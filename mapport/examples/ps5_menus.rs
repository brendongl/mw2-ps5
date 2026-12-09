//! The PS5 port's menu changes, made from the player's own fastfiles. Never alters inputs.
//!
//!   ps5_menus probe <file.ff> <menu>          the items of a menu: index, kind, name, text
//!   ps5_menus roundtrip <file.ff>             read and write back, which must give the same zone
//!   ps5_menus patch <patch_mp.ff> <out.ff>    the main menu: Play Locally, System Link, Options
//!   ps5_menus ui <ui_mp.ff> <out.ff>          Game Setup's BOTS and the bot settings it opens,
//!                                             Options' DISPLAY, the sign-in screen without save devices
//!   ps5_menus list <file.ff>                  every menu of its menu lists
use mw2_mapport::reader::{self, WriteOptions};
use mw2_mapport::tree::{self, FOLLOWING, Memo, Node, NodeId, Roots, Store, Tree};
use mw2_mapport::{fastfile, patch, port, rules};
use std::path::Path;

type Res<T> = Result<T, Box<dyn std::error::Error>>;

fn load(file: &Path) -> Res<(Store, Tree, fastfile::Fastfile)> {
    let ff = fastfile::read_fastfile(file)?;
    if ff.pc {
        return Err("needs the 360's fastfile".into());
    }
    let mut st = Store::new();
    let (tree, _) = reader::read_tree(&mut st, rules::xbox()?, reader::xbox(), ff.zone.clone(), true)?;
    Ok((st, tree, ff))
}

fn kind(st: &Store, n: Option<NodeId>) -> String {
    match n.map(|n| st.node(n)) {
        None => "none".into(),
        Some(Node::Struct(s)) => format!("struct {}", s.ty.name()),
        Some(Node::Array(a)) => format!("array[{}]", a.items.len()),
        Some(Node::Leaf(_)) => "leaf".into(),
        Some(Node::Str(s)) => format!("str {:?}", s.b),
        Some(Node::PtrList(p)) => format!("ptrlist[{}]", p.items.len()),
        Some(Node::Ref(r)) => format!("ref rel {} -> {}", r.rel, kind_shallow(st, r.target)),
        Some(Node::Slot(_)) => "slot".into(),
        Some(Node::Entry(e)) => format!("entry {}", e.ty),
    }
}

fn kind_shallow(st: &Store, n: Option<NodeId>) -> String {
    match n.map(|n| st.node(n)) {
        Some(Node::Struct(s)) => format!("struct {}", s.ty.name()),
        Some(Node::Str(s)) => format!("str {:?}", s.b),
        Some(other) => format!("{:?}", std::mem::discriminant(other)),
        None => "none".into(),
    }
}

// The struct a path leads to: the one holding the number member `path.<number>` names.
fn at(st: &mut Store, root: NodeId, path: &str) -> Res<NodeId> {
    Ok(patch::resolve(st, root, path, rules::xbox()?)?.node)
}

fn set_text(st: &mut Store, holder: NodeId, member: &'static str, text: &str) -> Res<()> {
    let before = st.as_str(st.child(holder, member)).map(|s| s.b.clone());
    if before.is_none() {
        return Err(format!("{member} holds no string here").into());
    }
    put(st, holder, member, text)?;
    println!("  {member}: {:?} -> {text:?}", before.unwrap());
    Ok(())
}

// A string member given new text: written where the pointer is (a pointer that named an
// earlier string would otherwise keep naming it).
fn put(st: &mut Store, holder: NodeId, member: &'static str, text: impl AsRef<str>) -> Res<()> {
    let s = st.make_str(text.as_ref());
    st.set_child(holder, member, Some(s));
    st.set_ptr(holder, member, FOLLOWING)?;
    Ok(())
}

fn item_named(st: &mut Store, menu: NodeId, name: &str) -> Res<usize> {
    let list = st.as_ptr_list(st.child(menu, "items")).ok_or("no items")?.items.clone();
    let mut found = Vec::new();
    for (k, item) in list.iter().enumerate() {
        let Some(item) = *item else { continue };
        let window = st.sub(item, "window")?;
        let named = match st.child(window, "name").map(|n| st.node(n).clone()) {
            Some(Node::Str(s)) => s.b == name,
            Some(Node::Ref(r)) => st.as_str(r.target).is_some_and(|s| s.b == name),
            _ => false,
        };
        if named {
            found.push(k);
        }
    }
    match found[..] {
        [k] => Ok(k),
        _ => Err(format!("{} items named {name}", found.len()).into()),
    }
}

// Items the menu keeps but no one sees or reaches: a decoration (never focused), not
// visible, off the screen. Taking them out would leave pointers into them dangling: the
// stock file shares what an item holds with the items after it.
const WINDOW_VISIBLE: i64 = 0x4;
const WINDOW_DECORATION: i64 = 0x100000;
const ITEM_TYPE_TEXT: i64 = 0;
const ITEM_TYPE_BUTTON: i64 = 1;

