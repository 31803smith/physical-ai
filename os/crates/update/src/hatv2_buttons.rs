//! HAT v2's buttons (#9865): BT_2, the primary button, on `/dev/gpiochip1`
//! line 12, and BT_3, the reset, on line 5, both pulled up and LOW when
//! pressed. Controls reads them from its pins file's `button_chip` (#11342),
//! which the factory kit never wrote: an update gives it to a HAT v2 lamp's
//! own pins ([`give`]), and the round moves the kit's stand-in for the
//! reset, `lamp-hatv2-reset`, aside once the Controls it starts reads BT_3
//! itself: its executable reads `button_chip` ([`reads_button_chip`]) and
//! its pins name BT_3 ([`reads_bt3`]). The stand-in holds BT_3's line, so
//! Controls' request would fail beside it. A later round to a Controls that
//! cannot read `button_chip` writes the stand-in back and starts it again.
//!
//! A lamp is HAT v2 when its pins name v2's slide section exactly (lampOS's
//! own v2 way, since #9964), or when the kit's dev drop-in is on it
//! ([`kit_dev_drop_in`]): that drop-in copies the kit's pins
//! ([`KIT_PINS`]) over Controls' before each start, so those gain the
//! section too, or the next start would undo it.
use pai_msgs::SoundCard;
use serde_json::{Map, Value, json};
use std::{fs, path::Path};

/// The kit's reset stand-in: held 5 s and let go, a factory reset, until
/// lampOS reads BT_3. Installed by `hatv2-setup.sh`, enabled in
/// `multi-user.target`.
pub const STAND_IN: &str = "lamp-hatv2-reset.service";
/// Where the kit puts it.
pub const STAND_IN_PATH: &str = "/etc/systemd/system/lamp-hatv2-reset.service";
/// The kit's pins, which its dev drop-in copies over Controls' before each
/// start (`head_touch::hatv2_dev_privacy`).
pub const KIT_PINS: &str = "/etc/lampOS/controls/controls-pins-hatv2.json";
/// Where the kit's dev drop-in is, for the old units and the renamed.
const KIT_DROP_INS: [&str; 2] = [
    "etc/systemd/system/lamp-controls.service.d/zz-hatv2-dev.conf",
    "etc/systemd/system/pai-controls.service.d/zz-hatv2-dev.conf",
];

/// The stand-in's command, as the kit's unit runs it.
const STAND_IN_COMMAND: &str = "ExecStart=/usr/bin/python3 /usr/local/libexec/lamp-hatv2-reset.py";

/// The kit's older dev drop-in on the early HAT v2 lamps, at the old
/// unit's folder, where `hatv2-setup.sh` wrote it (#11461).
pub const KIT_DROP_IN: &str = "/etc/systemd/system/lamp-controls.service.d/zz-hatv2-dev.conf";
/// That drop-in's bytes as the kit wrote them on every early lamp
/// (`head_touch`'s `KIT_DROP_IN`, comments included).
pub const KIT_DROP_IN_SHA256: &str =
    "314ae6d58e2c0e919d54d30a46e245a07ecaf4adfd334a8c780a829046629cec";
/// The kit's privacy reader beside that drop-in: it reads the slide for
/// the old Controls (`--privacy-from /run/lamp-dev/privacy`).
pub const DEV_PRIVACY: &str = "lamp-dev-privacy.service";
/// Its unit's SHA-256 as the kit wrote it: `hatv2-setup.sh` installs
/// `robots/lamp/hardware/test/tools/hatv2/lamp-dev-privacy.service` byte for
/// byte, and that file had one version only (`fd156920dc`, 9 Dec, removed
/// since). hw-first read `e27f8290…` on the lamps (#12192). Any other unit
/// at [`DEV_PRIVACY_PATH`] keeps the lamp's product.
const DEV_PRIVACY_SHA256: &str = "e27f829094f4474d9dc0dc99d59ed461701ac4a2c93bf5123df95ed2571893a9";

