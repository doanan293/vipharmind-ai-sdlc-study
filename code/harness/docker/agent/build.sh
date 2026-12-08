#!/usr/bin/env bash
# Build the B3 agent image (default tag b3-agent:1) from the host's pinned CLIs.
#   code/harness/docker/agent/build.sh [tag]
# Refuses to build when a host CLI is not the pinned version: the image must hold exactly the
# binaries the study pins. The staged copies (about 1.2 GB) are removed afterwards.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tag=${1:-b3-agent:1}

CLAUDE_VERSION=2.1.332
AGY_VERSION=1.5.18
CODEX_VERSION=0.172.0
UV_VERSION=0.12.13

check() {  # name, wanted version, actual --version output
  case "$3" in *"$2"*) ;; *) echo "host $1 is '$3', pinned $2: not building" >&2; exit 1 ;; esac
}
check claude "$CLAUDE_VERSION" "$(claude --version)"
check agy "$AGY_VERSION" "$(agy --version)"
check codex "$CODEX_VERSION" "$(codex --version)"
check uv "$UV_VERSION" "$(uv --version)"

ctx=$(mktemp -d "${TMPDIR:-/tmp}/b3-agent-ctx.XXXXXX")
trap 'rm -rf "$ctx"' EXIT
mkdir -p "$ctx/bin"
cp "$here/Dockerfile" "$ctx/"
cp -L "$(command -v claude)" "$ctx/bin/claude"
cp -L "$(command -v agy)" "$ctx/bin/agy"
cp -L "$(command -v uv)" "$ctx/bin/uv"
cp -L "$(command -v uvx)" "$ctx/bin/uvx"
codex_root=$(dirname "$(dirname "$(readlink -f "$(command -v codex)")")")
cp -rL "$codex_root" "$ctx/codex"

docker build -t "$tag" \
  --build-arg B3_IMAGE_VERSIONS="claude=$CLAUDE_VERSION agy=$AGY_VERSION codex=$CODEX_VERSION uv=$UV_VERSION" \
  "$ctx"
docker image ls "$tag"