fn hide_items(st: &mut Store, menu: NodeId, hide: &[usize]) -> Res<()> {
    for &k in hide {
        let item = self::item(st, menu, k)?;
        // A button no longer takes the cursor as text; other kinds keep their type, which
        // says what their typeData holds.
        if st.int(item, "type")? == ITEM_TYPE_BUTTON {
            st.set(item, "type", ITEM_TYPE_TEXT)?;
        }
        let window = st.sub(item, "window")?;
        let flags = st.int(window, "staticFlags")?;
        st.set(window, "staticFlags", flags | WINDOW_DECORATION)?;
        for p in 0..4 {
            let dynamic = st.int_at(window, "dynamicFlags", p)?;
            st.set_at(window, "dynamicFlags", dynamic & !WINDOW_VISIBLE, p)?;
        }
        let rect = st.sub(window, "rect")?;
        st.set_f(rect, "y", -2000.0)?;
    }
    println!("  hid items {hide:?}");
    Ok(())
}

// A struct inside another, by member names: "data.operand.internals.stringVal".
fn inner(st: &mut Store, mut n: NodeId, members: &str) -> Res<NodeId> {
    for m in members.split('.') {
        n = st.sub(n, m)?;
    }
    Ok(n)
}

fn item(st: &mut Store, menu: NodeId, k: usize) -> Res<NodeId> {
    own_entry(st, menu, "items", k)
}

fn items(st: &Store, menu: NodeId) -> Res<Vec<Option<NodeId>>> {
    Ok(st.as_ptr_list(st.child(menu, "items")).ok_or("no items")?.items.clone())
}

// Script k of an event handler set (an item's action, a menu's onOpen), made its own.
fn script(st: &mut Store, holder: NodeId, member: &'static str, k: usize) -> Res<NodeId> {
    let set = own(st, holder, member)?;
    let handler = own_entry(st, set, "eventHandlers", k)?;
    Ok(st.sub(handler, "eventData")?)
}

// An expression's string operand, entry k.
fn operand_string(st: &mut Store, holder: NodeId, statement: &'static str, k: usize) -> Res<NodeId> {
    let own_statement = own(st, holder, statement)?;
    if st.as_ref(st.child(own_statement, "entries")).is_some() {
        return Err(format!("{statement}'s entries are shared").into());
    }
    let entry = at(st, own_statement, &format!("entries[{k}].type"))?;
    inner(st, entry, "data.operand.internals.stringVal")
}

// An item's place, y: its rect, and its rectClient, which the game draws from: where it is
// in its menu, whose top is at `origin`.
fn set_y(st: &mut Store, it: NodeId, y: f64, origin: f64) -> Res<()> {
    let rect = inner(st, it, "window.rect")?;
    st.set_f(rect, "y", y)?;
    let client = inner(st, it, "window.rectClient")?;
    st.set_f(client, "y", y - origin)?;
    Ok(())
}

fn set_h(st: &mut Store, it: NodeId, h: f64) -> Res<()> {
    for r in ["window.rect", "window.rectClient"] {
        let rect = inner(st, it, r)?;
        st.set_f(rect, "h", h)?;
    }
    Ok(())
}

fn y_of(st: &mut Store, it: NodeId) -> Res<f64> {
    let rect = inner(st, it, "window.rect")?;
    Ok(st.f(rect, "y")?)
}

// A copy of a menu under another name. Other assets it points at (its materials) stay
// shared: the copy points at them.
fn copy_menu(st: &mut Store, menu: NodeId, name: &str) -> Res<NodeId> {
    let copy = copy_owned(st, menu)?;
    let window = st.sub(copy, "window")?;
    put(st, window, "name", name)?;
    Ok(copy)
}

// A struct a pointer names that was written earlier, elsewhere (data the stock menus
// share): what an edit must not change in place.
fn shared_struct(st: &Store, x: NodeId) -> Option<NodeId> {
    let r = st.as_ref(Some(x))?;
    let t = r.target?;
    let s = st.as_struct(Some(t))?;
    (r.rel == 0 && !s.is_asset() && s.owner().is_none()).then_some(t)
}

// A struct member a holder points at, made the holder's own first: when the pointer names
// a struct written earlier (stock menus share items, scripts and expressions), it is
// given a copy of it, written where the pointer is, so an edit changes nothing else.
fn own(st: &mut Store, holder: NodeId, member: &'static str) -> Res<NodeId> {
    let x = st.child(holder, member).ok_or_else(|| format!("no {member}"))?;
    if let Some(t) = shared_struct(st, x) {
        let copy = copy_owned(st, t)?;
        st.set_child(holder, member, Some(copy));
        st.set_ptr(holder, member, FOLLOWING)?;
        return Ok(copy);
    }
    if !st.is_struct(Some(x)) {
        return Err(format!("{member} is {}", kind(st, Some(x))).into());
    }
    Ok(x)
}