/// The hardware profile every HAT v2 lamp set up lampOS's own way carries
/// (`crate::image::PROFILE`), so its image files are ReSpeaker's. The kit's
/// dev setup never wrote one; an early lamp the switch moves is given it
/// where it has none (#11461).
pub const PROFILE_TEXT: &str = "pro-respeaker-lite\n";

/// HAT v2's sound board, by the lamp's ALSA cards, as the kit's
/// `hatv2-setup.sh` tells its two variants apart, and the Basic board by its
/// DAC's USB ID too.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Sound {
    /// The ReSpeaker Lite: its card `Lite`. Lamps set up lampOS's own way
    /// carry [`PROFILE_TEXT`].
    ReSpeaker,
    /// The Basic variant: a USB DAC (an AB17X), with a separate
    /// microphone. It has no image variant of its own yet, so the kit
    /// writes no profile and its `asound.conf` stays the lamp's own.
    Basic,
    /// Neither: the switch cannot tell which sound files the lamp needs, so
    /// an early lamp keeps its product. A card it does not know is never
    /// taken for Basic: a lamp whose sound board is missing stays too.
    Unknown,
}

/// The sound board of the lamp under `root`, read from `/proc/asound`:
/// the card `Lite` first, as the kit does, then the Basic board's DAC, an
/// AB17X, by its card `lamp_dac` or by its USB ID ([`hardware`]'s list), the
/// same on every Basic board built whatever its card is named. The kit names
/// it `lamp_dac`, four shipped lamps set up with an early copy of the kit
/// still call it `Audio`, and a lamp that never had the kit has the maker's
/// own name (hw-first, c8027860617 on #12862).
///
/// [`hardware`]: crate::hardware
pub fn sound(root: &Path) -> Sound {
    if has_card(root, "Lite") {
        Sound::ReSpeaker
    } else if crate::hardware::has_sound_card(root, SoundCard::BasicDac) {
        Sound::Basic
    } else {
        Sound::Unknown
    }
}

/// Whether the lamp under `root` has the ALSA card with id `name`.
pub(crate) fn has_card(root: &Path, name: &str) -> bool {
    root.join("proc/asound").join(name).is_dir()
}

/// Whether `sha256` is the kit's privacy reader's unit.
pub fn is_dev_privacy(sha256: &str) -> bool {
    sha256 == DEV_PRIVACY_SHA256
}

/// An early lamp's pins as the renamed Controls reads them, with no kit
/// drop-in before it: v2's slide section in place of the kit's, and
/// [`button_chip`] given. `None` when `text` is no JSON object or would not
/// take the buttons (a button or a reset already, or its hand inputs on
/// the buttons' chip).
pub fn early_pins(text: &str) -> Option<String> {
    let Ok(Value::Object(mut pins)) = serde_json::from_str::<Value>(text) else {
        return None;
    };
    if !give(&mut pins, true) {
        return None;
    }
    pins.insert("privacy".into(), v2_privacy());
    let mut text = serde_json::to_string_pretty(&Value::Object(pins)).ok()?;
    text.push('\n');
    Some(text)
}

/// The slide as HAT v2's pins name it, and no other board's: v1's slide on
/// the same line is active-low (`docs/privacy-switch.md`, #9865).
pub fn v2_privacy() -> Value {
    json!({"chip": "/dev/gpiochip1", "line": 9, "active_low": false, "pull": "up"})
}

/// The section an update gives a HAT v2 lamp's own pins.
pub fn button_chip() -> Value {
    json!({
        "chip": "/dev/gpiochip1",
        "buttons": [{"name": "primary", "line": 12, "active_low": true, "pull": "up"}],
        "reset": {"name": "reset", "line": 5, "active_low": true, "pull": "up"}
    })
}

