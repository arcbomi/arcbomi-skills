#!/usr/bin/env bash
set -euo pipefail

if ss -tln 2>/dev/null | grep -q ':13579 '; then
  echo "NCALayer already listening on port 13579."
  exit 0
fi

if [ ! -x /home/dm/NCALayer/jre8_ncalayer/bin/java ] || [ ! -f /home/dm/NCALayer/ncalayer.sh ]; then
  echo "ERROR: NCALayer runtime not found in /home/dm/NCALayer." >&2
  exit 1
fi

setsid -f env GDK_BACKEND=x11 DISPLAY="${DISPLAY:-:0}" \
  /home/dm/NCALayer/jre8_ncalayer/bin/java -jar /home/dm/NCALayer/ncalayer.sh \
  >/tmp/ncalayer.log 2>&1 </dev/null

for _ in $(seq 1 15); do
  sleep 1
  if ss -tln 2>/dev/null | grep -q ':13579 '; then
    echo "NCALayer started and listening on port 13579."
    exit 0
  fi
done

echo "ERROR: NCALayer did not open port 13579 within 15s. Check /tmp/ncalayer.log." >&2
exit 1
