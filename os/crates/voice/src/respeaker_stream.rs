//! HAT v2's ReSpeaker Lite: what the speech stream is sent (#12192
//! c7946715902, the hearing fix (b)).
//!
//! On lamp-9e5f the owner's asks at 1 m came back with no words. The
//! microphone heard them at -18 to -27 dBFS, and the stream carried them at
//! -35 to -46 (#12192 c7942565707). The Lite's own chip already cancels
//! the lamp's voice, so our canceller may be taking the person out a second
//! time. Two candidate fixes, each tried on the bench (R11e1) with the
//! voice's own flag [`FLAG`] (`pai-voice serve` or `directed`, as
//! `--echo-reference` is), with the default unchanged:
//! - `linear`: the stream is sent the canceller's linear stage, before its
//!   residual-echo suppressor;
//! - `chip`: our canceller's output is not sent; the block goes as the
//!   microphone gave it, the chip's own processing in it.
//!
//! The flag counts only where the Lite is on the lamp's USB
//! (its USB ID `2886:0019`, read at the capture worker's start): v1 lamps and HAT v2's
//! Basic variant keep their stream exactly. The block the capture worker
//! hands on is what the whole lamp hears: the provider, and also the stop
//! words (with their usual source), the end-of-turn classifier, the face's
//! level and `micN/audio`. That is what a default in code would change, so
//! R11e1 measures it whole. Only the local speech detector's score and the
//! echo evidence still read our canceller's output. The stop words leave
//! out the lamp's own words ([`crate::stop_words::stop_over`]), so a
//! residual echo in `linear` doesn't stop the lamp by its own story.
//!
//! Any value the flag names, `cancelled` included, also writes a line
//! for each burst of speech with the three levels ([`Levels`]): the
//! microphone's, our canceller's and the stream's. If neither fix hears the
//! asks, the lines say where the level went.

use std::sync::OnceLock;

/// The voice's flag, passed on to the capture worker: `linear` or `chip`
/// change the stream; `cancelled` keeps it and writes the level lines.
/// Without it: as every lamp, with no lines.
pub const FLAG: &str = "--respeaker-stream";

/// What the speech stream is sent on a lamp with the ReSpeaker Lite.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Stream {
    /// Our canceller's output, as on every other lamp.
    #[default]
    Cancelled,
    /// The canceller's linear stage. A block the canceller did not run for
    /// goes as it would anyway: as the microphone gave it.
    Linear,
    /// The block as the microphone gave it: the Lite's chip has cancelled
    /// the lamp's voice already.
    Chip,
}

impl Stream {
    /// The flag's value, as the argv and the journal write it.
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Cancelled => "cancelled",
            Self::Linear => "linear",
            Self::Chip => "chip",
        }
    }
}

impl std::str::FromStr for Stream {
    type Err = std::io::Error;
    fn from_str(value: &str) -> std::io::Result<Self> {
        match value {
            "cancelled" => Ok(Self::Cancelled),
            "linear" => Ok(Self::Linear),
            "chip" => Ok(Self::Chip),
            _ => Err(std::io::Error::new(
                std::io::ErrorKind::InvalidInput,
                "--respeaker-stream takes cancelled, linear or chip",
            )),
        }
    }
}

/// What the capture worker does: the stream, and whether it writes the
/// level lines.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Chosen {
    pub stream: Stream,
    pub levels: bool,
}

/// The flag as the capture worker takes it, on a lamp with the Lite
/// (`lite`) or not. Without the Lite, nothing changes.
pub fn chosen(asked: Option<Stream>, lite: bool) -> Chosen {
    match asked {
        Some(stream) if lite => Chosen {
            stream,
            levels: true,
        },
        _ => Chosen::default(),
    }
}

/// The flag the capture worker was started with: set once, by its entry
/// point, before its loop (`audio_workers::capture_with_options`).
static ASKED: OnceLock<Stream> = OnceLock::new();

/// Said once by the capture worker's entry point.
pub fn ask(stream: Option<Stream>) {
    if let Some(stream) = stream {
        let _ = ASKED.set(stream);
    }
}

/// The capture worker's choice, the USB list read once at its loop's start
/// and only when the flag was given.
pub fn here() -> Chosen {
    let Some(&asked) = ASKED.get() else {
        return Chosen::default();
    };
    chosen(Some(asked), lite_here())
}

/// Whether the ReSpeaker Lite (USB `2886:0019`, HAT v2's ReSpeaker
/// variant) is on this lamp's USB now. A list that could not be read says
/// it isn't, so the lamp keeps its stream.
fn lite_here() -> bool {
    use crate::slide_wiring::{HAT_V2_SPEAKER, USB_DEVICES, usb_ids};
    usb_ids(std::path::Path::new(USB_DEVICES)).is_some_and(|usb| {
        usb.iter()
            .any(|(vendor, product)| (vendor.as_str(), product.as_str()) == HAT_V2_SPEAKER)
    })
}

