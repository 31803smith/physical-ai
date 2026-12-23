//! Privileged first switch, independent of the updater service's mount namespace.
//! The preflight and the switch must make the same checks under the same lock.
mod automatic;
mod essentials;
pub mod guard;
pub use automatic::{Said, advance, continue_stable};
mod exits;
mod held;
mod mounts;
mod payload;
mod precheck;
pub use precheck::{precheck, precheck_with};
mod clean;
mod reserve;
mod runtime;
mod skills;
mod starts;
mod switch;
use super::{admission, catalog};
use crate::{
    fetch::Channel,
    fixed_copy, manifest, own,
    records::{Records, State},
    rollout,
    round::Config,
    world::{Disk, Statvfs, Systemd},
};
use std::{fs, io, path::Path};
pub(super) use switch::{ACTIVE, HELD};
pub use switch::{
    cleanup_completed, held_health, migrate, recover_if_abandoned, restore, return_gone,
    return_gone_at,
};

pub(super) fn absent(path: &Path) -> bool {
    fs::symlink_metadata(path).is_err_and(|e| e.kind() == io::ErrorKind::NotFound)
}

/// A Kept receipt means the switch already carried the boot links. A
/// lookup error must not grant permission to invent a missing link.
/// No need to read the private job on every gateway keeper tick.
pub(crate) fn preserve_boot_links(root: &Path) -> bool {
    let folder = root.join(crate::install::RECORDS.trim_start_matches('/'));
    !absent(&folder.join(switch::KEPT))
}

/// Whether the rename may move a HAT v2 lamp at all. Off until the HAT v2
/// hearing rows (R11) pass, Leo's word on #12192 (c7984578274): every lamp
/// with a trace of the kit ([`hatv2_traces`]) keeps its product, as on
/// 23970, whatever its handoff would allow. On, the checks below decide which
/// HAT v2 lamps move (#11461, #12265, #12326, #12330). Off, a lamp that a
/// live gate grant names for the release is not held ([`hatv2_held`]), so
/// the gate tests the real moves while customer lamps wait (Lead,
/// c7991906886).
const HATV2_MOVES: bool = false;

/// Why a HAT v2 lamp the switch cannot hand BT_3 over on keeps its product.
const HATV2_HELD: &str = "HAT v2 reset kit present; rename held for its handoff";
/// Why a HAT v2 lamp whose pins would read its slide backwards keeps its
/// product.
const HATV2_SLIDE_HELD: &str = "HAT v2 board whose pins read v1's slide; rename held";
/// Why an early HAT v2 lamp whose sound board is neither variant keeps its
/// product: the new OS's sound files follow the board.
const HATV2_SOUND_HELD: &str =
    "early HAT v2 lamp with neither the ReSpeaker Lite nor the Basic DAC; rename held";

/// What the factory kit leaves only on a HAT v2 board (#9865, #11461): its
/// reset stand-in, its privacy reader, and the lamp's own pins kept aside
/// by its dev way (`*.before-hatv2-dev.json`). Each stays after the dev way
/// is taken off by hand, so a lamp with any of them is HAT v2 whatever its
/// pins now say. The pins can't tell: v1's slide is the same line.
const V2_TRACES: [&str; 3] = [
    crate::hatv2_buttons::STAND_IN_PATH,
    crate::hatv2_buttons::DEV_PRIVACY_PATH,
    "/etc/lampOS/controls/controls-pins.before-hatv2-dev.json",
];
/// The lamp's own pins, which the switch carries for the renamed Controls.
const OWN_PINS: &str = "/etc/lampOS/controls/controls-pins.json";

/// Whether the lamp under `root` has a trace of the HAT v2 kit
/// ([`V2_TRACES`]). Anything at a trace's path counts, a link included.
fn v2_board(root: &Path) -> bool {
    V2_TRACES
        .iter()
        .any(|path| fs::symlink_metadata(root.join(&path[1..])).is_ok())
}

/// Whether the lamp under `root` has any trace of the HAT v2 kit: one of
/// [`V2_TRACES`], or the kit's dev drop-in under either Controls unit.
fn hatv2_traces(root: &Path) -> bool {
    let dir = root.join("etc/systemd/system");
    v2_board(root)
        || !absent(&dir.join("lamp-controls.service.d/zz-hatv2-dev.conf"))
        || !absent(&dir.join("pai-controls.service.d/zz-hatv2-dev.conf"))
}

