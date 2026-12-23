#!/usr/bin/env bash
# Headless NCALayer + Playwright Firefox login trigger for egov.kz (ZERO computer-use!).
# Usage: NCALAYER_PASS='...' egov_trigger_login.sh "/path/to/key.p12" [session_name]
set +x
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: NCALAYER_PASS=... $0 <path.p12> [session_name]" >&2
  exit 1
fi

P12_PATH="$1"
SESSION="${2:-egov}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 1. Pre-sign the egov.kz login XML using Kalkan GOST2015 (no NCALayer GUI needed)
SIGNED_XML="$(printf '<login><client-type>PORTAL</client-type></login>' | "$SCRIPT_DIR/sign_xml.sh" "$P12_PATH")"
unset NCALAYER_PASS
if [ -z "$SIGNED_XML" ]; then
  echo "ERROR: Failed to sign login XML." >&2
  exit 1
fi
SIGNED_B64="$(printf '%s' "$SIGNED_XML" | base64 -w0)"

# 2. Ensure Playwright Firefox session is open on https://egov.kz/kk
if ! CUR_URL="$(playwright-cli -s="$SESSION" eval "() => location.origin === 'https://egov.kz' && !location.pathname.includes('/identity/') ? 'EGOV_HOME' : 'NAVIGATE'" 2>/dev/null)"; then
  browser_options=(--persistent --browser=firefox)
  if [[ "${EGOV_HEADLESS:-0}" != 1 ]]; then
    browser_options+=(--headed)
  fi
  playwright-cli -s="$SESSION" open https://egov.kz/kk "${browser_options[@]}" >/dev/null
elif [[ $'\n'"$CUR_URL"$'\n' != *$'\n"EGOV_HOME"\n'* ]]; then
  playwright-cli -s="$SESSION" goto https://egov.kz/kk >/dev/null
fi

# 3. If logged in, click Шығу; then click Кіру to reach /kk/identity/main
playwright-cli -s="$SESSION" eval "async () => {
  if (location.origin !== 'https://egov.kz') {
    location.href = 'https://egov.kz/kk';
    return 'NAVIGATING';
  }
  const out = [...document.querySelectorAll('button')].find(x => x.textContent.trim() === 'Шығу');
  if (out) {
    out.click();
    for (let i = 0; i < 20; i++) {
      if ([...document.querySelectorAll('button')].some(x => x.textContent.trim() === 'Кіру')) break;
      await new Promise(r => setTimeout(r, 200));
    }
  }
  const kiru = [...document.querySelectorAll('button')].find(x => x.textContent.trim() === 'Кіру');
  if (kiru) kiru.click();
  return 'OK';
}" >/dev/null

# 4. Wait for ЭЦҚ button, install one-shot NCALayer WebSocket shim, and click ЭЦҚ
playwright-cli -s="$SESSION" eval "async () => {
  if (location.origin !== 'https://egov.kz') return 'WRONG_ORIGIN';
  const signedXml = new TextDecoder().decode(Uint8Array.from(atob('${SIGNED_B64}'), c => c.charCodeAt(0)));
  for (let i = 0; i < 30; i++) {
    if ([...document.querySelectorAll('button')].some(x => x.textContent.includes('ЭЦҚ'))) break;
    await new Promise(r => setTimeout(r, 250));
  }
  const OrigWS = window.WebSocket;
  window.WebSocket = function(url, protocols) {
    if (String(url).includes('127.0.0.1:13579')) {
      window.WebSocket = OrigWS;
      const ws = {
        readyState: 1,
        url: String(url),
        onopen: null, onmessage: null, onerror: null, onclose: null,
        _listeners: {},
        addEventListener(t, fn) { (this._listeners[t] ||= []).push(fn); },
        removeEventListener(t, fn) { this._listeners[t] = (this._listeners[t] || []).filter(f => f !== fn); },
        _emit(t, ev) {
          if (typeof this['on' + t] === 'function') this['on' + t](ev);
          for (const fn of (this._listeners[t] || [])) fn(ev);
        },
        send(raw) {
          setTimeout(() => {
            this._emit('message', { data: JSON.stringify({ body: { result: [signedXml] }, status: true }) });
          }, 50);
        },
        close() {
          this.readyState = 3;
          setTimeout(() => this._emit('close', { code: 1000, wasClean: true }), 10);
        }
      };
      setTimeout(() => {
        ws._emit('open', {});
        ws._emit('message', { data: JSON.stringify({ result: { version: '1.4' } }) });
      }, 30);
      return ws;
    }
    return protocols ? new OrigWS(url, protocols) : new OrigWS(url);
  };
  window.WebSocket.prototype = OrigWS.prototype;

  const ecp = [...document.querySelectorAll('button')].find(x => x.textContent.includes('ЭЦҚ'));
  if (!ecp) return 'NO_ECP';
  ecp.click();

  for (let i = 0; i < 40; i++) {
    if (location.href.includes('code_input')) return 'READY_FOR_OTP';
    await new Promise(r => setTimeout(r, 250));
  }
  return 'TIMEOUT: ' + location.href;
}"
