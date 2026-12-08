//! Convert shader-relative 16-vector blocks to physical constant-file blocks.
//! An unaligned window can span two physical blocks for each relative block.
pub fn physical_blocks(base: u32, relative: u32) -> u32 {
    debug_assert!(base <= 256);
    let relative = relative & 0xffff;
    let first = (relative as u64) << (base / 16);
    let mask = if base % 16 == 0 { first } else { first | (first << 1) };
    debug_assert!(mask <= u32::MAX as u64);
    mask as u32
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn matches_each_constant_for_every_window_and_single_block() {
        for base in 0..=256 {
            for block in 0..16 {
                let mut expected=0;
                for v in 0..16 {expected |= 1 << ((base+block*16+v)/16);}
                assert_eq!(physical_blocks(base,1<<block),expected);
            }
            assert_eq!(physical_blocks(base,0),0);
            let expected=(0..256).fold(0,|m,v|m | (1<<((base+v)/16)));
            assert_eq!(physical_blocks(base,0xffff),expected);
        }
    }
}
