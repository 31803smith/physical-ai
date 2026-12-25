//! The image's own files a build carries (#1369, #1680 step 6): the units,
//! udev rules, ALSA configuration and drop-ins `robots/lamp/rootfs/` (and a
//! variant's `robots/lamp/overrides/<variant>/rootfs/`) lays down, which
//! `install` never placed. Off unless `LAMP_UPDATE_IMAGE=on` is in
//! lamp-update.service's environment.
//!
//! They are written by `lamp-update-apply` with the settings
//! (crate::apply), by the same three-way rule, except that the build's
//! before is also every SHA-256 the image has shipped at that path for the
//! lamp's variant (`deploy/image/shipped.json`): a lamp's file that is none
//! of them, and not what an update wrote, is the lamp's own and kept. A
//! drop-in a lamp or a person made (lamp-4ace's `30-local-gain.conf`) is
//! never one of [`manifest::IMAGE_FILES`], so it is never touched.
//!
//! After a write: `systemctl daemon-reload` for a unit or a unit's drop-in,
//! `udevadm control --reload` for a rule (no trigger: a rule is used at the
//! next plug or boot), and the speaker's level unit started once. journald
//! is never restarted nor signalled, since that ends every part's log
//! stream (the first builder on #1680, 15 Oct): its drop-in is read at the
//! next boot. `/etc/asound.conf` restarts the voice, which a round does
//! only at a quiet moment (crate::quiet), as every switch of the voice.
use crate::manifest::{self, ImageFile, Setting};
use serde::Deserialize;
use std::{
    collections::BTreeMap,
    fs, io,
    path::{Path, PathBuf},
};

/// The switch, in lamp-update.service's environment: `on`, or off.
pub const SWITCH: &str = "LAMP_UPDATE_IMAGE";
/// Where the image says which variant it is: none, empty or `standard` is
/// the standard lamp (robots/lamp/imager, `apply-overrides.py`).
pub const PROFILE: &str = "/etc/autonomous/hardware-profile";
pub const STANDARD: &str = "standard";
/// The speaker's level unit: started once when written.
pub const SPEAKER_UNIT: &str = "pai-cmedia-speaker.service";
/// ALSA's configuration: read by the voice when it opens its devices.
pub const ASOUND: &str = "/etc/asound.conf";
/// journald's drop-in: read at the next boot, never by a restart.
pub const JOURNALD_DROP_IN: &str = "/etc/systemd/journald.conf.d/zz-lamp-journal.conf";
const UNITS: &str = "/etc/systemd/system/";
/// The HAT v2 kit's amp unit: tried again when its drop-in is written
/// (hat-v2's part), and left alone on a lamp without it.
const AMP_UNIT: &str = "lamp-amp-auto.service";
const RULES: &str = "/etc/udev/rules.d/";

/// Whether the switch is on, from its value.
pub fn on(value: Option<&str>) -> bool {
    value == Some("on")
}

/// The lamp's variant, from [`PROFILE`] under `root`. None: a name that is
/// not one, and nothing of the image is carried.
pub fn variant(root: &Path) -> io::Result<Option<String>> {
    let at = root.join(PROFILE.trim_start_matches('/'));
    let name = match fs::read_to_string(at) {
        Ok(text) => text.trim().to_owned(),
        Err(error) if error.kind() == io::ErrorKind::NotFound => String::new(),
        Err(error) => return Err(error),
    };
    if name.is_empty() {
        return Ok(Some(STANDARD.to_owned()));
    }
    Ok((manifest::is_variant(&name) && !is_part(&name)).then_some(name))
}

/// The hardware parts a lamp may have beside its variant (#12862), in the
/// order their files are laid over the variant's. A part's folder is
/// `robots/lamp/overrides/<part>/`, as a variant's, but a part is never a
/// variant: [`variant`] names none and [`from_tree`] skips them.
pub const PARTS: [&str; 2] = ["hat-v2", "body-v2"];

/// Whether `name` is one of [`PARTS`].
pub fn is_part(name: &str) -> bool {
    PARTS.contains(&name)
}

