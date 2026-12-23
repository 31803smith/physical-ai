//! An old product left stopped by its own reset in place (#12192, lamp-bde1).
//!
//! Before the rename, setup's done marker starts the lamp through
//! `lampos-setup-done.path` (`PathExists=` the marker, `Unit=lampos.target`):
//! the target pulls in the voice and every part. A product reset in place
//! (#4500) stops `lampos.target` with each part named, wipes, and starts
//! again only setup, the updater and its sockets and timers. On 18890 it
//! stopped the path unit too, so when the next setup wrote the marker
//! nothing started the target: no voice, set up or not, until a reboot. That
//! build's setup can't be changed on a lamp before its first update, and the
//! new updater, which runs on such a lamp until the migration job moves it,
//! is the one part there that can.
//!
//! So `serve`'s updater-only loop looks once a try: on a lamp not yet
//! renamed, set up (the marker there), with no migration under way, and with
//! **both** the path unit and the target down, it starts the path unit
//! again, which starts the target as at boot. A lamp a person stopped keeps
//! its path unit (only the target goes), and a lamp shutting down reads
//! `deactivating`, so neither is started. Nothing else of the product is
//! touched.
use crate::{judge::UnitState, world::Systemd};
use std::path::Path;

/// The old product's unit that starts the lamp once it is set up.
pub const PATH_UNIT: &str = "lampos-setup-done.path";
/// The old product's lamp.
pub const TARGET: &str = "lampos.target";

/// Whether the lamp under `root` is an old product, set up, with no
/// migration under way, and `states` say both [`PATH_UNIT`] and [`TARGET`]
/// are inactive: left stopped by a reset in place.
pub fn left(root: &Path, states: &[UnitState]) -> bool {
    let units = root.join("etc/systemd/system");
    let down = |unit: &str| {
        states
            .iter()
            .any(|state| state.unit == unit && state.active == "inactive")
    };
    units.join(TARGET).is_file()
        && !units.join("pai.target").exists()
        && crate::setup_lifecycle::done(root)
        && crate::migration::admission::settled(root).is_ok()
        && down(PATH_UNIT)
        && down(TARGET)
}

/// [`left`] on the lamp's own root, and if so the path unit started again
/// (`--no-block`): the line to say, or none when nothing was left stopped.
pub fn start_again(root: &Path, systemd: &mut dyn Systemd) -> Option<String> {
    if root != Path::new("/") {
        return None;
    }
    let states = systemd
        .states(&[PATH_UNIT.to_owned(), TARGET.to_owned()])
        .ok()?;
    if !left(root, &states) {
        return None;
    }
    Some(match systemd.start_added(PATH_UNIT) {
        Ok(()) => format!(
            "the lamp was left stopped after a reset in place: {PATH_UNIT} started again, so {TARGET} starts"
        ),
        Err(why) => format!(
            "the lamp was left stopped after a reset in place, and {PATH_UNIT} could not start: {why}"
        ),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    fn state(unit: &str, active: &str) -> UnitState {
        UnitState {
            unit: unit.into(),
            active: active.into(),
            ..UnitState::default()
        }
    }

    #[test]
    fn only_an_old_set_up_lamp_with_its_path_and_target_both_down_is_left_stopped() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path();
        let units = root.join("etc/systemd/system");
        fs::create_dir_all(&units).unwrap();
        fs::write(units.join(TARGET), "[Unit]\n").unwrap();
        let both_down = [state(PATH_UNIT, "inactive"), state(TARGET, "inactive")];
        // Not set up yet: setup is serving, nothing to start.
        assert!(!left(root, &both_down));
        let marker = root.join("var/lib/lampos-setup/done");
        fs::create_dir_all(marker.parent().unwrap()).unwrap();
        fs::write(&marker, "").unwrap();
        // lamp-bde1 after its reset in place and setup.
        assert!(left(root, &both_down));
        // A person's stop keeps the path unit; a shutdown is deactivating.
        assert!(!left(
            root,
            &[state(PATH_UNIT, "active"), state(TARGET, "inactive")]
        ));
        assert!(!left(
            root,
            &[state(PATH_UNIT, "inactive"), state(TARGET, "deactivating")]
        ));
        assert!(!left(
            root,
            &[state(PATH_UNIT, "inactive"), state(TARGET, "active")]
        ));
        // Nothing said of the units is no reason to start.
        assert!(!left(root, &[]));
        // A migration under way, or a renamed product: never.
        fs::write(units.join(".lampos-rename-fence"), "").unwrap();
        assert!(!left(root, &both_down));
        fs::remove_file(units.join(".lampos-rename-fence")).unwrap();
        fs::write(units.join("pai.target"), "").unwrap();
        assert!(!left(root, &both_down));
    }
}
