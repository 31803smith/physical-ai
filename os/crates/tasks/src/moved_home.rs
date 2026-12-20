//! #11635 (agent-builder on Nova): a lamp moved before the move rewrote
//! Harness's runtime records still has `.harness/runtime/current-node` (and
//! `current-grid`, `current-tmux`) naming the old home,
//! `/var/lib/lampos-tasks/...`. Through the old home's link the path still
//! resolves, but Harness's daemon then starts from a folder that isn't there,
//! so `harness start` never binds. A move from this build on rewrites them
//! itself (pai-update's `migration/host/texts.rs`); this repairs a lamp
//! already moved, once, when Tasks starts on it after its next update. The
//! updater's round can't write this home, and Tasks runs as its owner.
//!
//! Forward only, and only what is sure: a record is rewritten when it is a
//! regular file of one link owned by this user, a short text naming one path
//! under the old home, and the same path under this home exists. Anything
//! else is left as it is. The new bytes go to a fresh file beside it, which
//! is renamed over it, so a cut leaves the old record or the new one. Run
//! again, it finds nothing to do. Never a refusal: Tasks starts either way.
use std::{
    fs,
    io::Write,
    os::unix::fs::{MetadataExt, OpenOptionsExt, PermissionsExt},
    path::Path,
};

/// The tasks home before the move, and after it.
pub const OLD_HOME: &str = "/var/lib/lampos-tasks";
pub const NEW_HOME: &str = "/var/lib/pai-tasks";
/// Harness's records of the runtime it runs, in `.harness/runtime`.
pub const RECORDS: [&str; 3] = ["current-node", "current-grid", "current-tmux"];
/// A record is one path: anything longer is not one.
const MOST: u64 = 4096;
/// The fresh file beside a record.
const NEXT: &str = ".pai-moved-home";

/// Repairs the records under `home` when it is the moved tasks home, and
/// says what it did, one line each; nothing on any other home.
pub fn repair(home: &Path) -> Vec<String> {
    if home != Path::new(NEW_HOME) {
        return Vec::new();
    }
    repair_at(home, OLD_HOME, NEW_HOME)
}

/// [`repair`] with the two homes given: `old` and `new` are absolute, with
/// no trailing `/`, and `home` is where `new` is on this filesystem.
pub fn repair_at(home: &Path, old: &str, new: &str) -> Vec<String> {
    let runtime = home.join(".harness/runtime");
    let mut said = Vec::new();
    for name in RECORDS {
        match one(&runtime, name, old, new) {
            Ok(true) => said.push(format!(
                "Harness's {name} named the old home {old}; it now names {new} (#11635)"
            )),
            Ok(false) => (),
            Err(why) => said.push(format!("Harness's {name} left as it is: {why}")),
        }
    }
    said
}

