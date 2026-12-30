#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
src=$PWD
sha256sum -c SHA256SUMS
api=https://api.opensuse.org
project=home:poeml
package=apachestats
obs() { osc -A "$api" "$@"; }
packages=$(obs ls "$project")
work=$(mktemp -d)
echo "Temporary OBS checkout: $work"
cd "$work"
if ! grep -Fxq "$package" <<<"$packages"; then
    cat >meta.xml <<XML
<package name="$package" project="$project">
  <title>Apache mod_status visualizer</title>
  <description>Local historical Apache monitoring using Python 3 and RRDtool.</description>
</package>
XML
    obs meta pkg "$project" "$package" -F meta.xml
fi
obs checkout "$project" "$package"
cd "$project/$package"
if [[ -n $(find . -mindepth 1 -maxdepth 1 ! -name .osc -print -quit) ]]; then
    echo "Remote package already contains sources. No overwrite." >&2
    exit 1
fi
cp "$src"/*.dsc "$src"/*.orig.tar.gz "$src"/*.debian.tar.xz .
obs add ./*.dsc ./*.orig.tar.gz ./*.debian.tar.xz
obs commit -m 'Package apachestats 2.0 alpha 2 for Debian with systemd timer'
obs results
