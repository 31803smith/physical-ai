//! A lamp renamed before the speaker's level unit followed its drop-ins
//! (hw-first on #12192, 24 Dec) is repaired by its own next round.
use super::*;

const UNITS: &str = "etc/systemd/system";
const OLD: &str = "lamp-cmedia-speaker.service";
const NEW: &str = "pai-cmedia-speaker.service";
const TEXT: &str =
    "[Service]\nType=oneshot\nExecStart=/usr/bin/amixer -q -c device_cmedia sset Speaker 9\n";

/// The test lamp with the older image's unit, its target renamed or not,
/// and the speaker's card there or not.
fn lamp(moved: bool, card: bool) -> Lamp {
    let lamp = Lamp::new();
    let units = lamp.root.join(UNITS);
    fs::write(units.join(OLD), TEXT).unwrap();
    let target = if moved { "pai.target" } else { "lampos.target" };
    fs::write(units.join(target), "[Unit]\n").unwrap();
    if card {
        fs::create_dir_all(lamp.root.join("proc/asound/device_cmedia")).unwrap();
    }
    lamp
}

fn restarts(lamp: &Lamp) -> usize {
    let restart = format!("restart {NEW}");
    lamp.calls().iter().filter(|call| **call == restart).count()
}

#[test]
fn a_renamed_lamps_round_gives_the_level_unit_its_new_name_and_starts_it_once() {
    let mut lamp = lamp(true, true);
    lamp.round();
    let units = lamp.root.join(UNITS);
    assert_eq!(fs::read_link(units.join(OLD)).unwrap(), Path::new(NEW));
    assert_eq!(lamp.read(&format!("/{UNITS}/{NEW}")), TEXT);
    let calls = lamp.calls();
    let at = |call: &str| calls.iter().position(|made| made == call);
    assert!(at("reload").unwrap() < at(&format!("restart {NEW}")).unwrap());
    assert!(
        lamp.said.iter().any(|line| line.contains(NEW)),
        "{:?}",
        lamp.said
    );
    lamp.round();
    assert_eq!(restarts(&lamp), 1);
}

#[test]
fn a_lamp_without_the_card_gets_the_unit_and_no_start() {
    let mut lamp = lamp(true, false);
    lamp.round();
    let old = lamp.root.join(UNITS).join(OLD);
    assert_eq!(fs::read_link(old).unwrap(), Path::new(NEW));
    assert_eq!(restarts(&lamp), 0);
}

#[test]
fn a_lamp_with_the_old_names_is_left_alone() {
    let mut lamp = lamp(false, true);
    lamp.round();
    let units = lamp.root.join(UNITS);
    assert!(
        fs::symlink_metadata(units.join(OLD))
            .unwrap()
            .file_type()
            .is_file()
    );
    assert!(!units.join(NEW).exists());
    assert_eq!(restarts(&lamp), 0);
}
