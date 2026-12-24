//! Which hardware the lamp is, said on `update/status` for `system.info` and
//! the health reports (#12846). lamp-update works it out, as it runs as root
//! and already asks the board which HAT it has ([`hat_board`]).
//!
//! It is told, and it picks the hardware parts whose image files a round
//! lays over the variant's ([`Reader::parts`], crate::image::PARTS, #12862).
//! No other update, hold or voice decision reads it ([`pai_msgs::Hardware`]
//! keeps its fields to itself).
//!
//! The HAT is the board's answer, else the factory record's last `HAT=` line.
//! The body is told by the arm, from the factory record alone: its `ARM=`
//! line, else how far the head pitch servo can go (`SERVO_CAL=`). With
//! neither, `unknown`: never a guessed v1.
//!
//! The sound cards are the ones ALSA lists now, whatever the HAT says, each
//! known by its ALSA id or its USB id: read each time the status is made, as
//! a USB card can come late or drop off.
use crate::{
    hat_board::{self, Board},
    hatv2_buttons, regular_file,
};
use pai_msgs::{Hardware, HardwareVersion, HatFrom, SoundCard};
use std::{
    io::Read,
    path::{Path, PathBuf},
};

/// The factory run's record, `KEY=value` lines, which a reset keeps.
const RECORD: &str = "var/lib/lamp-test/factory.env";
/// Far over what a run records.
const RECORD_MOST: u64 = 64 * 1024;

/// The known cards, in the order they are said: the id lampOS's udev rules or
/// the factory kit give each, and its USB id, for a lamp where nothing named
/// it (only the kit's rule names `lamp_dac`).
const CARDS: [(&str, &str, SoundCard); 4] = [
    ("device_cmedia", "0d8c:0014", SoundCard::CMedia),
    ("Lite", "2886:0019", SoundCard::RespeakerLite),
    ("lamp_dac", "001f:0b23", SoundCard::BasicDac),
    ("device_micro2", "4c4a:4155", SoundCard::UsbMic),
];

/// The known cards present, each once; none when ALSA's list cannot be read.
fn sound_cards(root: &Path) -> Option<Vec<SoundCard>> {
    let usb: Vec<String> = std::fs::read_dir(root.join("proc/asound"))
        .ok()?
        .flatten()
        .filter(|entry| {
            // `card<N>` folders only: the links by name are not folders.
            let name = entry.file_name();
            let number = name.to_str().and_then(|name| name.strip_prefix("card"));
            number.is_some_and(|n| !n.is_empty() && n.bytes().all(|b| b.is_ascii_digit()))
                && entry.file_type().is_ok_and(|kind| kind.is_dir())
        })
        .filter_map(|card| usb_id(&card.path().join("usbid")))
        .collect();
    let present = CARDS.into_iter().filter(|(id, usbid, _)| {
        hatv2_buttons::has_card(root, id) || usb.iter().any(|found| found == usbid)
    });
    Some(present.map(|(_, _, card)| card).collect())
}

/// Whether the lamp under `root` has `card` now, by its ALSA id or its USB id.
pub(crate) fn has_sound_card(root: &Path, card: SoundCard) -> bool {
    sound_cards(root).is_some_and(|cards| cards.contains(&card))
}

/// The `vvvv:pppp` of a USB card's `usbid` file; none for a card without
/// one, or one that reads otherwise. Read no further than a few dozen bytes.
fn usb_id(file: &Path) -> Option<String> {
    let mut text = String::new();
    std::fs::File::open(file)
        .ok()?
        .take(32)
        .read_to_string(&mut text)
        .ok()?;
    let id = text.strip_suffix('\n').unwrap_or(&text);
    let hex = |part: &str| {
        part.len() == 4 && part.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
    };
    let (vendor, product) = id.split_once(':')?;
    (hex(vendor) && hex(product)).then(|| id.to_owned())
}

/// What one lamp-update process knows of its lamp's hardware.
pub struct Reader {
    root: PathBuf,
    ask: Box<dyn FnMut(&Path) -> Board + Send>,
    /// The board's answer; asked again only while it is unsure.
    board: Option<Board>,
    found: Option<Hardware>,
    parts: Vec<String>,
}

