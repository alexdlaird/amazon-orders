#!/usr/bin/env bash
# Runs the given command through the VPN that connect-vpn.sh set up, or directly if there isn't one.
# The environment (secrets, config, and the PATH and LD_LIBRARY_PATH the Python from setup-python needs) is handed to
# the command through a file only the runner's user can read, since the sudo on ubuntu-26.04 resets it even with -E,
# and passing it as arguments would put the secrets on sudo's logged command line.
# Usage: vpn-exec.sh <command> [args...]
set -euo pipefail

if [ -e /var/run/netns/vpn ]; then
    environment_file=$(mktemp)
    env -0 > "${environment_file}"
    exec sudo ip netns exec vpn sudo -u "$(id -un)" bash -c \
        'mapfile -d "" environment < "$1"; rm -f "$1"; exec env -i "${environment[@]}" "${@:2}"' _ \
        "${environment_file}" "$@"
fi

exec "$@"
