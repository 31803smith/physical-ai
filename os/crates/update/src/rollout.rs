//! Signed release policy for a product update. Updater-only climbs happen
//! before the product reader, so older lamps can still reach this code.
use crate::manifest::{self, Manifest};
use base64::{Engine, engine::general_purpose::STANDARD};
use ring::{
    digest::{Context, SHA256},
    signature::{ED25519, UnparsedPublicKey},
};
use serde::{Deserialize, Serialize};

/// This updater's level, and what every renamed build asks for
/// ([`manifest::UPDATER`] is this). 18 (#12192, R12e): a lamp already on
/// 23970's level-17 updater climbs to the build's own before it switches
/// anything, so it takes #12550's fixes (the old layout's first update read
/// at once, the voice started again) instead of waiting for a product switch.
/// 19: `update/status` names what stopped a round (`detail`), so a lamp held
/// on 17 or 18 takes it first and says why its product switch is refused.
/// 20 (#12862): the hardware parts' image files
/// ([`manifest::PARTS_UPDATER`]); an updater at 19 or older refuses their
/// paths, so it climbs first.
pub const LEVEL: u64 = 20;
/// The level whose updaters know authenticated rollout: the least a staged
/// release may ask ([`check_policy`]). Kept apart from [`LEVEL`], so an
/// updater at 20 still reads a release that asks 17.
pub const ROLLOUT_LEVEL: u64 = 17;
pub const FIRST_WAVE: u16 = 1000;
pub const ALL: u16 = 10000;

/// A separate authorization permits opening the same immutable build.
/// Distinct payload format prevents a signed product manifest being used
/// as a grant (and vice versa). No device information leaves the lamp.
#[derive(Debug, Serialize, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Grant {
    pub channel: String,
    pub sequence: u64,
    pub github_envelope_sha256: String,
    pub cdn_envelope_sha256: String,
    pub audience: Audience,
    pub gate_ids: Vec<String>,
    pub revision: u64,
    pub not_before: u64,
    pub expires_at: u64,
    pub share_bps: u16,
}

#[derive(Debug, Serialize, Deserialize, Eq, PartialEq)]
#[serde(rename_all = "lowercase")]
pub enum Audience {
    Gate,
    Stable,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Envelope {
    format: String,
    key: String,
    authorization: String,
    signature: String,
}

pub const ASSET: &str = "lampos-rollout.json";
/// No grant could be read: the feed was out of reach, said no, or had none.
pub(crate) const NO_GRANT: &str = "waiting for a signed rollout grant";
/// A grant was read, but not for this release or not now: another build's,
/// another envelope's, or outside its window.
pub(crate) const NOT_THIS: &str = "rollout grant does not authorize this release or time";
pub const FORMAT: &str = "lampos-rollout/1";
pub const MAX_GRANT: usize = 8192;

/// Only record a revision after authentication. Reject equivocation at a
/// revision even when the two feeds return independently valid signatures.
#[derive(Clone, Debug, Serialize, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Receipt {
    pub sequence: u64,
    pub github_envelope_sha256: String,
    pub cdn_envelope_sha256: String,
    pub revision: u64,
    pub grant_sha256: String,
}

#[derive(Debug, PartialEq, Eq)]
pub struct Admission {
    pub receipt: Receipt,
    pub allowed: bool,
    pub expires: u64,
    pub audience: Audience,
}

impl Admission {
    fn gate(&self) -> Result<(), &'static str> {
        if self.audience != Audience::Gate || !self.allowed {
            return Err("a live gate grant listing this lamp is required");
        }
        Ok(())
    }
}

/// The updater and its recovery chain are never in the product namespace.
/// Check the stem before suffix validation so templates cannot bypass this.
pub(crate) fn reserved(name: &str) -> bool {
    let stem = name.split(['.', '@']).next().unwrap_or_default();
    stem == "pai-update" || stem.starts_with("pai-update-")
}

pub(crate) fn renamed(build: &Manifest) -> bool {
    build.files.iter().any(|f| f.name.starts_with("pai-"))
        || build.units.iter().any(|u| u.unit.starts_with("pai-"))
}