// The same for entry k of a list of pointers to structs.
fn own_entry(st: &mut Store, holder: NodeId, member: &'static str, k: usize) -> Res<NodeId> {
    let list = st.child(holder, member).ok_or_else(|| format!("no {member}"))?;
    let p = st.as_ptr_list(Some(list)).ok_or_else(|| format!("{member} is no list of pointers"))?;
    let x = p.items.get(k).copied().flatten().ok_or_else(|| format!("{member}[{k}] is null"))?;
    if let Some(t) = shared_struct(st, x) {
        let copy = copy_owned(st, t)?;
        let p = st.ptr_list_mut(list);
        p.items[k] = Some(copy);
        if let Some(r) = p.raw.as_mut() {
            r[k] = FOLLOWING;
        }
        return Ok(copy);
    }
    if !st.is_struct(Some(x)) {
        return Err(format!("{member}[{k}] is {}", kind(st, Some(x))).into());
    }
    Ok(x)
}

// A copy of what a struct holds itself; what it points back at, and other assets, it
// shares with the original.
fn copy_owned(st: &mut Store, menu: NodeId) -> Res<NodeId> {
    // What the menu holds itself: reached from it without following a pointer back to
    // earlier data. Everything else it reaches (other menus' items, assets) is shared.
    let mut own = std::collections::HashSet::new();
    let mut stack = vec![menu];
    while let Some(n) = stack.pop() {
        if !own.insert(n) {
            continue;
        }
        if n != menu && st.as_struct(Some(n)).is_some_and(|s| s.is_asset()) {
            continue;
        }
        match st.node(n) {
            Node::Struct(s) => {
                if let Some(c) = s.ch() {
                    stack.extend(st.children(c).items.iter().filter_map(|(_, v)| *v));
                }
                stack.extend(s.lates().iter().filter_map(|l| l.n));
                // Its embedded structs, and what they point at.
                stack.extend(s.views().iter().map(|v| v.s));
            }
            Node::Array(a) => stack.extend(a.items.iter().flatten().copied()),
            Node::PtrList(p) => stack.extend(p.items.iter().flatten().copied()),
            Node::Slot(x) => stack.extend(x.asset),
            _ => {}
        }
    }
    let mut memo = Memo::new();
    for n in tree::collect(st, Roots::One(Some(menu)))? {
        let shared = !own.contains(&n) || (n != menu && st.as_struct(Some(n)).is_some_and(|s| s.is_asset()));
        if shared {
            memo.insert(n, Some(n));
        }
    }
    let before = st.count();
    let copy = st.deep_copy_struct(menu, Some(&mut memo))?;
    // A pointer of the copy to something the copy made but does not hold (data the
    // original shares with itself through a pointer: a string met before) points at the
    // original's instead, which is written before the copy.
    let original: std::collections::HashMap<NodeId, NodeId> =
        memo.iter().filter_map(|(&o, &c)| c.filter(|&c| c != o).map(|c| (c, o))).collect();
    let mut held = std::collections::HashSet::new();
    let mut stack = vec![copy];
    while let Some(n) = stack.pop() {
        if !held.insert(n) {
            continue;
        }
        match st.node(n) {
            Node::Struct(s) => {
                if let Some(c) = s.ch() {
                    stack.extend(st.children(c).items.iter().filter_map(|(_, v)| *v));
                }
                stack.extend(s.lates().iter().filter_map(|l| l.n));
                stack.extend(s.views().iter().map(|v| v.s));
            }
            Node::Array(a) => stack.extend(a.items.iter().flatten().copied()),
            Node::PtrList(p) => stack.extend(p.items.iter().flatten().copied()),
            Node::Slot(x) => stack.extend(x.asset),
            _ => {}
        }
    }
    for &n in &held {
        let Some(t) = st.as_ref(Some(n)).and_then(|r| r.target) else { continue };
        if t.0 as usize >= before && !held.contains(&t) {
            let o = *original.get(&t).ok_or("a pointer of the copy to something new")?;
            st.reference_mut(n).target = Some(o);
        }
    }
    Ok(copy)
}

// The items after `at` given copies of item `from`, `count` of them.
fn add_items(st: &mut Store, menu: NodeId, from: usize, after: usize, count: usize) -> Res<Vec<usize>> {
    let list = st.child(menu, "items").ok_or("no items")?;
    let mut p = st.as_ptr_list(Some(list)).ok_or("items is no list")?.clone();
    let source = p.items[from].ok_or("no item to copy")?;
    let raw = p.raw.as_ref().map(|r| r[from]);
    let mut made = Vec::new();
    for k in 0..count {
        let copy = copy_owned(st, source)?;
        p.items.insert(after + 1 + k, Some(copy));
        if let (Some(r), Some(v)) = (p.raw.as_mut(), raw) {
            r.insert(after + 1 + k, v);
        }
        made.push(after + 1 + k);
    }
    let n = p.items.len();
    let list = st.make_ptr_list(p.items, p.raw);
    st.set_child(menu, "items", Some(list));
    st.set(menu, "itemCount", n as i64)?;
    Ok(made)
}

// A menu list given one more menu.
fn list_add(st: &mut Store, list: NodeId, menu: NodeId) -> Res<()> {
    let menus = st.child(list, "menus").ok_or("the list has no menus")?;
    let mut p = st.as_ptr_list(Some(menus)).ok_or("menus is no list")?.clone();
    let raw = p.raw.as_ref().and_then(|r| r.last().copied());
    p.items.push(Some(menu));
    if let Some(r) = p.raw.as_mut() {
        r.push(raw.unwrap_or(FOLLOWING));
    }
    let n = p.items.len();
    let made = st.make_ptr_list(p.items, p.raw);
    st.set_child(list, "menus", Some(made));
    st.set(list, "menuCount", n as i64)?;
    Ok(())
}

