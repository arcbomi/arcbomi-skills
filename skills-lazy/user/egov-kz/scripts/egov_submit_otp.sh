#!/usr/bin/env bash
# Submit a 6-digit OTP into egov.kz/kk/identity/code_input via playwright-cli and verify login.
# Usage: egov_submit_otp.sh <6_DIGIT_CODE> [session_name]
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <6_DIGIT_CODE> [session_name]" >&2
  exit 1
fi

CODE="$1"
SESSION="${2:-egov}"

playwright-cli -s="$SESSION" eval "async () => {
  for (let i = 0; i < 20; i++) {
    const inp = document.querySelector('input');
    if (inp) { inp.focus(); return 'FOCUSED'; }
    await new Promise(r => setTimeout(r, 200));
  }
  return 'NO_INPUT';
}" >/dev/null

playwright-cli -s="$SESSION" type "$CODE" >/dev/null
sleep 3
playwright-cli -s="$SESSION" eval "() => location.href + ' | ' + document.body.innerText.slice(0, 120)"