/// Whether an ordinary round asks a grant for `build`. After the move (the
/// product owner, 22 Dec, #12192 c7932980096) a renamed release is an
/// ordinary update for a lamp already renamed: `admission::ordinary` keeps it
/// off any other lamp, and a lamp still on 21233 crosses only by the
/// migration job, which asks its own grant (`migration/job`). A staged
/// release that isn't renamed still asks one.
pub(crate) fn ordinary_grant(build: &Manifest) -> bool {
    build.rollout_bps.is_some() && !renamed(build)
}

pub fn check_policy(build: &Manifest) -> Result<(), &'static str> {
    if build.files.iter().any(|f| reserved(&f.name))
        || build.units.iter().any(|u| reserved(&u.unit))
    {
        return Err("reserved updater identity in the product namespace");
    }
    let renamed = renamed(build);
    if !renamed && build.rollout_bps.is_none() {
        return Ok(());
    }
    if build.min_updater.unwrap_or_default() < ROLLOUT_LEVEL {
        return Err("a staged release needs min_updater 17 or higher");
    }
    if !build.files.iter().any(|f| f.name == "lamp-update") {
        return Err("a staged release must carry lamp-update");
    }
    if build.rollout_bps != Some(FIRST_WAVE) {
        return Err("the initial signed share must be 1000 basis points");
    }
    if renamed
        && (build.files.iter().any(|f| {
            f.name.starts_with("lamp-")
                && f.name != "lamp-update"
                && f.name != crate::product_skills::BUNDLE
        }) || build.units.iter().any(|u| u.unit.starts_with("lamp-")))
    {
        return Err("mixed product names in a renamed release");
    }
    Ok(())
}

fn member(identity: &str, envelope_hash: &str, share: u16) -> bool {
    let mut hash = Context::new(&SHA256);
    for field in ["lampos-rollout/1", envelope_hash, identity] {
        hash.update(&(field.len() as u64).to_be_bytes());
        hash.update(field.as_bytes());
    }
    let mut first = [0; 8];
    first.copy_from_slice(&hash.finish().as_ref()[..8]);
    u128::from(u64::from_be_bytes(first)) * u128::from(ALL) < u128::from(share) << 64
}

/// Verify both envelopes against the same installed key. Unix time is in
/// seconds. The caller persists the receipt for both members and waiters.
pub fn admit(
    release: &[u8],
    signed_grant: &[u8],
    key: &[u8; 32],
    expected_channel: &str,
    identity: &str,
    now: u64,
    prior: Option<&Receipt>,
) -> Result<Admission, &'static str> {
    if signed_grant.len() > MAX_GRANT || !manifest::is_token(identity) {
        return Err("invalid rollout identity or grant length");
    }
    let (build, _) =
        manifest::open_as(release, key, LEVEL).map_err(|_| "invalid release for rollout")?;
    if build.channel != expected_channel || build.rollout_bps != Some(FIRST_WAVE) {
        return Err("release does not declare this rollout");
    }
    Lease {
        key,
        identity,
        channel: &build.channel,
        sequence: build.sequence,
        hash: &manifest::sha256_hex(release),
    }
    .verify(signed_grant, now, prior)
}

struct Lease<'a> {
    key: &'a [u8; 32],
    identity: &'a str,
    channel: &'a str,
    sequence: u64,
    hash: &'a str,
}

