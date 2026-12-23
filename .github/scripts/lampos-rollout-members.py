"""Which lamps a stable rollout share takes, as the lamp's updater decides it.

A stable grant names no lamps: a lamp takes it when the hash of its own
hostname and the release envelope's sha256 falls under the share
(`os/crates/update/src/rollout.rs` `member`). Once the envelope is signed the
set is fixed, so it can be known before the grant is published.

Hostnames are read from standard input, one per line (`lamp-xxxx`), and the
members are printed, then their count. Nothing is fetched, kept or sent: the
list of lamps stays on the machine that runs this.

    python3 -IB .github/scripts/lampos-rollout-members.py \
        --envelope-sha256 <github_envelope_sha256> [--share-bps 1000] < hosts.txt
"""
import argparse
import hashlib
import re
import sys

FORMAT = "lampos-rollout/1"
FIRST_WAVE = 1000
ALL = 10000


def member(host, envelope_sha256, share_bps):
    """`rollout.rs` `member`: each field length-prefixed (u64, big-endian),
    then the first 8 bytes of the sha256 against the share."""
    if not re.fullmatch(r"lamp-[0-9a-f]{4}", host):
        raise ValueError(f"not a lamp hostname: {host!r}")
    if not re.fullmatch(r"[0-9a-f]{64}", envelope_sha256):
        raise ValueError("the envelope's sha256 is 64 lowercase hex")
    if type(share_bps) is not int or not 0 <= share_bps <= ALL:
        raise ValueError("a stable grant's share is 0 to 10000")
    digest = hashlib.sha256()
    for field in (FORMAT, envelope_sha256, host):
        data = field.encode("ascii")
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    first = int.from_bytes(digest.digest()[:8], "big")
    return first * ALL < share_bps << 64


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--envelope-sha256", required=True,
                        help="the grant's github_envelope_sha256 for the release")
    parser.add_argument("--share-bps", type=int, default=FIRST_WAVE)
    args = parser.parse_args(argv)
    member("lamp-0000", args.envelope_sha256, args.share_bps)  # the arguments, once
    hosts = [line.strip() for line in sys.stdin if line.strip()]
    if len(set(hosts)) != len(hosts):
        raise SystemExit("a hostname is listed twice")
    # The updater takes a grant only on a lamp named `lamp-` and four lowercase
    # hex digits (`rollout.rs` `authorize_for`): any other line can take no
    # wave, so it is counted, not a stop.
    lamps = [h for h in hosts if re.fullmatch(r"lamp-[0-9a-f]{4}", h)]
    members = [h for h in lamps if member(h, args.envelope_sha256, args.share_bps)]
    for host in members:
        print(host)
    refused = len(hosts) - len(lamps)
    print(f"{len(members)} of {len(hosts)}" + (f" ({refused} refused: not lamp-xxxx)" if refused else ""),
          file=sys.stderr)


if __name__ == "__main__":
    main()