// One entry of a fixed array of string pointers (multiDef_s's dvarList, dvarStr): the
// pointer says whether a string follows.
fn set_strings(st: &mut Store, holder: NodeId, member: &'static str, texts: &[Option<&str>]) -> Res<()> {
    let list = st.child_at(holder, member, &[]).ok_or("no list of strings")?;
    let p = st.as_ptr_list(Some(list)).ok_or("not a list of strings")?.clone();
    if texts.len() != p.items.len() {
        return Err(format!("{member} has {} entries", p.items.len()).into());
    }
    let mut items = Vec::new();
    let mut raw = Vec::new();
    for t in texts {
        match t {
            Some(t) => {
                items.push(Some(st.make_str(*t)));
                raw.push(FOLLOWING);
            }
            None => {
                items.push(None);
                raw.push(0);
            }
        }
    }
    let made = st.make_ptr_list(items, Some(raw.clone()));
    st.set_child_at(holder, member, Some(made), &[]);
    for (k, r) in raw.iter().enumerate() {
        st.set_ptr_at(holder, member, *r, k)?;
    }
    Ok(())
}

fn write(st: &mut Store, tree: &Tree, out: &Path) -> Res<()> {
    if out.exists() {
        return Err(format!("{} exists; give a new path", out.display()).into());
    }
    // A copied menu points at the same materials as its original: each is written once,
    // and met again, named by the pointer that first held it, as stock files do.
    let options = WriteOptions { dedupe: true, ..WriteOptions::default() };
    let written = reader::write_tree(st, tree, rules::xbox()?, reader::xbox(), &options, Some(&tree.header))?;
    let table = port::pak_table(st, written.written)?;
    let file = fastfile::xbox_fastfile(&written.zone, &table);
    // It must read back, and write back the same.
    let mut check = Store::new();
    let (back, _) = reader::read_tree(&mut check, rules::xbox()?, reader::xbox(), written.zone.clone(), false)?;
    let again = WriteOptions { keep_bytes: true, ..WriteOptions::default() };
    let rewritten = reader::write_tree(&mut check, &back, rules::xbox()?, reader::xbox(), &again, Some(&back.header))?;
    if rewritten.zone != written.zone {
        return Err("the file written does not write back the same".into());
    }
    std::fs::write(out, &file)?;
    if fastfile::read_fastfile(out)?.zone != written.zone {
        return Err("the file written does not read back".into());
    }
    println!("wrote {} ({} bytes, zone {} bytes)", out.display(), file.len(), written.zone.len());
    Ok(())
}

// The multiplayer's main menu (patch_mp.ff, title update 6): no Download Content, Xbox LIVE or
// Main Menu (the campaign, which this port does not start), and Split Screen called Play
// Locally, the first button and the one focused.
fn main_menu(st: &mut Store, tree: &Tree) -> Res<()> {
    let (menu, _) = patch::find_asset(st, tree, "menu", "main")?;
    println!("menu main");
    let download = item_named(st, menu, "button_download_content")?;
    let live = item_named(st, menu, "button_xboxlive")?;
    let local = item_named(st, menu, "splitscreen")?;
    let link = item_named(st, menu, "system_link")?;
    let options = item_named(st, menu, "button_main_options")?;
    let campaign = item_named(st, menu, "button_main_singleplayer")?;
    // The "new" badge beside Download Content and the line above Options: the items
    // between, unnamed.
    let (badge, line) = (download + 1, link + 1);
    if !(badge == live - 1 && line == options - 1 && local == live + 1 && link == local + 1) {
        return Err("the main menu is not laid out as title update 6's".into());
    }
    let it = item(st, menu, local)?;
    set_text(st, it, "text", "PLAY LOCALLY")?;
    let window = st.sub(menu, "window")?;
    let rect = st.sub(window, "rect")?;
    let origin = st.f(rect, "y")?;
    for (k, y) in [(local, 28.0), (link, 48.0), (line, 68.0), (options, 68.0)] {
        let it = item(st, menu, k)?;
        set_y(st, it, y, origin)?;
    }
    let data = script(st, menu, "onOpen", 0)?;
    let script = st.as_str(st.child(data, "unconditionalScript")).ok_or("onOpen has no script")?.b.clone();
    if !script.contains("\"setFocus\" \"button_xboxlive\"") {
        return Err(format!("main's onOpen is {script:?}").into());
    }
    set_text(st, data, "unconditionalScript", &script.replace("button_xboxlive", "splitscreen"))?;
    hide_items(st, menu, &[download, badge, live, campaign])
}

// ---- the bots ---------------------------------------------------------------------------

// A setting of the bot menu: its row's label, the dvar its row shows, and its choices:
// (label, the value shown, the commands it runs).
struct Setting {
    label: &'static str,
    popup: &'static str,
    dvar: &'static str,
    choices: Vec<(String, String, String)>,
}

