#!/bin/bash
# On a lamp, as root: read-only check, then power off only if everything is ok.
bash /tmp/lamp-check.sh
bad=""
# The installed names: the renamed build's when pai.target is a unit file, the
# updater's own test (a legacy release refuses to install beside one, while a
# returned lamp can keep /opt/pai); else today's stable build's. The updater
# keeps its names on both. The speaker's unit is
# whichever this lamp has: an earlier factory image keeps lamp-cmedia-speaker.
if [ -f /etc/systemd/system/pai.target ] && [ ! -L /etc/systemd/system/pai.target ]; then P=pai; ETC=/etc/pai; SETUP_DONE=/var/lib/pai-setup/done
else P=lamp; ETC=/etc/lampOS; SETUP_DONE=/var/lib/lampos-setup/done; fi
SPK=$P-cmedia-speaker; systemctl cat $SPK >/dev/null 2>&1 || SPK=lamp-cmedia-speaker
for id in 01da:5875 0d8c:0014 1a86:55d3 4c4a:4155; do lsusb | grep -q $id || bad="$bad missing-$id"; done
grep -q "^PASS" /var/lib/lamp-test/factory-run.status 2>/dev/null || bad="$bad factory-not-passed"
test -e $SETUP_DONE && bad="$bad still-set-up"
grep -qs "sset Speaker" /etc/systemd/system/$SPK.service.d/*.conf || bad="$bad no-speaker-level"
grep -qs "device_cmedia ] && exit 0" /etc/systemd/system/$SPK.service.d/*.conf || bad="$bad no-boot-wait"
if [ -z "$bad" ]; then echo "VERDICT: all ok (left on)"; else echo "VERDICT: NOT ok:$bad"; fi
