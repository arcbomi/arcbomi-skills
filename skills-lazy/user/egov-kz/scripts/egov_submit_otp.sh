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

[[ "$CODE" =~ ^[0-9]{6}$ ]] || exit 1

focus_result="$(playwright-cli -s="$SESSION" eval "async () => {
  if (location.origin !== 'https://egov.kz' || !location.pathname.endsWith('/identity/code_input')) {
    return 'WRONG_PAGE';
  }
  for (let i = 0; i < 20; i++) {
    const inp = [...document.querySelectorAll('input')].find(input =>
      !input.disabled && !input.readOnly && input.getClientRects().length
    );
    if (inp) {
      inp.focus();
      if (document.activeElement === inp) return 'EGOV_OTP_FOCUSED';
    }
    await new Promise(r => setTimeout(r, 200));
  }
  return 'NO_INPUT';
}")"
[[ $'\n'"$focus_result"$'\n' == *$'\n"EGOV_OTP_FOCUSED"\n'* ]] || exit 1

playwright-cli -s="$SESSION" type "$CODE" >/dev/null
sleep 3
playwright-cli -s="$SESSION" eval "() => location.href + ' | ' + document.body.innerText.slice(0, 120)"
