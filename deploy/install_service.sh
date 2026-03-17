#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEMPLATE_PATH="${ROOT_DIR}/deploy/systemd/mitm.service"
TARGET_PATH="/etc/systemd/system/mitm.service"

if [[ ! -f "${ROOT_DIR}/.env" ]]; then
  echo "Missing ${ROOT_DIR}/.env"
  exit 1
fi

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this script with sudo."
  exit 1
fi

install -m 0644 "${TEMPLATE_PATH}" "${TARGET_PATH}"
systemctl daemon-reload

echo "Installed ${TARGET_PATH}"
echo "Next step: systemctl enable --now mitm.service"

