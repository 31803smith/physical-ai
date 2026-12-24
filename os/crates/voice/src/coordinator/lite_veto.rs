//! On the ReSpeaker Lite, a line begun with the lamp quiet is admitted
//! only once its voice print says it is a person's (#12837,
//! `docs/duplex-listening.md`, "On the ReSpeaker Lite").
//!
//! The Lite's chip lifts an empty room to about -30 dBFS, and the detector
//! opens lines on it that hear no words. Admitted at once, as everywhere
//! else, each such line cancels the request before it and takes its place:
//! on lamp-9e5f on 24 December those answers came 4.2 to 7.6 s after their
//! asks, against about 2.6 s on v1. So here a quiet-room line is held,
//! accepted by the admission but not yet a turn, while its first
//! [`crate::same_voice::ASKED_AT`] samples are printed, the same window the
//! provider worker prints; its later blocks are kept with it, in order.
//! Then [`RoomPrints::is_the_room`], the one judge:
//!
//! - **the room's:** never admitted. Nothing is cancelled and no Start is
//!   sent; the rest of the line is drained as an accepted one not sent, and
//!   the answer in hand plays on. Its print is learned as the room's.
//! - **a person's, or not known** (the judge not ready, a print that cannot
//!   be judged), **no print by the line's end, or none coming** (the child
//!   missing, busy or failed): admitted then, with every block kept, as an
//!   ordinary admission carries its pre-roll.
//!
//! Nothing waits on a clock: the print's coming and the line's own end are
//! the only triggers. A line begun over the lamp's voice (cut-ins, stops) is
//! never held, as the same-voice check never judges one. A person's line in
//! a quiet room is admitted about 1.6 to 2 s later than before, its speech
//! to text given the whole line at once; its answer latency against v1's
//! p50/p95 must be measured on the lamp.
//!
//! Each admitted line's print is learned by its words once the second route
//! tells how many it heard (`ProviderOutput::Stages`'s `heard_words`).
//! Off the Lite, or without a same-voice model, there is no veto and
//! nothing here runs.
use crate::activity::ObservedAudio;
use crate::admission::{Accepted, InputAdmission, Step};
use crate::room_prints::RoomPrints;
use crate::same_voice::{Printer, Voices};
use std::collections::VecDeque;

/// How many admitted lines are remembered for their words to come back:
/// as many as the prints [`Voices`] keeps.
const REMEMBERED: usize = 4;

/// What becomes of the line held, at a block.
pub(super) enum Held {
    /// Its print is still coming and it goes on: kept.
    Kept,
    /// Admitted now, with every block kept; its End, if it came, to be
    /// handled as an admitted line's End is, right after.
    Admit(Accepted, Option<Box<ObservedAudio>>),
    /// The room's: never admitted. `ended` says whether its End was among
    /// the blocks kept, so nothing more of it is to drain.
    Dropped { ended: bool },
}

/// The veto, on the Lite with a same-voice model only.
pub(super) struct LiteVeto {
    voices: Voices<Box<dyn Printer>>,
    judge: RoomPrints,
    /// The line held: its id, what the admission accepted with every block
    /// since, and its End once it came.
    held: Option<(u64, Accepted, Option<ObservedAudio>)>,
    /// A line closed and now being admitted: its id, for the request it
    /// becomes ([`Self::admitted_as`]).
    admitting: Option<u64>,
    /// Admitted lines whose words are still to come: request, line.
    admitted: VecDeque<(u64, u64)>,
}

impl LiteVeto {
    pub(super) fn new(printer: Box<dyn Printer>) -> Self {
        Self {
            voices: Voices::new(printer),
            judge: RoomPrints::default(),
            held: None,
            admitting: None,
            admitted: VecDeque::new(),
        }
    }

    /// The veto for this lamp: only with the ReSpeaker Lite on its USB and
    /// a same-voice model configured, as the provider worker is given it
    /// (`--same-voice-model`). Decided once, at the coordinator's start.
    pub(super) fn for_this_lamp() -> Option<Self> {
        #[cfg(test)]
        if let Some(veto) = TEST_VETO.with(|veto| veto.borrow_mut().take()) {
            return Some(veto);
        }
        if !crate::slide_wiring::respeaker_lite_here() {
            return None;
        }
        let arguments = crate::same_voice::arguments_from_environment();
        let model = match arguments.as_slice() {
            [flag, model, ..] if flag == crate::same_voice::FLAG => model.into(),
            _ => return None,
        };
        match crate::same_voice::Prints::beside_voice(model) {
            Ok(prints) => {
                eprintln!(
                    "pai-voice: the ReSpeaker Lite is present: a line begun with the lamp quiet is admitted once its voice print is judged a person's (#12837)"
                );
                Some(Self::new(Box::new(prints)))
            }
            Err(error) => {
                eprintln!(
                    "pai-voice: the ReSpeaker Lite is present, but no voice print can be made ({error}): every line is admitted as before (#12837)"
                );
                None
            }
        }
    }

