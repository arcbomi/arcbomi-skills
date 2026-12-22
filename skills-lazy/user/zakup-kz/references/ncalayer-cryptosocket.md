Local signing infrastructure on Linux (NCALayer and CryptoSocket)

Installing Goszakup NCALayer module ('NURSignBundle') headlessly:
Use when 'v3bl.goszakup.gov.kz' redirects to '/ru/sign_workaround/not_installed?type=2'.
1. Download the official signed module straight from 'v3bl.goszakup.gov.kz' (verify current URL in '~/.config/NCALayer/ncalayer.der'):
   'curl -fSL "https://v3bl.goszakup.gov.kz/uploads/crypto/NURSignBundle-5.1.2.jar" -o ~/.config/NCALayer/bundles/NURSignBundle-5.1.2.jar'
2. Restart NCALayer without 'kill':
   'setsid -f env GDK_BACKEND=x11 DISPLAY="${DISPLAY:-:0}" "$HOME/NCALayer/jre8_ncalayer/bin/java" -jar "$HOME/NCALayer/ncalayer.sh" --restart >/tmp/ncalayer_restart.log 2>&1 </dev/null'
3. Verify '(kz.ecc.NurSignBundle 5.1.2) successfully installed' in '~/.config/NCALayer/ncalayer.log'.

CryptoSocket and TumarCSP on Linux (Wine in Docker):
Verified on 'zakup.gov.kz' with Firefox, Ubuntu host, Wine 9.0 in an Ubuntu 24.04 Docker container, and Linux NCALayer on the host.
1. Download the combined Windows installer from an official Goszakup release notice on 'zakup.gov.kz'. Check the current version list before reuse (for example, the 30 September 2026 release shipped CryptoSocket 1.0.13.2289 with TumarCSP 6.2.3.12, Gamma Technologies Authenticode verified).
2. Enable i386 packages in an Ubuntu 24.04 container and install 'wine', 'wine64', 'wine32:i386', 'xauth', 'x11-utils', and 'ca-certificates'. Run Wine as the desktop user with a writable dedicated prefix, a UTF-8 locale, and the host X11 socket and authorization. Keep e-signature keys and passwords on the host.
3. Run the signed installer with '/SILENT /NORESTART /DIR=C:\TumarCSP' and an installer log (the shorter path avoids a documentation-file rename failure). Start 'C:\TumarCSP\lib\CryptoSocket.exe' from the same Wine prefix.
4. Expected quirks: the working install may report optional extension registration failures and a Wine fault in 'tumsrv204.exe'; verify functionality directly through the portal and 'zakup preflight'.
5. Network hardening: the vendor process binds to all interfaces under Docker host networking, so configure a dedicated firewall rule limiting inbound TCP 6126 and 6127 to loopback only.