impl Reader {
    /// For the lamp under `root`. Nothing is read until [`Reader::look`].
    pub fn new(root: &Path) -> Self {
        Self::asking(root, hat_board::board)
    }

    fn asking(root: &Path, ask: impl FnMut(&Path) -> Board + Send + 'static) -> Self {
        Self {
            root: root.to_owned(),
            ask: Box::new(ask),
            board: None,
            found: None,
            parts: Vec::new(),
        }
    }

    /// Looks again: the factory record each time, the board only until it
    /// has answered clearly. Called as a process starts and as each of its
    /// rounds does, never in a loop.
    pub fn look(&mut self) {
        if matches!(self.board, None | Some(Board::Unsure(_))) {
            self.board = Some((self.ask)(&self.root));
        }
        let record = regular_file::read(&self.root.join(RECORD), RECORD_MOST)
            .map(|bytes| String::from_utf8_lossy(&bytes).into_owned())
            .unwrap_or_default();
        let (hat, body) = (hat(self.board.as_ref(), &record), body(&record));
        self.parts = [(hat.map(|(hat, _)| hat), "hat-v2"), (body, "body-v2")]
            .into_iter()
            .filter(|(version, _)| *version == Some(HardwareVersion::V2))
            .map(|(_, part)| part.to_owned())
            .collect();
        self.found = Some(Hardware::new(hat, body));
    }

    /// The parts the last look found, in crate::image::PARTS' order:
    /// `hat-v2` for a v2 HAT, `body-v2` for a v2 arm. Unknown or unread is
    /// no part. Empty before the first look.
    pub fn parts(&self) -> Vec<String> {
        self.parts.clone()
    }

    /// The parts the last look rules out, so a recorded one is dropped
    /// (crate::image::kept_parts): `hat-v2` when the board answered v1. An
    /// unsure board, no chip or no look rules nothing out.
    pub fn ruled_out(&self) -> Vec<String> {
        match self.board {
            Some(Board::V1) => vec!["hat-v2".to_owned()],
            _ => Vec::new(),
        }
    }

    /// What the last look found, with the sound cards there now; none
    /// before the first look.
    pub fn found(&self) -> Option<Hardware> {
        let found = self.found.clone()?;
        Some(found.with_sound_cards(sound_cards(&self.root)))
    }
}

fn hat(board: Option<&Board>, record: &str) -> Option<(HardwareVersion, HatFrom)> {
    match board {
        Some(Board::V1) => Some((HardwareVersion::V1, HatFrom::Board)),
        Some(Board::V2) => Some((HardwareVersion::V2, HatFrom::Board)),
        _ => word(record, "HAT")
            .and_then(version)
            .map(|hat| (hat, HatFrom::Factory)),
    }
}

fn body(record: &str) -> Option<HardwareVersion> {
    word(record, "ARM")
        .and_then(version)
        .or_else(|| arm_by_head_pitch(value(record, "SERVO_CAL")?))
}

/// The arm by how far the head pitch servo, 5, can go, with the factory
/// kit's bounds: a v1 arm cannot reach a v2 arm's lower stand. The value is
/// `N:offset/low-high` for each servo, then anything in brackets.
fn arm_by_head_pitch(calibration: &str) -> Option<HardwareVersion> {
    let number = |text: &str| {
        text.bytes()
            .all(|byte| byte.is_ascii_digit())
            .then(|| text.parse::<u32>().ok())
            .flatten()
    };
    let servo = calibration
        .split_whitespace()
        .take_while(|word| !word.starts_with('('))
        .find_map(|word| word.trim_matches(['"', '\'']).strip_prefix("5:"))?;
    let (offset, range) = servo.split_once('/')?;
    offset.parse::<i32>().ok()?;
    let (low, high) = range.split_once('-')?;
    match (number(low)?, number(high)?) {
        (600..1000, high @ ..2650) if high >= 1000 => Some(HardwareVersion::V2),
        (1101.., 2651..3300) => Some(HardwareVersion::V1),
        _ => None,
    }
}

fn version(word: &str) -> Option<HardwareVersion> {
    match word {
        "v1" => Some(HardwareVersion::V1),
        "v2" => Some(HardwareVersion::V2),
        _ => None,
    }
}

