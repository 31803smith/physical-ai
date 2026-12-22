//! The product owner's word on a moved lamp (22 Dec, #12192 c7934983212):
//! whatever setting the old lamp has carries over as it is, with no new
//! setup. Here is every setting a lamp on 21233 holds, read from that
//! build's own code (`lampos-lamp-voice-21233`, the list on #12192), and
//! where the move keeps it. A store, an own-controls name, a converted
//! drop-in or a kept name that leaves the move fails here, naming the
//! setting. Paths are relative to the lamp's root.
use super::*;
use crate::{migration::settings_links, private_stores};
use std::path::Path;

/// Where the move keeps one of 21233's settings.
enum Home {
    /// Moved with its store, to this path.
    Moved(&'static str),
    /// The lamp's own copy, written over the build's default (`OWN_CONTROLS`).
    Own(&'static str),
    /// An old drop-in the switch turns into the new unit's (`controls`).
    Converted(&'static str),
    /// Kept at its old name, which lamp-update itself reads
    /// (`settings_links::KEPT`).
    Kept,
    /// Not under an old name: the system's own file, or a drop-in of a unit
    /// the product ships under its old name. It stays where it is.
    InPlace,
    /// The build's own text, the same on every lamp, written again at the
    /// switch (`Settings::fixed_files`).
    Build(&'static str),
    /// An old unit's drop-in from a developer, the factory bench or a kit.
    /// It is parked as found, and a return puts it back. No customer sets
    /// one of these.
    Parked,
}
use Home::*;

const SETTINGS_21233: &[(&str, Home)] = &[
    // The robot, the body's calibration and the zone.
    ("etc/lampOS/robot.toml", Moved("etc/pai/robot.toml")),
    ("etc/lampOS/ROBOT.md", Moved("etc/pai/ROBOT.md")),
    ("etc/lampOS/body/lamp.env", Moved("etc/pai/body/lamp.env")),
    ("etc/lampOS/zone.env", Moved("etc/pai/zone.env")),
    ("etc/lampOS/sysstat-on", Moved("etc/pai/sysstat-on")),
    (
        "var/lib/lampos-body/measured.env",
        Moved("var/lib/pai-body/measured.env"),
    ),
    (
        "var/lib/lampos-body/first-stand.json",
        Moved("var/lib/pai-body/first-stand.json"),
    ),
    (
        "var/lib/lampos-body/reach-map.json",
        Moved("var/lib/pai-body/reach-map.json"),
    ),
    // What the person chose at setup or in the app.
    (
        "etc/lampOS/setup/backend.json",
        Moved("etc/pai/setup/backend.json"),
    ),
    (
        "etc/lampOS/setup/reports.json",
        Moved("etc/pai/setup/reports.json"),
    ),
    (
        "etc/lampOS/setup/display-name",
        Moved("etc/pai/setup/display-name"),
    ),
    ("etc/lampOS/setup/language", Moved("etc/pai/setup/language")),
    ("etc/lampOS/setup/voice", Moved("etc/pai/setup/voice")),
    (
        "etc/lampOS/setup/character",
        Moved("etc/pai/setup/character"),
    ),
    ("etc/lampOS/setup/energy", Moved("etc/pai/setup/energy")),
    (
        "etc/lampOS/setup/quiet-hours",
        Moved("etc/pai/setup/quiet-hours"),
    ),
    (
        "etc/lampOS/setup/wifi-setup.json",
        Moved("etc/pai/setup/wifi-setup.json"),
    ),
    ("etc/lampOS/person/name", Moved("etc/pai/person/name")),
    ("etc/lampOS/person/place", Moved("etc/pai/person/place")),
    ("var/lib/lampos-setup/done", Moved("var/lib/pai-setup/done")),
    (
        "var/lib/lampos-setup/first-update",
        Moved("var/lib/pai-setup/first-update"),
    ),
    // The voice's routes and keys, the person's own keys and choices among them.
    (
        "etc/lampOS/voice/provider.json",
        Moved("etc/pai/voice/provider.json"),
    ),
    (
        "etc/lampOS/voice/second.json",
        Moved("etc/pai/voice/second.json"),
    ),
    (
        "etc/lampOS/voice/credential",
        Moved("etc/pai/voice/credential"),
    ),
    (
        "etc/lampOS/voice/care-lines.json",
        Moved("etc/pai/voice/care-lines.json"),
    ),
    (
        "etc/lampOS/voice/own/deepseek.key",
        Moved("etc/pai/voice/own/deepseek.key"),
    ),
    (
        "etc/lampOS/voice/own/openai_compatible.url",
        Moved("etc/pai/voice/own/openai_compatible.url"),
    ),
    (
        "etc/lampOS/voice/own/gemini.model",
        Moved("etc/pai/voice/own/gemini.model"),
    ),
    (
        "etc/lampOS/voice/own/elevenlabs.voice",
        Moved("etc/pai/voice/own/elevenlabs.voice"),
    ),
    (
        "etc/lampOS/voice/own/phonon.voice",
        Moved("etc/pai/voice/own/phonon.voice"),
    ),
    ("etc/lampOS/policy/jev.key", Moved("etc/pai/policy/jev.key")),
    ("etc/lampos/decisions.key", Moved("etc/pai/decisions.key")),
    // The person's volume, mute, light, consents and the voice's own marks.
    (
        "var/lib/lampos-output-caps/kept-volume",
        Moved("var/lib/pai-output-caps/kept-volume"),
    ),
    (
        "var/lib/lampos-output-caps/schedule.sqlite3",
        Moved("var/lib/pai-output-caps/schedule.sqlite3"),
    ),
    (
        "var/lib/lampOS/voice/mute/record.json",
        Moved("var/lib/pai/voice/mute/record.json"),
    ),
    (
        "var/lib/lampOS/light/person.json",
        Moved("var/lib/pai/light/person.json"),
    ),
    (
        "var/lib/lampOS/light/privacy.json",
        Moved("var/lib/pai/light/privacy.json"),
    ),
    (
        "var/lib/lampOS/consent/face-expressions.json",
        Moved("var/lib/pai/consent/face-expressions.json"),
    ),
    (
        "var/lib/lampOS/consent/room-sounds.json",
        Moved("var/lib/pai/consent/room-sounds.json"),
    ),
    (
        "var/lib/lampOS/consent/seen-activity.json",
        Moved("var/lib/pai/consent/seen-activity.json"),
    ),
    (
        "var/lib/lampOS/consent/app-revs.json",
        Moved("var/lib/pai/consent/app-revs.json"),
    ),
    (
        "var/lib/lampOS/consent/noticing-old-nos.done",
        Moved("var/lib/pai/consent/noticing-old-nos.done"),
    ),
    (
        "var/lib/lampOS/voice/near-call.json",
        Moved("var/lib/pai/voice/near-call.json"),
    ),
    (
        "var/lib/lampOS/voice/onboarding/progress.json",
        Moved("var/lib/pai/voice/onboarding/progress.json"),
    ),
    (
        "var/lib/lampOS/voice/language-said",
        Moved("var/lib/pai/voice/language-said"),
    ),
    (
        "var/lib/lampOS/voice/language-asked",
        Moved("var/lib/pai/voice/language-asked"),
    ),
    (
        "var/lib/lampos-memory/r-everyone/kept.jsonl",
        Moved("var/lib/pai-memory/r-everyone/kept.jsonl"),
    ),
    // The owner's voice print moves inside this same store. It is not named
    // here: only the voice's own module and the reset plans may name it
    // (the voice's guard, `nothing_but_the_reset_names_the_print`).
    (
        "var/lib/lampos-eyes/people.json",
        Moved("var/lib/pai-eyes/people.json"),
    ),
    (
        "var/lib/lampos-policy/goals.json",
        Moved("var/lib/pai-policy/goals.json"),
    ),
    // The cloud's choices and the lamp's place.
    (
        "var/lib/lampos-cloud/reports.json",
        Moved("var/lib/pai-cloud/reports.json"),
    ),
    (
        "var/lib/lampos-cloud/region",
        Moved("var/lib/pai-cloud/region"),
    ),
    (
        "var/lib/lampos-cloud/rotated.json",
        Moved("var/lib/pai-cloud/rotated.json"),
    ),
    (
        "var/lib/lampos-cloud/seen-clip.json",
        Moved("var/lib/pai-cloud/seen-clip.json"),
    ),
    (
        "var/lib/lampos-schedule/store/schedule.sqlite3",
        Moved("var/lib/pai-schedule/store/schedule.sqlite3"),
    ),
    // Paired computers, apps' settings and the developer door.
    (
        "var/lib/lampos-control/clients.json",
        Moved("var/lib/pai-control/clients.json"),
    ),
    (
        "var/lib/lampos-control/paired-by.json",
        Moved("var/lib/pai-control/paired-by.json"),
    ),
    (
        "var/lib/lampos-control/app-settings.json",
        Moved("var/lib/pai-control/app-settings.json"),
    ),
    (
        "var/lib/lampos-control/task-yes.json",
        Moved("var/lib/pai-control/task-yes.json"),
    ),
    (
        "var/lib/lampos-control/cert.der",
        Moved("var/lib/pai-control/cert.der"),
    ),
    // Agents: the default one, its targets, sign-ins and configs.
    (
        "var/lib/lampos-tasks/store/engine-default.json",
        Moved("var/lib/pai-tasks/store/engine-default.json"),
    ),
    (
        "var/lib/lampos-tasks/store/remote-default.json",
        Moved("var/lib/pai-tasks/store/remote-default.json"),
    ),
    (
        "var/lib/lampos-tasks/targets.json",
        Moved("var/lib/pai-tasks/targets.json"),
    ),
    (
        "var/lib/lampos-tasks/.harness/auth",
        Moved("var/lib/pai-tasks/.harness/auth"),
    ),
    (
        "var/lib/lampos-tasks/harness-hold.env",
        Moved("var/lib/pai-tasks/harness-hold.env"),
    ),
    (
        "var/lib/lampos-hermes/.hermes/config.yaml",
        Moved("var/lib/pai-hermes/.hermes/config.yaml"),
    ),
    (
        "var/lib/lampos-hermes-gateway/api-key",
        Moved("var/lib/pai-hermes-gateway/api-key"),
    ),
    (
        "var/lib/lampos-openclaw/state/openclaw.json",
        Moved("var/lib/pai-openclaw/state/openclaw.json"),
    ),
    (
        "var/lib/lampos-codex/home/config.toml",
        Moved("var/lib/pai-codex/home/config.toml"),
    ),
    (
        "var/lib/lampos-claude/home/.claude.json",
        Moved("var/lib/pai-claude/home/.claude.json"),
    ),
    (
        "var/lib/lampos-agents/hermes",
        Moved("var/lib/pai-agents/hermes"),
    ),
    // Skills and Store apps: which are on, installed, made, approved.
    (
        "var/lib/lampos-skills-state/off",
        Moved("var/lib/pai-skills-state/off"),
    ),
    (
        "var/lib/lampos-skills-state/on",
        Moved("var/lib/pai-skills-state/on"),
    ),
    (
        "var/lib/lampos-skills-state/camera",
        Moved("var/lib/pai-skills-state/camera"),
    ),
    (
        "var/lib/lampos-skills-state/seen_more",
        Moved("var/lib/pai-skills-state/seen_more"),
    ),
    (
        "var/lib/lampOS/skills/mine/skill.toml",
        Moved("var/lib/pai/skills/mine/skill.toml"),
    ),
    (
        "var/lib/lampOS/skills-dev/mine/skill.toml",
        Moved("var/lib/pai/skills-dev/mine/skill.toml"),
    ),
    (
        "var/lib/lampOS/voice/made-skills/made.json",
        Moved("var/lib/pai/voice/made-skills/made.json"),
    ),
    (
        "var/lib/lampos-services/skill-writes-approved.json",
        Moved("var/lib/pai-services/skill-writes-approved.json"),
    ),
    (
        "var/lib/lampos-services/skill-secrets/mine.json",
        Moved("var/lib/pai-services/skill-secrets/mine.json"),
    ),
    (
        "var/lib/lampos-apps-state/mine.stopped",
        Moved("var/lib/pai-apps-state/mine.stopped"),
    ),
    (
        "var/lib/lampos-bridge/apps/mine/.lamp-app.json",
        Moved("var/lib/pai-bridge/apps/mine/.lamp-app.json"),
    ),
    (
        "opt/lampOS/apps/mine/current",
        Moved("opt/pai/apps/mine/current"),
    ),
    (
        "var/lib/private/lampapp-mine/state.json",
        Moved("var/lib/private/paiapp-mine/state.json"),
    ),
    (
        "etc/lampOS/skills/store.env",
        Moved("etc/pai/skills/store.env"),
    ),
    (
        "etc/lampOS/skills/store-key.pub",
        Moved("etc/pai/skills/store-key.pub"),
    ),
    // Drop-ins the app writes for the person, and the factory's speaker pin.
    (
        "etc/systemd/system/lamp-peek.service.d/monitor.conf",
        Moved("etc/systemd/system/pai-peek.service.d/monitor.conf"),
    ),
    (
        "etc/systemd/system/lamp-cmedia-speaker.service.d/zzz-loudness-boost.conf",
        Moved("etc/systemd/system/pai-cmedia-speaker.service.d/zzz-loudness-boost.conf"),
    ),
    (
        "etc/systemd/system/lamp-cmedia-speaker.service.d/zz-factory-speaker.conf",
        Moved("etc/systemd/system/pai-cmedia-speaker.service.d/zz-factory-speaker.conf"),
    ),
    (
        "etc/systemd/system/lamp-control.service.d/developer.conf",
        Converted(pai_msgs::kit::FLAG),
    ),
    (
        "etc/systemd/system/lamp-control.service.d/agent.conf",
        Converted("/etc/systemd/system/pai-control.service.d/agent.conf"),
    ),
    // The lamp's own controls and expression, over the build's defaults.
    (
        "etc/lampOS/controls/controls.json",
        Own("/etc/pai/controls/controls.json"),
    ),
    (
        "etc/lampOS/controls/controls-pins.json",
        Own("/etc/pai/controls/controls-pins.json"),
    ),
    (
        "etc/lampOS/expression/expression.json",
        Own("/etc/pai/expression/expression.json"),
    ),
    // lamp-update's own names, read where they are.
    ("etc/lampOS/setup/auto-update-off", Kept),
    ("etc/lampOS/update.env", Kept),
    ("etc/lampOS/models.env", Kept),
    ("etc/lampOS/update/key.pub", Kept),
    // The system's own, where the person's Wi-Fi, zone and level live.
    ("etc/wpa_supplicant/wpa_supplicant-wlan0.conf", InPlace),
    ("etc/localtime", InPlace),
    ("etc/timezone", InPlace),
    ("etc/hostname", InPlace),
    ("var/lib/alsa/asound.state", InPlace),
    ("etc/resolvconf.conf", InPlace),
    ("etc/autonomous/hardware-profile", InPlace),
    ("var/lib/lamp-test/factory.env", InPlace),
    (
        "etc/systemd/system/lamp-update.service.d/zz-cdn-feed.conf",
        InPlace,
    ),
    // The build's text, the same on every 21233 lamp.
    ("etc/lampOS/parts/voice", Build("/etc/pai/parts/voice")),
    ("etc/lampOS/records.json", Build("/etc/pai/records.json")),
    (
        "etc/lampOS/setup/serve.json",
        Build("/etc/pai/setup/serve.json"),
    ),
    (
        "etc/lampOS/setup/reset-plan.json",
        Build(crate::manifest::RESET_PLAN),
    ),
    // Developer, bench and kit drop-ins: parked as found.
    (
        "etc/systemd/system/lamp-voice.service.d/own-keys.conf",
        Parked,
    ),
    (
        "etc/systemd/system/lamp-voice.service.d/30-local-gain.conf",
        Parked,
    ),
    (
        "etc/systemd/system/lamp-eyes.service.d/no-gaze-yet.conf",
        Parked,
    ),
    (
        "etc/systemd/system/lamp-body.service.d/zz-acceleration-50.conf",
        Parked,
    ),
    (
        "etc/systemd/system/lamp-controls.service.d/zz-hatv2-dev.conf",
        Parked,
    ),
];

/// Where the move puts `old`: its store's new name and the rest of the path.
fn moved(old: &str) -> Option<String> {
    let mut at = old;
    loop {
        if let Some(new) = private_stores::renamed_path(at) {
            return Some(format!("{new}{}", &old[at.len()..]));
        }
        at = at.rsplit_once('/')?.0;
    }
}

#[test]
fn every_21233_setting_has_its_home_after_the_move() {
    let parts = parts(Path::new("/"), "lampOS", true).unwrap();
    let build = Settings::fixed_files(&parts).unwrap();
    let mut wrong = Vec::new();
    for (old, home) in SETTINGS_21233 {
        let abs = format!("/{old}");
        let ok = match home {
            // Moved, and never written over by the build's own text.
            Moved(new) => {
                moved(old).as_deref() == Some(*new) && !build.contains_key(&format!("/{new}"))
            }
            Own(new) => OWN_CONTROLS.iter().any(|(o, n)| *o == abs && n == new),
            Converted(new) => controls().iter().any(|(o, n, _)| *o == abs && n == new),
            Kept => {
                moved(old).is_none()
                    && old.strip_prefix("etc/lampOS/").is_some_and(|rel| {
                        // As `settings_links` reads it: the name, or below it.
                        settings_links::KEPT.iter().any(|k| {
                            rel == *k || rel.strip_prefix(k).is_some_and(|r| r.starts_with('/'))
                        })
                    })
            }
            InPlace => {
                moved(old).is_none()
                    && !old_dropin(&abs)
                    && !old.contains("lampOS")
                    && !old.contains("lampos")
            }
            Build(new) => moved(old).is_none() && build.contains_key(*new),
            Parked => moved(old).is_none() && old_dropin(&abs) && !overrides().contains_key(&abs),
        };
        if !ok {
            wrong.push(*old);
        }
    }
    assert!(
        wrong.is_empty(),
        "21233 settings the move no longer keeps as the owner's word says (#12192): {wrong:?}"
    );
}

#[test]
fn every_setting_is_listed_once() {
    let mut seen = std::collections::BTreeSet::new();
    for (old, _) in SETTINGS_21233 {
        assert!(seen.insert(*old), "{old} is listed twice");
    }
}
