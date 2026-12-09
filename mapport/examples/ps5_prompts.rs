//! Inspect owned fastfiles for native controller prompt assets. Never alters inputs.
use mw2_mapport::{fastfile, reader, rules, query, patch};
use mw2_mapport::tree::{Store, NodeId};
use std::path::Path;
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().collect();
    let file = args.get(1).ok_or("usage: ps5_prompts file.ff [node-id]")?;
    let ff = fastfile::read_fastfile(Path::new(file))?;
    if ff.pc { return Err("requires owned Xbox360 fastfile".into()); }
    let rules = rules::xbox()?;
    let mut st = Store::new();
    let _ = reader::read_tree(&mut st, rules, reader::xbox(), ff.zone.clone(), true)?;
    if args.get(2).is_some_and(|s| s == "allstrings") {
        for n in 0..st.count() {
            if let Some(v)=st.as_str(Some(NodeId(n as u32))) { println!("{n}\t{:?}",v.b); }
        }
        return Ok(());
    }
    if args.get(2).is_some_and(|s| s == "strings") {
        for n in 0..st.count() {
            if let Some(v)=st.as_str(Some(NodeId(n as u32))) {
                let upper=v.b.to_uppercase();
                if ["XBOX", "BUTTON", "BUMPER", "TRIGGER", "THUMBSTICK", "START", "BACK"].iter().any(|s|upper.contains(s)) {
                    println!("{n}\t{:?}",v.b);
                }
            }
        }
        return Ok(());
    }
    if args.get(2).is_some_and(|s| s == "labels") {
        let manifest=Path::new(args.get(3).ok_or("missing label manifest")?);
        let out=Path::new(args.get(4).ok_or("missing output fastfile")?);
        if out.exists() { return Err("output exists; use a fresh private path".into()); }
        let mut zone=ff.zone.clone();let mut changes=0;
        for line in std::fs::read_to_string(manifest)?.lines().filter(|l|!l.is_empty()) {
            let (old,new)=line.split_once('\t').ok_or("expected old label TAB new label")?;
            if new.len()>old.len() || old.is_empty() || old.contains('\0') || new.contains('\0') {return Err("label must fit original footprint".into());}
            let known=(0..st.count()).any(|n|st.as_str(Some(NodeId(n as u32))).is_some_and(|v|v.b==old));
            if !known {return Err(format!("not a parsed string: {old}").into());}
            let mut needle=old.as_bytes().to_vec();needle.push(0);
            let offsets:Vec<_>=zone.windows(needle.len()).enumerate().filter_map(|(i,b)|(b==needle).then_some(i)).collect();
            if offsets.len()!=1 {return Err(format!("label not unique: {old}").into());}
            let at=offsets[0];zone[at..at+old.len()].fill(b' ');zone[at..at+new.len()].copy_from_slice(new.as_bytes());changes+=1;
        }
        if changes==0 {return Err("no labels changed".into());}
        std::fs::write(out,fastfile::xbox_fastfile(&zone,&ff.table))?;
        if fastfile::read_fastfile(out)?.zone!=zone {return Err("label readback mismatch".into());}
        println!("verified {changes} labels, offsets unchanged: {}",out.display());return Ok(());
    }
    if args.get(2).is_some_and(|s| s == "replace") {
        use mw2_mapport::images::{self, Gpu};
        let manifest=Path::new(args.get(3).ok_or("missing replacement manifest")?);
        let out=Path::new(args.get(4).ok_or("missing output fastfile")?);
        if out.exists() { return Err("output exists; use a fresh private path".into()); }
        let mut zone=ff.zone.clone();
        let mut changes=0;
        for line in std::fs::read_to_string(manifest)?.lines().filter(|l| !l.is_empty()) {
            let (name,path)=line.split_once('\t').ok_or("expected image-name TAB rgba-path")?;
            let ids: Vec<_>=(0..st.count()).map(|n|NodeId(n as u32)).filter(|&id| st.as_struct(Some(id)).is_some_and(|s|s.ty.name()=="GfxImage")).collect();
            let mut matched=Vec::new();
            for id in ids { if query::name(&mut st,id).as_deref()==Some(name) { matched.push(id); } }
            if matched.len()!=1 { return Err(format!("image {name}: {} definitions",matched.len()).into()); }
            let id=matched[0];
            let levels=st.int(id,"levelCount")? as i32;
            if !(1..=15).contains(&levels) || st.int(id,"streaming")?!=0 {return Err("only embedded prompt textures supported".into());}
            let leaf=query::target(&st,st.child(id,"pixels")).ok_or("no pixels")?;
            let raw=&st.leaf(leaf).raw;
            let (w,h)=(st.int(id,"width")? as i32,st.int(id,"height")? as i32);
            let g=match st.int(id,"textureFormat")?&63 {6=>Gpu::Argb8,18=>Gpu::Dxt1,19=>Gpu::Dxt3,20=>Gpu::Dxt5,58=>Gpu::Dxt3a,59=>Gpu::Dxt5a,_=>return Err("unsupported format".into())};
            let rgba=std::fs::read(path)?;
            if rgba.len()!=w as usize*h as usize*4 {return Err(format!("{name}: RGBA size mismatch").into());}
            let mut old_mips=Vec::new();let mut new_mips=Vec::new();let mut changed_blocks=0;
            for mip in 0..levels {
            let (mw,mh)=((w>>mip).max(1),(h>>mip).max(1));
            let rgba=if mip==0 {rgba.clone()} else {images::resize_lanczos(&rgba,w,h,mw,mh)?};
            let linear=images::untile_mip(raw,w,h,g,mip,levels==1)?;
            let (w,h)=(mw,mh);
            let before=images::decode_pixels(&linear,w,h,g)?;
            let mut encoded=images::encode_pixels(&rgba,w,h,g)?;
            let fmt=images::format_of(g);let bw=fmt.block_width as usize;let bb=fmt.block_bytes as usize;
            let columns=(w as usize+bw-1)/bw;
            for block in 0..encoded.len()/bb {
                let (x,y)=((block%columns)*bw,(block/columns)*bw);
                let changed=(y..(y+bw).min(h as usize)).any(|yy| {
                    let a=(yy*w as usize+x)*4;let b=(yy*w as usize+(x+bw).min(w as usize))*4;
                    rgba[a..b]!=before[a..b]
                });
                if changed {changed_blocks+=1;} else {encoded[block*bb..(block+1)*bb].copy_from_slice(&linear[block*bb..(block+1)*bb]);}
            }
            old_mips.push(linear);new_mips.push(encoded);
            }
            let tiled_before=images::tile(&old_mips,w,h,g,levels==1);
            let tiled_after=images::tile(&new_mips,w,h,g,levels==1);
            if tiled_before.len()!=raw.len() || tiled_after.len()!=raw.len() {return Err("unexpected native texture layout".into());}
            let anchor=raw.chunks_exact(64).position(|b|b.iter().any(|&v|v!=b[0])).ok_or("no distinctive pixel anchor")?*64;
            let prefix=&raw[anchor..anchor+64];
            let offsets: Vec<_>=ff.zone.windows(64).enumerate().filter_map(|(found,b)| {
                let at=found.checked_sub(anchor)?;
                (b==prefix && ff.zone.get(at..at+raw.len())==Some(raw.as_slice())).then_some(at)
            }).collect();
            if offsets.len()!=1 {return Err(format!("{name}: pixel payload not unique ({})",offsets.len()).into());}
            let at=offsets[0];
            for i in 0..raw.len() {if tiled_before[i]!=tiled_after[i] {zone[at+i]=tiled_after[i];}}
            println!("{name}: {changed_blocks} changed blocks; existing format/dimensions/UVs retained");
            changes+=changed_blocks;
        }
        if changes==0 {return Err("no changed image blocks".into());}
        std::fs::write(out,fastfile::xbox_fastfile(&zone,&ff.table))?;
        let check=fastfile::read_fastfile(out)?;
        if check.zone!=zone {return Err("fastfile readback mismatch".into());}
        println!("verified private fastfile {}",out.display());
        return Ok(());
    }
    if let Some(node) = args.get(2) {
        let id = NodeId(node.parse()?);
        if id.0 as usize >= st.count() { return Err("node out of range".into()); }
        if let Some(out) = args.get(3) {
            let leaf = query::target(&st, st.child(id, if st.st(id).ty.name() == "Font_s" { "glyphs" } else { "pixels" })).ok_or("missing data")?;
            let raw = &st.leaf(leaf).raw;
            if st.st(id).ty.name() == "Font_s" {
                std::fs::write(out, raw)?;
            } else {
                use mw2_mapport::images::{self, Gpu};
                let (w,h)=(st.int(id,"width")? as i32,st.int(id,"height")? as i32);
                let g=match st.int(id,"textureFormat")? & 63 {
                    6=>Gpu::Argb8,18=>Gpu::Dxt1,19=>Gpu::Dxt3,20=>Gpu::Dxt5,58=>Gpu::Dxt3a,59=>Gpu::Dxt5a,
                    _=>return Err("unsupported image format".into())
                };
                let linear=images::untile_top(raw,w,h,g)?;
                let rgba=images::decode_pixels(&linear,w,h,g)?;
                std::fs::write(out,&rgba)?;
                println!("{w} {h} {}",rgba.len());
            }
        } else {
            for line in patch::show(&mut st, id, rules)? { println!("{line}"); }
        }
    } else {
        for n in 0..st.count() {
            let id = NodeId(n as u32);
            let Some(s) = st.as_struct(Some(id)) else { continue };
            let ty = s.ty.name().to_owned();
            if !["GfxImage", "Material", "Font_s"].contains(&ty.as_str()) { continue; }
            let name = if ty == "Font_s" {
                st.as_str(st.child(id, "fontName")).map(|s| s.b.clone())
            } else { query::name(&mut st, id) };
            println!("{n}\t{ty}\t{}",name.unwrap_or_default());
        }
    }
    Ok(())
}