/// The build's files for this variant with these parts laid over it, in
/// [`PARTS`]' order: a part's file replaces the variant's at its path, and
/// what the image shipped there is both's. No part: [`for_variant`]'s,
/// by that path alone, so a v1 or Lite lamp is written as before.
pub fn for_parts(
    image: &[ImageFile],
    variant: &str,
    parts: &[String],
) -> (Vec<Setting>, BTreeMap<String, Vec<String>>) {
    if parts.is_empty() {
        return for_variant(image, variant);
    }
    let (mut settings, mut shipped) = for_variant(image, variant);
    for part in PARTS.iter().filter(|part| parts.iter().any(|p| p == *part)) {
        for file in image.iter().filter(|file| file.variant == *part) {
            settings.retain(|setting| setting.path != file.path);
            settings.push(file.setting());
            let at = shipped.entry(file.path.clone()).or_default();
            for sha in &file.shipped {
                if !at.contains(sha) {
                    at.push(sha.clone());
                }
            }
        }
    }
    (settings, shipped)
}

/// Whether the image file at `path` is written with the image switch off
/// (`LAMP_UPDATE_IMAGE`): one of the journal's (#7254,
/// [`manifest::JOURNAL_FILES`]), or one of `parts`' own files in `image`
/// (#12862, R16b), so a lamp's hardware parts reach it on every build
/// without the rest of the image. A lamp with no part gets the journal's
/// alone, as before.
pub fn carried_alone(image: &[ImageFile], parts: &[String], path: &str) -> bool {
    manifest::journal_file(path)
        || image
            .iter()
            .any(|file| file.path == path && parts.iter().any(|part| *part == file.variant))
}

/// The parts a lamp has: those recorded, and those `found` now
/// (crate::hardware::Reader::parts), in [`PARTS`]' order. A part once
/// recorded stays, so a later unsure or unread look never takes its files
/// away, unless the look rules it out (crate::hardware::Reader::ruled_out:
/// `hat-v2` when the board reads v1); a name not one of [`PARTS`] is dropped.
pub fn kept_parts(recorded: &[String], found: &[String], ruled_out: &[String]) -> Vec<String> {
    PARTS
        .iter()
        .filter(|part| recorded.iter().chain(found).any(|p| p == *part))
        .filter(|part| !ruled_out.iter().any(|p| p == *part))
        .map(|part| (*part).to_owned())
        .collect()
}

/// The build's files for this variant, as settings, and what the image
/// shipped at each path.
pub fn for_variant(
    image: &[ImageFile],
    variant: &str,
) -> (Vec<Setting>, BTreeMap<String, Vec<String>>) {
    let ours: Vec<&ImageFile> = image
        .iter()
        .filter(|file| file.variant == variant)
        .collect();
    (
        ours.iter().map(|file| file.setting()).collect(),
        ours.iter()
            .map(|file| (file.path.clone(), file.shipped.clone()))
            .collect(),
    )
}

/// The part a written file restarts, if any.
pub fn restarts(path: &str) -> Option<&'static str> {
    (path == ASOUND).then_some("pai-voice.service")
}

/// What is run once these of the image's files are written or put back, in
/// order. The second is whether a failure is only said: the speaker's level
/// unit fails on a lamp without its card.
pub fn after(paths: &[String]) -> Vec<(Vec<String>, bool)> {
    let mut commands = Vec::new();
    let has = |test: &dyn Fn(&str) -> bool| paths.iter().any(|path| test(path));
    if has(&|path| path.starts_with(UNITS)) {
        commands.push((vec!["systemctl".into(), "daemon-reload".into()], false));
    }
    if has(&|path| path.starts_with(&format!("{UNITS}{AMP_UNIT}.d/"))) {
        commands.push((
            vec!["systemctl".into(), "try-restart".into(), AMP_UNIT.into()],
            true,
        ));
    }
    if has(&|path| path.starts_with(RULES)) {
        commands.push((
            vec!["udevadm".into(), "control".into(), "--reload".into()],
            false,
        ));
    }
    for speaker in [SPEAKER_UNIT, "lamp-cmedia-speaker.service"] {
        if !has(&|path| path == format!("{UNITS}{speaker}")) {
            continue;
        }
        commands.push((
            vec!["systemctl".into(), "start".into(), speaker.into()],
            true,
        ));
    }
    commands
}

/// What is said of a written file nothing reloads now.
pub fn later(path: &str) -> Option<String> {
    (path == JOURNALD_DROP_IN).then(|| {
        format!("{path} is read by journald at the next boot; journald is never restarted")
    })
}

