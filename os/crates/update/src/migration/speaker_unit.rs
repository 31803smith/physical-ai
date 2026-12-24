//! The speaker's level unit on a renamed lamp (hw-first on #12192, 24 Dec).
//! The image lays down that unit, and a release leaves the image's files
//! out. The move renames the unit's two level drop-ins (`private_stores`),
//! the factory's and the loudness boost's, so on a lamp made from an older
//! image they belonged to a unit nobody had installed: the old udev rule
//! started the old unit without them, and the speaker was at the image's
//! -28 dB from the first power-on after the move.
//!
//! Here the lamp's own unit takes the new name and the old name becomes its
//! alias, as every product unit's does. The old rule then starts the new
//! unit with both drop-ins, and the boost finds the unit it starts. It is
//! the lamp's own text, so a variant's level or a hand edit stays.
//!
//! Nothing is copied back to a drop-in's old name: a file there counts as
//! an unfinished move, and the lamp's next factory reset would refuse.
//! A return needs no step: the drop-ins go back under the old name, and
//! systemd loads an alias's drop-ins too.
use std::{
    fs, io,
    os::unix::fs::{MetadataExt, symlink},
    path::Path,
};

const UNITS: &str = "etc/systemd/system";
const OLD: &str = "lamp-cmedia-speaker.service";
/// The unit's new name, which the boost and the voice's `After=` use.
pub const UNIT: &str = crate::image::SPEAKER_UNIT;
/// The link before it takes the old name.
const STAGED: &str = ".lamp-cmedia-speaker.service.lamp-update";

/// Whether the product's units have their new names: the new target is a
/// file, and the old one is not.
pub fn moved(root: &Path) -> bool {
    let file = |name: &str| {
        fs::symlink_metadata(root.join(UNITS).join(name)).is_ok_and(|found| found.is_file())
    };
    file("pai.target") && !file("lampos.target")
}

/// Whether the speaker's card is there: the unit fails without it.
pub fn card(root: &Path) -> bool {
    root.join("proc/asound/device_cmedia").exists()
}

fn entry(path: &Path) -> io::Result<Option<fs::Metadata>> {
    match fs::symlink_metadata(path) {
        Ok(found) => Ok(Some(found)),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(None),
        Err(error) => Err(error),
    }
}

/// On a moved lamp: the old unit's file given its new name, and the old
/// name made its alias. True when this call made the alias; false when there
/// is nothing to do. The old name starts a unit at every instant, so a power
/// cut at any step leaves a lamp the next call finishes.
pub fn forward(root: &Path) -> Result<bool, String> {
    link(root).map_err(|error| format!("{OLD} is not an alias of {UNIT}: {error}"))
}

fn link(root: &Path) -> io::Result<bool> {
    let units = root.join(UNITS);
    let (old, new, staged) = (units.join(OLD), units.join(UNIT), units.join(STAGED));
    // No old unit, or a link already: nothing of the older image's is here.
    let Some(before) = entry(&old)?.filter(fs::Metadata::is_file) else {
        return Ok(false);
    };
    match entry(&new)? {
        None => fs::hard_link(&old, &new)?,
        // Cut before the alias took the old name.
        Some(after) if (after.dev(), after.ino()) == (before.dev(), before.ino()) => {}
        Some(after) if after.is_file() && fs::read(&old)? == fs::read(&new)? => {}
        Some(_) => return Err(io::Error::other("both are there and differ; left as found")),
    }
    if entry(&staged)?.is_some() {
        fs::remove_file(&staged)?;
    }
    symlink(UNIT, &staged)?;
    // The new name is on the disk before the old one leads to it.
    crate::records::sync_folder(&units)?;
    fs::rename(&staged, &old)?;
    crate::records::sync_folder(&units)?;
    Ok(true)
}

#[cfg(test)]
mod tests;