fn setdvars(pairs: &[(&str, &str)]) -> String {
    pairs.iter().map(|(d, v)| format!("\"setdvar\" \"{d}\" \"{v}\" ; ")).collect()
}

fn settings() -> Vec<Setting> {
    let mut count = vec![(
        "Fill the Map".to_string(),
        "map".to_string(),
        setdvars(&[("ui_bots_count", "map"), ("bots_manage_fill_mode", "2"), ("bots_manage_fill_kick", "1")]),
    )];
    count.push((
        "None".into(),
        "0".into(),
        setdvars(&[
            ("ui_bots_count", "0"),
            ("bots_manage_fill_mode", "1"),
            ("bots_manage_fill", "0"),
            ("bots_manage_fill_kick", "1"),
        ]),
    ));
    for n in [1, 2, 3, 4, 5, 6, 8, 10, 12, 14] {
        let v = n.to_string();
        count.push((
            v.clone(),
            v.clone(),
            setdvars(&[
                ("ui_bots_count", &v),
                ("bots_manage_fill_mode", "1"),
                ("bots_manage_fill", &v),
                ("bots_manage_fill_kick", "1"),
            ]),
        ));
    }
    let skill = [("Mixed", "0"), ("Recruit", "1"), ("Regular", "3"), ("Hardened", "5"), ("Veteran", "7")]
        .iter()
        .map(|(l, v)| (l.to_string(), v.to_string(), setdvars(&[("bots_skill", v)])))
        .collect();
    let teams = vec![
        (
            "Mixed".to_string(),
            "mixed".to_string(),
            setdvars(&[("ui_bots_team", "mixed"), ("bots_team", "autoassign"), ("bots_team_force", "0")]),
        ),
        (
            "Players vs Bots".to_string(),
            "vs".to_string(),
            setdvars(&[("ui_bots_team", "vs"), ("bots_team", "axis"), ("bots_team_force", "1")]),
        ),
    ];
    vec![
        Setting { label: "Number of Bots:", popup: "settings_bots_count", dvar: "ui_bots_count", choices: count },
        Setting { label: "Difficulty:", popup: "settings_bots_skill", dvar: "bots_skill", choices: skill },
        Setting { label: "Teams:", popup: "settings_bots_team", dvar: "ui_bots_team", choices: teams },
    ]
}

const ROW: f64 = 18.0; // the rules screen's rows
const CHOICE: f64 = 15.0; // a choice popup's

// A choice popup, made from the rules screen's time limit one: its choices, its frame
// fitted to them, at row `row` of the screen.
fn choice_popup(st: &mut Store, template: NodeId, setting: &Setting, row: usize) -> Res<NodeId> {
    let popup = copy_menu(st, template, setting.popup)?;
    // Items 11-15 are the stock choices, 16 a blank one; 2-10 the frame.
    let stock = 5;
    let first = 11;
    let n = setting.choices.len();
    if n > stock {
        add_items(st, popup, first + stock - 1, first + stock - 1, n - stock)?;
    }
    let all = items(st, popup)?.len();
    let dy = row as f64 * ROW;
    for k in 0..all {
        let it = item(st, popup, k)?;
        // Its rect moves with the popup; its rectClient, relative to it, stays.
        let y = y_of(st, it)?;
        let rect = inner(st, it, "window.rect")?;
        st.set_f(rect, "y", y + dy)?;
    }
    let window = st.sub(popup, "window")?;
    let rect = st.sub(window, "rect")?;
    let y = st.f(rect, "y")?;
    st.set_f(rect, "y", y + dy)?;
    let top = 46.0 + dy;
    let h = n as f64 * CHOICE + 10.0;
    for k in [2, 6, 10] {
        let it = item(st, popup, k)?;
        set_h(st, it, h)?;
    }
    for k in [7, 8, 9] {
        let it = item(st, popup, k)?;
        set_y(st, it, top + h, top)?;
    }
    for (c, (label, value, commands)) in setting.choices.iter().enumerate() {
        let it = item(st, popup, first + c)?;
        set_y(st, it, top + c as f64 * CHOICE, top)?;
        put(st, it, "text", label.as_str())?;
        put(st, it, "dvarTest", setting.dvar)?;
        put(st, it, "enableDvar", format!("{value} "))?;
        let shown = operand_string(st, it, "visibleExp", 1)?;
        put(st, shown, "string", label.as_str())?;
        let data = script(st, it, "action", 0)?;
        put(st, data, "unconditionalScript", format!("{commands}\"play\" \"mouse_click\" ; \"close\" \"self\" ; "))?;
    }
    // The rest blank, as the stock popup's last: shown only when their text isn't empty,
    // so neither drawn nor reached.
    for k in first + n..all {
        let blank = item(st, popup, k)?;
        put(st, blank, "text", "")?;
        put(st, blank, "dvarTest", setting.dvar)?;
        put(st, blank, "enableDvar", "")?;
        let shown = operand_string(st, blank, "visibleExp", 1)?;
        put(st, shown, "string", "")?;
    }
    let data = script(st, popup, "onOpen", 0)?;
    put(st, data, "unconditionalScript", format!("\"focusFirst\" ; \"setfocusbydvar\" \"{}\" ; ", setting.dvar))?;
    println!("  {}: {n} choices at row {row}", setting.popup);
    Ok(popup)
}

