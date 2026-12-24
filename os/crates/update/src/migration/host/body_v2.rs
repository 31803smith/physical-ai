//! Lamp body v2 as the hardware kit put it on a 21233 lamp (its
//! `tools/body-v2/install.sh`, from 16 Dec 2026): one drop-in on lamp-body,
//! [`DROP_IN`], that runs the kit's own v2 lamp-body ([`LAMP_BODY`]) on the
//! low stand in [`STAND`]: `lamp.env`'s poses line with the stand taken from
//! this lamp's rest. The kit never changes `lamp.env`.
//!
//! The switch sets every drop-in on lamp-body aside as found (settings.rs),
//! this one included. The rename then recognises exactly the kit
//! ([`recognise`]): the drop-in byte for byte as the kit writes it for this
//! lamp's name and its installed lamp-body start line, the stand file as the
//! kit derives it from this lamp's `lamp.env`, and the kit's binary by
//! digest. Only then does the renamed Body get the same stand in the lamp's
//! own `lamp.env` with `--body v2` ([`Carried::converted`]), the form a v2
//! lamp has on this product (body.md, "The low stand"). A return puts both
//! back byte for byte. Anything else at the drop-in's path is set aside the
//! same way but not carried: that lamp's Body runs the poses its `lamp.env`
//! has.
use super::helpers::{path, read};
use crate::{manifest, records, regular_file};
use serde::{Deserialize, Serialize};
use std::path::Path;

/// The kit's drop-in on 21233's lamp-body.
pub(super) const DROP_IN: &str = "/etc/systemd/system/lamp-body.service.d/zz-hw-body-v2.conf";
/// The kit's stand file and lamp-body, which a return needs again: left
/// where they are.
const STAND: &str = "/opt/hw-first/body-v2/stand.env";
const LAMP_BODY: &str = "/opt/hw-first/body-v2/lamp-body";
/// The kit's lamp-body, built from 21233 (0fc31b4f00) with lamp body v2:
/// the kit's `lamp-body.sha256`, which its `put.sh` checks before it sends.
const LAMP_BODY_SHA: &str = "204d3bc0d43896602d295d208ee9061fc94da92d9c3606ec716cc0d36920ce29";
// Tests stand in for the kit's binary, which never enters the repository.
#[cfg(test)]
pub(super) const TEST_LAMP_BODY: &[u8] = b"a stand-in for the kit's lamp-body\n";
#[cfg(test)]
const TEST_BODY: Option<&[u8]> = Some(TEST_LAMP_BODY);
#[cfg(not(test))]
const TEST_BODY: Option<&[u8]> = None;
/// 21233's lamp-body, whose last start line the kit's drop-in repeats.
const UNIT: &str = "/etc/systemd/system/lamp-body.service";
/// The lamp's own `lamp.env`, before the rename and after the store move.
const OLD_ENV: &str = "/etc/lampOS/body/lamp.env";
pub(crate) const NEW_ENV: &str = "/etc/pai/body/lamp.env";
/// The kit's low stand from rest (its `LOWER_*`, the hardware lead's pose
/// of 14 Dec 2026), the same as `pai-body-measure --low-stand`'s.
const LOWER_PITCH: i64 = -994;
const LOWER_SHOULDER: i64 = 431;
const LOWER_ELBOW: i64 = 1;
/// The kit's drop-in as its `install.sh` writes it, with this lamp's
/// `{id}` and lamp-body's start `{args}`. A data file: the text is the kit's,
/// compared byte for byte, and nothing here reads the names in it.
const KIT_DROP_IN: &str = include_str!("body_v2_kit.conf");
/// Above the poses line in the converted `lamp.env`.
const NOTE: &str = "# lamp body v2: the low stand the hardware kit put on this lamp (tools/body-v2), carried at the rename.";
const MOST_LAMP_BODY: u64 = 64 * 1024 * 1024;

/// What the switch needs of a recognised kit, in the durable receipt.
#[derive(Clone, PartialEq, Eq, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Carried {
    /// The digest of the kit's drop-in, set aside at the switch.
    pub drop_in: String,
    /// The digest of the lamp's own `lamp.env`, kept beside at the switch.
    pub lamp_env: String,
    /// The lamp's `lamp.env` with the kit's stand and `--body v2`.
    pub converted: String,
}