/// Whether the lamp's own pins, a regular file, read v2's slide
/// (`hatv2_buttons::reads_v2_slide`). With none, the renamed Controls takes
/// the build's pins, which are v1's.
fn own_pins_read_v2_slide(root: &Path) -> bool {
    let pins = root.join(&OWN_PINS[1..]);
    fs::symlink_metadata(&pins).is_ok_and(|m| m.is_file())
        && fs::read_to_string(&pins).is_ok_and(|text| crate::hatv2_buttons::reads_v2_slide(&text))
}

/// Whether this lamp is held as a HAT v2 lamp for this round: it has a
/// trace of the kit ([`hatv2_traces`]) while [`HATV2_MOVES`] is off, and no
/// live gate grant names it for the release on offer. A gate lamp the grant
/// names goes on to the checks below, which decide whether it moves; a
/// customer lamp is never named by a gate grant, so it keeps its product. A
/// release or grant that can't be read holds it. Nothing is recorded: this
/// is the gate check's reading (`rollout::Purpose::GateCheck`), and the
/// round's own grant check still follows. `pin` is the manual job's
/// reviewed release; the automatic round (`automatic::advance`) has none and
/// reads the feed's release, which the grant names by its digest. The
/// offline `precheck` reads no grant and holds every HAT v2 lamp.
pub(super) fn hatv2_held(
    config: &Config,
    pin: Option<&str>,
    channel: &mut dyn Channel,
    records: &Records,
) -> bool {
    if HATV2_MOVES || !hatv2_traces(&config.root) {
        return false;
    }
    let bytes = match pin {
        Some(pin) => release(config, pin, channel),
        None => {
            let mut bytes = Vec::new();
            channel
                .fetch(
                    &format!("{}{}", config.channel_url, manifest::ENVELOPE),
                    manifest::MOST_ENVELOPE_BYTES,
                    &mut bytes,
                )
                .map(|_| bytes)
                .map_err(|_| String::new())
        }
    };
    let Ok(bytes) = bytes else {
        return true;
    };
    rollout::authorize_for(
        config,
        records.folder(),
        channel,
        &bytes,
        rollout::Purpose::GateCheck,
    )
    .is_err()
}

fn ready(root: &Path, records: &Records) -> Result<State, String> {
    ready_for(root, records, !HATV2_MOVES)
}

/// [`ready`], with `hold` saying whether a HAT v2 lamp is held
/// ([`hatv2_held`]).
pub(super) fn ready_for(root: &Path, records: &Records, hold: bool) -> Result<State, String> {
    admission::settled(root)?;
    let kept = root.join("var/lib/lamp-journal");
    if !absent(&root.join("var/lib/pai-journal"))
        || (!absent(&kept) && !fs::symlink_metadata(&kept).is_ok_and(|m| m.is_dir()))
    {
        return Err("unexpected image journal layout".into());
    }
    let dir = root.join("etc/systemd/system");
    if !fs::symlink_metadata(dir.join("lampos.target")).is_ok_and(|m| m.is_file())
        || !absent(&dir.join("pai.target"))
        || !absent(&records.folder().join("self.json"))
        || !absent(&records.folder().join("journal.json"))
        || !fs::symlink_metadata(root.join("var/lib/lampos-setup/done")).is_ok_and(|m| m.is_file())
    {
        return Err("need a settled old product with completed setup".into());
    }
    // HAT v2 lamps keep their product until R11 passes ([`HATV2_MOVES`]),
    // but for the gate's named lamps ([`hatv2_held`]).
    if hold && hatv2_traces(root) {
        return Err(HATV2_HELD.into());
    }
    // HAT v2 (#9865, #11461): the kit's older dev way, on the early lamps
    // (the factory kit's first way, 9-11 Dec), copies its own pins over Controls' at each start through a
    // drop-in and has it read the slide from the kit's privacy reader. The
    // switch parks the old unit's drop-in and sets the reader aside, and
    // the carried pins read v2's slide and BT_3 themselves, only when the
    // drop-in and the reader are the kit's exactly. Under the renamed unit
    // nothing would park it, and it would copy the kit's pins over the
    // carried ones at each start. Anything else keeps the lamp's product.
    let kit_drop_in = !absent(&dir.join("lamp-controls.service.d/zz-hatv2-dev.conf"));
    let early = kit_drop_in && super::host::moves_early_lamp(root)?;
    if kit_drop_in && !early && super::host::early_lamp_of_unknown_sound(root)? {
        return Err(HATV2_SOUND_HELD.into());
    }
    if !absent(&dir.join("pai-controls.service.d/zz-hatv2-dev.conf"))
        || (!absent(&dir.join("lamp-controls.service.d/zz-hatv2-dev.conf")) && !early)
    {
        return Err(HATV2_HELD.into());
    }
    // The kit's reset stand-in reads BT_3 through the old product's setup
    // paths, which this switch moves. The switch hands BT_3 to the renamed
    // Controls only when the unit is the kit's own and the lamp's carried
    // pins then read BT_3 (host::settings, #11467): it stops the stand-in
    // and sets it aside, and every return puts it back and starts it. Any
    // other unit at its path, or pins that would not read BT_3, would leave
    // the old reader on moved paths, so such a lamp keeps its product.
    if !absent(&dir.join(crate::hatv2_buttons::STAND_IN)) && !super::host::hands_bt3_over(root)? {
        return Err(HATV2_HELD.into());
    }
    use crate::hatv2_buttons as v2;
    // HAT v2's slide is on v1's line, the other way round (#9865). The
    // switch carries the lamp's own pins as they are, so a HAT v2 board
    // whose pins read v1's slide, or that has none (the build's are v1's),
    // would have the renamed Controls read privacy ON as open and allow the
    // microphones. A lamp the kit marked as HAT v2 moves only when its own
    // pins read v2's slide (the PM on #12192, c7941594993). An early lamp
    // the switch moves is past this: its pins on disk are the kit's, with
    // v1's slide, but the switch carries them with v2's
    // (`hatv2_buttons::early_pins`), and its preflight above read them so.
    if !early && v2_board(root) && !own_pins_read_v2_slide(root) {
        return Err(HATV2_SLIDE_HELD.into());
    }
    // The kit's privacy reader holds the slide's line for the old Controls
    // and stays live after the dev drop-in is taken off by hand. The switch
    // sets it aside only on an early lamp it moves, and the renamed
    // Controls could not take the line beside it, so any other lamp with it
    // keeps its product.
    if !early && !absent(&root.join(&v2::DEV_PRIVACY_PATH[1..])) {
        return Err(HATV2_HELD.into());
    }
    let state = records.legacy_state()?;
    if state.installed.is_none()
        || state.startup.is_some()
        || state.systemd_owed
        || !state.settings_writing.is_empty()
    {
        return Err("unfinished product work or missing installed build".into());
    }
    Ok(state)
}

