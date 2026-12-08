//! Frame-local index reuse. Every hit compares CPU-cached source bytes, so in-frame
//! guest rewrites cannot reuse stale indices. Never reads write-combined GPU memory.
const SLOTS: usize = 4096;
const LIMIT: usize = 16 << 20;
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Key { pub address: u32, pub count: u32, pub wide: bool }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Value { pub offset: u32, pub lowest: u32, pub highest: u32 }
#[derive(Clone, Copy)]
struct Entry { key: Key, value: Value, start: usize, len: usize }
pub struct Cache {
    entries: Vec<Option<Entry>>, bytes: Vec<u8>,
    pub hits: u64, pub misses: u64,
}
fn slot(k: Key) -> usize {
    (k.address.wrapping_mul(0x9e3779b1).rotate_left(13) ^ k.count.wrapping_mul(0x85ebca6b) ^ u32::from(k.wide)) as usize & (SLOTS-1)
}
impl Cache {
    pub fn new() -> Self { Self { entries: vec![None; SLOTS], bytes: Vec::new(), hits: 0, misses: 0 } }
    pub fn begin_frame(&mut self) { self.entries.fill(None); self.bytes.clear(); }
    pub fn lookup(&mut self, key: Key, bytes: &[u8]) -> Option<Value> {
        if let Some(e)=self.entries[slot(key)] {
            if e.key==key && e.len==bytes.len() && self.bytes[e.start..e.start+e.len]==*bytes {
                self.hits+=1;return Some(e.value);
            }
        }
        self.misses+=1;None
    }
    pub fn insert(&mut self, key: Key, bytes: &[u8], value: Value) {
        if bytes.len()>LIMIT.saturating_sub(self.bytes.len()) {return;}
        let start=self.bytes.len();self.bytes.extend_from_slice(bytes);
        self.entries[slot(key)]=Some(Entry {key,value,start,len:bytes.len()});
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rewrites_formats_collisions_and_frame_reuse() {
        let mut c=Cache::new();let k=Key{address:0xa0001000,count:3,wide:false};
        let v=Value{offset:256,lowest:1,highest:3};let a=[0,1,0,2,0,3];
        assert_eq!(c.lookup(k,&a),None);c.insert(k,&a,v);assert_eq!(c.lookup(k,&a),Some(v));
        assert_eq!(c.lookup(k,&[0,1,0,4,0,3]),None);
        assert_eq!(c.lookup(Key{wide:true,..k},&a),None);
        assert_eq!(c.lookup(Key{count:2,..k},&a[..4]),None);
        let other=(1..100000).map(|n|Key{address:n,..k}).find(|&q|slot(q)==slot(k)&&q!=k).unwrap();
        c.insert(other,&a,Value{offset:512,..v});assert_eq!(c.lookup(k,&a),None);
        c.insert(k,&a,v);c.begin_frame();assert_eq!(c.lookup(k,&a),None);
    }
    #[test]
    fn bounded_storage_never_creates_partial_entries() {
        let mut c=Cache::new();let k=Key{address:1,count:1,wide:false};let v=Value{offset:1,lowest:0,highest:0};
        c.insert(k,&vec![7;LIMIT],v);c.insert(Key{address:2,..k},&[8],v);
        assert_eq!(c.bytes.len(),LIMIT);assert_eq!(c.lookup(Key{address:2,..k},&[8]),None);
    }
}
