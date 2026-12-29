#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
output=${1:-"$root/local_assets/releases"}
version=$(<"$root/VERSION")
name=dimensions-recompiled-launcher

if [[ ! $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  printf 'Invalid RPM version in VERSION: %s\n' "$version" >&2
  exit 1
fi

build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT
source_dir="$build/$name-$version"
mkdir -p -- "$source_dir" "$build/SOURCES" "$output"

# Select tracked build inputs. The user's dumps, mods and build outputs never
# enter the source archive, even when the builder runs in a populated checkout.
while IFS= read -r -d '' path; do
  case "$path" in
    Jogar-Fedora|LICENSE|README.md|rexlego/CMakeLists.txt|rexlego/*.toml|rexlego/*.toml.example|\
    rexlego/src/*.cpp|rexlego/src/*.h|rexlego/res/*.rc|\
    DimensionsModManager-CLI/*.cs|DimensionsModManager-CLI/*.csproj|DimensionsModManager-CLI/*.patch|\
    rexlego-installer/StfsPackage.cs|rexlego-installer/Xex2Info.cs|rexlego-installer/KnownGame.cs|\
    tools/launcher*.py|tools/fedora_toypad*.py|tools/ptbr_*.py|tools/ptbr_ui.json|tools/toypad_icon_import.py|\
    tools/rexglue-*.patch|tools/apply-rexglue-vulkan-patch.sh|\
    tools/tu23-import/Program.cs|tools/tu23-import/Tu23Import.csproj)
      if [[ ! -f "$root/$path" || -L "$root/$path" ]]; then
        printf 'Expected a tracked regular file: %s\n' "$path" >&2
        exit 1
      fi
      install -D -p -m "$([[ -x "$root/$path" ]] && printf 755 || printf 644)" \
        "$root/$path" "$source_dir/$path"
      ;;
  esac
done < <(git -C "$root" ls-files -z)

test -x "$source_dir/Jogar-Fedora"
install -m 644 "$root/tools/fedora-rpm/dimensions-recompiled.desktop" "$source_dir/"
tar -czf "$build/SOURCES/$name-$version.tar.gz" -C "$build" "$name-$version"
rpmbuild -bb --define "_tmppath $build" --define "_topdir $build" --define "launcher_version $version" \
  "$root/tools/fedora-rpm/dimensions-recompiled-launcher.spec"

for package in "$build"/RPMS/x86_64/"$name"-*.rpm; do
  install -m 644 -- "$package" "$output/"
  printf '%s\n' "$output/${package##*/}"
done