/// The on-disk sequence check alone never grants a migration. The caller
/// also verifies the running bytes, the signed release and the live grant.
pub fn confirmed_bridge(records: &Records, state: &State, sequence: u64) -> Result<(), String> {
    candidate(state, own::confirmed_sequence(records.folder())?, sequence)
}

fn candidate(state: &State, confirmed: u64, sequence: u64) -> Result<(), String> {
    if confirmed != sequence
        || state
            .installed
            .as_ref()
            .is_none_or(|b| b.sequence >= sequence)
        || state.refusal(sequence).is_some()
    {
        return Err("need the newer, confirmed, non-refused bridge".into());
    }
    Ok(())
}

fn release(config: &Config, pin: &str, channel: &mut dyn Channel) -> Result<Vec<u8>, String> {
    if pin.len() != 64 || !manifest::is_lower_hex(pin) {
        return Err("expected the reviewed envelope SHA256".into());
    }
    let mut bytes = Vec::new();
    channel
        .fetch(
            &format!("{}{}", config.channel_url, manifest::ENVELOPE),
            manifest::MOST_ENVELOPE_BYTES,
            &mut bytes,
        )
        .map_err(|_| "cannot read pinned release")?;
    if manifest::sha256_hex(&bytes) != pin {
        return Err("release changed since review".into());
    }
    Ok(bytes)
}

// Check before Records::lock, which can create the lock and previous/.
// Never apply the forward admission floor to an interrupted recovery.
fn check_space(records: &Records, disk: &dyn Disk) -> Result<(), String> {
    if disk
        .free(records.folder())
        .map_err(|_| "cannot check migration free space")?
        < 3_000_000_000
    {
        return Err("migration requires at least 3 GB free".into());
    }
    Ok(())
}

fn forward_lock(records: &Records, disk: &dyn Disk) -> Result<crate::records::Lock, String> {
    check_space(records, disk)?;
    records.lock().map_err(|_| "update lock unavailable".into())
}

