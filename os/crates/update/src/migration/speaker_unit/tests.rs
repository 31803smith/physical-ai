use super::*;
use std::collections::BTreeMap;

/// The older image's unit, at the standard lamp's level.
const IMAGE: &str = "[Unit]\nDescription=level\n\n[Service]\nType=oneshot\nExecStart=/usr/bin/amixer -q -c device_cmedia sset Speaker 9\n";
/// The factory's drop-in, as `factory-run.sh` writes it.
const FACTORY: &str =
    "[Service]\nExecStart=\nExecStart=/usr/bin/amixer -q -c device_cmedia sset Speaker 100%\n";
const DROP_IN: &str = "etc/systemd/system/lamp-cmedia-speaker.service.d/zz-factory-speaker.conf";

fn write(root: &Path, path: &str, text: &str) {
    let at = root.join(path);
    fs::create_dir_all(at.parent().unwrap()).unwrap();
    fs::write(at, text).unwrap();
}

/// A lamp made from the older image and run at the factory, then moved: its
/// drop-in renamed as the move's store list renames it.
fn moved_lamp() -> tempfile::TempDir {
    let lamp = tempfile::tempdir().unwrap();
    let root = lamp.path();
    write(root, &format!("{UNITS}/{OLD}"), IMAGE);
    write(root, &format!("{UNITS}/pai.target"), "[Unit]\n");
    symlink("pai.target", root.join(UNITS).join("lampos.target")).unwrap();
    let new = crate::private_stores::renamed_store(DROP_IN).unwrap();
    write(root, new, FACTORY);
    lamp
}

/// The level a power-on sets when udev starts `asked`, by systemd's rules:
/// an alias is its target, the drop-ins of every name of the unit apply, in
/// the order of their file names, and an empty `ExecStart=` clears the list.
fn level(root: &Path, asked: &str) -> Option<String> {
    let units = root.join(UNITS);
    let at = units.join(asked);
    let name = match fs::read_link(&at) {
        Ok(to) => to.to_str().unwrap().to_owned(),
        Err(_) => asked.to_owned(),
    };
    let mut texts = vec![fs::read_to_string(units.join(&name)).ok()?];
    let mut drop_ins = BTreeMap::new();
    for entry in fs::read_dir(&units).unwrap() {
        let file = entry.unwrap().file_name().into_string().unwrap();
        let alias = fs::read_link(units.join(&file)).is_ok_and(|to| to == Path::new(&name));
        if file != name && !alias {
            continue;
        }
        let Ok(folder) = fs::read_dir(units.join(format!("{file}.d"))) else {
            continue;
        };
        for entry in folder {
            let entry = entry.unwrap();
            drop_ins.insert(entry.file_name(), fs::read_to_string(entry.path()).unwrap());
        }
    }
    texts.extend(drop_ins.into_values());
    let mut starts = Vec::new();
    for line in texts.iter().flat_map(|text| text.lines()) {
        match line.strip_prefix("ExecStart=") {
            Some("") => starts.clear(),
            Some(command) => starts.push(command.to_owned()),
            None => {}
        }
    }
    let set = starts.iter().find(|start| start.contains("sset Speaker"))?;
    set.rsplit(' ').next().map(str::to_owned)
}

#[test]
fn a_moved_lamps_next_power_on_has_the_factorys_level() {
    let lamp = moved_lamp();
    let root = lamp.path();
    // The fault: the old rule starts the old unit, without the drop-in.
    assert_eq!(level(root, OLD).as_deref(), Some("9"));
    assert_eq!(level(root, UNIT), None);
    assert_eq!(forward(root), Ok(true));
    // The old rule and the new one, and the boost, start the same unit.
    assert_eq!(level(root, OLD).as_deref(), Some("100%"));
    assert_eq!(level(root, UNIT).as_deref(), Some("100%"));
    assert_eq!(
        fs::read_link(root.join(UNITS).join(OLD)).unwrap(),
        Path::new(UNIT)
    );
    assert!(entry(&root.join(UNITS).join(STAGED)).unwrap().is_none());
    // Every later round: nothing to do.
    assert_eq!(forward(root), Ok(false));
}

/// A file at a drop-in's old name would make the next factory reset refuse.
#[test]
fn the_factory_reset_finds_no_unfinished_move() {
    let lamp = moved_lamp();
    let root = lamp.path().canonicalize().unwrap();
    forward(&root).unwrap();
    assert_eq!(
        crate::private_stores::remaining_originals(&root),
        Ok(Vec::new())
    );
    assert!(!root.join(DROP_IN).exists());
}

#[test]
fn the_lamps_own_unit_is_kept_whatever_its_level() {
    let lamp = moved_lamp();
    let root = lamp.path();
    let pro = IMAGE.replace("Speaker 9", "Speaker 6");
    write(root, &format!("{UNITS}/{OLD}"), &pro);
    assert_eq!(forward(root), Ok(true));
    assert_eq!(
        fs::read_to_string(root.join(UNITS).join(UNIT)).unwrap(),
        pro
    );
}

#[test]
fn a_cut_at_either_step_is_finished_by_the_next_call() {
    for staged in [false, true] {
        let lamp = moved_lamp();
        let units = lamp.path().join(UNITS);
        fs::hard_link(units.join(OLD), units.join(UNIT)).unwrap();
        if staged {
            symlink(UNIT, units.join(STAGED)).unwrap();
        }
        // Cut: the old name still starts a unit.
        assert!(level(lamp.path(), OLD).is_some());
        assert_eq!(forward(lamp.path()), Ok(true));
        assert_eq!(level(lamp.path(), OLD).as_deref(), Some("100%"));
    }
}

#[test]
fn a_return_to_the_old_names_keeps_the_level() {
    let lamp = moved_lamp();
    let root = lamp.path();
    forward(root).unwrap();
    let new = crate::private_stores::renamed_store(DROP_IN).unwrap();
    fs::create_dir_all(root.join(DROP_IN).parent().unwrap()).unwrap();
    fs::rename(root.join(new), root.join(DROP_IN)).unwrap();
    assert_eq!(level(root, OLD).as_deref(), Some("100%"));
}

#[test]
fn a_newer_image_and_two_units_that_differ_are_left_as_found() {
    let lamp = moved_lamp();
    let root = lamp.path();
    let units = root.join(UNITS);
    write(root, &format!("{UNITS}/{UNIT}"), "[Service]\n");
    assert!(forward(root).unwrap_err().contains("differ"));
    assert_eq!(fs::read_to_string(units.join(OLD)).unwrap(), IMAGE);
    assert_eq!(fs::read_to_string(units.join(UNIT)).unwrap(), "[Service]\n");
    // A lamp made with the new names has no old unit.
    fs::remove_file(units.join(OLD)).unwrap();
    assert_eq!(forward(root), Ok(false));
}

#[test]
fn only_a_lamp_with_the_new_names_is_moved() {
    let lamp = moved_lamp();
    let units = lamp.path().join(UNITS);
    assert!(moved(lamp.path()));
    fs::remove_file(units.join("lampos.target")).unwrap();
    assert!(moved(lamp.path()));
    fs::write(units.join("lampos.target"), "[Unit]\n").unwrap();
    assert!(!moved(lamp.path()));
    fs::remove_file(units.join("pai.target")).unwrap();
    assert!(!moved(lamp.path()));
}