    /// Whether a line is held.
    pub(super) fn holding(&self) -> bool {
        self.held.is_some()
    }

    /// Hold the line `line` the admission just accepted: None, kept, or
    /// the line back to be admitted now (it ended too short to print, or
    /// its print could not be asked for).
    pub(super) fn hold(&mut self, line: u64, accepted: Accepted) -> Option<Accepted> {
        self.voices.began(line, true);
        for frame in &accepted.audio {
            self.voices.heard(line, &frame.samples);
        }
        let ended = accepted.ended;
        self.held = Some((line, accepted, None));
        if ended {
            self.voices.ended(line);
        }
        match self.decide() {
            Held::Kept => None,
            Held::Admit(accepted, _) => Some(accepted),
            // A print cannot have come as it is first asked for.
            Held::Dropped { .. } => None,
        }
    }

    /// One more block of the line held, its End with `ended`: an End is
    /// kept apart, for the End's own handling once the line is admitted.
    pub(super) fn heard(&mut self, frame: ObservedAudio, ended: bool) {
        let Some((line, accepted, end)) = self.held.as_mut() else {
            return;
        };
        let line = *line;
        self.voices.heard(line, &frame.samples);
        if ended {
            *end = Some(frame);
            self.voices.ended(line);
        } else {
            accepted.audio.push(frame);
        }
    }

    /// What becomes of the line held now.
    pub(super) fn decide(&mut self) -> Held {
        let Some((line, ended)) = self
            .held
            .as_ref()
            .map(|(line, held, end)| (*line, held.ended || end.is_some()))
        else {
            return Held::Kept;
        };
        let print = self.voices.print_of(line);
        let why = match print.as_deref().map(|print| self.judge.is_the_room(print)) {
            Some(Some(true)) => {
                let print = print.expect("judged");
                self.journal(line, "the room's: not admitted, nothing cancelled", &print);
                self.judge.learn(&print, false);
                self.held = None;
                return Held::Dropped { ended };
            }
            Some(Some(false)) => "a person's: admitted",
            Some(None) => "not judged (the judge has not heard both kinds yet): admitted",
            None if ended => "no print by its end: admitted",
            None if !self.voices.print_coming(line) => "no print coming: admitted",
            None => return Held::Kept,
        };
        if let Some(print) = &print {
            self.journal(line, why, print);
        } else if self.voices.print_coming(line) {
            eprintln!("pai-voice: Lite line {line}: {why} (#12837)");
        }
        self.admitting = Some(line);
        let (_, accepted, end) = self.held.take().expect("held");
        Held::Admit(accepted, end.map(Box::new))
    }

    /// The line being admitted became `request`: its print is learned when
    /// its words come back ([`Self::heard_words`]).
    pub(super) fn admitted_as(&mut self, request: u64) {
        let Some(line) = self.admitting.take() else {
            return;
        };
        if self.admitted.len() == REMEMBERED {
            self.admitted.pop_front();
        }
        self.admitted.push_back((request, line));
    }

    /// A line being admitted was not (no ready provider, a fault): nothing
    /// of it is learned.
    pub(super) fn not_admitted(&mut self) {
        self.admitting = None;
    }

    /// `request` heard `words` words: its line's print, if it had one, is
    /// learned as a person's when it heard any, else as the room's.
    pub(super) fn heard_words(&mut self, request: u64, words: u64) {
        let Some(index) = self.admitted.iter().position(|(of, _)| *of == request) else {
            return;
        };
        let (_, line) = self.admitted.remove(index).expect("found");
        if let Some(print) = self.voices.print_of(line) {
            self.judge.learn(&print, words > 0);
        }
    }

    /// The journal line of a line with a print, closed (#12841).
    fn journal(&self, line: u64, verdict: &str, print: &[f32]) {
        let means = match self.judge.distances(print) {
            Some((person, room)) => {
                format!("mean cosine {person:.3} to a person's lines, {room:.3} to the room's")
            }
            None => "the judge has not heard both kinds yet".to_owned(),
        };
        eprintln!("pai-voice: Lite line {line}: {verdict}; {means} (#12837)");
    }
}