/// Every command the apply path runs passes here first: none may name
/// journald, whose restart or signal ends every part's log stream.
pub fn guard(command: &[&str]) -> Result<(), String> {
    if command.iter().any(|part| part.contains("journald")) {
        return Err(format!(
            "{:?} is refused: an update never restarts or signals journald",
            command.join(" ")
        ));
    }
    Ok(())
}

/// `deploy/image/shipped.json` as this program was built with it.
pub const SHIPPED: &str = include_str!("../../../deploy/image/shipped.json");

/// `deploy/image/shipped.json`: for each variant, each path's SHA-256s the
/// image has shipped.
pub type Shipped = BTreeMap<String, BTreeMap<String, Vec<String>>>;

/// The image's files of `robots/lamp` (`lamp`), each variant merged as
/// `apply-overrides.py` merges it: the variant's own file where it has one,
/// else the standard one. Each file's SHA-256 must be among those
/// `shipped` lists for it, so the next build knows it as the image's. A
/// part's folder ([`PARTS`]) is no variant's and is skipped: its files are
/// [`parts_from_tree`]'s.
pub fn from_tree(lamp: &Path, shipped: &Shipped) -> io::Result<Vec<ImageFile>> {
    let mut variants = vec![(STANDARD.to_owned(), None::<PathBuf>)];
    let overrides = lamp.join("overrides");
    if overrides.is_dir() {
        let mut names = Vec::new();
        for entry in fs::read_dir(&overrides)? {
            let entry = entry?;
            let name = entry.file_name().to_string_lossy().into_owned();
            if entry.path().join("rootfs").is_dir()
                && manifest::is_variant(&name)
                && !is_part(&name)
            {
                names.push(name);
            }
        }
        names.sort();
        variants.extend(
            names
                .into_iter()
                .map(|name| (name.clone(), Some(overrides.join(name).join("rootfs")))),
        );
    }
    let base = lamp.join("rootfs");
    let mut files = Vec::new();
    for (variant, own) in &variants {
        for path in manifest::IMAGE_FILES {
            let relative = path.trim_start_matches('/');
            let at = own
                .as_ref()
                .map(|own| own.join(relative))
                .filter(|at| at.is_file())
                .unwrap_or_else(|| base.join(relative));
            files.extend(listed_file(&at, path, variant, shipped)?);
        }
    }
    manifest::check_image(&files).map_err(|why| invalid(why.0))?;
    Ok(files)
}

/// Each part's own files under `robots/lamp/overrides/<part>/rootfs`, in
/// [`PARTS`]' order, named by the part: never the variant's files again,
/// so a lamp with no part is given exactly what [`from_tree`] gives it.
/// Each SHA-256 must be among those `parts` lists for it.
pub fn parts_from_tree(lamp: &Path, parts: &Shipped) -> io::Result<Vec<ImageFile>> {
    let mut files = Vec::new();
    for part in PARTS {
        let own = lamp.join("overrides").join(part).join("rootfs");
        for path in manifest::IMAGE_FILES {
            files.extend(listed_file(
                &own.join(path.trim_start_matches('/')),
                path,
                part,
                parts,
            )?);
        }
    }
    manifest::check_image(&files).map_err(|why| invalid(why.0))?;
    Ok(files)
}

fn invalid(why: String) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, why)
}

/// The file at `at` as `owner`'s (a variant or a part) image file at
/// `path`, if there is one, once `shipped` lists its SHA-256 for it.
fn listed_file(
    at: &Path,
    path: &str,
    owner: &str,
    shipped: &Shipped,
) -> io::Result<Option<ImageFile>> {
    let bytes = match fs::read(at) {
        Ok(bytes) => bytes,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(error),
    };
    let text =
        String::from_utf8(bytes).map_err(|_| invalid(format!("{} is not text", at.display())))?;
    let sha256 = manifest::sha256_hex(text.as_bytes());
    let listed = shipped
        .get(owner)
        .and_then(|paths| paths.get(path))
        .cloned()
        .unwrap_or_default();
    if !listed.contains(&sha256) {
        return Err(invalid(format!(
            "{path} of {owner} is {sha256}, which deploy/image/{} does not list",
            if is_part(owner) {
                "parts.json"
            } else {
                "shipped.json"
            }
        )));
    }
    Ok(Some(ImageFile {
        variant: owner.to_owned(),
        path: path.to_owned(),
        text,
        sha256,
        shipped: listed,
    }))
}

