#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="${ROOT_DIR}/.venv"
ENV_FILE="${ROOT_DIR}/.env"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Missing ${ENV_FILE}. Copy .env.production.example to .env and fill in values."
  exit 1
fi

python3 -m venv "${VENV_DIR}"
"${VENV_DIR}/bin/pip" install --upgrade pip
"${VENV_DIR}/bin/pip" install -e "${ROOT_DIR}"
"${VENV_DIR}/bin/python" "${ROOT_DIR}/deploy/validate_env.py"

echo "Bootstrap complete."
echo "Next steps:"
echo "  1. Install the systemd unit from deploy/systemd/mitm.service"
echo "  2. Run: sudo systemctl daemon-reload"
echo "  3. Run: sudo systemctl enable --now mitm.service"

