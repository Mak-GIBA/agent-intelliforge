#!/bin/sh
# Generated from tools/intelliforge/bootstrap; no Python or Node required to start.
set -eu
apply=0
dry=0
state=${INTELLIFORGE_STATE_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/agent-intelliforge}
ref=${INTELLIFORGE_BOOTSTRAP_REF:-}
expect=
all=0
only=0
for argument in "$@"; do
    if [ -n "$expect" ]; then
        case "$argument" in ''|--*) printf '%s\n' 'Missing bootstrap option value' >&2; exit 2;; esac
        case "$expect" in
            state) state=$argument;; ref) ref=$argument;;
            agent) case "$argument" in codex|claude|both) ;; *) printf '%s\n' 'Unknown agent' >&2; exit 2;; esac;;
            only)
                case "$argument" in *[!a-z,-]*|,*|*,|*,,*) printf '%s\n' 'Invalid kit selection' >&2; exit 2;; esac
                for id in $(printf '%s' "$argument" | tr ',' ' '); do
                    case "$id" in workgraph|ux-stack|repository-director|design-research|ecc|office|kotonoha) ;; *) printf '%s\n' 'Unknown/non-Plugin kit' >&2; exit 2;; esac
                done;;
        esac
        expect=
        continue
    fi
    case "$argument" in
        --apply) apply=1;;
        --dry-run) dry=1;;
        --state-dir) expect=state;;
        --marketplace-ref) expect=ref;;
        --all) all=1;;
        --only) only=1; expect=only;;
        --agent) expect=agent;;
        --with-mcp|--memory-project|--memory-dir) expect=value;;
        --json|--no-modify-path) ;;
        --help|-h) printf '%s\n' 'Usage: sh install_native.sh --agent codex|claude|both (--all | --only IDS) [--with-mcp IDS] [--apply]'; exit 0;;
        *) printf '%s\n' 'Unknown bootstrap option; use --help' >&2; exit 2;;
    esac
done
[ -z "$expect" ] || { printf '%s\n' 'Missing bootstrap option value' >&2; exit 2; }
[ "$apply$dry" != 11 ] || { printf '%s\n' '--apply and --dry-run are exclusive' >&2; exit 2; }
if [ "$apply" = 0 ]; then
    printf '%s\n' 'PREVIEW: Git is required; missing uv/Python 3.12/Node.js 24/selected host CLIs are prepared in the user directory.'
    printf '%s\n' 'Then: prepare selected kits, register through official host CLIs, diagnose. No OS packages, login or OAuth.'
    printf '%s\n' 'Use --all or --only and --apply to install. No downloads or settings changed.'
    exit 0
fi
[ "$all$only" = 10 ] || [ "$all$only" = 01 ] || { printf '%s\n' 'Choose exactly one of --all or --only' >&2; exit 2; }
command -v git >/dev/null 2>&1 || { printf '%s\n' 'Git is required: https://git-scm.com/install/ (no changes made)' >&2; exit 2; }
system=$(uname -s)
architecture=$(uname -m)
if [ "$system" = Darwin ] && [ "$(command -v git)" = /usr/bin/git ] && ! xcode-select -p >/dev/null 2>&1; then
    printf '%s\n' 'Git needs Command Line Tools: https://git-scm.com/install/mac (no changes made)' >&2; exit 2
fi
git --version >/dev/null 2>&1 || { printf '%s\n' 'Git is unavailable: https://git-scm.com/install/' >&2; exit 2; }
case "$system-$architecture" in
    Linux-x86_64) url=https://github.com/astral-sh/uv/releases/download/0.13.1/uv-x86_64-unknown-linux-gnu.tar.gz; digest=eadd9d27c134ab5ac1ffd4473b97a741407f3ea238288f03121fc4deddf90220;;
    Darwin-x86_64) url=https://github.com/astral-sh/uv/releases/download/0.13.1/uv-x86_64-apple-darwin.tar.gz; digest=bb7b805bdcf3d0bc8c74ceb94569e6b3e8aa35bd492acdbb9d46bf46d9d4ff6b;;
    Darwin-arm64) url=https://github.com/astral-sh/uv/releases/download/0.13.1/uv-aarch64-apple-darwin.tar.gz; digest=cfe454573412ff7380d15fc7dae5997ab53ffce72fce0a78e91ddbc84001acd2;;
    *) printf '%s\n' 'Unsupported OS/CPU: use Windows x64, macOS 13+ x64/ARM64, Ubuntu 22.04+/Debian 12+ x64' >&2; exit 2;;
