//! The fixed name `update/status` says for why a round or the automatic
//! migration stopped (`pai_msgs::UpdateResult::detail`). The reason's own
//! text stays in the journal: it may name paths. Each name is read off that
//! text, so a changed journal line needs its row here changed with it; a
//! line with no row is `other`. What each name means: `docs/updates.md`,
//! "Why a round was refused".

use crate::round::Outcome;

/// A name, and the parts of a journal line that mean it. The first row
/// that matches wins.
const NAMES: &[(&str, &[&str])] = &[
    // Starting the job: the message carries the whole command, so it is
    // read before any other row.
    ("job_start", &["systemd-run"]),
    (
        "local_override",
        &["has a local override", "unverified override"],
    ),
    (
        "needs_migration",
        &[
            "requires the migration job",
            "requires the reviewed manual job",
        ],
    ),
    ("updater_too_old", &[" needs updater "]),
    ("hat_unsure", &["cannot tell a HAT v1 board from a v2"]),
    ("hatv2_hold", &["HAT v2"]),
    ("rollout_no_grant", &["waiting for a signed rollout grant"]),
    ("rollout_wave", &["waiting for this lamp's rollout wave"]),
    (
        "rollout_grant_invalid",
        &[
            "invalid rollout envelope",
            "wrong rollout format",
            "invalid authorization",
            "invalid signature encoding",
            "invalid rollout signature",
            "invalid rollout grant",
            "invalid rollout identity or grant length",
            "invalid rollout audience",
            "invalid gate list",
            "went backwards",
        ],
    ),
    ("rollout_identity", &["lamp identity", "rollout identity"]),
    (
        "rollout_record",
        &["rollout record", "invalid receipt", "rollout receipt"],
    ),
    (
        "rollout_refused",
        &["rollout", "gate grant", "outside gate"],
    ),
    (
        "feed_unreachable",
        &[
            "cannot read automatic migration feed",
            "cannot read pinned release",
            "the channel cannot be reached",
        ],
    ),
    ("file_missing", &["the channel has no such file"]),
    ("checksum_mismatch", &["does not match its SHA-256"]),
    (
        "release_policy",
        &[
            "staged release",
            "initial signed share",
            "reserved updater identity",
            "mixed product names",
        ],
    ),
    ("feed_unapproved", &["unapproved automatic migration feed"]),
    (
        "manifest_rejected",
        &[
            "signed with key",
            "signature",
            "invalid rename envelope",
            "is not an envelope",
        ],
    ),
    (
        "wrong_channel",
        &["the build is of channel", "requires stable feed"],
    ),
    ("older_build", &["is older than build"]),
    ("build_put_back", &["was put back on this lamp"]),
    ("retry_spent", &["has spent its startup retry"]),
    ("own_switch_unconfirmed", &["lamp-update's own switch"]),
    (
        "migration_held",
        &["migration held for review", "migration held"],
    ),
    ("migration_running", &["migration job in progress"]),
    ("migration_fenced", &["product migration still fenced"]),
    (
        "product_layout",
        &[
            "cannot inspect product layout",
            "ambiguous product targets",
            "a legacy release cannot replace",
        ],
    ),
    ("head_pins", &["head pins", "head touch"]),
    ("settings_writer", &["settings writer"]),
    ("unit_start_mismatch", &["does not start"]),
    ("disk_full", &["MB free", "3 GB free"]),
    ("skills_incompatible", &["would not load these skills"]),
    ("unit_failed", &["failed, restarting or held"]),
    ("target_inactive", &["target not active"]),
    ("unit_result", &["unsuccessful result"]),
    ("unit_not_ready", &["activation unit not ready"]),
    ("unit_restarted", &["restart count not zero"]),
    ("unit_skipped", &["unexpected condition skip"]),
    ("unit_no_process", &["no live process"]),
    ("lamp_part_missing", &["missing lamp part"]),
    ("part_unwell", &["healthy restored parts"]),
    ("auto_update_off", &["Auto update is off"]),
    ("setup_walk", &["the setup walk is under way"]),
    ("reset_hold", &["a reset of the lamp", "the lamp booted"]),
    ("no_quiet_moment", &["no quiet moment"]),
    (
        "updater_busy",
        &[
            "another lamp-update is at work",
            "updater busy",
            "busy updater",
            "busy after 21233",
        ],
    ),
    (
        "migration_unavailable",
        &["automatic migration unavailable"],
    ),
    (
        "migration_blocked",
        &["pending updater or previous migration"],
    ),
    (
        "target_state",
        &[
            "need active legacy target",
            "expected only the legacy target active",
            "missing activation state",
            "unsettled activation state",
        ],
    ),
    (
        "activation_receipt",
        &["activation receipt contains", "unexpected activation name"],
    ),
    (
        "dormant_unit",
        &[
            "cannot secure dormant unit",
            "dormant unit unexpectedly",
            "dormant member",
        ],
    ),
    ("unit_not_started", &["required unit did not start"]),
    (
        "runtime_path",
        &["unverified product runtime path", "cannot prepare /run/"],
    ),
    (
        "unreviewed_baseline",
        &["unreviewed migration baseline", "no installed product"],
    ),
    (
        "activation_without_unit",
        &["activation link without installed unit"],
    ),
    (
        "unit_inventory",
        &[
            "unverified product unit inventory",
            "missing or unsafe installed unit",
        ],
    ),
    ("unknown_activation", &["unknown product activation"]),
    ("model_inventory", &["model inventory differs"]),
    ("sysstat_condition", &["legacy sysstat"]),
    (
        "unit_overrides",
        &["missing, changed or stale unit", "unknown overrides"],
    ),
    (
        "units_changed",
        &[
            "installed unit",
            "installed activation changed",
            "cannot encode original units",
            "pre-publication inventory",
        ],
    ),
    (
        "agent_entry",
        &["agent entry point", "agent destination", "entry point: "],
    ),
    (
        "harness_unit",
        &["Harness at boot", "Harness user unit", "Harness launcher"],
    ),
    ("robot_profile", &["robot profile"]),
    (
        "control_settings",
        &["control setting", "control change in progress"],
    ),
    ("developer_access", &["developer access"]),
    ("lamp_body_v2", &["lamp body v2"]),
    ("setting_path", &["unsafe setting path", "occupied setting"]),
    (
        "settings_unverified",
        &[
            "unverified migration setting",
            "product settings",
            "candidate settings",
            "changed setting",
        ],
    ),
    ("sdk_contents", &["unexpected migration SDK contents"]),
    ("late_install", &["generated installation during return"]),
    ("systemctl_query", &["systemctl query failed"]),
    (
        "unit_snapshot",
        &[
            "missing product identity",
            "unknown, duplicate or unloaded unit",
            "missing product state",
            "unknown activation state",
            "missing original unit",
            "missing wanted unit",
            "missing state",
            "ambiguous unit identity",
        ],
    ),
    (
        "observation_incomplete",
        &["incomplete product observation"],
    ),
    (
        "gateway_unit",
        &["gateway variant", "selected gateway", "gateway absent"],
    ),
    ("unit_not_loaded", &["not loaded"]),
    (
        "product_files",
        &[
            "setup marker missing",
            "invalid robot files",
            "missing robot files",
            "expected a lamp",
        ],
    ),
    (
        "executable_wrong",
        &["wrong or vanished executable", "missing product link"],
    ),
    ("bridge_inconsistent", &["bridge inconsistent"]),
    (
        "health_missing",
        &["no fresh product health", "bus unavailable"],
    ),
    (
        "health_invalid",
        &[
            "invalid health report",
            "ambiguous health part",
            "invalid product health",
        ],
    ),
    ("health_degraded", &["previously healthy diagnostic"]),
    (
        "ask_unsaved",
        &["cannot encode Update now", "cannot save Update now"],
    ),
    ("recovery_not_ready", &["independent recovery is not ready"]),
    (
        "stepup_inputs",
        &[
            "21233 envelope",
            "21233 signature",
            "21233 release or installer",
            "cannot stage 21233",
        ],
    ),
    (
        "stepup_intent",
        &["cannot save step-up intent", "cannot encode step-up source"],
    ),
    (
        "stepup_previous",
        &[
            "previous product",
            "21233 rollback receipt",
            "not an eligible source",
            "product journal before 21233",
        ],
    ),
    (
        "stepup_not_settled",
        &["switch did not settle", "transaction has not settled"],
    ),
    ("stepup_receipt", &["receipt missing after switch"]),
    ("rename_changed", &["rename changed"]),
    (
        "recovery_pending",
        &["recovery", "product journal", "step-up intent"],
    ),
    ("stepup_refused", &["21233 previously refused"]),
    ("stepup_failed", &["21233", "step-up"]),
    (
        "updater_not_confirmed",
        &["non-refused bridge", "confirmed newer updater"],
    ),
    ("updater_not_current", &["run the confirmed updater"]),
    ("not_rename_build", &["not a rename candidate"]),
    ("unsupported_product", &["unsupported product receipt"]),
    (
        "product_missing",
        &["missing product", "missing installed build"],
    ),
    (
        "legacy_not_set_up",
        &["need a settled old product", "set-up legacy product"],
    ),
    ("image_journal_layout", &["unexpected image journal layout"]),
];