// A settings screen of three rows, made from deathmatch's rules screen: its first rows,
// the rest hidden. The bots' and the display's.
fn rules_screen(st: &mut Store, template: NodeId, name: &str, title: &str, heading: &str, settings: &[Setting], back: &str) -> Res<NodeId> {
    let menu = copy_menu(st, template, name)?;
    // The title, and the first panel's heading.
    for (k, text) in [(5, title), (24, heading)] {
        let it = item(st, menu, k)?;
        let shown = operand_string(st, it, "textExp", 1)?;
        put(st, shown, "string", text)?;
    }
    // Rows: a button (label, opens the choices) and a multi item showing the value.
    let rows = [(25, 26), (27, 28), (30, 31)];
    for (r, ((button, shown), setting)) in rows.iter().zip(settings).enumerate() {
        let y = 46.0 + r as f64 * ROW;
        let b = item(st, menu, *button)?;
        set_y(st, b, y, 0.0)?;
        put(st, b, "text", setting.label)?;
        put(st, b, "dvar", setting.dvar)?;
        let data = script(st, b, "action", 1)?;
        put(st, data, "unconditionalScript", format!("\"open\" \"{}\" ; \"play\" \"mouse_click\" ; ", setting.popup))?;
        let m = item(st, menu, *shown)?;
        set_y(st, m, y, 0.0)?;
        put(st, m, "dvar", setting.dvar)?;
        let td = st.sub(m, "typeData")?;
        let multi = own(st, td, "multi")?;
        let labels: Vec<Option<&str>> = (0..32).map(|k| setting.choices.get(k).map(|c| c.0.as_str())).collect();
        let values: Vec<Option<&str>> = (0..32).map(|k| setting.choices.get(k).map(|c| c.1.as_str())).collect();
        set_strings(st, multi, "dvarList", &labels)?;
        set_strings(st, multi, "dvarStr", &values)?;
        st.set(multi, "count", setting.choices.len() as i64)?;
    }
    // Everything else of the rules screen: the second row of the first panel's, the other
    // panels' rows and headings, and the lower panel's frame.
    let mut hide: Vec<usize> = (15..=23).collect();
    hide.extend([29]);
    hide.extend(32..=59);
    hide.retain(|k| ![30, 31].contains(k));
    hide_items(st, menu, &hide)?;
    // Back (Circle) closed the screen it was copied from by name; close this one, and
    // open what it came from when that closed for it.
    let esc = script(st, menu, "onESC", 0)?;
    put(st, esc, "unconditionalScript", format!("\"close\" \"{name}\" ; {back}"))?;
    println!("  {name}: {} rows", settings.len());
    Ok(menu)
}

// ---- the display ------------------------------------------------------------------------

// Options > DISPLAY: what src/runtime/display.rs reads at the next start. Each choice runs
// `ps5_display <setting> <value>`, which the runtime saves (hooks/display_command.rs).
fn display_settings() -> Vec<Setting> {
    let choice = |label: &str, key: &str, dvar: &str, value: &str| {
        (label.to_string(), value.to_string(), format!("\"setdvar\" \"{dvar}\" \"{value}\" ; \"exec\" \"ps5_display {key} {value}\" ; "))
    };
    let output = [("4K (2160p)", "2160"), ("1440p", "1440"), ("1080p", "1080")]
        .iter()
        .map(|(l, v)| choice(l, "output", "ui_ps5_output", v))
        .collect();
    let render = [
        ("4K (2160p)", "2160"),
        ("3264x1836", "1836"),
        ("2880x1620", "1620"),
        ("1440p", "1440"),
        ("1080p", "1080"),
    ]
    .iter()
    .map(|(l, v)| choice(l, "render", "ui_ps5_render", v))
    .collect();
    let aa = [("Auto", "auto"), ("On", "on"), ("Off", "off")].iter().map(|(l, v)| choice(l, "aa", "ui_ps5_aa", v)).collect();
    vec![
        Setting { label: "Screen Output:", popup: "settings_display_output", dvar: "ui_ps5_output", choices: output },
        Setting { label: "Render Resolution:", popup: "settings_display_render", dvar: "ui_ps5_render", choices: render },
        Setting { label: "Anti-Aliasing:", popup: "settings_display_aa", dvar: "ui_ps5_aa", choices: aa },
    ]
}

// Options (the controls menu) gets DISPLAY below its last row, a copy of its first
// button (THUMBSTICK LAYOUT), which opens settings_display.
fn options_display(st: &mut Store, tree: &Tree) -> Res<()> {
    let (menu, _) = patch::find_asset(st, tree, "menu", "controls")?;
    println!("menu controls");
    let gamma = item_named(st, menu, "slider_r_gamma")?;
    let made = add_items(st, menu, 8, gamma, 1)?[0];
    let it = item(st, menu, made)?;
    set_y(st, it, 208.0, 0.0)?;
    put(st, it, "text", "DISPLAY")?;
    let data = script(st, it, "action", 1)?;
    put(st, data, "unconditionalScript", "\"close\" \"controls\" ; \"open\" \"settings_display\" ; ")?;
    println!("  {made}: DISPLAY, opens settings_display");
    Ok(())
}