/// [`Shipped`] from its text.
pub fn shipped_from(text: &str) -> io::Result<Shipped> {
    #[derive(Deserialize)]
    struct File {
        variants: Shipped,
    }
    serde_json::from_str::<File>(text)
        .map(|file| file.variants)
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))
}

/// `deploy/image/parts.json` as this program was built with it: each
/// part's SHA-256s, apart from `shipped.json`, which the rename's replay
/// pins (`os/tools/rename_records.py`).
pub const PARTS_SHIPPED: &str = include_str!("../../../deploy/image/parts.json");

/// The parts' [`Shipped`] from `parts.json`'s text: a name not one of
/// [`PARTS`] is refused.
pub fn parts_from(text: &str) -> io::Result<Shipped> {
    #[derive(Deserialize)]
    struct File {
        parts: Shipped,
    }
    let parts = serde_json::from_str::<File>(text)
        .map(|file| file.parts)
        .map_err(|error| invalid(error.to_string()))?;
    if let Some(name) = parts.keys().find(|name| !is_part(name)) {
        return Err(invalid(format!("{name:?} is not one of the parts")));
    }
    Ok(parts)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The standard lamp's tree, outside os/: None in a lampOS-only
    /// copy (`repo_file`, #9220).
    fn tree() -> Option<PathBuf> {
        crate::repo_file::path("robots/lamp")
    }

    fn shipped() -> Shipped {
        shipped_from(SHIPPED).unwrap()
    }

    /// Each file the image lays down today is listed as shipped: change one
    /// in `robots/lamp`, and its new SHA-256 is added beside the old ones.
    #[test]
    fn every_image_file_of_every_variant_is_listed_as_shipped() {
        let Some(tree) = tree() else { return };
        let files = from_tree(&tree, &shipped()).unwrap();
        let of = |variant: &str, path: &str| {
            files
                .iter()
                .find(|file| file.variant == variant && file.path == path)
                .unwrap_or_else(|| panic!("{path} of {variant}"))
        };
        let wants = format!("ENV{{SYSTEMD_WANTS}}+=\"{SPEAKER_UNIT}\"");
        for variant in shipped().keys() {
            let rule = of(variant, "/etc/udev/rules.d/99-lamp-device.rules");
            assert!(
                rule.text
                    .lines()
                    .any(|line| line.starts_with("SUBSYSTEM==\"sound\"") && line.contains(&wants)),
                "{variant} must start {SPEAKER_UNIT} when the C-Media card returns"
            );
            of(variant, &format!("/etc/systemd/system/{SPEAKER_UNIT}"));
        }
        let standard = of(STANDARD, "/etc/systemd/system/pai-cmedia-speaker.service");
        let pro = of("pro", "/etc/systemd/system/pai-cmedia-speaker.service");
        assert!(
            standard.text.contains("sset Speaker 9"),
            "{}",
            standard.text
        );
        assert!(pro.text.contains("sset Speaker 6"), "{}", pro.text);
        // A variant without its own file has the standard one.
        assert_eq!(of("pro", ASOUND).text, of(STANDARD, ASOUND).text);
        assert_ne!(of("pro-xvf3800", ASOUND).text, of(STANDARD, ASOUND).text);
        // Only the respeaker image has its own rule and unit.
        assert!(
            files
                .iter()
                .filter(|file| file.path == "/etc/udev/rules.d/90-respeaker-lite.rules")
                .all(|file| file.variant == "pro-respeaker-lite")
        );
        for file in &files {
            assert!(file.shipped.contains(&file.sha256), "{}", file.path);
        }
        // Never V1's HAL.
        assert!(!files.iter().any(|file| file.path.starts_with("/opt/hal")));
    }

    /// #7254: a lamp with the switch off gets `JOURNAL_FILES` and nothing
    /// else of the image, so every unit and helper those files name must be
    /// one of them. Without the setup's timer, its kept journal is never
    /// deleted after 72 hours.
    #[test]
    fn the_journal_files_carry_every_unit_and_helper_they_name() {
        let Some(tree) = tree() else { return };
        let mut files = from_tree(&tree, &shipped()).unwrap();
        files.retain(|file| manifest::journal_file(&file.path));
        let has = |variant: &str, path: &str| {
            files
                .iter()
                .any(|file| file.variant == variant && file.path == path)
        };
        let mut named = 0;
        for file in &files {
            for line in file.text.lines().filter(|line| !line.starts_with('#')) {
                let mut needs: Vec<String> = Vec::new();
                if let Some(units) = line.strip_prefix("Wants=") {
                    needs.extend(units.split_whitespace().map(|u| format!("{UNITS}{u}")));
                }
                if line.starts_with("Exec") {
                    needs.extend(
                        line.split_whitespace()
                            .filter(|word| word.starts_with("/usr/local/libexec/"))
                            .map(str::to_owned),
                    );
                }
                for path in needs {
                    named += 1;
                    assert!(
                        has(&file.variant, &path),
                        "{} of {} names {path}, which is not carried",
                        file.path,
                        file.variant
                    );
                }
            }
            // A timer with no Unit= runs the service of its own name.
            if let Some(stem) = file.path.strip_suffix(".timer") {
                assert!(has(&file.variant, &format!("{stem}.service")), "{stem}");
            }
        }
        assert!(named > 0);
    }

    #[test]
    fn a_file_not_listed_as_shipped_is_refused() {
        let mut shipped = shipped();
        shipped
            .get_mut(STANDARD)
            .unwrap()
            .get_mut(ASOUND)
            .unwrap()
            .clear();
        let Some(tree) = tree() else { return };
        let error = from_tree(&tree, &shipped).unwrap_err();
        assert!(error.to_string().contains("does not list"), "{error}");
    }

    #[test]
    fn the_variant_is_the_images_and_none_is_standard() {
        let folder = tempfile::tempdir().unwrap();
        assert_eq!(variant(folder.path()).unwrap().as_deref(), Some(STANDARD));
        let at = folder.path().join(PROFILE.trim_start_matches('/'));
        fs::create_dir_all(at.parent().unwrap()).unwrap();
        fs::write(&at, "pro\n").unwrap();
        assert_eq!(variant(folder.path()).unwrap().as_deref(), Some("pro"));
        fs::write(&at, "\n").unwrap();
        assert_eq!(variant(folder.path()).unwrap().as_deref(), Some(STANDARD));
        fs::write(&at, "../pro").unwrap();
        assert_eq!(variant(folder.path()).unwrap(), None);
    }

    fn parts() -> Shipped {
        parts_from(PARTS_SHIPPED).unwrap()
    }

    /// #12862: a lamp with no part (every v1 and Lite lamp today) is given
    /// byte for byte what it is given without parts: a part's folder
    /// changes no variant's files, and no part laid over is none at all.
    #[test]
    fn a_lamp_with_no_part_gets_its_variants_files_byte_for_byte() {
        let Some(tree) = tree() else { return };
        let files = from_tree(&tree, &shipped()).unwrap();
        assert!(!files.iter().any(|file| is_part(&file.variant)));
        // The same tree with every part's folder taken away.
        let bare = tempfile::tempdir().unwrap();
        std::os::unix::fs::symlink(tree.join("rootfs"), bare.path().join("rootfs")).unwrap();
        fs::create_dir(bare.path().join("overrides")).unwrap();
        for entry in fs::read_dir(tree.join("overrides")).unwrap() {
            let entry = entry.unwrap();
            if !is_part(&entry.file_name().to_string_lossy()) {
                std::os::unix::fs::symlink(
                    entry.path(),
                    bare.path().join("overrides").join(entry.file_name()),
                )
                .unwrap();
            }
        }
        assert_eq!(from_tree(bare.path(), &shipped()).unwrap(), files);
        let mut image = files.clone();
        image.extend(parts_from_tree(&tree, &parts()).unwrap());
        for variant in shipped().keys() {
            assert_eq!(
                for_parts(&image, variant, &[]),
                for_variant(&files, variant),
                "{variant}"
            );
        }
    }

    /// The kit's `zz-hatv2.conf` as `hatv2-setup.sh` writes it (since
    /// f3604bfb5b, 10 Dec; hw-first/kit-hat-v2), for its audio variant and
    /// its gpiod.
    fn kit_amp_drop_in(audio: &str, stand_in: bool) -> String {
        let pylib = "/usr/local/lib/lamp-hatv2/py";
        let (gpiod, path) = if stand_in {
            (
                format!("the kit's stand-in, {pylib}/gpiod.py"),
                format!("Environment=PYTHONPATH={pylib}\n"),
            )
        } else {
            ("python3-libgpiod".to_owned(), String::new())
        };
        let cards = if audio == "basic" {
            "Lite,lamp_dac"
        } else {
            "Lite"
        };
        format!(
            "# hatv2-setup.sh ({audio} audio, gpiod: {gpiod})\n[Service]\n{path}Environment=LAMP_AMP_CARDS={cards}\n"
        )
    }

    /// #12862 step 1: the HAT v2 part carries lamp-amp-auto's drop-in, the
    /// kit's own bytes for a Basic lamp with the gpiod stand-in (lamp-bde1,
    /// c8019834658), which also serve a ReSpeaker lamp and one with
    /// python3-libgpiod. Every way the kit wrote it is the part's, so a
    /// kit's file is replaced and never kept as the lamp's own.
    #[test]
    fn the_hat_v2_part_carries_the_amp_drop_in_over_any_variant() {
        let Some(tree) = tree() else { return };
        const AMP: &str = "/etc/systemd/system/lamp-amp-auto.service.d/zz-hatv2.conf";
        let own = parts_from_tree(&tree, &parts()).unwrap();
        assert_eq!(
            own.iter()
                .map(|file| (file.variant.as_str(), file.path.as_str()))
                .collect::<Vec<_>>(),
            [("hat-v2", AMP)]
        );
        assert_eq!(own[0].text, kit_amp_drop_in("basic", true));
        for audio in ["basic", "respeaker"] {
            for stand_in in [true, false] {
                let sha = manifest::sha256_hex(kit_amp_drop_in(audio, stand_in).as_bytes());
                assert!(own[0].shipped.contains(&sha), "{audio} {stand_in}");
            }
        }
        let mut image = from_tree(&tree, &shipped()).unwrap();
        image.extend(own.clone());
        manifest::check_image(&image).unwrap();
        let hat = ["hat-v2".to_owned()];
        for variant in shipped().keys() {
            let (base, base_shipped) = for_variant(&image, variant);
            let (with, with_shipped) = for_parts(&image, variant, &hat);
            assert_eq!(with[..base.len()], base[..], "{variant}");
            assert_eq!(with[base.len()..], [own[0].setting()], "{variant}");
            assert_eq!(with_shipped.get(AMP), Some(&own[0].shipped));
            assert!(
                base_shipped
                    .iter()
                    .all(|(path, shas)| with_shipped[path] == *shas)
            );
        }
        // A name not a part, or a part twice, lays nothing more.
        let odd = [
            "hat-v2".to_owned(),
            "hat-v2".to_owned(),
            "hat-v3".to_owned(),
        ];
        assert_eq!(
            for_parts(&image, STANDARD, &odd),
            for_parts(&image, STANDARD, &hat)
        );
    }

    #[test]
    fn a_part_is_never_a_variant_and_its_files_must_be_listed() {
        let folder = tempfile::tempdir().unwrap();
        let at = folder.path().join(PROFILE.trim_start_matches('/'));
        fs::create_dir_all(at.parent().unwrap()).unwrap();
        for part in PARTS {
            fs::write(&at, format!("{part}\n")).unwrap();
            assert_eq!(variant(folder.path()).unwrap(), None, "{part}");
            assert!(!shipped().contains_key(part), "{part}");
        }
        let error = parts_from(r#"{"parts": {"pro": {}}}"#).unwrap_err();
        assert!(
            error.to_string().contains("not one of the parts"),
            "{error}"
        );
        let Some(tree) = tree() else { return };
        let mut parts = parts();
        parts
            .get_mut("hat-v2")
            .unwrap()
            .values_mut()
            .for_each(Vec::clear);
        let error = parts_from_tree(&tree, &parts).unwrap_err();
        assert!(
            error.to_string().contains("parts.json does not list"),
            "{error}"
        );
    }

    /// The first builder on #1680, 19:48: an update never restarts or
    /// signals journald.
    #[test]
    fn journald_is_never_restarted_nor_signalled() {
        for command in [
            &["systemctl", "restart", "systemd-journald.service"][..],
            &["systemctl", "restart", "systemd-journald"],
            &["systemctl", "kill", "systemd-journald"],
            &["systemctl", "kill", "-s", "HUP", "systemd-journald.service"],
            &["systemctl", "try-restart", "systemd-journald.socket"],
            &["pkill", "-HUP", "systemd-journald"],
        ] {
            assert!(guard(command).is_err(), "{command:?}");
        }
        // What every carried file asks, all at once: nothing of journald.
        let all: Vec<String> = manifest::IMAGE_FILES.iter().map(|p| (*p).into()).collect();
        for (command, _) in after(&all) {
            let parts: Vec<&str> = command.iter().map(String::as_str).collect();
            guard(&parts).unwrap();
        }
        assert!(after(&[JOURNALD_DROP_IN.into()]).is_empty());
        assert!(later(JOURNALD_DROP_IN).unwrap().contains("next boot"));
        for path in manifest::IMAGE_FILES {
            assert!(!restarts(path).is_some_and(|unit| unit.contains("journald")));
        }
        guard(&["systemctl", "daemon-reload"]).unwrap();
    }

    #[test]
    fn a_unit_reloads_systemd_a_rule_reloads_udev_and_asound_restarts_the_voice() {
        let commands = |paths: &[&str]| {
            after(&paths.iter().map(|p| (*p).to_owned()).collect::<Vec<_>>())
                .into_iter()
                .map(|(command, only_said)| (command.join(" "), only_said))
                .collect::<Vec<_>>()
        };
        assert_eq!(
            commands(&[
                "/etc/udev/rules.d/99-lamp-device.rules",
                "/etc/systemd/system/pai-cmedia-speaker.service",
            ]),
            [
                ("systemctl daemon-reload".to_owned(), false),
                ("udevadm control --reload".to_owned(), false),
                (
                    "systemctl start pai-cmedia-speaker.service".to_owned(),
                    true
                ),
            ]
        );
        assert_eq!(
            commands(&["/etc/systemd/system/logrotate.service.d/zz-lamp-ramlog.conf"]),
            [("systemctl daemon-reload".to_owned(), false)]
        );
        assert!(commands(&[ASOUND]).is_empty());
        assert_eq!(restarts(ASOUND), Some("pai-voice.service"));
        assert_eq!(restarts("/etc/udev/rules.d/99-lamp-device.rules"), None);
    }

    /// A part once recorded stays (#12862): a later look that finds
    /// nothing, or only the other part, never takes it away.
    #[test]
    fn a_recorded_part_stays_and_parts_keep_their_order() {
        let names = |list: &[&str]| list.iter().map(|p| (*p).to_owned()).collect::<Vec<_>>();
        for (recorded, found, kept) in [
            (&[][..], &[][..], &[][..]),
            (&[], &["body-v2", "hat-v2"], &["hat-v2", "body-v2"]),
            (&["hat-v2"], &[], &["hat-v2"]),
            (&["body-v2"], &["hat-v2"], &["hat-v2", "body-v2"]),
            (&["hat-v2", "hat-v2"], &["hat-v2"], &["hat-v2"]),
            (&["pro"], &["hat-v3"], &[]),
        ] {
            assert_eq!(
                kept_parts(&names(recorded), &names(found), &[]),
                names(kept),
                "{recorded:?} {found:?}"
            );
        }
    }

    /// hat-v2's amp drop-in tries the kit's amp unit again once systemd has
    /// reloaded; a lamp without the unit is left as it is.
    #[test]
    fn the_amp_drop_in_tries_the_amp_unit_again_after_the_reload() {
        let path = "/etc/systemd/system/lamp-amp-auto.service.d/zz-hatv2.conf";
        assert!(manifest::IMAGE_FILES.contains(&path));
        let commands: Vec<(String, bool)> = after(&[path.to_owned()])
            .into_iter()
            .map(|(command, only_said)| (command.join(" "), only_said))
            .collect();
        assert_eq!(
            commands,
            [
                ("systemctl daemon-reload".to_owned(), false),
                (
                    "systemctl try-restart lamp-amp-auto.service".to_owned(),
                    true
                ),
            ]
        );
        let other = after(&["/etc/systemd/system/pai-cmedia-speaker.service".to_owned()]);
        assert!(
            !other
                .iter()
                .any(|(command, _)| command.contains(&"try-restart".to_owned()))
        );
    }
}