/// Whether `pins`, a lamp's own pins object, are a HAT v2 lamp's with no
/// button yet: v2's slide section, exactly, or `v2` (the kit's dev drop-in
/// is on the lamp); no `button_chip`, no `reset`, no button; and its hand
/// inputs on another chip than the buttons'. Never a v1 lamp's, whose slide
/// is active-low (and whose PL12 is held low and PL5 floats).
pub fn wants_buttons(pins: &Map<String, Value>, v2: bool) -> bool {
    (v2 || pins.get("privacy") == Some(&v2_privacy()))
        && !pins.contains_key("button_chip")
        && !pins.contains_key("reset")
        && pins
            .get("buttons")
            .is_none_or(|buttons| buttons.as_array().is_some_and(Vec::is_empty))
        && pins
            .get("chip")
            .and_then(Value::as_str)
            .is_some_and(|chip| chip != "/dev/gpiochip1")
}

/// [`button_chip`] given to `pins` when [`wants_buttons`]: whether it was.
pub fn give(pins: &mut Map<String, Value>, v2: bool) -> bool {
    if !wants_buttons(pins, v2) {
        return false;
    }
    pins.insert("button_chip".into(), button_chip());
    true
}

/// The pins file `text` with [`button_chip`] given, written as install
/// writes a lamp's own object (pretty JSON, a newline at the end); `None`
/// when it is no JSON object or gains nothing.
pub fn given_text(text: &str, v2: bool) -> Option<String> {
    let Ok(Value::Object(mut pins)) = serde_json::from_str::<Value>(text) else {
        return None;
    };
    if !give(&mut pins, v2) {
        return None;
    }
    let mut text = serde_json::to_string_pretty(&Value::Object(pins)).ok()?;
    text.push('\n');
    Some(text)
}

/// Whether the kit's dev drop-in is on the lamp under `root`: its `[Unit]`
/// and its two copies, as `hatv2-setup.sh` wrote them. Only the kit writes
/// it, and only on a HAT v2 lamp.
pub fn kit_dev_drop_in(root: &Path) -> bool {
    KIT_DROP_INS.iter().any(|path| {
        fs::read_to_string(root.join(path))
            .is_ok_and(|text| crate::head_touch::hatv2_dev_copies(&text))
    })
}

/// Whether Controls may be given BT_3 on the lamp under `root`: no unit at
/// [`STAND_IN_PATH`], or the kit's own, which a round moves aside. A unit
/// of a person's there keeps BT_3, and Controls is not given it: its
/// request would fail beside it.
pub fn stand_in_allows(root: &Path) -> bool {
    match fs::read_to_string(root.join(STAND_IN_PATH.trim_start_matches('/'))) {
        Ok(text) => is_stand_in(&text),
        Err(error) => error.kind() == std::io::ErrorKind::NotFound,
    }
}

/// The kit's privacy reader: it holds chip 1 line 9 (the slide) for the old
/// Controls' `--privacy-from`. The switch sets it aside only on an early
/// lamp it moves ([`is_dev_privacy`]); anywhere else it holds the lamp.
pub const DEV_PRIVACY_PATH: &str = "/etc/systemd/system/lamp-dev-privacy.service";

/// Whether the pins file `text` reads HAT v2's slide the right way round:
/// chip 1 line 9, high is private (`active_low: false`). A file that isn't
/// JSON, or has no such section, reads it not: Controls would read v1's.
pub fn reads_v2_slide(text: &str) -> bool {
    serde_json::from_str::<Value>(text).is_ok_and(|pins| {
        let slide = &pins["privacy"];
        slide["chip"] == "/dev/gpiochip1" && slide["line"] == 9 && slide["active_low"] == false
    })
}

/// Whether the pins file `text` has Controls read BT_3 as its reset: a
/// `button_chip` whose `reset` is chip 1 line 5. A file that isn't JSON
/// reads it not.
pub fn reads_bt3(text: &str) -> bool {
    let Ok(pins) = serde_json::from_str::<Value>(text) else {
        return false;
    };
    let section = &pins["button_chip"];
    section["chip"] == "/dev/gpiochip1" && section["reset"]["line"] == 5
}

