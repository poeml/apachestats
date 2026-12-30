#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
src=$PWD
sha256sum -c SHA256SUMS
obs() { osc -A https://api.opensuse.org "$@"; }
work=$(mktemp -d)
echo "Working copy: $work"
cd "$work"
obs checkout home:poeml apachestats
cd home:poeml/apachestats
md5sum -c - <<'SUM'
180a936d8c411da2c2c2c1a1af2f1e18  apachestats_2.0.0~alpha2-2.debian.tar.xz
c30444ffbd2252974aa3545530800771  apachestats_2.0.0~alpha2-2.dsc
381d2b117d542de99417e3fbb80cc85c  apachestats_2.0.0~alpha2.orig.tar.gz
SUM
test "$(find . -mindepth 1 -maxdepth 1 ! -name .osc -print | wc -l)" -eq 3
cp "$src"/*-3.dsc "$src"/*-3.debian.tar.xz .
obs add apachestats_2.0.0~alpha2-3.{dsc,debian.tar.xz}
obs rm apachestats_2.0.0~alpha2-2.{dsc,debian.tar.xz}
obs commit -m 'Provide optional loopback Apache site for apachestats (alpha2-3)'
obs results