/// The admission's `step` at a block, as the veto leaves it: a block of
/// the line held is kept with it (no step); the held line judged to be
/// admitted, or released and not yet taken, is a candidate deciding now
/// (`lite_released`); the room's is drained as an accepted line not sent.
/// With no line held or released, `step` as it was.
pub(super) fn lite_step(
    step: Step,
    veto: Option<&mut LiteVeto>,
    released: &mut Option<Accepted>,
    end: &mut Option<ObservedAudio>,
    admission: &mut InputAdmission,
) -> std::io::Result<Step> {
    // Released, it is taken at the candidate's decision; a block before
    // then is its own, and its End waits for it.
    if let Some(accepted) = released.as_mut() {
        match step {
            Step::Audio(frame) => accepted.audio.push(frame),
            Step::End(frame) => *end = Some(frame),
            _ => {}
        }
        return Ok(Step::Candidate(accepted.candidate));
    }
    // Admitted, the line's End is handled as any admitted line's: the
    // admission has nothing newer at the block after an End.
    if let Some(frame) = end.take() {
        return Ok(Step::End(frame));
    }
    let Some(veto) = veto.filter(|veto| veto.holding()) else {
        return Ok(step);
    };
    match step {
        Step::Audio(frame) => veto.heard(frame, false),
        Step::End(frame) => veto.heard(frame, true),
        _ => {}
    }
    Ok(match veto.decide() {
        Held::Kept => Step::None,
        Held::Admit(accepted, its_end) => {
            let candidate = accepted.candidate;
            *released = Some(accepted);
            *end = its_end.map(|frame| *frame);
            Step::Candidate(candidate)
        }
        Held::Dropped { ended } => {
            if !ended {
                admission.discard_stream_until_end(super::monotonic_us())?;
            }
            Step::None
        }
    })
}

/// The veto a coordinator's cycle uses, put back for the next cycle when
/// it ends however it ends: what the judge has learned outlasts a mute or
/// a provider's restart. Decided once, on the first cycle.
pub(super) struct Kept(Option<LiteVeto>);

#[cfg(not(test))]
static KEPT: std::sync::Mutex<Option<Option<LiteVeto>>> = std::sync::Mutex::new(None);

impl Kept {
    pub(super) fn take() -> Self {
        // A test's coordinator has its own printer, or none, never the
        // process's.
        #[cfg(test)]
        let veto = LiteVeto::for_this_lamp();
        #[cfg(not(test))]
        let veto = KEPT
            .lock()
            .ok()
            .and_then(|mut kept| kept.get_or_insert_with(LiteVeto::for_this_lamp).take());
        Self(veto.map(|mut veto| {
            // A line held in a cycle that ended is no line of this one.
            veto.held = None;
            veto.admitting = None;
            veto.admitted.clear();
            veto
        }))
    }

    pub(super) fn as_mut(&mut self) -> Option<&mut LiteVeto> {
        self.0.as_mut()
    }
}

impl Drop for Kept {
    fn drop(&mut self) {
        #[cfg(not(test))]
        if let Some(veto) = self.0.take()
            && let Ok(mut kept) = KEPT.lock()
        {
            *kept = Some(Some(veto));
        }
    }
}

#[cfg(test)]
thread_local! {
    /// A loop test's veto, in place of the Lite and its child: taken by the
    /// next coordinator cycle to start.
    pub(super) static TEST_VETO: std::cell::RefCell<Option<LiteVeto>> =
        const { std::cell::RefCell::new(None) };
}

#[cfg(test)]
impl LiteVeto {
    /// The veto with `print` already learned, a person's with `words`.
    pub(super) fn learned(mut self, print: &[f32], words: bool) -> Self {
        self.judge.learn(print, words);
        self
    }
}

/// A stand-in for the same-voice child: each line asked for is answered
/// with `print` at once, or never (`None`), the first with `first` if
/// given; `busy` takes none.
#[cfg(test)]
pub(super) struct StandIn {
    pub(super) print: Option<Vec<f32>>,
    pub(super) first: Option<Vec<f32>>,
    pub(super) busy: bool,
    pub(super) asked: std::sync::Arc<std::sync::atomic::AtomicUsize>,
    pending: Option<u64>,
}

#[cfg(test)]
impl StandIn {
    pub(super) fn answering(print: Option<Vec<f32>>) -> Self {
        Self {
            print,
            first: None,
            busy: false,
            asked: Default::default(),
            pending: None,
        }
    }
}

