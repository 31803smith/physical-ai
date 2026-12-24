//! Which HAT the lamp has, asked of the board itself.
//!
//! The rename must not move a HAT v2 lamp with v1's pins: the privacy slide
//! is on the same line on both, the other way round, so privacy ON would
//! read open and the microphones would be allowed. No file proves which
//! board a lamp has: the factory kit's files are only on a lamp that passed
//! its run, and a new lamp set up from the app has none (hw-first on #12192,
//! c8022344962).
//!
//! The board does. PL4 (`/dev/gpiochip1` line 4) is wired on v2, to the
//! slide's second end: the HAT's 10k pull-up or the switch's ground holds it
//! at one level whichever pull is set. On v1 nothing is wired there, and it
//! follows the pull. The factory tells them apart so on every run
//! (`input-check.py --detect`). The line is only ever read as an input,
//! never driven.
use std::{io, path::Path, time::Duration};

const CHIP: &str = "dev/gpiochip1";
#[cfg(target_os = "linux")]
const SLIDES_SECOND_END: u32 = 4;
/// How long a pull is given to move the line, as the factory gives it.
const SETTLE: Duration = Duration::from_millis(5);
/// Each pull is tried this many times, so a slide moved by hand during the
/// first pair is not taken for a line that follows the pull.
const PAIRS: usize = 2;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Pull {
    Up,
    Down,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Board {
    V1,
    V2,
    /// It could not be read, or did not answer clearly. A line that is in
    /// use counts here: the kit's privacy reader (`lamp-dev-privacy`) holds
    /// it on early v2 lamps, and nothing does on v1.
    Unsure(String),
    /// No such chip under this root: a snapshot of a disk, or a machine that
    /// is no lamp. It says nothing, and only the kit's files can.
    NoChip,
}

impl Board {
    /// Whether the lamp may be HAT v2, so v1's pins must not be given to it.
    pub fn may_be_v2(&self) -> bool {
        matches!(self, Self::V2 | Self::Unsure(_))
    }
}

/// The board of the lamp under `root`.
pub fn board(root: &Path) -> Board {
    let chip = root.join(CHIP);
    match std::fs::symlink_metadata(&chip) {
        Err(error) if error.kind() == io::ErrorKind::NotFound => Board::NoChip,
        _ => told_by(|pull| level(&chip, pull)),
    }
}

/// The board, by the level `read` finds with each pull.
fn told_by(mut read: impl FnMut(Pull) -> io::Result<bool>) -> Board {
    let (mut follows, mut holds, mut first) = (true, true, None);
    for pull in [Pull::Down, Pull::Up].repeat(PAIRS) {
        let high = match read(pull) {
            Ok(high) => high,
            Err(error) => return Board::Unsure(error.to_string()),
        };
        follows &= high == (pull == Pull::Up);
        holds &= high == *first.get_or_insert(high);
    }
    match (follows, holds) {
        (true, _) => Board::V1,
        (_, true) => Board::V2,
        _ => Board::Unsure("its level changed while it was read".into()),
    }
}

/// The line's level with `pull` on it. The line is let go again each time.
#[cfg(target_os = "linux")]
fn level(chip: &Path, pull: Pull) -> io::Result<bool> {
    use gpiocdev::line::{Bias, Value};
    let request = gpiocdev::Request::builder()
        .on_chip(chip)
        .with_consumer("lamp-update-hat")
        .with_line(SLIDES_SECOND_END)
        .as_input()
        .with_bias(match pull {
            Pull::Up => Bias::PullUp,
            Pull::Down => Bias::PullDown,
        })
        .request()
        .map_err(io::Error::other)?;
    std::thread::sleep(SETTLE);
    request
        .value(SLIDES_SECOND_END)
        .map(|value| value == Value::Active)
        .map_err(io::Error::other)
}

#[cfg(not(target_os = "linux"))]
fn level(_: &Path, _: Pull) -> io::Result<bool> {
    std::thread::sleep(SETTLE);
    Err(io::Error::other("no GPIO on this system"))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn told(levels: [bool; 4]) -> Board {
        let mut pulls = Vec::new();
        let mut levels = levels.into_iter();
        let board = told_by(|pull| {
            pulls.push(pull);
            Ok(levels.next().unwrap())
        });
        use Pull::{Down, Up};
        assert_eq!(pulls, [Down, Up, Down, Up]);
        board
    }

    #[test]
    fn a_line_that_follows_the_pull_is_v1_and_one_that_holds_its_level_v2() {
        assert_eq!(told([false, true, false, true]), Board::V1);
        assert_eq!(told([true; 4]), Board::V2, "the slide at one end");
        assert_eq!(told([false; 4]), Board::V2, "and at the other");
    }

    /// The slide of a v2 lamp moved by hand while it is asked, at any point:
    /// never v1, and held for the true reason.
    #[test]
    fn a_slide_moved_while_it_is_asked_is_never_taken_for_v1() {
        for at in 1..4 {
            for from in [false, true] {
                let board = told(std::array::from_fn(|read| (read < at) == from));
                assert!(
                    matches!(board, Board::Unsure(_)),
                    "{from} until read {at}: {board:?}"
                );
            }
        }
    }

    #[test]
    fn a_line_that_cannot_be_read_is_not_taken_for_v1() {
        for fails in 0..4 {
            let mut reads = 0;
            let board = told_by(|pull| {
                reads += 1;
                if reads > fails {
                    return Err(io::Error::other("busy"));
                }
                Ok(pull == Pull::Up)
            });
            assert_eq!(board, Board::Unsure("busy".into()), "after {fails}");
            assert!(board.may_be_v2());
        }
    }

    #[test]
    fn a_root_without_the_chip_says_nothing_and_one_that_is_no_chip_is_unsure() {
        let root = tempfile::tempdir().unwrap();
        assert_eq!(board(root.path()), Board::NoChip);
        assert!(!Board::NoChip.may_be_v2());
        std::fs::create_dir(root.path().join("dev")).unwrap();
        std::fs::write(root.path().join(CHIP), "").unwrap();
        assert!(matches!(board(root.path()), Board::Unsure(_)));
    }
}