fn text(root: &Path, name: &str, most: usize) -> Result<Option<String>, String> {
    read(root, &path(root, name, false)?, 0o644, most as u64)
        .map_err(|why| format!("{why} {name}"))?
        .map(|bytes| String::from_utf8(bytes).map_err(|_| format!("{} {name}", not_kit("text"))))
        .transpose()
}

fn not_kit(why: &str) -> String {
    format!("lamp body v2 drop-in is not the kit's: {why}")
}

/// The kit's drop-in for lamp `id` whose lamp-body starts with `args`.
fn drop_in(id: &str, args: &str) -> String {
    KIT_DROP_IN.replace("{id}", id).replace("{args}", args)
}

/// What `grep -oE -- '<flag> [0-9,]+'` finds first in `text`: the digits
/// and commas after the first `<flag> ` followed by at least one.
fn first_list<'a>(text: &'a str, flag: &str) -> Option<(usize, &'a str)> {
    let lead = format!("{flag} ");
    let mut from = 0;
    while let Some(at) = text[from..].find(&lead) {
        let start = from + at + lead.len();
        let len = text[start..]
            .bytes()
            .take_while(|b| b.is_ascii_digit() || *b == b',')
            .count();
        if len > 0 {
            return Some((from + at, &text[start..start + len]));
        }
        from = start;
    }
    None
}

/// Exactly `n` counts as bash reads them: decimal, no leading zero.
fn counts(list: &str, n: usize) -> Option<Vec<i64>> {
    let fields: Vec<&str> = list.split(',').collect();
    if fields.len() != n
        || fields
            .iter()
            .any(|f| f.is_empty() || f.len() > 5 || f.len() > 1 && f.starts_with('0'))
    {
        return None;
    }
    fields.iter().map(|f| f.parse().ok()).collect()
}

/// The kit's stand from `lamp.env`: pitch, roll and yaw from `--home`,
/// shoulder and elbow from `--folded-arm`, each with the kit's offset.
fn stand(lamp_env: &str) -> Option<String> {
    let home = counts(first_list(lamp_env, "--home")?.1, 3)?;
    let arm = counts(first_list(lamp_env, "--folded-arm")?.1, 2)?;
    let pose = [
        home[0] + LOWER_PITCH,
        home[1],
        home[2],
        arm[0] + LOWER_SHOULDER,
        arm[1] + LOWER_ELBOW,
    ];
    pose.iter()
        .all(|c| (0..=4095).contains(c))
        .then(|| pose.map(|c| c.to_string()).join(","))
}

/// `line` with its first stand replaced by `stand`, as the kit's `sed`.
fn with_stand(line: &str, stand: &str) -> Option<String> {
    let (at, old) = first_list(line, "--stand")?;
    let end = at + "--stand ".len() + old.len();
    Some(format!("{}--stand {stand}{}", &line[..at], &line[end..]))
}

/// The kit on the lamp under `root`, exactly as it puts it there, or none:
/// no file at [`DROP_IN`], or one that is not exactly the kit's. Never a
/// refusal: settings.rs sets whatever is there aside as found.
pub(super) fn recognise(root: &Path) -> Option<Carried> {
    recognise_why(root).ok().flatten()
}