/// Check only. No product is staged and no grant or approval is cached.
pub fn check(
    config: &Config,
    pin: &str,
    channel: &mut dyn Channel,
    manager: &mut dyn Systemd,
) -> Result<u64, String> {
    let records = Records::new(config.on(&config.records));
    let _lock = forward_lock(&records, &Statvfs)?;
    let (_, build, _) = review(
        config,
        pin,
        channel,
        manager,
        &records,
        rollout::Purpose::GateCheck,
    )?;
    Ok(build.sequence)
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Route {
    Gate,
    Stable,
}

impl Route {
    fn switch(self) -> rollout::Purpose {
        match self {
            Self::Gate => rollout::Purpose::GateSwitch,
            Self::Stable => rollout::Purpose::StableSwitch,
        }
    }
}

fn review(
    config: &Config,
    pin: &str,
    channel: &mut dyn Channel,
    manager: &mut dyn Systemd,
    records: &Records,
    purpose: rollout::Purpose,
) -> Result<(State, manifest::Manifest, Vec<u8>), String> {
    let hold = hatv2_held(config, Some(pin), channel, records);
    let state = ready_for(&config.root, records, hold)?;
    own::recovery_ready(&config.root, manager)?;
    let bytes = release(config, pin, channel)?;
    let (build, _) =
        manifest::open(&bytes, &config.key).map_err(|_| "invalid release signature or manifest")?;
    confirmed_bridge(records, &state, build.sequence)?;
    verify_running(config, &build)?;
    rollout::authorize_for(config, records.folder(), channel, &bytes, purpose)?;
    runtime::admit(&config.root, manager)?;
    Ok((state, build, bytes))
}

fn verify_running(config: &Config, build: &manifest::Manifest) -> Result<(), String> {
    let running = fixed_copy::own_bytes()?;
    let digest = manifest::sha256_hex(&running);
    let current = config.on(own::CURRENT);
    if !fs::read_link(&current).is_ok_and(|t| t.as_os_str() == digest.as_str())
        || !fs::canonicalize(current.join(own::BINARY))
            .is_ok_and(|exe| fs::canonicalize("/proc/self/exe").is_ok_and(|me| me == exe))
    {
        return Err("run the confirmed updater through update/current".into());
    }
    catalog::verify_release(build, &running)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::records::Build;

    #[test]
    fn a_pending_switch_or_an_ambiguous_layout_never_qualifies() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path();
        let records = Records::new(root.join("var/lib/lampos-update"));
        let units = root.join("etc/systemd/system");
        let setup = root.join("var/lib/lampos-setup");
        for dir in [records.folder(), &units, &setup] {
            fs::create_dir_all(dir).unwrap();
        }
        fs::write(units.join("lampos.target"), "old").unwrap();
        fs::write(setup.join("done"), "").unwrap();
        let state = State {
            installed: Some(Build {
                sequence: 21434,
                commit: "a".repeat(40),
            }),
            ..State::default()
        };
        records.save_state(&state).unwrap();
        let before = ready(root, &records).unwrap();
        assert!(candidate(&before, 21526, 21526).is_ok());
        assert!(candidate(&before, 21526, 21434).is_err());
        assert!(candidate(&before, 21434, 21434).is_err());
        assert!(candidate(&before, 0, 21526).is_err());
        for path in [
            records.folder().join("self.json"),
            records.folder().join("journal.json"),
            units.join("pai.target"),
            root.join("var/lib/pai-journal"),
            root.join("var/lib/lamp-journal"),
            units.join(".lampos-rename-fence"),
            units.join("lamp-hatv2-reset.service"),
            units.join("lamp-controls.service.d/zz-hatv2-dev.conf"),
            units.join("pai-controls.service.d/zz-hatv2-dev.conf"),
        ] {
            fs::create_dir_all(path.parent().unwrap()).unwrap();
            fs::write(&path, "pending").unwrap();
            assert!(ready(root, &records).is_err());
            assert_eq!(fs::read(&path).unwrap(), b"pending");
            fs::remove_file(path).unwrap();
        }
    }

    /// Why a case is held while HAT v2 lamps are ([`HATV2_MOVES`] off): a
    /// lamp with a trace of the kit is held for that alone, any other as its
    /// case says.
    fn while_held(held: Option<&'static str>, traced: bool) -> Option<&'static str> {
        if !HATV2_MOVES && traced {
            Some(HATV2_HELD)
        } else {
            held
        }
    }

    /// While HAT v2 lamps are held (Leo on #12192), a lamp with any one
    /// trace of the kit keeps its product, whatever its handoff would allow,
    /// and the check changes nothing; a v1 lamp moves.
    #[test]
    fn every_hat_v2_lamp_keeps_its_product_while_they_are_held() {
        use crate::hatv2_buttons as v2;
        use std::os::unix::fs::PermissionsExt;
        if HATV2_MOVES {
            return;
        }
        for trace in [
            &v2::STAND_IN_PATH[1..],
            &v2::DEV_PRIVACY_PATH[1..],
            "etc/lampOS/controls/controls-pins.before-hatv2-dev.json",
            "etc/systemd/system/lamp-controls.service.d/zz-hatv2-dev.conf",
            "etc/systemd/system/pai-controls.service.d/zz-hatv2-dev.conf",
        ] {
            let tmp = tempfile::tempdir().unwrap();
            let root = tmp.path().canonicalize().unwrap();
            let put = |name: &str, text: &[u8]| {
                let file = root.join(name);
                fs::create_dir_all(file.parent().unwrap()).unwrap();
                fs::set_permissions(file.parent().unwrap(), fs::Permissions::from_mode(0o755))
                    .unwrap();
                crate::records::write_whole(&file, text, 0o644).unwrap();
            };
            let records = Records::new(root.join("var/lib/lampos-update"));
            fs::create_dir_all(records.folder()).unwrap();
            put("etc/systemd/system/lampos.target", b"old");
            put("var/lib/lampos-setup/done", b"");
            records
                .save_state(&State {
                    installed: Some(Build {
                        sequence: 21233,
                        commit: "a".repeat(40),
                    }),
                    ..State::default()
                })
                .unwrap();
            put(
                "etc/lampOS/controls/controls-pins.json",
                include_bytes!("../../../controls/fixtures/privacy-pins-hat-v2.json"),
            );
            assert!(ready(&root, &records).is_ok(), "{trace}: no trace yet");
            put(trace, b"[Service]\n");
            assert_eq!(
                ready(&root, &records).err().as_deref(),
                Some(HATV2_HELD),
                "{trace}"
            );
            assert_eq!(
                fs::read(root.join(trace)).unwrap(),
                b"[Service]\n",
                "{trace}"
            );
        }
    }

    /// A HAT v2 lamp moves only when the switch hands its reset, BT_3, to
    /// the renamed Controls: the kit's own stand-in, and carried pins that
    /// then read BT_3 (#11461). Any other unit there, pins that would not
    /// read BT_3, or the kit's dev drop-in keep the lamp on its product, and
    /// the preflight changes nothing.
    #[test]
    fn a_hat_v2_lamp_qualifies_only_when_the_switch_hands_bt3_over() {
        use crate::hatv2_buttons as v2;
        use std::os::unix::fs::PermissionsExt;
        let v2_pins = include_str!("../../../controls/fixtures/privacy-pins-hat-v2.json");
        let v1_pins = include_str!("../../../../deploy/product/settings/controls-pins.json");
        let kit = fs::read_to_string("tests/fixtures/lamp-hatv2-reset.service").unwrap();
        let person = kit.replace("lamp-hatv2-reset.py", "my-reset.py");
        let drop_in = "lamp-controls.service.d/zz-hatv2-dev.conf";
        // A kit lamp's own pins as `hatv2-setup.sh` writes them, lampOS's own
        // way: the kit's `controls-pins-hatv2.json`, its head pad included,
        // with v2's slide section (`jq '.privacy = $V2_PRIVACY'`).
        let mut kit_pins: serde_json::Value = serde_json::from_str(
            r#"{
  "chip": "/dev/gpiochip0",
  "buttons": [],
  "head_pads": [
    {"name": "head-4", "line": 98, "active_low": true, "pull": "up"}
  ],
  "every_ms": 5,
  "privacy": {"chip": "/dev/gpiochip1", "line": 9, "active_low": true, "pull": "up"}
}"#,
        )
        .unwrap();
        kit_pins["privacy"] = serde_json::json!(
            {"chip": "/dev/gpiochip1", "line": 9, "active_low": false, "pull": "up"}
        );
        let kit_pins = serde_json::to_string_pretty(&kit_pins).unwrap() + "\n";
        // (pins, unit at the stand-in's path, the dev drop-in, whether it qualifies)
        for (case, pins, unit, dev, qualifies) in [
            ("kit, v2 pins", Some(v2_pins), &kit, false, true),
            (
                "kit, a kit lamp's own pins",
                Some(kit_pins.as_str()),
                &kit,
                false,
                true,
            ),
            ("kit, v1 pins", Some(v1_pins), &kit, false, false),
            ("kit, no pins", None, &kit, false, false),
            ("a person's unit", Some(v2_pins), &person, false, false),
            ("kit and the dev drop-in", Some(v2_pins), &kit, true, false),
        ] {
            let tmp = tempfile::tempdir().unwrap();
            let root = tmp.path().canonicalize().unwrap();
            // As a lamp has them, whatever the test's umask.
            let put = |name: &str, text: &[u8]| {
                let file = root.join(name);
                fs::create_dir_all(file.parent().unwrap()).unwrap();
                fs::set_permissions(file.parent().unwrap(), fs::Permissions::from_mode(0o755))
                    .unwrap();
                crate::records::write_whole(&file, text, 0o644).unwrap();
            };
            let records = Records::new(root.join("var/lib/lampos-update"));
            fs::create_dir_all(records.folder()).unwrap();
            put("etc/systemd/system/lampos.target", b"old");
            put("var/lib/lampos-setup/done", b"");
            records
                .save_state(&State {
                    installed: Some(Build {
                        sequence: 21233,
                        commit: "a".repeat(40),
                    }),
                    ..State::default()
                })
                .unwrap();
            if let Some(pins) = pins {
                put("etc/lampOS/controls/controls-pins.json", pins.as_bytes());
            }
            put(&v2::STAND_IN_PATH[1..], unit.as_bytes());
            if dev {
                put(&format!("etc/systemd/system/{drop_in}"), b"[Service]\n");
            }
            // A lamp a live gate grant names is not held: its case decides.
            assert_eq!(
                ready_for(&root, &records, false).is_ok(),
                qualifies,
                "{case}: named by a gate grant"
            );
            // While HAT v2 lamps are held, none of these moves.
            let qualifies = qualifies && HATV2_MOVES;
            match ready(&root, &records) {
                Ok(_) => assert!(qualifies, "{case}: qualified"),
                Err(why) => {
                    assert!(!qualifies, "{case}: {why}");
                    assert_eq!(why, HATV2_HELD, "{case}");
                }
            }
            assert_eq!(
                fs::read_to_string(root.join(&v2::STAND_IN_PATH[1..])).unwrap(),
                *unit,
                "{case}: the unit is left as it was"
            );
        }
    }

    /// A lamp the HAT v2 kit marked (its stand-in, its privacy reader, or
    /// pins kept aside by its dev way) moves only when its own pins read
    /// v2's slide: otherwise the renamed Controls would read privacy ON as
    /// open (the PM on #12192, c7941594993). The kit's reader, left on with
    /// no dev drop-in, keeps the lamp too. A v1 lamp, with none of them,
    /// moves with v1's pins, and the preflight changes nothing.
    #[test]
    fn a_hat_v2_board_moves_only_with_pins_that_read_its_slide() {
        use crate::hatv2_buttons as v2;
        use std::os::unix::fs::PermissionsExt;
        let v2_pins = include_str!("../../../controls/fixtures/privacy-pins-hat-v2.json");
        let v1_pins = include_str!("../../../../deploy/product/settings/controls-pins.json");
        let kit = fs::read_to_string("tests/fixtures/lamp-hatv2-reset.service").unwrap();
        let kept = "etc/lampOS/controls/controls-pins.before-hatv2-dev.json";
        let reader = &v2::DEV_PRIVACY_PATH[1..];
        let stand_in = &v2::STAND_IN_PATH[1..];
        // Pins that already read BT_3, so the stand-in hands it over, but
        // v1's slide: only the slide's check holds them.
        let mut buttons_v1: serde_json::Value = serde_json::from_str(v2_pins).unwrap();
        buttons_v1["button_chip"] = v2::button_chip();
        buttons_v1["privacy"]["active_low"] = true.into();
        let buttons_v1 = serde_json::to_string_pretty(&buttons_v1).unwrap() + "\n";
        let mut buttons_v2: serde_json::Value = serde_json::from_str(&buttons_v1).unwrap();
        buttons_v2["privacy"]["active_low"] = false.into();
        let buttons_v2 = serde_json::to_string_pretty(&buttons_v2).unwrap() + "\n";
        // (case, own pins, other files, a link at the kept pins' path, why it's held)
        for (case, pins, files, link, held) in [
            ("a v1 lamp", Some(v1_pins), vec![], false, None),
            (
                "kept pins, v2's slide",
                Some(v2_pins),
                vec![(kept, v1_pins)],
                false,
                None,
            ),
            (
                "kept pins, v1's slide",
                Some(v1_pins),
                vec![(kept, v1_pins)],
                false,
                Some(HATV2_SLIDE_HELD),
            ),
            (
                "kept pins, no own pins",
                None,
                vec![(kept, v1_pins)],
                false,
                Some(HATV2_SLIDE_HELD),
            ),
            (
                "a link where pins were kept",
                Some(v1_pins),
                vec![],
                true,
                Some(HATV2_SLIDE_HELD),
            ),
            (
                "the stand-in, v2's slide",
                Some(buttons_v2.as_str()),
                vec![(stand_in, kit.as_str())],
                false,
                None,
            ),
            (
                "the stand-in, v1's slide",
                Some(buttons_v1.as_str()),
                vec![(stand_in, kit.as_str())],
                false,
                Some(HATV2_SLIDE_HELD),
            ),
            (
                "the reader, v1's slide",
                Some(v1_pins),
                vec![(reader, "[Service]\n")],
                false,
                Some(HATV2_SLIDE_HELD),
            ),
            (
                "the reader, v2's slide",
                Some(v2_pins),
                vec![(reader, "[Service]\n")],
                false,
                Some(HATV2_HELD),
            ),
        ] {
            let tmp = tempfile::tempdir().unwrap();
            let root = tmp.path().canonicalize().unwrap();
            let put = |name: &str, text: &[u8]| {
                let file = root.join(name);
                fs::create_dir_all(file.parent().unwrap()).unwrap();
                fs::set_permissions(file.parent().unwrap(), fs::Permissions::from_mode(0o755))
                    .unwrap();
                crate::records::write_whole(&file, text, 0o644).unwrap();
            };
            let records = Records::new(root.join("var/lib/lampos-update"));
            fs::create_dir_all(records.folder()).unwrap();
            put("etc/systemd/system/lampos.target", b"old");
            put("var/lib/lampos-setup/done", b"");
            records
                .save_state(&State {
                    installed: Some(Build {
                        sequence: 21233,
                        commit: "a".repeat(40),
                    }),
                    ..State::default()
                })
                .unwrap();
            if let Some(pins) = pins {
                put("etc/lampOS/controls/controls-pins.json", pins.as_bytes());
            }
            for (name, text) in &files {
                put(name, text.as_bytes());
            }
            if link {
                std::os::unix::fs::symlink("controls-pins.json", root.join(kept)).unwrap();
            }
            // A lamp a live gate grant names is not held: its case decides.
            match (ready_for(&root, &records, false), held) {
                (Ok(_), None) => {}
                (Err(why), Some(held)) => assert_eq!(why, held, "{case}: named"),
                (got, _) => panic!("{case}: named by a gate grant: {got:?}"),
            }
            // While HAT v2 lamps are held, each lamp with a trace is.
            let held = while_held(held, !files.is_empty() || link);
            match (ready(&root, &records), held) {
                (Ok(_), None) => {}
                (Err(why), Some(held)) => assert_eq!(why, held, "{case}"),
                (got, _) => panic!("{case}: {got:?}"),
            }
            assert_eq!(
                fs::read_to_string(root.join("etc/lampOS/controls/controls-pins.json")).ok(),
                pins.map(str::to_owned),
                "{case}: the pins are left as they were"
            );
            for (name, text) in files {
                assert_eq!(fs::read_to_string(root.join(name)).unwrap(), text, "{case}");
            }
        }
    }

    /// An early HAT v2 lamp moves only with the kit's dev drop-in exactly,
    /// at the old unit's folder, and the kit's privacy reader or none, with
    /// the kit's own stand-in beside them or none (#11461). The drop-in under the renamed unit, a changed one or
    /// another reader keep it on its product, and the preflight changes
    /// nothing.
    #[test]
    fn an_early_hat_v2_lamp_qualifies_only_with_the_kits_exact_drop_in() {
        use crate::hatv2_buttons as v2;
        use std::os::unix::fs::PermissionsExt;
        let kit = include_str!("../../tests/fixtures/zz-hatv2-dev.conf");
        let kit_reader = include_str!("../../tests/fixtures/lamp-dev-privacy.service");
        let pins = r#"{
  "chip": "/dev/gpiochip0",
  "buttons": [],
  "head_pads": [{"name": "head-4", "line": 98, "active_low": true, "pull": "up"}],
  "every_ms": 5,
  "privacy": {"chip": "/dev/gpiochip1", "line": 9, "active_low": true, "pull": "up"}
}
"#;
        let renamed = "/etc/systemd/system/pai-controls.service.d/zz-hatv2-dev.conf";
        let mine = format!("{kit}# mine\n");
        let stand_in = fs::read_to_string("tests/fixtures/lamp-hatv2-reset.service").unwrap();
        let person = stand_in.replace("lamp-hatv2-reset.py", "my-reset.py");
        // The sound board: the ReSpeaker Lite's card, the Basic variant's DAC,
        // or neither.
        const LITE: Option<&str> = Some("Lite");
        const HELD: Option<&str> = Some(HATV2_HELD);
        // (case, files beside the lamp's pins, the sound card, why it's held)
        for (case, files, card, held) in [
            (
                "the kit's drop-in, the Basic variant's DAC",
                vec![(v2::KIT_DROP_IN, kit), (v2::DEV_PRIVACY_PATH, kit_reader)],
                Some("lamp_dac"),
                None,
            ),
            (
                "the kit's drop-in, neither variant's card",
                vec![(v2::KIT_DROP_IN, kit), (v2::DEV_PRIVACY_PATH, kit_reader)],
                None,
                Some(HATV2_SOUND_HELD),
            ),
            (
                "a changed drop-in, neither variant's card",
                vec![(v2::KIT_DROP_IN, mine.as_str())],
                None,
                HELD,
            ),
            (
                "the kit's drop-in",
                vec![(v2::KIT_DROP_IN, kit)],
                LITE,
                None,
            ),
            (
                "and the kit's reader",
                vec![(v2::KIT_DROP_IN, kit), (v2::DEV_PRIVACY_PATH, kit_reader)],
                LITE,
                None,
            ),
            (
                "and another reader",
                vec![
                    (v2::KIT_DROP_IN, kit),
                    (v2::DEV_PRIVACY_PATH, "[Service]\n"),
                ],
                LITE,
                HELD,
            ),
            (
                "both kits: the drop-in, the reader and the stand-in",
                vec![
                    (v2::KIT_DROP_IN, kit),
                    (v2::DEV_PRIVACY_PATH, kit_reader),
                    (v2::STAND_IN_PATH, stand_in.as_str()),
                ],
                LITE,
                None,
            ),
            (
                "the drop-in and a person's unit at the stand-in's path",
                vec![(v2::KIT_DROP_IN, kit), (v2::STAND_IN_PATH, person.as_str())],
                LITE,
                HELD,
            ),
            (
                "a changed drop-in",
                vec![(v2::KIT_DROP_IN, mine.as_str())],
                LITE,
                HELD,
            ),
            ("under the renamed unit", vec![(renamed, kit)], LITE, HELD),
            (
                "under both units",
                vec![(v2::KIT_DROP_IN, kit), (renamed, kit)],
                LITE,
                HELD,
            ),
        ] {
            let tmp = tempfile::tempdir().unwrap();
            let root = tmp.path().canonicalize().unwrap();
            let put = |name: &str, text: &[u8]| {
                let file = root.join(name.trim_start_matches('/'));
                fs::create_dir_all(file.parent().unwrap()).unwrap();
                fs::set_permissions(file.parent().unwrap(), fs::Permissions::from_mode(0o755))
                    .unwrap();
                crate::records::write_whole(&file, text, 0o644).unwrap();
            };
            let records = Records::new(root.join("var/lib/lampos-update"));
            fs::create_dir_all(records.folder()).unwrap();
            put("etc/systemd/system/lampos.target", b"old");
            put("var/lib/lampos-setup/done", b"");
            records
                .save_state(&State {
                    installed: Some(Build {
                        sequence: 21233,
                        commit: "a".repeat(40),
                    }),
                    ..State::default()
                })
                .unwrap();
            put("etc/lampOS/controls/controls-pins.json", pins.as_bytes());
            if let Some(card) = card {
                fs::create_dir_all(root.join("proc/asound").join(card)).unwrap();
            }
            for (name, text) in &files {
                put(name, text.as_bytes());
            }
            // A lamp a live gate grant names is not held: its case decides.
            match (ready_for(&root, &records, false), held) {
                (Ok(_), None) => {}
                (Err(why), Some(held)) => assert_eq!(why, held, "{case}: named"),
                (got, _) => panic!("{case}: named by a gate grant: {got:?}"),
            }
            // While HAT v2 lamps are held, each lamp with a trace is.
            let held = while_held(held, true);
            match (ready(&root, &records), held) {
                (Ok(_), None) => {}
                (Err(why), Some(held)) => assert_eq!(why, held, "{case}"),
                (got, _) => panic!("{case}: {got:?}"),
            }
            for (name, text) in files {
                assert_eq!(
                    fs::read_to_string(root.join(name.trim_start_matches('/'))).unwrap(),
                    text,
                    "{case}: left as it was"
                );
            }
            assert_eq!(
                fs::read_to_string(root.join("etc/lampOS/controls/controls-pins.json")).unwrap(),
                pins
            );
        }
    }
}