/// The field Controls' pins reader knows since #11342, named in its
/// executable's own bytes: serde's derive keeps each field's name there
/// (its duplicate-field error and the field list), and no Controls before
/// #11342 has the word anywhere, its sources nor what they link.
const BUTTON_CHIP_FIELD: &[u8] = b"button_chip";

/// Whether the Controls executable at `path` reads `button_chip`, so BT_3
/// as its reset when its pins name it (#11342): the field's name is in its
/// bytes ([`BUTTON_CHIP_FIELD`]). A build before #11342 (stable 21233 among
/// them) reads past the section, and BT_3 stays unread unless the kit's
/// stand-in holds it. An executable that cannot be read reads it not.
pub fn reads_button_chip(path: &Path) -> bool {
    fs::read(path).is_ok_and(|bytes| {
        bytes
            .windows(BUTTON_CHIP_FIELD.len())
            .any(|window| window == BUTTON_CHIP_FIELD)
    })
}

/// Whether `text` is the kit's stand-in unit: its own command, word for
/// word. Any other unit at its path is a person's, and is left.
pub fn is_stand_in(text: &str) -> bool {
    text.lines()
        .map(str::trim)
        .any(|line| line == STAND_IN_COMMAND)
        && text
            .lines()
            .map(str::trim)
            .filter(|line| line.starts_with("ExecStart="))
            .count()
            == 1
}

#[cfg(test)]
mod tests {
    /// The fixture is the kit's privacy reader's unit byte for byte, so the
    /// switch's tests set aside and give back the very unit the lamps have.
    #[test]
    fn the_kit_privacy_reader_fixture_is_the_kits_bytes() {
        let unit = include_str!("../tests/fixtures/lamp-dev-privacy.service");
        assert!(super::is_dev_privacy(&crate::manifest::sha256_hex(
            unit.as_bytes()
        )));
        assert!(!super::is_dev_privacy(&crate::manifest::sha256_hex(
            format!("{unit}# mine\n").as_bytes()
        )));
    }

    use super::*;

    /// The Basic board is told by its DAC's USB ID whatever its card's name,
    /// and an unknown card is never Basic (hw-first, c8027860617).
    #[test]
    fn the_basic_board_is_told_by_its_usb_id() {
        let at = |cards: &[(&str, Option<&str>)]| {
            let tmp = tempfile::tempdir().unwrap();
            for (name, usbid) in cards {
                let dir = tmp.path().join("proc/asound").join(name);
                fs::create_dir_all(&dir).unwrap();
                if let Some(id) = usbid {
                    fs::write(dir.join("usbid"), format!("{id}\n")).unwrap();
                }
            }
            sound(tmp.path())
        };
        // lamp-bde1's cards: the kit's name and the DAC's ID.
        let bde1 = [
            ("card0", Some("")),
            ("card2", Some("001f:0b23")),
            ("lamp_dac", None),
            ("card3", Some("01da:5875")),
        ];
        assert_eq!(at(&bde1), Sound::Basic);
        // An early kit's `Audio`, or the maker's name: the ID alone.
        assert_eq!(
            at(&[("card1", Some("001f:0b23")), ("Audio", None)]),
            Sound::Basic
        );
        // The kit's name alone, as before.
        assert_eq!(at(&[("lamp_dac", None)]), Sound::Basic);
        // Another USB card, the ID outside a card folder, or none at all.
        assert_eq!(at(&[("card1", Some("01da:5875"))]), Sound::Unknown);
        assert_eq!(at(&[("Audio", Some("001f:0b23"))]), Sound::Unknown);
        assert_eq!(at(&[]), Sound::Unknown);
        // The ReSpeaker Lite first, as the kit reads them.
        assert_eq!(
            at(&[("Lite", None), ("card2", Some("001f:0b23"))]),
            Sound::ReSpeaker
        );
    }