/// [`recognise`], with why a file at [`DROP_IN`] is not the kit's.
fn recognise_why(root: &Path) -> Result<Option<Carried>, String> {
    let Some(found) = text(root, DROP_IN, manifest::MOST_SETTINGS_BYTES)? else {
        return Ok(None);
    };
    let host = regular_file::read(&root.join("etc/hostname"), 64)
        .ok()
        .and_then(|b| String::from_utf8(b).ok())
        .unwrap_or_default();
    let id = host
        .trim()
        .strip_prefix("lamp-")
        .filter(|id| {
            id.len() == 4
                && id
                    .bytes()
                    .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
        })
        .ok_or_else(|| not_kit("no lamp name"))?;
    let unit = text(root, UNIT, manifest::MOST_UNIT_BYTES as usize)?
        .ok_or_else(|| not_kit("no installed lamp-body"))?;
    // The kit's `grep '^ExecStart=/' | tail -1`, then `${start#* }`.
    let args = unit
        .lines()
        .rfind(|l| l.starts_with("ExecStart=/"))
        .and_then(|start| start.split_once(' '))
        .filter(|(command, rest)| command.ends_with("/lamp-body") && rest.contains("$BODY_POSES"))
        .map(|(_, rest)| rest)
        .ok_or_else(|| not_kit("lamp-body's start line is not 21233's"))?;
    if found != drop_in(id, args) {
        return Err(not_kit("its bytes"));
    }
    let lamp_env = text(root, OLD_ENV, manifest::MOST_SETTINGS_BYTES)?
        .ok_or_else(|| not_kit("no lamp.env"))?;
    let mut poses = lamp_env.lines().filter(|l| l.starts_with("BODY_POSES="));
    let (Some(line), None) = (poses.next(), poses.next()) else {
        return Err(not_kit("lamp.env has not one poses line"));
    };
    let low = stand(&lamp_env).ok_or_else(|| not_kit("no stand from lamp.env"))?;
    let kit_line = with_stand(line, &low).ok_or_else(|| not_kit("no --stand in lamp.env"))?;
    if text(root, STAND, manifest::MOST_SETTINGS_BYTES)?.as_deref()
        != Some(&format!("{kit_line}\n"))
    {
        return Err(not_kit("its stand file"));
    }
    let body = regular_file::read(&root.join(&LAMP_BODY[1..]), MOST_LAMP_BODY)
        .map_err(|_| not_kit("no lamp-body"))?;
    let sha = manifest::sha256_hex(&body);
    if sha != LAMP_BODY_SHA && TEST_BODY != Some(body.as_slice()) {
        return Err(not_kit("its lamp-body"));
    }
    let value = kit_line
        .strip_prefix("BODY_POSES=\"")
        .and_then(|v| v.strip_suffix('"'))
        .filter(|v| !v.contains(['"', '\\', '$', '`']) && !v.split(' ').any(|w| w == "--body"))
        .ok_or_else(|| not_kit("lamp.env's poses are not literal"))?;
    let mut converted = String::with_capacity(lamp_env.len() + NOTE.len() + 64);
    for piece in lamp_env.split_inclusive('\n') {
        if piece.trim_end_matches('\n') == line {
            converted.push_str(NOTE);
            converted.push('\n');
            converted.push_str(&format!("BODY_POSES=\"{value} --body v2\""));
            if piece.ends_with('\n') {
                converted.push('\n');
            }
        } else {
            converted.push_str(piece);
        }
    }
    Ok(Some(Carried {
        drop_in: manifest::sha256_hex(found.as_bytes()),
        lamp_env: manifest::sha256_hex(lamp_env.as_bytes()),
        converted,
    }))
}

/// The factory's own record, which a reset leaves (hardware-process.md).
const FACTORY_ENV: &str = "var/lib/lamp-test/factory.env";
const MOST_FACTORY_ENV: u64 = 1024 * 1024;
/// The v1 stand's pitch, lamp-4ace's (pai-body's `poses::STAND_PITCH`): a
/// v2 lamp still standing on it faces the table (hw-first, c8020450421).
const V1_STAND_PITCH: i64 = 1772;
/// Kept beside the lamp's `lamp.env` before its stand is lowered.
pub(crate) const BEFORE_LOW_STAND: &str = "/etc/pai/body/lamp.env.before-v2-stand";
/// Left when pai-body refused the low stand and the lamp's own `lamp.env`
/// was put back ([`settle`]): never lowered again by an update.
pub(crate) const LOW_STAND_REFUSED: &str = "/etc/pai/body/lamp.env.v2-stand-refused";
/// Written before the low stand is, and gone once the body's start was read
/// ([`settle`]): when it was written, then the `lamp.env` it replaced. A
/// cut before that read leaves it, so the next round reads again.
pub(crate) const LOW_STAND_PENDING: &str = "/etc/pai/body/lamp.env.v2-stand-pending";

/// A low stand written whose start the body has not been read on yet.
#[derive(Debug, PartialEq, Eq)]
pub(crate) struct Pending {
    /// When it was written, seconds since the epoch: the journal's `--since`.
    pub since: u64,
    /// The lamp's own `lamp.env` it replaced.
    pub was: String,
    /// Written by this call, not found from an earlier cut round.
    pub new: bool,
}
const SHIPPED_NOTE: &str = "# lamp body v2: the low stand, which its head pitch servo's own stored limits hold (factory.env SERVO_CAL), given by an update.";

/// pai-body's own margin inside a servo's stored limits (body.rs
/// `OWN_RANGE_MARGIN`): a stand nearer them is refused at its start.
const OWN_RANGE_MARGIN: i64 = 20;

