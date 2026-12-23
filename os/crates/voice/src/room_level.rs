//! How loud the room is with nobody speaking, and whether a sound stands out
//! of it. The ReSpeaker Lite's chip lifts an empty room to about -25 dBFS,
//! where the speech detector gives noise the weak scores a soft opening is
//! made of, so the room opened lines by itself (R11e1 on #12192). In a quiet
//! room every sound stands out and nothing changes.
use pai_audio::CaptureBlock;
use std::collections::VecDeque;

/// The room's level is the quietest tenth of this much sound: 5 s.
const KEPT_BLOCKS: usize = 500;
/// Not known before this much of it: 1 s.
const KNOWN_BLOCKS: usize = 100;
/// A room quieter than this, in dBFS, opens no lines by itself.
const LOUD_ROOM_DBFS: i32 = -45;
/// How far over a loud room a weak sound must be to count. On the Lite's
/// recording of 23 Dec (300 s, 21 asks), 12 dB left 15 of 58 lines with
/// nothing surely said, 6 dB left 43, and neither missed an ask (#12192).
const STANDS_OUT_DB: i32 = 12;
/// Levels are kept as whole dB, from full scale down to this far under it.
const LOWEST_DB: usize = 100;

#[derive(Default)]
pub(crate) struct RoomLevel {
    /// Each block's level, in dB under full scale, oldest first.
    kept: VecDeque<usize>,
    /// How many of them are at each level.
    counts: Vec<u16>,
}

impl RoomLevel {
    /// One more block heard with the lamp silent.
    pub fn heard(&mut self, block: &CaptureBlock) {
        if self.counts.is_empty() {
            self.counts = vec![0; LOWEST_DB + 1];
        }
        if self.kept.len() == KEPT_BLOCKS
            && let Some(oldest) = self.kept.pop_front()
        {
            self.counts[oldest] -= 1;
        }
        let under = under_full_scale(block);
        self.kept.push_back(under);
        self.counts[under] += 1;
    }

    /// The room's own level in dBFS, once enough of it was heard.
    fn dbfs(&self) -> Option<i32> {
        if self.kept.len() < KNOWN_BLOCKS {
            return None;
        }
        let mut quieter = 0;
        for (under, count) in self.counts.iter().enumerate().rev() {
            quieter += usize::from(*count);
            if quieter > self.kept.len() / 10 {
                return Some(-(under as i32));
            }
        }
        None
    }

    /// Whether a weak sound in `block` may be someone, not the room.
    pub fn stands_out(&self, block: &CaptureBlock) -> bool {
        self.dbfs().is_none_or(|room| {
            room < LOUD_ROOM_DBFS || -(under_full_scale(block) as i32) >= room + STANDS_OUT_DB
        })
    }
}

/// A block's level, in whole dB under full scale.
fn under_full_scale(block: &CaptureBlock) -> usize {
    let energy: f64 = block.iter().map(|s| f64::from(*s).powi(2)).sum();
    let mean = energy / block.len() as f64 / 32_768f64.powi(2);
    if mean <= 0.0 {
        return LOWEST_DB;
    }
    (-10.0 * mean.log10()).round().clamp(0.0, LOWEST_DB as f64) as usize
}

#[cfg(test)]
mod tests {
    use super::*;
    use pai_audio::CAPTURE_SAMPLES;

    fn at(dbfs: f64) -> CaptureBlock {
        [(32_768.0 * 10f64.powf(dbfs / 20.0)) as i16; CAPTURE_SAMPLES]
    }

    #[test]
    fn only_a_loud_room_hides_a_weak_sound() {
        let mut room = RoomLevel::default();
        for _ in 0..KNOWN_BLOCKS - 1 {
            room.heard(&at(-25.0));
        }
        assert!(room.stands_out(&at(-25.0)), "not known yet");
        room.heard(&at(-25.0));
        assert!(!room.stands_out(&at(-25.0)));
        assert!(!room.stands_out(&at(-14.0)));
        assert!(room.stands_out(&at(-12.0)));
        // Someone speaking for half of it doesn't raise the room's level.
        for n in 0..KEPT_BLOCKS {
            room.heard(&at(if n % 2 == 0 { -12.0 } else { -25.0 }));
        }
        assert_eq!(room.dbfs(), Some(-25));
        // The room goes quiet: within the kept 5 s everything counts again.
        for _ in 0..KEPT_BLOCKS {
            room.heard(&at(-60.0));
        }
        assert!(room.stands_out(&at(-60.0)));
        assert_eq!(room.kept.len(), KEPT_BLOCKS);
        assert_eq!(
            room.counts.iter().map(|n| usize::from(*n)).sum::<usize>(),
            KEPT_BLOCKS
        );
        room.heard(&[0; CAPTURE_SAMPLES]);
    }
}