    fn v2_pins() -> Map<String, Value> {
        json!({
            "chip": "/dev/gpiochip0",
            "buttons": [],
            "head_pads": [{"name": "head-4", "line": 98, "active_low": true, "pull": "up"}],
            "every_ms": 5,
            "privacy": v2_privacy()
        })
        .as_object()
        .unwrap()
        .clone()
    }

    #[test]
    fn a_hat_v2_lamps_own_pins_gain_its_buttons_once() {
        let mut pins = v2_pins();
        assert!(give(&mut pins, false));
        assert_eq!(pins["button_chip"], button_chip());
        assert!(reads_bt3(&Value::Object(pins.clone()).to_string()));
        // Once is all.
        assert!(!give(&mut pins, false));
    }

    #[test]
    fn v1_pins_and_pins_with_any_button_are_left() {
        let mut v1 = v2_pins();
        v1["privacy"]["active_low"] = json!(true);
        let mut button = v2_pins();
        button["buttons"] =
            json!([{"name": "primary", "line": 99, "active_low": true, "pull": "up"}]);
        let mut reset = v2_pins();
        reset.insert(
            "reset".into(),
            json!({"name": "reset", "line": 100, "active_low": true, "pull": "up"}),
        );
        let mut chip_one = v2_pins();
        chip_one["chip"] = json!("/dev/gpiochip1");
        let mut no_slide = v2_pins();
        no_slide.remove("privacy");
        for (why, mut pins) in [
            ("v1", v1),
            ("button", button),
            ("reset", reset),
            ("chip one", chip_one),
            ("no slide", no_slide),
        ] {
            let before = pins.clone();
            assert!(!give(&mut pins, false), "{why}");
            assert_eq!(pins, before, "{why}");
        }
    }

    /// The kit's dev drop-in says HAT v2 where its pins' slide is the kit's
    /// active-low copy; nothing else does.
    #[test]
    fn the_kits_pins_gain_the_buttons_only_with_its_drop_in() {
        let mut kit = v2_pins();
        kit["privacy"]["active_low"] = json!(true);
        let text = Value::Object(kit).to_string();
        assert!(given_text(&text, false).is_none());
        let given = given_text(&text, true).unwrap();
        assert!(reads_bt3(&given));
        assert!(given.ends_with("}\n"));
        assert!(given_text(&given, true).is_none());
        assert!(given_text("[1]", true).is_none());
    }

    #[test]
    fn bt3_is_read_only_from_button_chips_reset_on_chip_one_line_five() {
        let mut pins = v2_pins();
        assert!(!reads_bt3(&Value::Object(pins.clone()).to_string()));
        give(&mut pins, false);
        let mut other = pins.clone();
        other["button_chip"]["reset"]["line"] = json!(6);
        assert!(!reads_bt3(&Value::Object(other).to_string()));
        assert!(!reads_bt3("not json"));
    }

    #[test]
    fn only_the_kits_stand_in_is_known() {
        let kit = include_str!("../tests/fixtures/lamp-hatv2-reset.service");
        assert!(is_stand_in(kit));
        assert!(!is_stand_in(
            &kit.replace("lamp-hatv2-reset.py", "other.py")
        ));
        assert!(!is_stand_in(&format!("{kit}ExecStart=/bin/true\n")));
    }

    /// #11361's later-round P2: a Controls whose executable names the field
    /// reads BT_3; one without it (any before #11342), or none, reads it not.
    #[test]
    fn a_controls_reads_button_chip_only_when_its_executable_names_the_field() {
        let folder = tempfile::tempdir().unwrap();
        let newer = folder.path().join("pai-controls");
        let older = folder.path().join("lamp-controls");
        fs::write(&newer, b"\x7fELF..duplicate field `button_chip`..").unwrap();
        fs::write(&older, b"\x7fELF..duplicate field `buttons`..button_chi").unwrap();
        assert!(reads_button_chip(&newer));
        assert!(!reads_button_chip(&older));
        assert!(!reads_button_chip(&folder.path().join("missing")));
    }
}