esac
if [ "$system" = Linux ]; then
    distribution=$(sed -n 's/^ID=//p' /etc/os-release | tr -d '"')
    version=$(sed -n 's/^VERSION_ID=//p' /etc/os-release | tr -d '"')
    major=${version%%.*}
    case "$distribution" in
        ubuntu) [ "$major" -ge 22 ] || exit 2;;
        debian) [ "$major" -ge 12 ] || exit 2;;
        *) printf '%s\n' 'Automatic Linux installation supports Ubuntu/Debian only; no changes made' >&2; exit 2;;
    esac
else
    version=$(sw_vers -productVersion)
    [ "${version%%.*}" -ge 13 ] || { printf '%s\n' 'macOS 13 or later is required' >&2; exit 2; }
fi
if [ -z "$ref" ]; then
    ref=$(GIT_TERMINAL_PROMPT=0 git -c http.lowSpeedLimit=1024 -c http.lowSpeedTime=30 ls-remote --exit-code https://github.com/Mak-GIBA/agent-intelliforge.git HEAD | cut -f1)
fi
case "$ref" in ''|*[!0-9a-fA-F]*) printf '%s\n' 'Expected an exact Git commit SHA' >&2; exit 2;; esac
[ "${#ref}" = 40 ] || { printf '%s\n' 'Expected a 40-character Git commit SHA' >&2; exit 2; }
case "$state" in /*) ;; *) state=$PWD/$state;; esac
cursor=$state/bootstrap/seed
while [ "$cursor" != / ] && [ "$cursor" != . ]; do
    [ ! -L "$cursor" ] || { printf '%s\n' 'Linked bootstrap destination preserved' >&2; exit 2; }
    cursor=$(dirname "$cursor")
done
base=$state/bootstrap/seed
marker=$base/.native-bootstrap-owner
[ ! -L "$marker" ] || { printf '%s\n' 'Linked bootstrap marker preserved' >&2; exit 2; }
if [ -f "$marker" ]; then
    [ "$(cat "$marker")" = agent-intelliforge/native-bootstrap ] || { printf '%s\n' 'Foreign bootstrap directory preserved' >&2; exit 2; }
elif [ -d "$base" ] && [ -n "$(find "$base" -mindepth 1 -maxdepth 1 -print -quit)" ]; then
    printf '%s\n' 'Unmanaged bootstrap directory preserved' >&2; exit 2
else
    mkdir -p "$base"
    printf '%s\n' agent-intelliforge/native-bootstrap > "$marker"
fi
hash_file() {
    if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d ' ' -f1
    else shasum -a 256 "$1" | cut -d ' ' -f1; fi
}
uvbin=$(command -v uv || true)
if [ -z "$uvbin" ]; then
    if [ -f "$base/uv" ]; then
        [ ! -L "$base/uv" ] && [ ! -L "$base/uv.sha256" ] && [ "$(hash_file "$base/uv")" = "$(cat "$base/uv.sha256")" ] || { printf '%s\n' 'Edited prepared uv preserved' >&2; exit 2; }
    else
        stage=$(mktemp -d "$base/.uv-XXXXXX")
        trap 'rm -rf "$stage"' EXIT HUP INT TERM
        if command -v curl >/dev/null 2>&1; then
            curl -fLsS --connect-timeout 15 --max-time 180 "$url" -o "$stage/uv.tar.gz"
        else
            wget --timeout=30 --tries=2 -q "$url" -O "$stage/uv.tar.gz"
        fi
        [ "$(hash_file "$stage/uv.tar.gz")" = "$digest" ] || { printf '%s\n' 'uv SHA-256 mismatch' >&2; exit 2; }
        tar -xzf "$stage/uv.tar.gz" -C "$stage"
        candidate=$(find "$stage" -type f -name uv | head -n 1)
        [ -n "$candidate" ] || exit 2
        cp "$candidate" "$base/uv"
        chmod 755 "$base/uv"
        hash_file "$base/uv" > "$base/uv.sha256"
        rm -rf "$stage"
        trap - EXIT HUP INT TERM
    fi
    uvbin=$base/uv
fi
export UV_PYTHON_INSTALL_DIR="$base/python" UV_PYTHON_BIN_DIR="$base/python-bin" UV_CACHE_DIR="$base/uv-cache"
export UV_TOOL_DIR="$base/tools" UV_TOOL_BIN_DIR="$base/cli-bin" UV_NO_MODIFY_PATH=1 UV_PYTHON_PREFERENCE=only-managed
export PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1
PATH=$(dirname "$uvbin"):$PATH
export PATH
"$uvbin" python install 3.12 >&2
python=$("$uvbin" python find 3.12)
# Never overwrite a global tool installation: uv uses only this owned tool directory.
"$uvbin" tool install --python "$python" --reinstall "git+https://github.com/Mak-GIBA/agent-intelliforge.git@$ref" >&2
export INTELLIFORGE_STATE_DIR="$state"
"$UV_TOOL_BIN_DIR/intelliforge" install --host-managed "$@" --marketplace-ref "$ref" --state-dir "$state"
