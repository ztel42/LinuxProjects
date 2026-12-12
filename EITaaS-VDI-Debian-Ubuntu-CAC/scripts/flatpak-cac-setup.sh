#!/usr/bin/env bash
# UNTESTED: syntax-checked only; never run end to end. Review before use.
# Make a Flatpak Chromium-family browser (Brave / Edge) see your CAC.
#
#   flatpak-cac-setup.sh com.brave.Browser   ~/.var/app/com.brave.Browser/.pki/nssdb
#   flatpak-cac-setup.sh com.microsoft.Edge  ~/.var/app/com.microsoft.Edge/data/pki/nssdb
#
# Why: a Flatpak sandbox cannot read the host's /usr, so an NSS entry pointing at
# /usr/lib/x86_64-linux-gnu/onepin-opensc-pkcs11.so is invisible to the browser.  We copy the
# module plus the libraries it needs into a user directory, share that directory read-only,
# and point the browser's own NSS database at the copy.
# Quit the browser completely before running this.  Needs: opensc-pkcs11 patchelf libnss3-tools
set -euo pipefail
app=${1:?app id, e.g. com.brave.Browser}
nss=${2:?path to the nssdb directory of the browser}
lib=$HOME/cac-setup/pkcs11-libs
host=/usr/lib/x86_64-linux-gnu

mkdir -p "$lib"
cp -aL "$host/onepin-opensc-pkcs11.so" "$host/opensc-pkcs11.so" "$lib/"
cp -a  "$host"/libopensc.so* "$host"/libpcsclite.so* "$lib/"
cp -a  "$host"/libeac.so* "$lib/" 2>/dev/null || true      # present on OpenSC 0.25
patchelf --set-rpath '$ORIGIN' "$lib/onepin-opensc-pkcs11.so" "$lib/opensc-pkcs11.so"

# Reset the card on disconnect. Without this the card goes "absent or mute" on every second
# PC/SC session and the browser shows the PIN prompt but finds no usable certificates.
cat > "$lib/opensc-flatpak.conf" <<'CONF'
app default {
  reader_driver pcsc {
    disconnect_action = reset;
  }
}
CONF

flatpak override --user \
  --filesystem="$lib:ro" \
  --filesystem=xdg-run/p11-kit/pkcs11 \
  --env=LD_LIBRARY_PATH="$lib" \
  --env=OPENSC_CONF="$lib/opensc-flatpak.conf" \
  "$app"

mkdir -p "$nss"
[ -f "$nss/cert9.db" ] || certutil -N -d "sql:$nss" --empty-password
modutil -dbdir "sql:$nss" -force -delete OpenSC 2>/dev/null || true
modutil -dbdir "sql:$nss" -force -add OpenSC -libfile "$lib/onepin-opensc-pkcs11.so"
modutil -dbdir "sql:$nss" -list | grep -A1 OpenSC
echo "Now import the DoD CAs into $nss (scripts/import-dod-certs.sh BUNDLE.p7b $nss), then restart $app completely."