// ---- split screen sign-in --------------------------------------------------------------

// The sign-in screen's Triangle Select Save Device and "Sign in to save your progress.":
// this port saves to the console by itself. Four panels, a copy of each.
fn signin_screen(st: &mut Store, tree: &Tree) -> Res<()> {
    let (menu, _) = patch::find_asset(st, tree, "menu", "menu_splitscreensignin")?;
    println!("menu menu_splitscreensignin");
    let list = items(st, menu)?;
    let mut hide = Vec::new();
    for k in 0..list.len() {
        let it = item(st, menu, k)?;
        let text = match st.child(it, "text").map(|n| st.node(n).clone()) {
            Some(Node::Str(s)) => Some(s.b),
            Some(Node::Ref(r)) => st.as_str(r.target).map(|s| s.b.clone()),
            _ => None,
        };
        if text.is_some_and(|t| t == "@XBOXLIVE_SELECTSAVEDEVICE_CAPS" || t == "@XBOXLIVE_SIGN_IN_TO_SAVE") {
            hide.push(k);
        }
    }
    if hide.len() != 8 {
        return Err(format!("menu_splitscreensignin: {} save device items, not 8", hide.len()).into());
    }
    hide_items(st, menu, &hide)
}

// Game Setup's fourth button, Xbox LIVE unlocks (online stats, which this port has none
// of), becomes BOTS.
fn game_setup(st: &mut Store, tree: &Tree) -> Res<()> {
    let (menu, _) = patch::find_asset(st, tree, "menu", "popup_gamesetup")?;
    let k = item_named(st, menu, "settings_offlineoptions")?;
    let it = item(st, menu, k)?;
    println!("menu popup_gamesetup");
    // Its text comes from an expression (the dvar it toggles); BOTS is plain text.
    st.set_child(it, "textExp", None);
    st.set_ptr(it, "textExp", 0)?;
    put(st, it, "text", "BOTS")?;
    st.set_ptr(it, "text", FOLLOWING)?;
    let set = own(st, it, "action")?;
    let handlers = st.child(set, "eventHandlers").ok_or("no handlers")?;
    let p = st.as_ptr_list(Some(handlers)).ok_or("handlers is no list")?.clone();
    let first = p.items[0];
    let made = st.make_ptr_list(vec![first], p.raw.map(|r| vec![r[0]]));
    st.set_child(set, "eventHandlers", Some(made));
    st.set(set, "eventHandlerCount", 1)?;
    let data = script(st, it, "action", 0)?;
    put(st, data, "unconditionalScript", "\"play\" \"mouse_click\" ; \"open\" \"settings_bots\" ; ")?;
    println!("  {k}: Xbox LIVE unlocks -> BOTS, opens settings_bots");
    Ok(())
}

// The split screen setup screen's title.
fn setup_title(st: &mut Store, tree: &Tree) -> Res<()> {
    for (menu_name, text) in [("menu_gamesetup_splitscreen", "@MENU_SPLIT_SCREEN_SETUP")] {
        let (menu, _) = patch::find_asset(st, tree, "menu", menu_name)?;
        let list = items(st, menu)?;
        let mut done = 0;
        for k in 0..list.len() {
            let it = item(st, menu, k)?;
            if st.as_str(st.child(it, "text")).is_some_and(|s| s.b == text) {
                println!("menu {menu_name}");
                set_text(st, it, "text", "PLAY LOCALLY")?;
                done += 1;
            }
        }
        if done != 1 {
            return Err(format!("{menu_name}: {done} titles {text}").into());
        }
    }
    Ok(())
}

fn ui(st: &mut Store, tree: &Tree) -> Res<()> {
    game_setup(st, tree)?;
    setup_title(st, tree)?;
    let (rules, _) = patch::find_asset(st, tree, "menu", "settings_quick_dm")?;
    let (choices, _) = patch::find_asset(st, tree, "menu", "settings_quick_dm_@mpui_rules_time_limit")?;
    let (list, _) = patch::find_asset(st, tree, "menufile", "ui_mp/menus.txt")?;
    options_display(st, tree)?;
    signin_screen(st, tree)?;
    println!("new menus");
    for (name, title, heading, settings, back) in [
        ("settings_bots", "BOTS", "Bots", settings(), ""),
        ("settings_display", "DISPLAY", "Applies at next start", display_settings(), "\"open\" \"controls\" ; "),
    ] {
        let screen = rules_screen(st, rules, name, title, heading, &settings, back)?;
        list_add(st, list, screen)?;
        for (row, setting) in settings.iter().enumerate() {
            let popup = choice_popup(st, choices, setting, row)?;
            list_add(st, list, popup)?;
        }
    }
    Ok(())
}