/// The last `key=` line's value.
fn value<'a>(record: &'a str, key: &str) -> Option<&'a str> {
    record
        .lines()
        .rev()
        .find_map(|line| line.strip_prefix(key)?.strip_prefix('='))
}

/// The first word of that value, quoted or not: the kit writes what it saw
/// after it, as in `HAT=v2 (PL4 wired, PL5 wired)`.
fn word<'a>(record: &'a str, key: &str) -> Option<&'a str> {
    value(record, key)?
        .trim_start_matches(|c: char| c.is_whitespace() || c == '"' || c == '\'')
        .split(|c: char| !c.is_ascii_alphanumeric())
        .next()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs,
        sync::{
            Arc,
            atomic::{AtomicUsize, Ordering},
        },
    };

    fn lamp(record: Option<&[u8]>) -> tempfile::TempDir {
        let root = tempfile::tempdir().unwrap();
        fs::create_dir_all(root.path().join(RECORD).parent().unwrap()).unwrap();
        if let Some(record) = record {
            fs::write(root.path().join(RECORD), record).unwrap();
        }
        root
    }

    fn said(root: &Path, board: Board) -> String {
        let mut reader = Reader::asking(root, move |_| board.clone());
        assert_eq!(reader.found(), None);
        reader.look();
        serde_json::to_string(&reader.found().unwrap()).unwrap()
    }

    /// `sound_cards` as said for a lamp with `ids` in `/proc/asound`.
    fn cards(ids: Option<&[&str]>) -> serde_json::Value {
        let root = lamp(None);
        if let Some(ids) = ids {
            fs::create_dir_all(root.path().join("proc/asound/card0")).unwrap();
            for id in ids {
                fs::create_dir(root.path().join("proc/asound").join(id)).unwrap();
            }
        }
        let said = said(root.path(), Board::NoChip);
        serde_json::from_str::<serde_json::Value>(&said).unwrap()["sound_cards"].clone()
    }

    #[test]
    fn every_known_card_present_is_said_in_one_order_and_no_other() {
        use serde_json::json;
        for (ids, said) in [
            (
                vec!["device_micro2", "device_cmedia"],
                json!(["c-media", "usb-mic"]),
            ),
            (vec!["Lite"], json!(["respeaker-lite"])),
            (
                vec!["device_micro2", "lamp_dac"],
                json!(["basic-dac", "usb-mic"]),
            ),
            (vec![], json!([])),
            (vec!["allwinnerhdmi", "Device", "device_speaker"], json!([])),
        ] {
            assert_eq!(cards(Some(&ids)), said, "{ids:?}");
        }
        assert!(cards(None).is_null(), "no list to read: left out");
    }

    /// A card that nothing named is known by its USB id, once however many
    /// ways it matches.
    #[test]
    fn a_card_is_known_by_its_usb_id_too() {
        use serde_json::json;
        let cards = |folders: &[(&str, Option<&str>)]| {
            let root = lamp(None);
            let asound = root.path().join("proc/asound");
            for (name, usbid) in folders {
                fs::create_dir_all(asound.join(name)).unwrap();
                if let Some(usbid) = usbid {
                    fs::write(asound.join(name).join("usbid"), usbid).unwrap();
                }
            }
            let said = said(root.path(), Board::NoChip);
            serde_json::from_str::<serde_json::Value>(&said).unwrap()["sound_cards"].clone()
        };
        assert_eq!(
            cards(&[("card0", None), ("card1", Some("001f:0b23\n"))]),
            json!(["basic-dac"])
        );
        assert_eq!(
            cards(&[("card1", Some("001f:0b23\n")), ("lamp_dac", None)]),
            json!(["basic-dac"])
        );
        assert_eq!(
            cards(&[
                ("card1", Some("4c4a:4155\n")),
                ("card2", Some("2886:0019")),
                ("card3", Some("0d8c:0014\n")),
                ("card4", Some("0d8c:0014\n")),
            ]),
            json!(["c-media", "respeaker-lite", "usb-mic"])
        );
        for passed_over in [
            "",
            "1234:abcd\n",
            "001F:0B23\n",
            "001f:0b23 001f:0b23\n",
            "001f0b23\n",
            &"001f:0b23\n".repeat(20),
        ] {
            assert_eq!(
                cards(&[("card1", Some(passed_over))]),
                json!([]),
                "{passed_over:?}"
            );
        }
        assert_eq!(cards(&[("cardX", Some("001f:0b23\n"))]), json!([]));
    }

    fn json(hat: &str, body: &str, from: &str) -> String {
        format!(r#"{{"hat":"{hat}","body":"{body}","hat_from":"{from}"}}"#)
    }

    #[test]
    fn the_board_comes_first_then_the_factory_record_then_nothing() {
        let with = lamp(Some(
            b"HAT=v1 (PL4 floating)\nHAT=v2 (PL4 wired, PL5 wired)\n",
        ));
        let without = lamp(None);
        for (board, hat) in [(Board::V1, "v1"), (Board::V2, "v2")] {
            assert_eq!(
                said(without.path(), board.clone()),
                json(hat, "unknown", "board")
            );
            assert_eq!(said(with.path(), board), json(hat, "unknown", "board"));
        }
        for board in [Board::Unsure("busy".into()), Board::NoChip] {
            assert_eq!(
                said(with.path(), board.clone()),
                json("v2", "unknown", "factory")
            );
            assert_eq!(
                said(without.path(), board),
                json("unknown", "unknown", "none")
            );
        }
    }

    #[test]
    fn values_are_read_quoted_or_not_and_only_fixed_ones_are_said() {
        for (record, hat, body) in [
            ("HAT=v1\n", "v1", "unknown"),
            ("HAT=\"v2 (PL4 wired)\"\n", "v2", "unknown"),
            ("HAT='v1'\r\n", "v1", "unknown"),
            ("HAT=v2\nHAT=v9\n", "unknown", "unknown"),
            ("HAT=V2\nHATV2_SETUP=PASS\n", "unknown", "unknown"),
            ("ARM=v2 (head pitch servo 765-2436)\n", "unknown", "v2"),
            ("ARM=\"v1\"\n", "unknown", "v1"),
            ("ARM=v2\nARM=v1\n", "unknown", "v1"),
            (
                "ARM=unknown (head pitch servo not read)\n",
                "unknown",
                "unknown",
            ),
            ("BODY_V2=on\n", "unknown", "unknown"),
            (
                "BODY_V2=off: lampOS's own lamp-body\n",
                "unknown",
                "unknown",
            ),
            (
                "SERVO_STRESS_BODY=v2: rest -> lower\n",
                "unknown",
                "unknown",
            ),
            (
                "MAC_WLAN0=aa:bb\nLAMP_ID=0000\nHAT=/etc/shadow\n",
                "unknown",
                "unknown",
            ),
        ] {
            let root = lamp(Some(record.as_bytes()));
            let from = if hat == "unknown" { "none" } else { "factory" };
            assert_eq!(
                said(root.path(), Board::NoChip),
                json(hat, body, from),
                "{record:?}"
            );
        }
    }

    #[test]
    fn the_arm_is_told_by_the_arm_line_else_the_head_pitch_servos_range() {
        let calibrated = |head: &str| {
            format!(
                "SERVO_CAL=1:-1023/831-3317 2:-1603/0-4095 3:-1072/0-4095 4:1514/731-3187 \
                 {head} (2026-12-23 17:19:13 +0700)\n"
            )
        };
        let body = |record: &str| {
            let root = lamp(Some(record.as_bytes()));
            let said = said(root.path(), Board::NoChip);
            serde_json::from_str::<serde_json::Value>(&said).unwrap()["body"].clone()
        };
        for (head, arm) in [
            ("5:468/765-2436", "v2"),
            ("5:-1482/743-2419", "v2"),
            ("5:1686/1395-3090", "v1"),
            ("5:-1901/1402-3032", "v1"),
            ("5:0/1050-2700", "unknown"),
            ("5:0/765-3090", "unknown"),
            ("5:0/1395-2436", "unknown"),
            ("5:0/765-500", "unknown"),
            ("6:468/765-2436", "unknown"),
            ("5:468/765", "unknown"),
            ("5:x/765-2436", "unknown"),
            ("5:468/+765-2436", "unknown"),
            ("5:468/-765-2436", "unknown"),
            ("5:468/765-99999999999999999999", "unknown"),
            ("5:99999999999999999999/765-2436", "unknown"),
        ] {
            assert_eq!(body(&calibrated(head)), arm, "{head}");
        }
        let v2 = calibrated("5:468/765-2436");
        assert_eq!(
            body(&format!("{v2}ARM=v1 (x)\n")),
            "v1",
            "the arm line first"
        );
        assert_eq!(body(&format!("{v2}ARM=unknown (x)\n")), "v2");
        assert_eq!(body(&format!("{v2}SERVO_CAL=FAIL no servo\n")), "unknown");
        assert_eq!(body("SERVO_CAL=(5:468/765-2436)\n"), "unknown");
        assert_eq!(body("SERVO_CAL=\n"), "unknown");
        assert_eq!(body("SERVO_CAL=\"5:468/765-2436\"\n"), "v2");
    }

    #[test]
    fn a_record_that_is_missing_too_big_a_link_or_garbage_says_nothing() {
        let nothing = json("unknown", "unknown", "none");
        let good = b"HAT=v2\nARM=v2\n";
        let mut big = good.to_vec();
        big.resize(RECORD_MOST as usize + 1, b'\n');
        for record in [None, Some(&big[..]), Some(&[0xff, 0, b'=', 0xfe][..])] {
            assert_eq!(said(lamp(record).path(), Board::NoChip), nothing);
        }
        let linked = lamp(None);
        let elsewhere = linked.path().join("elsewhere");
        fs::write(&elsewhere, good).unwrap();
        std::os::unix::fs::symlink(&elsewhere, linked.path().join(RECORD)).unwrap();
        assert_eq!(said(linked.path(), Board::NoChip), nothing);
        let folder = lamp(None);
        fs::create_dir(folder.path().join(RECORD)).unwrap();
        assert_eq!(said(folder.path(), Board::NoChip), nothing);
    }

    /// The parts a round lays over the variant (#12862): `hat-v2` from the
    /// board, else the record's `HAT=`; `body-v2` from the record's arm;
    /// anything unknown is no part.
    #[test]
    fn the_parts_are_a_v2_hat_and_a_v2_arm_and_nothing_unknown() {
        let parts = |record: &str, board: Board| {
            let root = lamp((!record.is_empty()).then_some(record.as_bytes()));
            let mut reader = Reader::asking(root.path(), move |_| board.clone());
            assert!(reader.parts().is_empty());
            reader.look();
            reader.parts()
        };
        let v2_arm = "SERVO_CAL=1:-1023/831-3317 5:468/765-2436 (x)\n";
        let v1_arm = "SERVO_CAL=1:-1023/831-3317 5:1686/1395-3090\n";
        let unsure = || Board::Unsure("busy".into());
        for (record, board, want) in [
            ("", Board::V2, &["hat-v2"][..]),
            ("HAT=v2\n", Board::V1, &[]),
            ("HAT=v2\n", Board::NoChip, &["hat-v2"]),
            ("HAT=v2\n", unsure(), &["hat-v2"]),
            ("HAT=v1\n", unsure(), &[]),
            ("HAT=v9\n", unsure(), &[]),
            (v2_arm, Board::NoChip, &["body-v2"]),
            (v1_arm, Board::V2, &["hat-v2"]),
            (
                &format!("HAT=v2\n{v2_arm}"),
                Board::V2,
                &["hat-v2", "body-v2"],
            ),
            (&format!("{v2_arm}ARM=v1\n"), Board::NoChip, &[]),
            ("SERVO_CAL=5:0/1050-2700\n", Board::NoChip, &[]),
            ("SERVO_CAL=FAIL no servo\n", unsure(), &[]),
            ("", Board::NoChip, &[]),
        ] {
            assert_eq!(parts(record, board.clone()), want, "{record:?} {board:?}");
        }
    }

    /// A recorded `hat-v2` (a first look that was unsure, with `HAT=v2`) is
    /// dropped once the board reads v1, and kept while it is unsure or
    /// absent; a recorded `body-v2` is kept whatever the board says.
    #[test]
    fn a_board_read_of_v1_drops_a_recorded_hat_v2() {
        let recorded = ["hat-v2".to_owned(), "body-v2".to_owned()];
        for (board, kept) in [
            (Board::V1, &["body-v2"][..]),
            (Board::Unsure("busy".into()), &["hat-v2", "body-v2"]),
            (Board::NoChip, &["hat-v2", "body-v2"]),
            (Board::V2, &["hat-v2", "body-v2"]),
        ] {
            let root = lamp(Some(b"HAT=v2\n"));
            let mut reader = Reader::asking(root.path(), move |_| board.clone());
            assert!(reader.ruled_out().is_empty());
            reader.look();
            let parts = crate::image::kept_parts(&recorded, &reader.parts(), &reader.ruled_out());
            assert_eq!(parts, kept, "{:?}", reader.board);
        }
    }

    #[test]
    fn the_board_is_asked_again_only_while_it_is_unsure() {
        let root = lamp(None);
        for (answers, asked) in [
            (vec![Board::V1], 1),
            (vec![Board::NoChip], 1),
            (vec![Board::Unsure("busy".into()), Board::V2], 2),
        ] {
            let asks = Arc::new(AtomicUsize::new(0));
            let count = asks.clone();
            let mut reader = Reader::asking(root.path(), move |_| {
                answers[count.fetch_add(1, Ordering::SeqCst)].clone()
            });
            for _ in 0..5 {
                reader.look();
            }
            assert_eq!(asks.load(Ordering::SeqCst), asked);
        }
    }

    /// Said with every status, and read from the board once however often
    /// the status goes out.
    #[test]
    fn many_statuses_ask_the_board_once() {
        let root = lamp(None);
        let records = tempfile::tempdir().unwrap();
        let bus_root = tempfile::tempdir().unwrap();
        let bus = pai_bus::Bus::new(bus_root.path()).unwrap();
        let asks = Arc::new(AtomicUsize::new(0));
        let count = asks.clone();
        let reader = Reader::asking(root.path(), move |_| {
            count.fetch_add(1, Ordering::SeqCst);
            Board::V2
        });
        let mut telling = crate::status::Telling::start_every(
            bus_root.path(),
            records.path(),
            std::time::Duration::from_millis(5),
            false,
            None,
            &mut |_| {},
        )
        .with_hardware(Arc::new(std::sync::Mutex::new(reader)));
        let kept = || {
            bus.latest(pai_msgs::UpdateStatus::TOPIC)
                .unwrap()
                .unwrap()
                .parse::<pai_msgs::UpdateStatus>()
                .unwrap()
                .hardware
        };
        let v2 = Some(Hardware::new(
            Some((HardwareVersion::V2, HatFrom::Board)),
            None,
        ));
        assert_eq!(kept(), v2.clone());
        for _ in 0..3 {
            telling.phase("checking");
            telling.phase("fetching");
            assert_eq!(kept(), v2.clone());
            telling.ended(&crate::round::Outcome::UpToDate(1), 1);
            std::thread::sleep(std::time::Duration::from_millis(25));
            assert_eq!(kept(), v2.clone());
        }
        telling.let_go();
        assert_eq!(kept(), v2.clone());
        // A card that comes late is said with the next status.
        fs::create_dir_all(root.path().join("proc/asound/device_micro2")).unwrap();
        telling.phase("checking");
        assert_eq!(
            kept(),
            v2.clone()
                .map(|hardware| hardware.with_sound_cards(Some(vec![SoundCard::UsbMic])))
        );
        telling.let_go();
        // And with the next of the statuses said again, asking the board no more.
        fs::create_dir(root.path().join("proc/asound/device_cmedia")).unwrap();
        let both = v2.map(|hardware| {
            hardware.with_sound_cards(Some(vec![SoundCard::CMedia, SoundCard::UsbMic]))
        });
        let began = std::time::Instant::now();
        while kept() != both && began.elapsed() < std::time::Duration::from_secs(5) {
            std::thread::sleep(std::time::Duration::from_millis(5));
        }
        assert_eq!(kept(), both);
        assert_eq!(asks.load(Ordering::SeqCst), 1);
    }
}