impl Lease<'_> {
    fn verify(
        &self,
        signed_grant: &[u8],
        now: u64,
        prior: Option<&Receipt>,
    ) -> Result<Admission, &'static str> {
        let key = self.key;
        let identity = self.identity;
        let outer: Envelope =
            serde_json::from_slice(signed_grant).map_err(|_| "invalid rollout envelope")?;
        if outer.format != FORMAT || outer.key != manifest::fingerprint(key) {
            return Err("wrong rollout format or key");
        }
        let payload = STANDARD
            .decode(outer.authorization)
            .map_err(|_| "invalid authorization")?;
        let signature = STANDARD
            .decode(outer.signature)
            .map_err(|_| "invalid signature encoding")?;
        let message = [FORMAT.as_bytes(), b"\0", payload.as_slice()].concat();
        UnparsedPublicKey::new(&ED25519, key)
            .verify(&message, &signature)
            .map_err(|_| "invalid rollout signature")?;
        let grant: Grant = serde_json::from_slice(&payload).map_err(|_| "invalid rollout grant")?;
        let hash = self.hash;
        let valid = |s: &str| {
            s.len() == 64
                && s.bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
        };
        if grant.channel != self.channel
            || grant.sequence != self.sequence
            || !valid(&grant.github_envelope_sha256)
            || !valid(&grant.cdn_envelope_sha256)
            || (hash != grant.github_envelope_sha256 && hash != grant.cdn_envelope_sha256)
            || grant.revision == 0
            || grant.share_bps > ALL
            || now < grant.not_before
            || now >= grant.expires_at
        {
            return Err(NOT_THIS);
        }
        let allowed = match grant.audience {
            Audience::Stable if grant.gate_ids.is_empty() => {
                member(identity, &grant.github_envelope_sha256, grant.share_bps)
            }
            Audience::Gate if (1..=32).contains(&grant.gate_ids.len()) => {
                let mut ids = std::collections::BTreeSet::new();
                if grant
                    .gate_ids
                    .iter()
                    .any(|id| !valid(id) || !ids.insert(id))
                {
                    return Err("invalid gate list");
                }
                let local = manifest::sha256_hex(format!("{FORMAT}\0{identity}").as_bytes());
                if !ids.contains(&local) {
                    return Err("outside gate");
                }
                member(identity, &grant.github_envelope_sha256, grant.share_bps)
            }
            _ => return Err("invalid rollout audience"),
        };
        let receipt = Receipt {
            sequence: grant.sequence,
            github_envelope_sha256: grant.github_envelope_sha256,
            cdn_envelope_sha256: grant.cdn_envelope_sha256,
            revision: grant.revision,
            grant_sha256: manifest::sha256_hex(&payload),
        };
        if let Some(old) = prior
            && (old.sequence > receipt.sequence
                || (old.sequence == receipt.sequence
                    && (old.github_envelope_sha256 != receipt.github_envelope_sha256
                        || old.cdn_envelope_sha256 != receipt.cdn_envelope_sha256
                        || old.revision > receipt.revision
                        || (old.revision == receipt.revision && old != &receipt))))
        {
            return Err("rollout grant changed or went backwards");
        }
        Ok(Admission {
            receipt,
            allowed,
            expires: grant.expires_at,
            audience: grant.audience,
        })
    }
}

/// Called under the update lock. A different mirror is never a different
/// lottery ticket. A pinned hostname also prevents a CLI override changing
/// the assigned cohort on retry.
pub(crate) fn authorize(
    config: &crate::round::Config,
    records: &std::path::Path,
    channel: &mut dyn crate::fetch::Channel,
    release: &[u8],
) -> Result<(), &'static str> {
    authorize_for(config, records, channel, release, Purpose::Ordinary)
}

#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Purpose {
    Ordinary,
    GateCheck,
    GateSwitch,
    StableSwitch,
}