#[cfg(test)]
impl Printer for StandIn {
    fn ask(&mut self, request: u64, _samples: &[i16]) -> bool {
        if self.busy {
            return false;
        }
        self.asked.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        self.pending = Some(request);
        true
    }
    fn answer(&mut self) -> Option<(u64, Result<Vec<f32>, String>)> {
        self.pending?;
        let print = self.first.take().or_else(|| self.print.clone())?;
        self.pending.take().map(|request| (request, Ok(print)))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::activity::ObservedAudio;
    use crate::admission::{AcceptanceBasis, Candidate, CandidateId, CaptureLineage};
    use crate::same_voice::ASKED_AT;

    const PERSON: [f32; 2] = [0.0, 1.0];
    const ROOM: [f32; 2] = [1.0, 0.0];
    const BLOCK: usize = pai_audio::CAPTURE_SAMPLES;

    fn frame(sequence: u64) -> ObservedAudio {
        ObservedAudio {
            sequence,
            captured_at_us: sequence * 10_000,
            samples: [sequence as i16; BLOCK],
        }
    }

    /// A line accepted with its pre-roll, blocks 1 to 30.
    fn accepted() -> Accepted {
        Accepted {
            candidate: Candidate {
                id: CandidateId::for_test(1),
                capture: CaptureLineage {
                    worker: pai_turn_owner::BootId::new([7; 16]).unwrap(),
                    epoch: 1,
                    dsp_epoch: 1,
                    privacy_generation: 1,
                },
                displaced_owner: None,
                trigger_sequence: 30,
                trigger_read_at_us: 300_000,
                first_read_at_us: 10_000,
                decision_deadline_us: 500_000,
            },
            basis: AcceptanceBasis::DirectedSessionVadOnly,
            audio: (1..=30).map(frame).collect(),
            ended: false,
        }
    }

    /// A veto that has heard a person's line and the room's, its stand-in
    /// answering `print`.
    fn veto(print: Option<&[f32]>) -> LiteVeto {
        LiteVeto::new(Box::new(StandIn::answering(print.map(<[f32]>::to_vec))))
            .learned(&PERSON, true)
            .learned(&ROOM, false)
    }

    /// The line's blocks after its pre-roll, through `last`, each told to
    /// the veto as the admission gives it: what became of it at each.
    fn go_on(veto: &mut LiteVeto, last: u64, ended: bool) -> Vec<Step> {
        let (mut released, mut end) = (None, None);
        let mut admission = InputAdmission::default();
        (31..=last)
            .map(|sequence| {
                let block = frame(sequence);
                let step = if ended && sequence == last {
                    Step::End(block)
                } else {
                    Step::Audio(block)
                };
                lite_step(step, Some(veto), &mut released, &mut end, &mut admission).unwrap()
            })
            .collect()
    }

    fn sequences(accepted: &Accepted) -> Vec<u64> {
        accepted.audio.iter().map(|frame| frame.sequence).collect()
    }

    const PRINTED_AT: u64 = (ASKED_AT / BLOCK) as u64;

    #[test]
    fn a_line_judged_the_room_is_never_admitted_and_is_learned_as_the_room() {
        let mut veto = veto(Some(&[1.0, 0.1]));
        let before = veto.judge.clone();
        assert!(veto.hold(30, accepted()).is_none());
        // Kept until its print, and dropped at it: no candidate ever.
        let steps = go_on(&mut veto, PRINTED_AT, false);
        assert!(steps.iter().all(|step| matches!(step, Step::None)));
        assert!(!veto.holding());
        assert_ne!(veto.judge, before);
        let mut after = before.clone();
        after.learn(&[1.0, 0.1], false);
        assert_eq!(veto.judge, after);
    }

    #[test]
    fn a_line_judged_a_persons_is_admitted_with_every_block_in_order_once_its_print_comes() {
        let mut veto = veto(Some(&[0.1, 1.0]));
        assert!(veto.hold(30, accepted()).is_none());
        let (mut released, mut end) = (None, None);
        let mut admission = InputAdmission::default();
        for sequence in 31..PRINTED_AT {
            let step = lite_step(
                Step::Audio(frame(sequence)),
                Some(&mut veto),
                &mut released,
                &mut end,
                &mut admission,
            )
            .unwrap();
            assert!(matches!(step, Step::None), "kept at block {sequence}");
        }
        let step = lite_step(
            Step::Audio(frame(PRINTED_AT)),
            Some(&mut veto),
            &mut released,
            &mut end,
            &mut admission,
        )
        .unwrap();
        assert!(matches!(step, Step::Candidate(candidate) if candidate.trigger_sequence == 30));
        // A block before the release is taken is the line's too.
        let step = lite_step(
            Step::Audio(frame(PRINTED_AT + 1)),
            Some(&mut veto),
            &mut released,
            &mut end,
            &mut admission,
        )
        .unwrap();
        assert!(matches!(step, Step::Candidate(_)));
        let admitted = released.unwrap();
        assert_eq!(
            sequences(&admitted),
            (1..=PRINTED_AT + 1).collect::<Vec<_>>()
        );
        assert!(!admitted.ended);
    }

    #[test]
    fn a_line_that_ends_before_its_print_is_admitted_at_its_end_with_its_end() {
        let mut veto = veto(None);
        assert!(veto.hold(30, accepted()).is_none());
        let last = PRINTED_AT + 5;
        let (mut released, mut end) = (None, None);
        let mut admission = InputAdmission::default();
        for sequence in 31..=last {
            let block = frame(sequence);
            let step = if sequence == last {
                Step::End(block)
            } else {
                Step::Audio(block)
            };
            let step = lite_step(
                step,
                Some(&mut veto),
                &mut released,
                &mut end,
                &mut admission,
            )
            .unwrap();
            if sequence < last {
                assert!(matches!(step, Step::None), "kept at block {sequence}");
            } else {
                assert!(matches!(step, Step::Candidate(_)));
            }
        }
        assert!(!veto.holding());
        // Admitted with every block before its End; the End, at the block
        // after, is handled as an admitted line's End.
        let admitted = released.take().unwrap();
        assert_eq!(sequences(&admitted), (1..last).collect::<Vec<_>>());
        assert!(!admitted.ended);
        let step = lite_step(
            Step::None,
            Some(&mut veto),
            &mut released,
            &mut end,
            &mut admission,
        )
        .unwrap();
        assert!(matches!(step, Step::End(frame) if frame.sequence == last));
        let step = lite_step(
            Step::None,
            Some(&mut veto),
            &mut released,
            &mut end,
            &mut admission,
        )
        .unwrap();
        assert!(matches!(step, Step::None));
    }

    #[test]
    fn a_line_too_short_to_print_that_ended_is_admitted_at_once() {
        let mut veto = veto(Some(&ROOM));
        let mut line = accepted();
        line.ended = true;
        let admitted = veto.hold(30, line).expect("admitted now");
        assert_eq!(sequences(&admitted), (1..=30).collect::<Vec<_>>());
        assert!(admitted.ended);
    }

    #[test]
    fn with_the_judge_not_ready_a_printed_line_is_admitted() {
        let mut veto =
            LiteVeto::new(Box::new(StandIn::answering(Some(ROOM.to_vec())))).learned(&ROOM, false);
        assert!(veto.hold(30, accepted()).is_none());
        let steps = go_on(&mut veto, PRINTED_AT, false);
        assert!(matches!(steps.last(), Some(Step::Candidate(_))));
    }

    #[test]
    fn a_line_whose_print_cannot_be_asked_for_is_admitted_as_soon_as_it_would_be() {
        let mut stand_in = StandIn::answering(Some(ROOM.to_vec()));
        stand_in.busy = true;
        let mut veto = LiteVeto::new(Box::new(stand_in))
            .learned(&PERSON, true)
            .learned(&ROOM, false);
        assert!(veto.hold(30, accepted()).is_none());
        let steps = go_on(&mut veto, PRINTED_AT, false);
        assert!(matches!(steps.last(), Some(Step::Candidate(_))));
    }

    #[test]
    fn an_admitted_lines_print_is_learned_by_its_word_count() {
        for (words, heard_words) in [(3, true), (0, false)] {
            let print = [0.6, 0.8];
            // Not ready: the line is admitted, and only its words teach.
            let mut veto = LiteVeto::new(Box::new(StandIn::answering(Some(print.to_vec()))));
            assert!(veto.hold(30, accepted()).is_none());
            assert!(matches!(
                go_on(&mut veto, PRINTED_AT, false).last(),
                Some(Step::Candidate(_))
            ));
            veto.admitted_as(7);
            let before = veto.judge.clone();
            // Another request's words teach nothing.
            veto.heard_words(8, words);
            assert_eq!(veto.judge, before);
            veto.heard_words(7, words);
            let mut expected = before;
            expected.learn(&print, heard_words);
            assert_eq!(veto.judge, expected);
            // Once only.
            veto.heard_words(7, words);
            assert_eq!(veto.judge, expected);
        }
    }
}
