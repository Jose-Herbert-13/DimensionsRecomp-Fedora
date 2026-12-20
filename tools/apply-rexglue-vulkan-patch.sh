#!/usr/bin/env bash
set -euo pipefail

tool_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
sdk_dir=${1:-"$tool_dir/../rexglue-sdk"}

if [[ ! -f "$sdk_dir/src/graphics/vulkan/pipeline_cache.cpp" ]]; then
  printf 'Initialize the pinned ReXGlue checkout first: %s\n' "$sdk_dir" >&2
  exit 1
fi

for patch_name in rexglue-vulkan.patch rexglue-linux-toypad.patch rexglue-codegen-registration.patch \
                  rexglue-linux-shm.patch rexglue-vulkan-render-correctness.patch \
                  rexglue-vulkan-addressing.patch rexglue-vulkan-texture-exponent.patch \
                  rexglue-vulkan-present-sync.patch rexglue-vulkan-present-pipeline.patch \
                  rexglue-vulkan-resolve-barrier.patch rexglue-vulkan-occlusion.patch \
                  rexglue-vulkan-memexport-rendering.patch rexglue-vulkan-readback-lifetime.patch \
                  rexglue-vulkan-memexport-streams.patch rexglue-geometry-cache-invalidation.patch \
                  rexglue-sdl-audio-endpoint.patch rexglue-file-read-position.patch \
                  rexglue-vfs-read-completion.patch rexglue-runtime-transition-safety.patch \
                  rexglue-scatter-read-completion.patch rexglue-archive-read-diagnostics.patch \
                  rexglue-posix-wait-deadline.patch rexglue-posix-alertable-poll.patch \
                  rexglue-vulkan-storage-version.patch rexglue-vulkan-fence-diagnostics.patch \
                  rexglue-vulkan-progress-watchdog.patch rexglue-linux-frame-pacing.patch \
                  rexglue-vulkan-async-pipeline.patch \
                  rexglue-toypad-overlay.patch; do
  patch_file="$tool_dir/$patch_name"
  if git -C "$sdk_dir" apply --reverse --check "$patch_file" 2>/dev/null; then
    printf '%s is already applied.\n' "$patch_name"
  else
    git -C "$sdk_dir" apply --check "$patch_file"
    git -C "$sdk_dir" apply "$patch_file"
    printf 'Applied %s.\n' "$patch_name"
  fi
done