/// A burst of speech is a run of blocks the detector scores at least this.
const SPEECH: f32 = 0.5;
/// It ends after this many blocks below [`SPEECH`] (0.3 s of 10 ms blocks).
const QUIET_BLOCKS: u32 = 30;
/// A burst with fewer speech blocks than this (0.2 s) writes no line.
const SHORTEST_BLOCKS: u32 = 20;

/// The three levels over a burst of speech: the sum of squares of the
/// microphone's block, our canceller's and the stream's, over the burst's
/// speech blocks.
#[derive(Debug, Default)]
pub struct Levels {
    speech_blocks: u32,
    quiet_blocks: u32,
    squares: [f64; 3],
    samples: u64,
}

impl Levels {
    /// One block: its detector score, then the microphone's block, our
    /// canceller's and the stream's. Returns the burst's line when this
    /// block ends one long enough to be said.
    pub fn block(
        &mut self,
        probability: f32,
        raw: &[i16],
        cancelled: &[i16],
        sent: &[i16],
        stream: Stream,
    ) -> Option<String> {
        if probability >= SPEECH {
            self.speech_blocks += 1;
            self.quiet_blocks = 0;
            for (sum, block) in self.squares.iter_mut().zip([raw, cancelled, sent]) {
                *sum += block
                    .iter()
                    .map(|&s| f64::from(s) * f64::from(s))
                    .sum::<f64>();
            }
            self.samples += raw.len() as u64;
            return None;
        }
        if self.speech_blocks == 0 {
            return None;
        }
        self.quiet_blocks += 1;
        if self.quiet_blocks < QUIET_BLOCKS {
            return None;
        }
        let burst = std::mem::take(self);
        (burst.speech_blocks >= SHORTEST_BLOCKS).then(|| burst.line(stream))
    }

    fn line(&self, stream: Stream) -> String {
        let [raw, cancelled, sent] = self.squares.map(|sum| dbfs(sum, self.samples));
        format!(
            "pai-voice: capture: the ReSpeaker Lite heard speech for {} ms: microphone rms {raw:.1} dBFS, our canceller {cancelled:.1}, sent {sent:.1} ({FLAG} {})",
            self.speech_blocks * 10,
            stream.as_str()
        )
    }
}

/// The rms of `samples` samples whose squares sum to `sum`, in dBFS.
fn dbfs(sum: f64, samples: u64) -> f64 {
    if samples == 0 || sum <= 0.0 {
        return f64::NEG_INFINITY;
    }
    let rms = (sum / samples as f64).sqrt() / 32768.0;
    20.0 * rms.log10()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_flag_counts_only_with_the_lite() {
        for (value, stream) in [
            ("cancelled", Stream::Cancelled),
            ("linear", Stream::Linear),
            ("chip", Stream::Chip),
        ] {
            let parsed: Stream = value.parse().unwrap();
            assert_eq!(parsed, stream);
            assert_eq!(parsed.as_str(), value);
            assert_eq!(
                chosen(Some(stream), true),
                Chosen {
                    stream,
                    levels: true
                },
                "{value}"
            );
            assert_eq!(chosen(Some(stream), false), Chosen::default(), "{value}");
        }
        assert_eq!(chosen(None, true), Chosen::default());
        for value in ["", "Linear", "raw", "on", "chip "] {
            assert!(value.parse::<Stream>().is_err(), "{value:?}");
        }
    }

    #[test]
    fn a_burst_says_its_three_levels_once_it_has_ended() {
        let mut levels = Levels::default();
        // Full scale halved, a tenth, and a quarter: -6.0, -20.0, -12.0 dBFS.
        let raw = [16384i16; 160];
        let cancelled = [3277i16; 160];
        let sent = [8192i16; 160];
        let quiet = [0i16; 160];
        for _ in 0..25 {
            assert_eq!(
                levels.block(0.9, &raw, &cancelled, &sent, Stream::Chip),
                None
            );
        }
        for _ in 1..QUIET_BLOCKS {
            assert_eq!(
                levels.block(0.1, &quiet, &quiet, &quiet, Stream::Chip),
                None
            );
        }
        let line = levels
            .block(0.1, &quiet, &quiet, &quiet, Stream::Chip)
            .expect("the burst's line");
        assert!(line.contains("speech for 250 ms"), "{line}");
        assert!(line.contains("microphone rms -6.0 dBFS"), "{line}");
        assert!(line.contains("our canceller -20.0"), "{line}");
        assert!(line.contains("sent -12.0"), "{line}");
        assert!(line.ends_with("(--respeaker-stream chip)"), "{line}");
        // Said once, and a burst too short to say nothing.
        assert_eq!(
            levels.block(0.1, &quiet, &quiet, &quiet, Stream::Chip),
            None
        );
        for _ in 0..SHORTEST_BLOCKS - 1 {
            levels.block(0.9, &raw, &cancelled, &sent, Stream::Chip);
        }
        for _ in 0..QUIET_BLOCKS {
            assert_eq!(
                levels.block(0.1, &quiet, &quiet, &quiet, Stream::Chip),
                None
            );
        }
    }
}