fn main() -> Res<()> {
    let args: Vec<String> = std::env::args().collect();
    match args.get(1).map(String::as_str) {
        Some("probe") => {
            let (mut st, tree, _) = load(Path::new(&args[2]))?;
            let (menu, _) = patch::find_asset(&mut st, &tree, "menu", &args[3])?;
            let items = st.child(menu, "items");
            println!("items: {}", kind(&st, items));
            if let Some(list) = st.as_ptr_list(items).map(|p| p.items.clone()) {
                for (k, item) in list.iter().enumerate() {
                    let Some(item) = *item else { continue };
                    let window = st.sub(item, "window")?;
                    println!(
                        "{k}: {} name {} text {} y {}",
                        kind(&st, Some(item)),
                        kind(&st, st.child(window, "name")),
                        kind(&st, st.child(item, "text")),
                        {
                            let r = st.sub(window, "rect")?;
                            st.f(r, "y")?
                        }
                    );
                }
            }
            Ok(())
        }
        Some("list") => {
            let (mut st, tree, _) = load(Path::new(&args[2]))?;
            for &e in &tree.assets {
                let (t, asset) = {
                    let entry = st.entry(e);
                    (entry.ty.clone(), entry.asset)
                };
                let Some(a) = asset.filter(|&a| st.is_struct(Some(a))) else { continue };
                if t != "menufile" {
                    continue;
                }
                let file = patch::asset_name(&mut st, a).unwrap_or_default();
                let menus = st.child(a, "menus");
                let menus = st.as_ref(menus).and_then(|r| r.target).or(menus);
                for m in st.as_ptr_list(menus).map(|p| p.items.clone()).unwrap_or_default().into_iter().flatten() {
                    let m = st.as_ref(Some(m)).and_then(|r| r.target).unwrap_or(m);
                    if st.is_struct(Some(m)) {
                        println!("{file}\t{}", patch::asset_name(&mut st, m).unwrap_or_default());
                    }
                }
            }
            Ok(())
        }
        Some("events") => {
            let (mut st, tree, _) = load(Path::new(&args[2]))?;
            let (menu, _) = patch::find_asset(&mut st, &tree, "menu", &args[3])?;
            fn res(st: &Store, x: NodeId) -> NodeId {
                st.as_ref(Some(x)).and_then(|r| r.target).unwrap_or(x)
            }
            fn dump(st: &mut Store, set: Option<NodeId>, depth: usize) {
                let Some(set) = set else { return };
                let set = res(st, set);
                let Some(list) = st.as_ptr_list(st.child(set, "eventHandlers")).map(|p| p.items.clone()) else {
                    return;
                };
                for h in list.into_iter().flatten() {
                    let h = res(st, h);
                    let ty = st.int(h, "eventType").unwrap_or(-1);
                    let data = st.sub(h, "eventData").ok();
                    let text = data
                        .and_then(|d| st.child(d, "unconditionalScript"))
                        .and_then(|x| st.as_str(Some(res(st, x))).map(|s| s.b.clone()));
                    println!("{}type {ty} {:?}", "  ".repeat(depth), text);
                    if ty == 1 || ty == 3 {
                        if let Some(d) = data {
                            if let Some(c) = st.child(d, "conditionalScript") {
                                let c = res(st, c);
                                let e = st.child(c, "eventHandlerSet");
                                dump(st, e, depth + 1);
                            }
                            let e = st.child(d, "elseScript");
                            dump(st, e, depth + 1);
                        }
                    }
                }
            }
            for m in ["onOpen", "onCloseRequest", "onClose", "onESC"] {
                println!("{m}:");
                let x = st.child(menu, m);
                dump(&mut st, x, 1);
            }
            let list = st.as_ptr_list(st.child(menu, "items")).map(|p| p.items.clone()).unwrap_or_default();
            for (k, it) in list.into_iter().enumerate() {
                let Some(it) = it else { continue };
                let it = res(&st, it);
                for m in ["action", "onFocus", "leaveFocus", "onAccept", "mouseEnter"] {
                    let x = st.child(it, m);
                    if x.is_some() {
                        println!("item {k} {m}:");
                        dump(&mut st, x, 1);
                    }
                }
            }
            Ok(())
        }
        Some("roundtrip") => {
            let (mut st, tree, ff) = load(Path::new(&args[2]))?;
            let options = WriteOptions { keep_bytes: true, ..WriteOptions::default() };
            let written =
                reader::write_tree(&mut st, &tree, rules::xbox()?, reader::xbox(), &options, Some(&tree.header))?;
            println!(
                "zone {} bytes, written {} bytes, same: {}",
                ff.zone.len(),
                written.zone.len(),
                written.zone == ff.zone
            );
            Ok(())
        }
        Some("patch") => {
            let (mut st, tree, _) = load(Path::new(&args[2]))?;
            main_menu(&mut st, &tree)?;
            write(&mut st, &tree, Path::new(&args[3]))
        }
        Some("ui") => {
            let (mut st, tree, _) = load(Path::new(&args[2]))?;
            ui(&mut st, &tree)?;
            write(&mut st, &tree, Path::new(&args[3]))
        }
        _ => Err("usage: ps5_menus probe|list|events|roundtrip|patch|ui ...".into()),
    }
}
