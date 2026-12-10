#!/bin/sh
# Copyright (C) 2026 jkatz5671
# SPDX-License-Identifier: GPL-3.0-only
# Install Silkscreen Knockout into the KiCad user scripting-plugins directory.
# Usage: ./install.sh [kicad-version]   (default: 10.0)
set -eu

version="${1:-10.0}"
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
source_dir="$here/silkscreen-knockout"

if [ ! -f "$source_dir/__init__.py" ]; then
    echo "Cannot find silkscreen-knockout next to this script." >&2
    exit 1
fi

case "$(uname -s)" in
    Darwin)
        data_root="$HOME/Documents/KiCad"
        ;;
    Linux)
        data_root="${XDG_DATA_HOME:-$HOME/.local/share}/kicad"
        ;;
    *)
        echo "Unsupported platform. Copy silkscreen-knockout manually." >&2
        exit 1
        ;;
esac

plugins_dir="$data_root/$version/scripting/plugins"
target="$plugins_dir/silkscreen-knockout"

mkdir -p "$plugins_dir"
rm -rf "$target"
cp -R "$source_dir" "$target"

echo "Installed to $target"
echo "Restart KiCad, then use Tools > External Plugins > Silkscreen Knockout."
