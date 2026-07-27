#!/usr/bin/env bash
# Ensure /data is writable on Unraid volume mounts, then start the app.
set -euo pipefail

DATA_DIR="${PIIWIPE_DATA_DIR:-/data}"

mkdir -p "${DATA_DIR}/evidence" "${DATA_DIR}/logs"

if [ "$(id -u)" = "0" ]; then
  # Host-mounted volumes keep host ownership; image USER chown does not apply.
  # Make the data tree writable for the process we run as.
  chmod -R a+rwX "${DATA_DIR}" 2>/dev/null || true

  # Optional Unraid-style identity (nobody:users = 99:100)
  PUID="${PUID:-}"
  PGID="${PGID:-}"
  if [ -n "${PUID}" ] && [ -n "${PGID}" ]; then
    chown -R "${PUID}:${PGID}" "${DATA_DIR}" 2>/dev/null || true
  fi
fi

# Verify write access early with a clear message
if ! touch "${DATA_DIR}/.write_test" 2>/dev/null; then
  echo "ERROR: cannot write to ${DATA_DIR}." >&2
  echo "On Unraid, map host path (e.g. /mnt/user/appdata/piiwipe) to /data" >&2
  echo "and ensure the container can create files there (or run without a read-only mount)." >&2
  exit 1
fi
rm -f "${DATA_DIR}/.write_test"

exec "$@"