/// The head pitch servo's own stored limits as the factory calibrated them:
/// the fifth entry, `5:<offset>/<min>-<max>`, of the record's last
/// `SERVO_CAL=` line (a reset keeps the record). None: no record, or not
/// read as that.
fn pitch_limits(root: &Path) -> Option<(i64, i64)> {
    let text = regular_file::read(&root.join(FACTORY_ENV), MOST_FACTORY_ENV)
        .ok()
        .and_then(|b| String::from_utf8(b).ok())?;
    let cal = text
        .lines()
        .filter_map(|l| l.strip_prefix("SERVO_CAL="))
        .next_back()?;
    let (min, max) = cal
        .split(' ')
        .find_map(|entry| entry.strip_prefix("5:"))?
        .split_once('/')?
        .1
        .split_once('-')?;
    Some((min.parse().ok()?, max.parse().ok()?))
}

/// The kit's (5739be198d) lower stand from `lamp.env`'s poses line: pitch
/// from `--home`, roll and yaw as the stand has them, shoulder and elbow
/// from `--folded-arm`, each with the kit's offset. Only for a stand that
/// is still v1's, on a body not yet told what it is, and only when the head
/// pitch servo's own `limits` hold the lower pitch as pai-body needs them
/// to (inside, less its margin): that is a v2 arm. A v1 arm's lower limit
/// (1172 to 1441 in the factory's records) is far over home − 994, a v2
/// arm's (738 to 892) under it (hw-first, c8025756195), so no new number
/// tells them apart and the body never refuses the stand it gets.
fn shipped_stand(line: &str, limits: (i64, i64)) -> Option<String> {
    if line.split([' ', '"']).any(|w| w == "--body") {
        return None;
    }
    let home = counts(first_list(line, "--home")?.1, 3)?;
    let arm = counts(first_list(line, "--folded-arm")?.1, 2)?;
    let now = counts(first_list(line, "--stand")?.1, 5)?;
    if now[0] != V1_STAND_PITCH {
        return None;
    }
    let (min, max) = limits;
    if !(min + OWN_RANGE_MARGIN..=max - OWN_RANGE_MARGIN).contains(&(home[0] + LOWER_PITCH)) {
        return None;
    }
    let pose = [
        home[0] + LOWER_PITCH,
        now[1],
        now[2],
        arm[0] + LOWER_SHOULDER,
        arm[1] + LOWER_ELBOW,
    ];
    pose.iter()
        .all(|c| (0..=4095).contains(c))
        .then(|| pose.map(|c| c.to_string()).join(","))
}

/// A lamp body v2 that still stands on the v1 stand (#12860, hw-first
/// c8020450421, c8026799460), told by its head pitch servo's own limits: its renamed `lamp.env` gets the kit's
/// lower stand and `--body v2`, the old file kept at [`BEFORE_LOW_STAND`].
/// The caller runs it only once no return can run (`job::return_gone`):
/// 20540's and 21233's lamp-body has no `--body` and would not start on it,
/// and a body that reads `/etc/pai/body/lamp.env` is 23970's or later,
/// which has it. What it wrote over, when it wrote: the caller restarts
/// pai-body then, and [`settle`]s it once the body's start is read. A
/// pending one from a cut round comes back as it is, not written again. Not
/// on a lamp whose body refused it once ([`LOW_STAND_REFUSED`]).
pub(crate) fn give_low_stand(root: &Path) -> Result<Option<Pending>, String> {
    if let Some(text) = text(root, LOW_STAND_PENDING, manifest::MOST_SETTINGS_BYTES)? {
        let (since, was) = text.split_once('\n').ok_or("a pending low stand unread")?;
        let since = since.parse().map_err(|_| "a pending low stand unread")?;
        let was = was.to_owned();
        return Ok(Some(Pending {
            since,
            was,
            new: false,
        }));
    }
    let Some(limits) = pitch_limits(root) else {
        return Ok(None);
    };
    if std::fs::symlink_metadata(path(root, LOW_STAND_REFUSED, false)?).is_ok() {
        return Ok(None);
    }
    let Some(lamp_env) = text(root, NEW_ENV, manifest::MOST_SETTINGS_BYTES)? else {
        return Ok(None);
    };
    let mut poses = lamp_env.lines().filter(|l| l.starts_with("BODY_POSES="));
    let (Some(line), None) = (poses.next(), poses.next()) else {
        return Ok(None);
    };
    let literal = line
        .strip_prefix("BODY_POSES=\"")
        .and_then(|v| v.strip_suffix('"'))
        .is_some_and(|v| !v.contains(['"', '\\', '$', '`']));
    let Some(low) = shipped_stand(line, limits).filter(|_| literal) else {
        return Ok(None);
    };
    let lowered = with_stand(line, &low).ok_or("no --stand")?;
    let lowered = format!("{} --body v2\"", &lowered[..lowered.len() - 1]);
    let mut converted = String::with_capacity(lamp_env.len() + SHIPPED_NOTE.len() + 16);
    for piece in lamp_env.split_inclusive('\n') {
        if piece.trim_end_matches('\n') == line {
            converted.push_str(SHIPPED_NOTE);
            converted.push('\n');
            converted.push_str(&lowered);
            if piece.ends_with('\n') {
                converted.push('\n');
            }
        } else {
            converted.push_str(piece);
        }
    }
    let live = path(root, NEW_ENV, false)?;
    let kept = path(root, BEFORE_LOW_STAND, false)?;
    // The first old file is kept: a cut between the two writes leaves it,
    // and the next round writes again from the same lamp.env.
    if std::fs::symlink_metadata(&kept).is_err() {
        records::write_whole(&kept, lamp_env.as_bytes(), 0o644)
            .map_err(|e| format!("{BEFORE_LOW_STAND}: {e}"))?;
    }
    let since = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_or(0, |d| d.as_secs());
    records::write_whole(
        &path(root, LOW_STAND_PENDING, false)?,
        format!("{since}\n{lamp_env}").as_bytes(),
        0o644,
    )
    .map_err(|e| format!("{LOW_STAND_PENDING}: {e}"))?;
    records::write_whole(&live, converted.as_bytes(), 0o644)
        .map_err(|e| format!("{NEW_ENV}: {e}"))?;
    Ok(Some(Pending {
        since,
        was: lamp_env,
        new: true,
    }))
}

