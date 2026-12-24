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
    ("hatv2_hold", &["HAT v2"]),
    ("rollout_no_grant", &["waiting for a signed rollout grant"]),
    ("rollout_wave", &["waiting for this lamp's rollout wave"]),
    (
        "rollout_refused",
        &["rollout", "gate grant", "outside gate", "invalid gate list"],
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
        "manifest_rejected",
        &[
            "signed with key",
            "signature",
            "invalid rename envelope",
            "is not an envelope",
        ],
    ),
    ("wrong_channel", &["the build is of channel"]),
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
    (
        "part_unwell",
        &[
            "healthy restored parts",
            "failed, restarting or held",
            "target not active",
            "unsuccessful result",
            "activation unit not ready",
            "restart count not zero",
            "unexpected condition skip",
            "no live process",
            "missing lamp part",
        ],
    ),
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
    ("recovery_not_ready", &["independent recovery is not ready"]),
    (
        "recovery_pending",
        &["recovery", "product journal", "step-up intent"],
    ),
    ("stepup_refused", &["21233 previously refused"]),
    ("stepup_failed", &["21233", "step-up", "rename changed"]),
    ("updater_not_confirmed", &["non-refused bridge"]),
    ("updater_not_current", &["run the confirmed updater"]),
    ("not_rename_build", &["not a rename candidate"]),
    (
        "unsupported_product",
        &[
            "unsupported product receipt",
            "missing product",
            "need a settled old product",
            "unexpected image journal layout",
            "set-up legacy product",
            "missing installed build",
        ],
    ),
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

    /// Journal lines as the updater writes them.
    #[test]
    fn a_journal_line_gets_its_own_name_and_an_unknown_one_is_other() {
        for (line, want) in [
            (
                "HAT v2 reset kit present; rename held for its handoff",
                "hatv2_hold",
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
            ("/home/somebody did something new", "other"),
        ] {
            assert_eq!(name(line), want, "{line}");
        }
    }
}
