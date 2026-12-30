#!/bin/bash
# Run as the user owning the old state after disabling the cron job.
set -euo pipefail
src=${1:-"$HOME/scm/apachestats/state"}
cd "$src"
test -s apache-v2.rrd
exec 8>>lock
flock -w 30 8
files=(*.rrd)
for name in previous.json counters.json; do
    if [[ -f $name ]]; then files+=("$name"); fi
done
for name in "${files[@]}"; do
    [[ -f $name && ! -L $name ]]
    if [[ $name == *.rrd ]]; then rrdtool info "./$name" >/dev/null; fi
done
sudo -v
sudo systemctl stop apachestats.timer
trap 'sudo systemctl start apachestats.timer' EXIT
sudo systemctl stop apachestats.service
base=/var/lib/apachestats
backup=$base/state.before-import
sudo test ! -e "$backup" || { echo "Backup exists, stopping."; exit 1; }
stage=$(sudo -u apachestats mktemp -d "$base/import.XXXXXX")
tar -cf - -- "${files[@]}" | sudo -u apachestats tar --no-same-owner -xf - -C "$stage"
sudo mv "$base/state" "$backup"
sudo mv "$stage" "$base/state" || { sudo mv "$backup" "$base/state"; exit 1; }
sudo systemctl start apachestats.service
echo "Imported into $base/state. Original data retained. Backup: $backup"
