#!/usr/bin/env bash
# UNTESTED: syntax-checked only; never run end to end. Review before use.
# Import the official DoD PKI CA bundle (PKCS#7) into the system trust store and one or more NSS databases.
#
#   import-dod-certs.sh BUNDLE.p7b [NSSDB_DIR ...]
#
# BUNDLE.p7b : a *.pem.p7b (or *.der.p7b) file from the DoD Cyber Exchange "unclass-certificates_pkcs7_DoD.zip"
# NSSDB_DIR  : e.g. ~/.pki/nssdb  ~/.var/app/com.brave.Browser/.pki/nssdb  ~/.var/app/com.microsoft.Edge/data/pki/nssdb
#              (default: ~/.pki/nssdb). Created with an empty password if it does not exist.
# Get the bundle ONLY from https://public.cyber.mil/pki-pke/ (dl.dod.cyber.mil) and verify its checksum file.
set -euo pipefail

bundle=${1:?usage: $0 BUNDLE.p7b [NSSDB_DIR ...]}; shift
dbs=("$@"); [ ${#dbs[@]} -gt 0 ] || dbs=("$HOME/.pki/nssdb")

work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
if openssl pkcs7 -print_certs -inform DER -in "$bundle" -out "$work/all.pem" 2>/dev/null; then :;
else openssl pkcs7 -print_certs -in "$bundle" -out "$work/all.pem"; fi

# split into one PEM per certificate
awk -v d="$work" '/-----BEGIN CERTIFICATE-----/{n++} n{print > (d "/cert_" sprintf("%03d",n) ".pem")}' "$work/all.pem"
count=$(ls "$work"/cert_*.pem | wc -l)
echo "Found $count certificates in bundle."

# 1) system trust store (Debian/Ubuntu)
sudo mkdir -p /usr/local/share/ca-certificates/dod
for f in "$work"/cert_*.pem; do
  h=$(openssl x509 -in "$f" -noout -hash)
  sudo cp "$f" "/usr/local/share/ca-certificates/dod/dod_ca_${h}_$(basename "$f" .pem).crt"
done
sudo update-ca-certificates

# 2) NSS databases used by Chrome/Chromium/Brave/Edge
for db in "${dbs[@]}"; do
  mkdir -p "$db"
  [ -f "$db/cert9.db" ] || certutil -N -d "sql:$db" --empty-password
  for f in "$work"/cert_*.pem; do
    cn=$(openssl x509 -in "$f" -noout -subject -nameopt multiline | awk -F' = ' '/commonName/{print $2; exit}')
    certutil -A -d "sql:$db" -n "DoD-$cn" -t "CT,C,C" -i "$f" 2>/dev/null || true
  done
  echo "NSS db $db now has $(certutil -L -d "sql:$db" | grep -c '^DoD-') DoD certs."
done
echo "Done. Fully quit and restart your browsers."