pub(crate) fn authorize_for(
    config: &crate::round::Config,
    records: &std::path::Path,
    channel: &mut dyn crate::fetch::Channel,
    release: &[u8],
    purpose: Purpose,
) -> Result<(), &'static str> {
    use crate::{records, regular_file};
    let host = regular_file::read(&config.on("/etc/hostname"), 64)
        .map_err(|_| "missing rollout identity")?;
    let host = std::str::from_utf8(&host)
        .map_err(|_| "invalid lamp identity")?
        .trim();
    // Without `--lamp` the identity is the host's name now, not the one read
    // when lamp-update started (`Config::lamp_from_host`); a name given on
    // the command line must still be the host's.
    if (!config.lamp_from_host && host != config.lamp)
        || !host.strip_prefix("lamp-").is_some_and(|s| {
            s.len() == 4
                && s.bytes()
                    .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
        })
    {
        return Err("unverified rollout identity");
    }
    let path = records.join("rollout.json");
    #[derive(Serialize, Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Saved {
        id: String,
        receipt: Receipt,
    }
    let id = manifest::sha256_hex(host.as_bytes());
    let previous: Option<Saved> = match regular_file::read(&path, MAX_GRANT as u64) {
        Ok(bytes) => Some(serde_json::from_slice(&bytes).map_err(|_| "unreadable rollout record")?),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => None,
        Err(_) => return Err("unsafe rollout record"),
    };
    if previous.as_ref().is_some_and(|saved| saved.id != id) {
        return Err("rollout identity changed");
    }
    let mut bytes = vec![];
    channel
        .fetch(
            &format!("{}{ASSET}", config.channel_url),
            MAX_GRANT as u64,
            &mut bytes,
        )
        .map_err(|_| NO_GRANT)?;
    let prior = previous.as_ref().map(|s| &s.receipt);
    let admission = admit(
        release,
        &bytes,
        &config.key,
        &config.channel,
        host,
        records::unix_ms() / 1000,
        prior,
    )?;
    // Manual inspection never advances the revision. Applying checks must
    // remember even a pause before returning, so an older mirror cannot
    // resume a wave. Never advance the record for the wrong audience. The
    // stable switch takes either audience: a gate grant moves only the
    // lamps it lists (`admit`), so one guest can move on the stable feed by
    // its own rounds before a wave's stable grant (#12192).
    match purpose {
        Purpose::GateCheck => return admission.gate(),
        Purpose::GateSwitch if admission.audience != Audience::Gate => {
            return Err("a gate grant is required");
        }
        _ => {}
    }
    if prior != Some(&admission.receipt) {
        let saved = Saved {
            id,
            receipt: admission.receipt,
        };
        records::write_whole(
            &path,
            &serde_json::to_vec(&saved).map_err(|_| "invalid receipt")?,
            0o600,
        )
        .map_err(|_| "cannot persist rollout receipt")?;
    }
    if !admission.allowed {
        return Err("waiting for this lamp's rollout wave");
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use ring::{
        rand::SystemRandom,
        signature::{Ed25519KeyPair, KeyPair},
    };

    /// The members `.github/scripts/lampos-rollout-members.py` names for a
    /// 10% share (its own test pins the same list), so the list a person
    /// works out before a stable wave is the one the lamps take.
    #[test]
    fn the_members_script_names_the_lamps_a_share_takes() {
        let envelope = "ab".repeat(32);
        let taken: Vec<String> = (0..256)
            .map(|i| format!("lamp-{i:04x}"))
            .filter(|host| member(host, &envelope, FIRST_WAVE))
            .collect();
        assert_eq!(
            taken,
            [
                "lamp-002e",
                "lamp-004d",
                "lamp-005b",
                "lamp-006b",
                "lamp-0071",
                "lamp-007b",
                "lamp-007d",
                "lamp-0084",
                "lamp-008b",
                "lamp-0093",
                "lamp-009f",
                "lamp-00b4",
                "lamp-00b6",
                "lamp-00b7",
                "lamp-00bb",
                "lamp-00bf",
                "lamp-00c3",
                "lamp-00d0",
                "lamp-00e8",
            ]
        );
        assert!((0..256).all(|i| member(&format!("lamp-{i:04x}"), &envelope, ALL)));
        assert!((0..256).all(|i| !member(&format!("lamp-{i:04x}"), &envelope, 0)));
    }

    fn release(key: &Ed25519KeyPair, host: &str) -> Vec<u8> {
        let file = |name: &str| manifest::File {
            name: name.into(),
            size: 1,
            sha256: manifest::sha256_hex(b"a"),
        };
        let build = Manifest {
            schema: 1,
            channel: "lamp-voice".into(),
            sequence: 23456,
            commit: "a".repeat(40),
            files_url: format!("https://{host}/"),
            files: vec![file("lamp-update"), file("pai-voice")],
            units: vec![],
            min_updater: Some(LEVEL),
            rollout_bps: Some(FIRST_WAVE),
            models: vec![],
            settings: vec![],
            image: vec![],
            reset_plan: None,
        };
        manifest::seal(&serde_json::to_vec(&build).unwrap(), key).unwrap()
    }

    #[test]
    fn applying_checks_remember_pauses_across_reopen_and_mirrors() {
        struct Feed(Vec<u8>);
        impl crate::fetch::Channel for Feed {
            fn fetch(
                &mut self,
                _: &str,
                _: u64,
                out: &mut dyn std::io::Write,
            ) -> Result<u64, crate::fetch::Fetch> {
                out.write_all(&self.0).unwrap();
                Ok(self.0.len() as u64)
            }
        }
        let key = Ed25519KeyPair::generate_pkcs8(&SystemRandom::new()).unwrap();
        let key = Ed25519KeyPair::from_pkcs8(key.as_ref()).unwrap();
        let public: [u8; 32] = key.public_key().as_ref().try_into().unwrap();
        let github = release(&key, "origin.test");
        let cdn = release(&key, "cdn.test");
        let host = "lamp-7071";
        let now = crate::records::unix_ms() / 1000;
        // A gate grant listing this lamp authorizes the stable switch too
        // (#12192): it has no wrong switch.
        for (gate, purpose, wrong) in [
            (false, Purpose::StableSwitch, Some(Purpose::GateSwitch)),
            (true, Purpose::GateSwitch, None),
            (true, Purpose::StableSwitch, None),
        ] {
            let dir = tempfile::tempdir().unwrap();
            std::fs::create_dir(dir.path().join("etc")).unwrap();
            std::fs::write(dir.path().join("etc/hostname"), host).unwrap();
            let config = crate::round::Config {
                root: dir.path().to_owned(),
                units: "/etc/systemd/system/".into(),
                records: "/var/lib/lampos-update/".into(),
                channel: "lamp-voice".into(),
                channel_url: "https://channel.test/".into(),
                key: public,
                lamp: host.into(),
                lamp_from_host: false,
                apply: true,
                quiet_wait: std::time::Duration::ZERO,
                watch: std::time::Duration::ZERO,
                keep_free: 0,
                self_switch: true,
                running: None,
                updater: manifest::UPDATER,
                models: false,
                models_file: false,
                settings: false,
                product_settings: false,
                image: false,
                first_update: false,
                auto_update: false,
                writer_from: None,
            };
            let path = dir.path().join("rollout.json");
            let attempt = |mode, release: &[u8], revision, share_bps| {
                let grant = Grant {
                    channel: config.channel.clone(),
                    sequence: 23456,
                    github_envelope_sha256: manifest::sha256_hex(&github),
                    cdn_envelope_sha256: manifest::sha256_hex(&cdn),
                    revision,
                    not_before: now - 1,
                    expires_at: now + 3600,
                    share_bps,
                    audience: if gate {
                        Audience::Gate
                    } else {
                        Audience::Stable
                    },
                    gate_ids: if gate {
                        vec![manifest::sha256_hex(format!("{FORMAT}\0{host}").as_bytes())]
                    } else {
                        vec![]
                    },
                };
                let payload = serde_json::to_vec(&grant).unwrap();
                let msg = [FORMAT.as_bytes(), b"\0", &payload].concat();
                let mut feed = Feed(
                    serde_json::to_vec(&Envelope {
                        format: FORMAT.into(),
                        key: manifest::fingerprint(&public),
                        authorization: STANDARD.encode(payload),
                        signature: STANDARD.encode(key.sign(&msg)),
                    })
                    .unwrap(),
                );
                authorize_for(&config, dir.path(), &mut feed, release, mode)
            };
            if let Some(wrong) = wrong {
                assert!(attempt(wrong, &github, 1, ALL).is_err());
            }
            assert_eq!(attempt(Purpose::GateCheck, &github, 1, ALL).is_ok(), gate);
            assert!(!path.exists());
            attempt(purpose, &github, 1, ALL).unwrap();
            let first = std::fs::read(&path).unwrap();
            assert!(attempt(Purpose::GateCheck, &cdn, 2, 0).is_err());
            if let Some(wrong) = wrong {
                assert!(attempt(wrong, &cdn, 2, 0).is_err());
            }
            assert_eq!(std::fs::read(&path).unwrap(), first);
            assert_eq!(
                attempt(purpose, &cdn, 2, 0),
                Err("waiting for this lamp's rollout wave")
            );
            let saved: serde_json::Value =
                serde_json::from_slice(&std::fs::read(&path).unwrap()).unwrap();
            assert_eq!(saved["receipt"]["revision"], 2);
            assert_eq!(
                attempt(purpose, &github, 1, ALL),
                Err("rollout grant changed or went backwards")
            );
            assert!(attempt(purpose, &github, 2, ALL).is_err());
            attempt(purpose, &github, 3, ALL).unwrap();
            assert!(attempt(purpose, &cdn, 2, 0).is_err());
        }
    }

    /// #12192 c8054687844: lamp-update read the image's own name at its
    /// start, and setup named the lamp `lamp-abcd` after it. Without
    /// `--lamp`, its next round is admitted by the host's name now; with
    /// `--lamp` naming another lamp, it is still refused.
    #[test]
    fn a_lamp_named_after_the_updater_started_is_admitted_at_its_next_round() {
        struct Feed(Vec<u8>);
        impl crate::fetch::Channel for Feed {
            fn fetch(
                &mut self,
                _: &str,
                _: u64,
                out: &mut dyn std::io::Write,
            ) -> Result<u64, crate::fetch::Fetch> {
                out.write_all(&self.0).unwrap();
                Ok(self.0.len() as u64)
            }
        }
        let key = Ed25519KeyPair::generate_pkcs8(&SystemRandom::new()).unwrap();
        let key = Ed25519KeyPair::from_pkcs8(key.as_ref()).unwrap();
        let public: [u8; 32] = key.public_key().as_ref().try_into().unwrap();
        let github = release(&key, "origin.test");
        let now = crate::records::unix_ms() / 1000;
        let grant = Grant {
            channel: "lamp-voice".into(),
            sequence: 23456,
            github_envelope_sha256: manifest::sha256_hex(&github),
            cdn_envelope_sha256: manifest::sha256_hex(&github),
            revision: 1,
            not_before: now - 1,
            expires_at: now + 3600,
            share_bps: ALL,
            audience: Audience::Stable,
            gate_ids: vec![],
        };
        let payload = serde_json::to_vec(&grant).unwrap();
        let msg = [FORMAT.as_bytes(), b"\0", &payload].concat();
        let signed = serde_json::to_vec(&Envelope {
            format: FORMAT.into(),
            key: manifest::fingerprint(&public),
            authorization: STANDARD.encode(payload),
            signature: STANDARD.encode(key.sign(&msg)),
        })
        .unwrap();
        // (the host's name now, the name it started with, read from the
        // host, what it says)
        for (host, started, from_host, said) in [
            ("lamp-abcd", "lamp", true, None),
            (
                "lamp-abcd",
                "lamp",
                false,
                Some("unverified rollout identity"),
            ),
            (
                "lamp-abcd",
                "lamp-dcba",
                false,
                Some("unverified rollout identity"),
            ),
            ("lamp-abcd", "lamp-abcd", false, None),
            // Still `lamp-` and four lowercase hex: a host not yet named is refused.
            ("lamp", "lamp", true, Some("unverified rollout identity")),
        ] {
            let dir = tempfile::tempdir().unwrap();
            std::fs::create_dir(dir.path().join("etc")).unwrap();
            // The name setup gave the lamp after lamp-update started.
            std::fs::write(dir.path().join("etc/hostname"), format!("{host}\n")).unwrap();
            let config = crate::round::Config {
                root: dir.path().to_owned(),
                units: "/etc/systemd/system/".into(),
                records: "/var/lib/lampos-update/".into(),
                channel: "lamp-voice".into(),
                channel_url: "https://channel.test/".into(),
                key: public,
                lamp: started.into(),
                lamp_from_host: from_host,
                apply: true,
                quiet_wait: std::time::Duration::ZERO,
                watch: std::time::Duration::ZERO,
                keep_free: 0,
                self_switch: true,
                running: None,
                updater: manifest::UPDATER,
                models: false,
                models_file: false,
                settings: false,
                product_settings: false,
                image: false,
                first_update: false,
                auto_update: false,
                writer_from: None,
            };
            let got = authorize_for(
                &config,
                dir.path(),
                &mut Feed(signed.clone()),
                &github,
                Purpose::StableSwitch,
            );
            assert_eq!(
                got.err(),
                said,
                "{host}, started as {started}, from host {from_host}"
            );
        }
    }

    #[test]
    fn both_mirrors_have_one_bucket_and_only_new_signed_grants_can_widen() {
        let key = Ed25519KeyPair::generate_pkcs8(&SystemRandom::new()).unwrap();
        let key = Ed25519KeyPair::from_pkcs8(key.as_ref()).unwrap();
        let public: [u8; 32] = key.public_key().as_ref().try_into().unwrap();
        let release = |host: &str| release(&key, host);
        let github = release("origin.test");
        let cdn = release("cdn.test");
        let (valid, _) = manifest::open_as(&github, &public, LEVEL).unwrap();
        for name in [
            "pai-update",
            "pai-update-back",
            "pai-update-apply",
            "pai-update-writer",
        ] {
            let mut bad = valid.clone();
            let mut fake = bad.files[0].clone();
            fake.name = name.into();
            bad.files.push(fake);
            assert!(manifest::seal(&serde_json::to_vec(&bad).unwrap(), &key).is_err());
            assert!(!manifest::is_binary_name(name));
            for suffix in [".service", ".timer", ".socket", "@.service", ".path"] {
                let mut bad = valid.clone();
                bad.units.push(manifest::Unit {
                    lamp: manifest::PRODUCT_LAMP.into(),
                    unit: format!("{name}{suffix}"),
                    sha256: manifest::sha256_hex(b"a"),
                    size: 1,
                });
                let err = manifest::parse(&serde_json::to_vec(&bad).unwrap()).unwrap_err();
                assert!(err.0.contains("reserved updater"));
            }
        }
        for level in 5..LEVEL {
            let manifest::Opened::TooOld(old) =
                manifest::open_or_too_old(&github, &public, level).unwrap()
            else {
                panic!("product reached old reader")
            };
            assert_eq!(old.carried.unwrap().name, "lamp-update");
        }
        let mut grant = Grant {
            channel: "lamp-voice".into(),
            sequence: 23456,
            github_envelope_sha256: manifest::sha256_hex(&github),
            cdn_envelope_sha256: manifest::sha256_hex(&cdn),
            revision: 1,
            not_before: 100,
            expires_at: 200,
            share_bps: FIRST_WAVE,
            audience: Audience::Stable,
            gate_ids: vec![],
        };
        let sign = |g: &Grant| {
            let payload = serde_json::to_vec(g).unwrap();
            let message = [FORMAT.as_bytes(), b"\0", &payload].concat();
            serde_json::to_vec(&Envelope {
                format: FORMAT.into(),
                key: manifest::fingerprint(&public),
                authorization: STANDARD.encode(payload),
                signature: STANDARD.encode(key.sign(&message)),
            })
            .unwrap()
        };
        let first = sign(&grant);
        let check = |env: &[u8], grant: &[u8], id: &str, now, old: Option<&Receipt>| {
            admit(env, grant, &public, "lamp-voice", id, now, old)
        };
        let host = "lamp-7071";
        let a = check(&github, &first, host, 100, None).unwrap();
        assert_eq!(a, check(&cdn, &first, host, 199, Some(&a.receipt)).unwrap());
        assert!(check(&github, &first, host, 99, None).is_err());
        assert!(check(&github, &first, host, 200, None).is_err());
        assert!(check(&release("unknown.test"), &first, host, 100, None).is_err());
        assert!(check(&github, &github, host, 100, None).is_err());
        let mut tampered = first.clone();
        let ix = tampered.len() - 10;
        tampered[ix] ^= 1;
        assert!(check(&github, &tampered, host, 100, None).is_err());
        // Any share from 0 to 10000 is a wave, so the steps can be 5%, 30% and
        // 75% (the product owner, #12192); above 10000 is no grant at all.
        for share in [500, 3000, 7500] {
            grant.share_bps = share;
            let step = check(&github, &sign(&grant), host, 100, None).unwrap();
            assert_eq!(
                step.allowed,
                member(host, &grant.github_envelope_sha256, share)
            );
        }
        grant.share_bps = ALL + 1;
        assert_eq!(
            check(&github, &sign(&grant), host, 100, None).unwrap_err(),
            NOT_THIS
        );
        grant.share_bps = 0;
        grant.revision = 2;
        let pause = check(&cdn, &sign(&grant), host, 100, Some(&a.receipt)).unwrap();
        assert!(!pause.allowed);
        assert!(check(&github, &first, host, 100, Some(&pause.receipt)).is_err());
        grant.share_bps = ALL;
        assert!(check(&github, &sign(&grant), host, 100, Some(&pause.receipt)).is_err());
        grant.revision = 3;
        assert!(
            check(&github, &sign(&grant), host, 100, Some(&pause.receipt))
                .unwrap()
                .allowed
        );
        assert!(
            check(&github, &sign(&grant), host, 100, None)
                .unwrap()
                .gate()
                .is_err()
        );
        grant.audience = Audience::Gate;
        grant
            .gate_ids
            .push(manifest::sha256_hex(format!("{FORMAT}\0{host}").as_bytes()));
        assert!(
            check(&github, &sign(&grant), host, 100, None)
                .unwrap()
                .allowed
        );
        assert!(
            check(&github, &sign(&grant), host, 100, None)
                .unwrap()
                .gate()
                .is_ok()
        );
        grant.share_bps = 0;
        assert!(
            check(&github, &sign(&grant), host, 100, None)
                .unwrap()
                .gate()
                .is_err()
        );
        assert!(check(&github, &sign(&grant), "lamp-abcd", 100, None).is_err());
    }

    #[test]
    fn initial_wave_is_near_a_tenth_of_the_lamp_id_space() {
        let digest = "ab".repeat(32);
        let selected = (0..=u16::MAX)
            .filter(|id| member(&format!("lamp-{id:04x}"), &digest, FIRST_WAVE))
            .count();
        assert!((6200..6900).contains(&selected));
    }

    // A wave only grows: each lamp a share takes, every larger share takes too,
    // so a lamp that moved at 5% is still inside at 30%, 75% and 100%.
    #[test]
    fn a_larger_share_keeps_every_lamp_a_smaller_one_took() {
        let digest = "ab".repeat(32);
        let shares = [0, 1, 500, FIRST_WAVE, 3000, 7500, ALL];
        for id in (0..=u16::MAX).step_by(7) {
            let host = format!("lamp-{id:04x}");
            let taken: Vec<bool> = shares.iter().map(|&s| member(&host, &digest, s)).collect();
            assert!(taken.windows(2).all(|w| !w[0] || w[1]), "{host}");
            assert!(!taken[0] && taken[shares.len() - 1], "{host}");
        }
        let five = (0..=u16::MAX)
            .filter(|id| member(&format!("lamp-{id:04x}"), &digest, 500))
            .count();
        assert!((2900..3700).contains(&five), "{five}");
    }

    // OpenSSL reference vectors from Pipeline, #11017. No private key.
    #[test]
    fn the_publisher_and_both_mirrors_agree() {
        let f: serde_json::Value =
            serde_json::from_slice(include_bytes!("../tests/fixtures/rollout-21435.json")).unwrap();
        let key = manifest::read_public_key(f["test_public"].as_str().unwrap()).unwrap();
        let lease = Lease {
            key: &key,
            identity: "lamp-7071",
            channel: "lamp-voice",
            sequence: 21435,
            hash: &"ab".repeat(32),
        };
        let cdn = Lease {
            hash: &"cd".repeat(32),
            ..lease
        };
        let vector = |name: &str| serde_json::to_vec(&f[name]).unwrap();
        let mut prior = None;
        for stage in ["gate", "stable", "pause", "widen"] {
            let bytes = vector(stage);
            let auth = lease.verify(&bytes, 1800000001, prior.as_ref()).unwrap();
            assert_eq!(
                auth,
                cdn.verify(&bytes, 1800000001, prior.as_ref()).unwrap()
            );
            if stage != "stable" {
                assert_eq!(auth.allowed, stage != "pause");
            }
            prior = Some(auth.receipt);
        }
        assert!(
            lease
                .verify(&vector("pause"), 1800000001, prior.as_ref())
                .is_err()
        );
    }
}
