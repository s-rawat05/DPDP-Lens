#!/bin/sh
# Trust an extra CA bundle during an image build, if one was provided.
#
# Used by the Dockerfiles as:
#   RUN --mount=type=secret,id=extra_ca,required=false install-extra-ca
#
# On a normal laptop no secret is passed and this script does nothing. Behind a
# TLS-intercepting proxy (corporate network, CI sandbox) build with
#   docker build --secret id=extra_ca,src=/path/to/ca-bundle.crt ...
# and the bundle is added to the system trust store (/etc/ssl/certs/ca-certificates.crt),
# which apt, curl, pip (truststore) and Node (NODE_EXTRA_CA_CERTS) then use.
set -eu

SRC="${EXTRA_CA_FILE:-/run/secrets/extra_ca}"
[ -s "$SRC" ] || exit 0

mkdir -p /usr/local/share/ca-certificates
cp "$SRC" /usr/local/share/ca-certificates/extra-ca.crt
chmod 0644 /usr/local/share/ca-certificates/extra-ca.crt
if command -v update-ca-certificates >/dev/null 2>&1; then
  update-ca-certificates >/dev/null 2>&1 || true
fi
# Some update-ca-certificates builds skip multi-certificate files: append the bundle as well.
# Duplicate certificates in the bundle are harmless.
mkdir -p /etc/ssl/certs
cat "$SRC" >> /etc/ssl/certs/ca-certificates.crt
echo "install-extra-ca: extra CA bundle trusted for this build"
