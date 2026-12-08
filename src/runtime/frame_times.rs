// Bounded nearest-rank frame-time quantiles. Each finite result is an upper
// bound at 0.1 ms resolution. The last bin is overflow, never a false bound.
const STEP_NS: u64 = 100_000;
const BINS: usize = 10_001;

pub struct FrameTimes {
    bins: [u64; BINS],
    count: u64,
}

impl FrameTimes {
    pub const fn new() -> Self { Self { bins: [0; BINS], count: 0 } }
    pub fn record(&mut self, ns: u64) {
        let bin = ns.div_ceil(STEP_NS).min((BINS - 1) as u64) as usize;
        self.bins[bin] += 1;
        self.count += 1;
    }
    pub fn upper_ms(&self, percentile: u32) -> f64 {
        if self.count == 0 || percentile == 0 || percentile > 100 { return f64::NAN; }
        let rank = (u128::from(self.count) * u128::from(percentile)).div_ceil(100);
        let mut seen = 0u128;
        for (bin, count) in self.bins.iter().enumerate() {
            seen += u128::from(*count);
            if seen >= rank {
                return if bin == BINS - 1 { f64::INFINITY } else { bin as f64 / 10.0 };
            }
        }
        f64::NAN
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn tails_cross_nearest_rank_boundary() {
        let mut times = FrameTimes::new();
        for _ in 0..99 { times.record(16_666_667); }
        times.record(50_000_000);
        assert_eq!(times.upper_ms(95), 16.7);
        assert_eq!(times.upper_ms(99), 16.7);
        assert_eq!(times.upper_ms(100), 50.0);
        times.record(50_000_000);
        assert_eq!(times.upper_ms(99), 50.0);
    }
    #[test]
    fn boundaries_empty_and_overflow_are_honest() {
        let mut times = FrameTimes::new();
        assert!(times.upper_ms(95).is_nan());
        times.record(100_000);
        assert_eq!(times.upper_ms(100), 0.1);
        times.record(100_001);
        assert_eq!(times.upper_ms(100), 0.2);
        times.record(u64::MAX);
        assert_eq!(times.upper_ms(100), f64::INFINITY);
        assert!(times.upper_ms(0).is_nan());
        assert!(times.upper_ms(101).is_nan());
    }
}
