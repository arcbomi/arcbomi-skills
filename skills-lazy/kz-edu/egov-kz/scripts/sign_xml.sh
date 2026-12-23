#!/usr/bin/env bash
# Sign XML from stdin using Kalkan GOST2015 (.p12) without NCALayer GUI.
# Usage: printf '<login>...</login>' | NCALAYER_PASS='...' sign_xml.sh "/path/to/key.p12"
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: NCALAYER_PASS=... $0 <path.p12>" >&2
  exit 1
fi

P12_PATH="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CP="$(find "$HOME/.config/NCALayer/ncalayer-cache" -name 'bundle.jar' 2>/dev/null | paste -sd: || true)"

if [ -z "$CP" ]; then
  echo "ERROR: NCALayer Kalkan JARs not found in $HOME/.config/NCALayer/ncalayer-cache" >&2
  exit 1
fi

exec java -cp "$CP" "$SCRIPT_DIR/SignXml.java" "$P12_PATH" 2>/dev/null