/// The body's start on the low stand was read: refused (its pitch servo's
/// stored limits do not hold it, body.md "The low stand") puts the lamp's
/// own `lamp.env`, `was`, back and leaves [`LOW_STAND_REFUSED`] so no later
/// round lowers it again; either way [`LOW_STAND_PENDING`] goes last.
pub(crate) fn settle(root: &Path, refused: bool, was: &str) -> Result<(), String> {
    if refused {
        records::write_whole(&path(root, NEW_ENV, false)?, was.as_bytes(), 0o644)
            .map_err(|e| format!("{NEW_ENV}: {e}"))?;
        records::write_whole(
            &path(root, LOW_STAND_REFUSED, false)?,
            b"pai-body refused the low stand; lamp.env put back\n",
            0o644,
        )
        .map_err(|e| format!("{LOW_STAND_REFUSED}: {e}"))?;
    }
    std::fs::remove_file(path(root, LOW_STAND_PENDING, false)?)
        .map_err(|e| format!("{LOW_STAND_PENDING}: {e}"))
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use crate::records;
    use std::{fs, os::unix::fs::PermissionsExt};

    /// lamp-9adf's kit files as it ran on 18 Dec 2026 (read-only, from the
    /// lamp): its drop-in, stand file and `lamp.env`.
    pub(in crate::migration) const DROP_IN_9ADF: &str =
        include_str!("../../../tests/fixtures/body-v2/zz-hw-body-v2.conf");
    pub(in crate::migration) const STAND_9ADF: &str =
        include_str!("../../../tests/fixtures/body-v2/stand.env");
    pub(in crate::migration) const LAMP_ENV_9ADF: &str =
        include_str!("../../../tests/fixtures/body-v2/lamp.env");

    /// The kit as lamp-9adf has it, on a 21233 fixture under `root`.
    pub(in crate::migration) fn put_kit(root: &Path) {
        let put = |name: &str, bytes: &[u8], mode: u32| {
            let file = root.join(name);
            fs::create_dir_all(file.parent().unwrap()).unwrap();
            fs::set_permissions(file.parent().unwrap(), fs::Permissions::from_mode(0o755)).unwrap();
            records::write_whole(&file, bytes, mode).unwrap();
        };
        put("etc/hostname", b"lamp-9adf\n", 0o644);
        put(&DROP_IN[1..], DROP_IN_9ADF.as_bytes(), 0o644);
        put(&STAND[1..], STAND_9ADF.as_bytes(), 0o644);
        put(&LAMP_BODY[1..], TEST_LAMP_BODY, 0o755);
        put(&OLD_ENV[1..], LAMP_ENV_9ADF.as_bytes(), 0o644);
    }

    fn unit_root() -> tempfile::TempDir {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path();
        let units = root.join("etc/systemd/system");
        fs::create_dir_all(&units).unwrap();
        fs::write(
            units.join("lamp-body.service"),
            include_str!("../../../tests/fixtures/21233/product/lamp-body.service.fixture"),
        )
        .unwrap();
        fs::set_permissions(
            units.join("lamp-body.service"),
            fs::Permissions::from_mode(0o644),
        )
        .unwrap();
        tmp
    }

    #[test]
    fn the_kits_files_on_lamp_9adf_are_recognised_and_given_main_s_form() {
        let tmp = unit_root();
        let root = tmp.path().canonicalize().unwrap();
        put_kit(&root);
        let kit = recognise(&root).unwrap();
        assert_eq!(kit.drop_in, manifest::sha256_hex(DROP_IN_9ADF.as_bytes()));
        assert_eq!(kit.lamp_env, manifest::sha256_hex(LAMP_ENV_9ADF.as_bytes()));
        // The kit's stand, this lamp's (rest 1989,1955,1988 and 2408,2043),
        // with --body v2: everything else in lamp.env as it was.
        let poses = "BODY_POSES=\"--home 1989,1955,1988 --folded-arm 2408,2043 --stand 995,1955,1988,2839,2044 --pitch-window 1740,2030 --torque on --gaze 755,555 --body v2\"";
        let expected = LAMP_ENV_9ADF.replace(
            LAMP_ENV_9ADF
                .lines()
                .find(|l| l.starts_with("BODY_POSES="))
                .unwrap(),
            &format!("{NOTE}\n{poses}"),
        );
        assert_eq!(kit.converted, expected);
        assert_eq!(STAND_9ADF.trim_end(), poses.replace(" --body v2", ""));
        // The kit's numbers are the measure's own (#11334).
        assert_eq!((LOWER_PITCH, LOWER_SHOULDER, LOWER_ELBOW), (-994, 431, 1));
        // The template is lamp-9adf's file with its name and start line.
        assert!(KIT_DROP_IN.contains(STAND) && KIT_DROP_IN.contains(LAMP_BODY));
        assert_eq!(DROP_IN_9ADF.matches("9adf").count(), 1);
    }

    #[test]
    fn anything_not_exactly_the_kits_is_not_carried() {
        type Change = Box<dyn Fn(&Path)>;
        let edit = |name: &'static str, from: &'static str, to: &'static str| {
            move |root: &Path| {
                let file = root.join(&name[1..]);
                let text = fs::read_to_string(&file).unwrap();
                assert!(text.contains(from), "{name}: {from}");
                fs::write(&file, text.replacen(from, to, 1)).unwrap();
            }
        };
        let cases: Vec<(&str, Change)> = vec![
            (
                "an edited drop-in",
                Box::new(edit(DROP_IN, "the lower stand", "the low stand")),
            ),
            (
                "another lamp's drop-in",
                Box::new(edit(DROP_IN, "install.sh 9adf off", "install.sh 3595 off")),
            ),
            (
                "a line added",
                Box::new(edit(DROP_IN, "[Service]\n", "[Service]\nNice=5\n")),
            ),
            (
                "an edited stand",
                Box::new(edit(STAND, "--stand 995,", "--stand 996,")),
            ),
            (
                "a lamp.env the stand is not from",
                Box::new(edit(OLD_ENV, "--folded-arm 2408,", "--folded-arm 2409,")),
            ),
            (
                "another lamp-body",
                Box::new(|root: &Path| fs::write(root.join(&LAMP_BODY[1..]), b"other\n").unwrap()),
            ),
            (
                "another lamp's name",
                Box::new(|root: &Path| {
                    fs::write(root.join("etc/hostname"), b"lamp-3595\n").unwrap()
                }),
            ),
            (
                "another start line",
                Box::new(edit(UNIT, "--speed 300 ", "--speed 301 ")),
            ),
        ];
        for (what, change) in cases {
            let tmp = unit_root();
            let root = tmp.path().canonicalize().unwrap();
            put_kit(&root);
            change(&root);
            // Not carried, never refused: the switch sets it aside as found.
            assert_eq!(recognise(&root), None, "{what}");
            let why = recognise_why(&root).expect_err(what);
            assert!(
                why.starts_with("lamp body v2 drop-in is not the kit's"),
                "{what}: {why}"
            );
        }
        // No drop-in: nothing to carry, and nothing else is read.
        let tmp = unit_root();
        let root = tmp.path().canonicalize().unwrap();
        assert_eq!(recognise_why(&root).unwrap(), None);
        assert_eq!(recognise(&root), None);
    }

    pub(crate) const POSES_V1_BDE1: &str = "BODY_POSES=\"--home 2017,2006,2045 --folded-arm 1956,2051 --stand 1772,2006,2045,2643,2587 --pitch-window 1740,2030 --torque on --gaze 755,555\"";
    const POSES_V2_BDE1: &str = "BODY_POSES=\"--home 2017,2006,2045 --folded-arm 1956,2051 --stand 1023,2006,2045,2387,2052 --pitch-window 1740,2030 --torque on --gaze 755,555 --body v2\"";
    /// lamp-bde1's factory record's calibration line (a v2 arm: pitch 765-2383).
    pub(crate) const FACTORY_V2: &str = "HAT=v2 (PL4 wired, PL5 wired)\nSERVO_CAL=1:470/807-3272 2:1543/0-4095 3:1954/0-4095 4:-75/690-3413 5:51/765-2383 (2026-12-22 17:11:44 +0700)\n";

    pub(crate) fn lamp_env_with(poses: &str) -> String {
        format!("# lamp body\n{poses}\nOTHER=1\n")
    }

    /// Writes `bytes` at `name` under `root` (0644, parents 0755).
    fn put_file(root: &Path, name: &str, bytes: &str) {
        let file = root.join(name);
        fs::create_dir_all(file.parent().unwrap()).unwrap();
        fs::set_permissions(file.parent().unwrap(), fs::Permissions::from_mode(0o755)).unwrap();
        records::write_whole(&file, bytes.as_bytes(), 0o644).unwrap();
    }

    /// A root holding factory.env `factory` (if any) and lamp.env `env` (if any).
    pub(crate) fn low_root(
        factory: Option<&str>,
        env: Option<&str>,
    ) -> (tempfile::TempDir, std::path::PathBuf) {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().canonicalize().unwrap();
        if let Some(f) = factory {
            put_file(&root, FACTORY_ENV, f);
        }
        if let Some(e) = env {
            put_file(&root, &NEW_ENV[1..], e);
        }
        (tmp, root)
    }

    /// Asserts `give_low_stand` declines and leaves lamp.env and no backup.
    fn assert_declined(factory: Option<&str>, env: Option<&str>) {
        let (_tmp, root) = low_root(factory, env);
        assert_eq!(give_low_stand(&root), Ok(None));
        match env {
            Some(e) => assert_eq!(fs::read_to_string(root.join(&NEW_ENV[1..])).unwrap(), e),
            None => assert!(!root.join(&NEW_ENV[1..]).exists()),
        }
        assert!(!root.join(&BEFORE_LOW_STAND[1..]).exists());
    }

    /// lamp-bde1's v1 stand is lowered as kit 5739be198d wrote it, once.
    #[test]
    fn a_v2_lamp_on_the_v1_stand_is_lowered_once() {
        let before = lamp_env_with(POSES_V1_BDE1);
        let (_tmp, root) = low_root(Some(FACTORY_V2), Some(&before));
        let pending = give_low_stand(&root).unwrap().unwrap();
        assert_eq!((pending.was.as_str(), pending.new), (before.as_str(), true));
        // A cut before the body's start was read: the next round reads it.
        let again = give_low_stand(&root).unwrap().unwrap();
        assert_eq!(
            (again.since, again.was.as_str(), again.new),
            (pending.since, before.as_str(), false)
        );
        settle(&root, false, &again.was).unwrap();
        assert!(!root.join(&LOW_STAND_PENDING[1..]).exists());
        let live = root.join(&NEW_ENV[1..]);
        let expected = format!("# lamp body\n{SHIPPED_NOTE}\n{POSES_V2_BDE1}\nOTHER=1\n");
        assert_eq!(fs::read_to_string(&live).unwrap(), expected);
        let kept = root.join(&BEFORE_LOW_STAND[1..]);
        assert_eq!(fs::read_to_string(&kept).unwrap(), before);
        assert_eq!(give_low_stand(&root), Ok(None));
        assert_eq!(fs::read_to_string(&live).unwrap(), expected);
        assert_eq!(fs::read_to_string(&kept).unwrap(), before);
    }

    /// Only a head pitch servo whose own stored limits hold the lower
    /// pitch (less pai-body's margin) is a v2 arm; the last SERVO_CAL counts.
    #[test]
    fn a_lamp_whose_pitch_limits_do_not_hold_the_low_stand_is_left_alone() {
        let env = lamp_env_with(POSES_V1_BDE1);
        let cal = |five: &str| format!("SERVO_CAL=1:470/807-3272 4:-75/690-3413 5:{five} (t)\n");
        assert_declined(None, Some(&env));
        assert_declined(Some("HAT=v2\nSERVO_STRESS_BODY=v2: a\n"), Some(&env));
        // A v1 arm: lower limit 1172 over home 2017 - 994 = 1023.
        assert_declined(Some(&cal("51/1172-3000")), Some(&env));
        // Just inside the limit but not its margin: 1023 - 20 < 1004.
        assert_declined(Some(&cal("51/1004-2383")), Some(&env));
        // The last line counts.
        assert_declined(
            Some(&format!("{}{}", cal("51/765-2383"), cal("51/1172-3000"))),
            Some(&env),
        );
        assert_declined(Some(&cal("51/x-2383")), Some(&env));
        assert_declined(Some("SERVO_CAL=1:470/807-3272 (t)\n"), Some(&env));
    }

    /// The margin is pai-body's own, so the updater never lowers a stand
    /// the body would refuse (Reviewer-lead, #12865).
    #[test]
    fn the_margin_is_the_bodys() {
        let body = include_str!("../../../../body/src/body.rs");
        assert!(body.contains(&format!(
            "const OWN_RANGE_MARGIN: u16 = {OWN_RANGE_MARGIN};"
        )));
    }

    /// The margin's edge: 1023 - 20 = 1003 is the highest lower limit taken.
    #[test]
    fn a_lower_limit_at_the_margin_is_a_v2_arm() {
        let env = lamp_env_with(POSES_V1_BDE1);
        let (_tmp, root) = low_root(Some("SERVO_CAL=5:51/1003-2383\n"), Some(&env));
        assert!(give_low_stand(&root).unwrap().unwrap().new);
    }

    #[test]
    fn a_lamp_env_that_is_not_one_plain_v1_stand_is_left_alone() {
        let lowered = POSES_V1_BDE1.replace("1772,", "1023,");
        let v1_body = POSES_V1_BDE1.replace("555\"", "555 --body v1\"");
        let dollar = POSES_V1_BDE1.replace("--torque on", "--torque $T");
        let two = format!("{POSES_V1_BDE1}\n{POSES_V1_BDE1}");
        for poses in [lowered, v1_body, dollar, two] {
            assert_declined(Some(FACTORY_V2), Some(&lamp_env_with(&poses)));
        }
        assert_declined(Some(FACTORY_V2), None);
    }

    /// A backup already there is the first old file and stays as it is.
    #[test]
    fn an_existing_backup_is_kept() {
        let (_tmp, root) = low_root(Some(FACTORY_V2), Some(&lamp_env_with(POSES_V1_BDE1)));
        put_file(&root, &BEFORE_LOW_STAND[1..], "older\n");
        assert!(give_low_stand(&root).unwrap().is_some());
        let kept = root.join(&BEFORE_LOW_STAND[1..]);
        assert_eq!(fs::read_to_string(kept).unwrap(), "older\n");
    }

    /// A refused stand puts the lamp's own lamp.env back, and no later
    /// round lowers it again.
    #[test]
    fn a_refused_low_stand_is_put_back_for_good() {
        let before = lamp_env_with(POSES_V1_BDE1);
        let (_tmp, root) = low_root(Some(FACTORY_V2), Some(&before));
        let was = give_low_stand(&root).unwrap().unwrap().was;
        settle(&root, true, &was).unwrap();
        assert!(!root.join(&LOW_STAND_PENDING[1..]).exists());
        let live = root.join(&NEW_ENV[1..]);
        assert_eq!(fs::read_to_string(&live).unwrap(), before);
        assert!(root.join(&LOW_STAND_REFUSED[1..]).is_file());
        assert_eq!(give_low_stand(&root), Ok(None));
        assert_eq!(fs::read_to_string(&live).unwrap(), before);
    }

    /// A lower stand outside 0..=4095 is not written.
    #[test]
    fn a_pose_out_of_range_is_left_alone() {
        let poses = POSES_V1_BDE1.replace("--home 2017,", "--home 900,");
        assert_declined(Some(FACTORY_V2), Some(&lamp_env_with(&poses)));
    }
}