/// One record: whether it was rewritten, or why it named the old home and
/// was left. A record that doesn't name the old home is no error.
fn one(runtime: &Path, name: &str, old: &str, new: &str) -> Result<bool, String> {
    let path = runtime.join(name);
    let Ok(meta) = fs::symlink_metadata(&path) else {
        return Ok(false);
    };
    if !meta.file_type().is_file() || meta.len() > MOST {
        return Ok(false);
    }
    let Ok(text) = fs::read_to_string(&path) else {
        return Ok(false);
    };
    let line = text.trim_end_matches('\n');
    let Some(rest) = line.strip_prefix(old).filter(|rest| rest.starts_with('/')) else {
        return Ok(false);
    };
    if line.contains('\n') || rest.split('/').any(|part| part == "..") {
        return Err("not one path".into());
    }
    if meta.nlink() != 1 || meta.uid() != rustix::process::geteuid().as_raw() {
        return Err("not this user's file of one link".into());
    }
    let moved = format!("{new}{rest}");
    if fs::symlink_metadata(&moved).is_err() {
        return Err("the same path under the new home isn't there".into());
    }
    let fresh = runtime.join(NEXT);
    match fs::remove_file(&fresh) {
        Err(e) if e.kind() != std::io::ErrorKind::NotFound => return Err(e.to_string()),
        _ => (),
    }
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(meta.permissions().mode() & 0o7777)
        .open(&fresh)
        .map_err(|e| e.to_string())?;
    let bytes = format!("{moved}{}", &text[line.len()..]);
    file.write_all(bytes.as_bytes())
        .and_then(|()| file.sync_all())
        .map_err(|e| e.to_string())?;
    drop(file);
    // The record must still be the one read: a Harness that wrote it since
    // keeps its own.
    if fs::read_to_string(&path).ok().as_deref() != Some(text.as_str()) {
        let _ = fs::remove_file(&fresh);
        return Ok(false);
    }
    fs::rename(&fresh, &path).map_err(|e| e.to_string())?;
    if let Ok(dir) = fs::File::open(runtime) {
        let _ = dir.sync_all();
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::fs::symlink;

    /// A moved lamp: the new home with Harness's runtime in it, and the old
    /// home a link to it, as the move leaves them.
    fn lamp() -> (tempfile::TempDir, String, String) {
        let tmp = tempfile::tempdir().unwrap();
        let base = tmp.path().canonicalize().unwrap();
        let new = base.join("pai-tasks");
        let old = base.join("lampos-tasks");
        fs::create_dir_all(new.join(".harness/runtime/node-v24.22.3-linux-arm64/bin")).unwrap();
        fs::write(
            new.join(".harness/runtime/node-v24.22.3-linux-arm64/bin/node"),
            "",
        )
        .unwrap();
        fs::create_dir_all(new.join(".harness/runtime/grid-1")).unwrap();
        symlink(&new, &old).unwrap();
        (tmp, old.display().to_string(), new.display().to_string())
    }

    fn record(new: &str, name: &str) -> String {
        fs::read_to_string(Path::new(new).join(".harness/runtime").join(name)).unwrap()
    }

    fn put(new: &str, name: &str, text: &str) {
        fs::write(Path::new(new).join(".harness/runtime").join(name), text).unwrap();
    }

    /// Nova's case: `current-node` and `current-grid` named the old home.
    /// Each is rewritten to the new one, its ending kept, and a second run
    /// finds nothing to do.
    #[test]
    fn records_naming_the_old_home_name_the_new_one() {
        let (_tmp, old, new) = lamp();
        put(
            &new,
            "current-node",
            &format!("{old}/.harness/runtime/node-v24.22.3-linux-arm64/bin/node"),
        );
        put(
            &new,
            "current-grid",
            &format!("{old}/.harness/runtime/grid-1\n"),
        );
        let said = repair_at(Path::new(&new), &old, &new);
        assert_eq!(said.len(), 2, "{said:?}");
        assert_eq!(
            record(&new, "current-node"),
            format!("{new}/.harness/runtime/node-v24.22.3-linux-arm64/bin/node")
        );
        assert_eq!(
            record(&new, "current-grid"),
            format!("{new}/.harness/runtime/grid-1\n")
        );
        assert!(!Path::new(&new).join(".harness/runtime").join(NEXT).exists());
        assert!(repair_at(Path::new(&new), &old, &new).is_empty());
    }

    /// What isn't sure is left: a path with no twin under the new home, a
    /// record already naming the new home, another root, a `..`, a link.
    #[test]
    fn only_a_sure_record_is_rewritten() {
        let (_tmp, old, new) = lamp();
        let runtime = Path::new(&new).join(".harness/runtime");
        let gone = format!("{old}/.harness/runtime/node-v9/bin/node");
        put(&new, "current-node", &gone);
        put(
            &new,
            "current-grid",
            &format!("{new}/.harness/runtime/grid-1"),
        );
        put(&new, "current-tmux", "/usr/bin/tmux\n");
        let said = repair_at(Path::new(&new), &old, &new);
        assert_eq!(said.len(), 1, "{said:?}");
        assert!(said[0].contains("isn't there"), "{said:?}");
        assert_eq!(record(&new, "current-node"), gone);
        assert_eq!(
            record(&new, "current-grid"),
            format!("{new}/.harness/runtime/grid-1")
        );
        assert_eq!(record(&new, "current-tmux"), "/usr/bin/tmux\n");

        let up = format!("{old}/../elsewhere/node");
        put(&new, "current-node", &up);
        assert!(repair_at(Path::new(&new), &old, &new)[0].contains("not one path"));
        assert_eq!(record(&new, "current-node"), up);

        fs::remove_file(runtime.join("current-node")).unwrap();
        let target = runtime.join("elsewhere");
        fs::write(&target, format!("{old}/.harness/runtime/grid-1")).unwrap();
        symlink(&target, runtime.join("current-node")).unwrap();
        assert!(repair_at(Path::new(&new), &old, &new).is_empty());
        assert!(
            fs::symlink_metadata(runtime.join("current-node"))
                .unwrap()
                .is_symlink()
        );
        assert_eq!(
            fs::read_to_string(&target).unwrap(),
            format!("{old}/.harness/runtime/grid-1")
        );
    }

    /// No runtime folder, or a home that isn't the moved one: nothing.
    #[test]
    fn another_home_is_never_touched() {
        let tmp = tempfile::tempdir().unwrap();
        assert!(repair_at(tmp.path(), "/var/lib/lampos-tasks", "/var/lib/pai-tasks").is_empty());
        assert!(repair(tmp.path()).is_empty());
    }
}
