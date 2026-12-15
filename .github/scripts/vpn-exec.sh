#!/usr/bin/env bash
# Runs the given command through the VPN that connect-vpn.sh set up, or directly if there isn't one.
# The environment (secrets, config, and the PATH and LD_LIBRARY_PATH the Python from setup-python needs) is handed to
# the command by env, since the sudo on ubuntu-26.04 resets it even with -E.
# Usage: vpn-exec.sh <command> [args...]
set -euo pipefail

if [ -e /var/run/netns/vpn ]; then
    mapfile -d '' environment < <(env -0)
    exec sudo ip netns exec vpn sudo -u "$(id -un)" env -i "${environment[@]}" "$@"
fi

exec "$@"
