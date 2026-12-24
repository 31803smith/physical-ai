//! Whether a line on the ReSpeaker Lite is someone speaking or only the
//! room (#12837, `docs/duplex-listening.md`, "On the ReSpeaker Lite").
//!
//! The Lite's chip lifts an empty room to about -30 dBFS, and the voice's
//! detector opens lines on it that hear no words: on lamp-9e5f on 24
//! December, 13 of 24 lines in ten asks, and 87 of 153 over the day's
//! recordings. Each such line, by starting, cuts short the request before
//! it, whose answer then waits for the empty line to end.
//!
//! The judge reads each line's voice print (the same-voice check's,
//! [`crate::same_voice`]) against two prints the lamp learns as it goes:
//! the lines that heard words, a person's, and the lines that heard none,
//! the room's and the lamp's own leftover. A line nearer the room's is the
//! room. Each is learned as a running sum of unit prints and a count, so
//! a line's mean cosine to every line of a kind is its dot with the sum
//! over the count: nothing is kept per line and nothing is capped. There
//! is no bar: the nearer of the two decides, and with either kind not yet
//! heard nothing is decided.
//!
//! On lamp-9e5f's recordings of 24 December (153 lines, 87 empty), judged
//! in time order as the lamp would, it called 86 of the 87 empty lines the
//! room and kept 35 of 36 asks; the one lost was a piece of a line whose
//! words were mostly the lamp's own answer heard back.
//!
//! No clock, no allocation after the first print, no I/O.

/// One kind of line, learned: the sum of its unit prints and how many.
#[derive(Clone, Debug, Default, PartialEq)]
struct Kind {
    sum: Vec<f64>,
    count: u64,
}

impl Kind {
    fn add(&mut self, unit: &[f64]) {
        if self.sum.is_empty() {
            self.sum = vec![0.0; unit.len()];
        }
        for (total, value) in self.sum.iter_mut().zip(unit) {
            *total += value;
        }
        self.count += 1;
    }

    /// The mean cosine of `unit` to every print of this kind, none before
    /// one is learned or for a print of another length.
    fn mean_cosine(&self, unit: &[f64]) -> Option<f64> {
        (self.count > 0 && self.sum.len() == unit.len())
            .then(|| self.sum.iter().zip(unit).map(|(a, b)| a * b).sum::<f64>() / self.count as f64)
    }
}

/// A print scaled to length one, none for one that is not finite or is
/// all zero.
fn unit(print: &[f32]) -> Option<Vec<f64>> {
    if print.is_empty() || print.iter().any(|value| !value.is_finite()) {
        return None;
    }
    let norm = print
        .iter()
        .map(|&v| f64::from(v).powi(2))
        .sum::<f64>()
        .sqrt();
    (norm > 0.0).then(|| print.iter().map(|&v| f64::from(v) / norm).collect())
}

/// What the lamp has learned of a person's lines and of the room's.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct RoomPrints {
    person: Kind,
    room: Kind,
}

impl RoomPrints {
    /// A line's print once its words are known: a person's when it heard
    /// any, the room's when it heard none. A print that cannot be scaled
    /// is passed over.
    pub fn learn(&mut self, print: &[f32], heard_words: bool) {
        if let Some(unit) = unit(print) {
            if heard_words {
                self.person.add(&unit);
            } else {
                self.room.add(&unit);
            }
        }
    }

    /// Whether a line with `print` is the room's: nearer the room's lines
    /// than a person's. None while either kind is still unheard, or for a
    /// print that cannot be compared.
    pub fn is_the_room(&self, print: &[f32]) -> Option<bool> {
        let (person, room) = self.distances(print)?;
        Some(room > person)
    }

    /// The two means [`Self::is_the_room`] compares, for the journal
    /// (#12841): `print`'s mean cosine to a person's lines, then to the
    /// room's. None as for it.
    pub fn distances(&self, print: &[f32]) -> Option<(f64, f64)> {
        let unit = unit(print)?;
        let room = self.room.mean_cosine(&unit)?;
        let person = self.person.mean_cosine(&unit)?;
        Some((person, room))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nothing_is_decided_until_both_kinds_are_heard() {
        let mut prints = RoomPrints::default();
        assert_eq!(prints.is_the_room(&[1.0, 0.0]), None);
        prints.learn(&[1.0, 0.0], false);
        assert_eq!(prints.is_the_room(&[1.0, 0.0]), None);
        prints.learn(&[0.0, 1.0], true);
        assert_eq!(prints.is_the_room(&[1.0, 0.1]), Some(true));
        assert_eq!(prints.is_the_room(&[0.1, 1.0]), Some(false));
    }

    #[test]
    fn the_judge_is_the_mean_cosine_to_every_line_of_a_kind() {
        let mut prints = RoomPrints::default();
        // Two room lines, one far from the line judged and one near it:
        // their mean, not the nearest, decides.
        prints.learn(&[1.0, 0.0, 0.0], false);
        prints.learn(&[0.0, 0.0, 1.0], false);
        prints.learn(&[0.6, 0.8, 0.0], true);
        let line = [0.0, 0.2, 1.0];
        let cosine = |a: &[f32]| crate::same_voice::cosine(a, &line).unwrap() as f64;
        let room = (cosine(&[1.0, 0.0, 0.0]) + cosine(&[0.0, 0.0, 1.0])) / 2.0;
        let person = cosine(&[0.6, 0.8, 0.0]);
        assert_eq!(prints.is_the_room(&line), Some(room > person));
        assert_eq!(prints.is_the_room(&line), Some(true));
    }

    #[test]
    fn the_scale_of_a_print_does_not_count() {
        let mut prints = RoomPrints::default();
        prints.learn(&[10.0, 0.0], false);
        prints.learn(&[0.0, 0.1], true);
        assert_eq!(prints.is_the_room(&[3.0, 2.0]), Some(true));
        assert_eq!(prints.is_the_room(&[0.002, 0.003]), Some(false));
    }

    #[test]
    fn a_print_that_cannot_be_scaled_or_compared_decides_nothing() {
        let mut prints = RoomPrints::default();
        prints.learn(&[0.0, 0.0], false);
        prints.learn(&[f32::NAN, 1.0], true);
        assert_eq!(prints, RoomPrints::default());
        prints.learn(&[1.0, 0.0], false);
        prints.learn(&[0.0, 1.0], true);
        assert_eq!(prints.is_the_room(&[0.0, 0.0]), None);
        assert_eq!(prints.is_the_room(&[1.0, 0.0, 0.0]), None);
    }
}