/// The name for the reason `why`.
fn name(why: &str) -> &'static str {
    NAMES
        .iter()
        .find(|(_, parts)| parts.iter().any(|part| why.contains(part)))
        .map_or("other", |(name, _)| name)
}

/// The name for a round's end; none for one that was not stopped.
pub(crate) fn detail(outcome: &Outcome) -> Option<&'static str> {
    match outcome {
        Outcome::Refused(why) | Outcome::NotQuiet(why) => Some(name(why)),
        Outcome::WaitsForModels(_) => Some("models_off"),
        Outcome::Unreachable(_) => Some("feed_unreachable"),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_name_is_one_update_status_may_say() {
        let said: Vec<&str> = NAMES
            .iter()
            .map(|(name, _)| *name)
            .chain(["models_off", "other"])
            .collect();
        assert_eq!(said, pai_msgs::UpdateResult::DETAILS);
    }

    /// The sources of the checks a round or the automatic migration can
    /// still stop at once it says `switching`, and of the checks before it.
    const CHECKS: &[&str] = &[
        include_str!("rollout.rs"),
        include_str!("legacy_21233.rs"),
        include_str!("migration/job/automatic.rs"),
        include_str!("migration/job/runtime.rs"),
        include_str!("migration/job/starts.rs"),
        include_str!("migration/host/mod.rs"),
        include_str!("migration/host/helpers.rs"),
        include_str!("migration/host/helpers/boot.rs"),
        include_str!("migration/host/settings.rs"),
        include_str!("migration/host/generated.rs"),
        include_str!("migration/host/sdk.rs"),
        include_str!("migration/host/late.rs"),
        include_str!("migration/host/health.rs"),
        include_str!("migration/catalog.rs"),
    ];

    /// What an error's fixed text follows in the source.
    const BEFORE: &[&str] = &[
        "Err(",
        "ok_or(",
        "ok_or_else(||",
        "map_err(|_|",
        "errors.push(",
        "const BAD: &str =",
    ];

    /// The fixed texts of the errors `source` can end with, its tests left
    /// out. A text that is only placeholders is another error passed on.
    fn messages(source: &str) -> Vec<&str> {
        let source = source.split("#[cfg(test)]\nmod ").next().unwrap_or(source);
        BEFORE
            .iter()
            .flat_map(|before| source.split(before).skip(1))
            .filter_map(|rest| {
                let rest = rest.trim_start();
                let rest = rest.strip_prefix("format!(").unwrap_or(rest);
                let text = rest.trim_start().strip_prefix('"')?.split('"').next()?;
                text.split('{')
                    .enumerate()
                    .map(|(n, part)| match n {
                        0 => part,
                        _ => part.split_once('}').map_or("", |(_, after)| after),
                    })
                    .any(|part| part.contains(|c: char| c.is_ascii_alphabetic()))
                    .then_some(text)
            })
            .collect()
    }

    /// A new message in one of these checks needs a row in the table.
    #[test]
    fn every_fixed_message_of_the_checks_has_a_name() {
        let said: Vec<&str> = CHECKS.iter().flat_map(|source| messages(source)).collect();
        assert!(said.len() > 150, "read only {}", said.len());
        let unnamed: Vec<&str> = said
            .into_iter()
            .filter(|why| detail(&Outcome::Refused((*why).to_owned())) == Some("other"))
            .collect();
        assert!(unnamed.is_empty(), "no name for {unnamed:#?}");
    }

    /// Journal lines as the updater writes them.
    #[test]
    fn a_journal_line_gets_its_own_name_and_an_unknown_one_is_other() {
        for (line, want) in [
            (
                "HAT v2 reset kit present; rename held for its handoff",
                "hatv2_hold",
            ),
            ("HAT v2 board; rename held", "hatv2_hold"),
            (
                "cannot tell a HAT v1 board from a v2; rename held: the pin is busy",
                "hat_unsure",
            ),
            (
                "first product rename requires the migration job",
                "needs_migration",
            ),
            (
                "head touch mode has a local override in /etc/x; pair its units and pins before updating",
                "local_override",
            ),
            (
                "build 2 needs updater 19 or newer, and this is updater 18; waiting for a newer updater",
                "updater_too_old",
            ),
            (crate::rollout::NO_GRANT, "rollout_no_grant"),
            ("waiting for this lamp's rollout wave", "rollout_wave"),
            ("cannot read automatic migration feed", "feed_unreachable"),
            (crate::auto::OFF_WAITS, "auto_update_off"),
            (crate::walk::UNDER_WAY, "setup_walk"),
            ("the setup walk is under way", "setup_walk"),
            ("independent recovery is not ready: x", "recovery_not_ready"),
            ("unverified product runtime path", "runtime_path"),
            ("installed unit changed", "units_changed"),
            ("unverified agent entry point", "agent_entry"),
            ("invalid robot profile pair", "robot_profile"),
            (
                "unknown, duplicate or unloaded unit: a.service",
                "unit_snapshot",
            ),
            ("no fresh product health", "health_missing"),
            (
                "systemd-run --unit=x stable-migration-job: exit 1: rollout",
                "job_start",
            ),
            ("/home/somebody did something new", "other"),
        ] {
            assert_eq!(name(line), want, "{line}");
        }
    }
}
