#!/bin/bash
set -euo pipefail
version=$(dpkg-parsechangelog -SVersion)
base=apachestats-${version%-*}
out=$PWD/build/obs
mkdir -p "$out"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git archive --prefix="$base/" HEAD README.md test.py web apachestats-log |gzip -n >"$tmp/apachestats_${version%-*}.orig.tar.gz"
git archive --prefix="$base/" HEAD debian |tar xf - -C "$tmp"
tar xf "$tmp"/*.orig.tar.gz -C "$tmp"
(cd "$tmp" && dpkg-source -b "$base")
cp "$tmp"/*.dsc "$tmp"/*.tar.* "$out/"
