#!/usr/bin/env bash
# Zimo Scribe update server: one-command setup for a Debian/Ubuntu VPS.
#
#   sudo bash vps-setup.sh updates.YOURDOMAIN.com
#
# What it does (safe to run again):
#   1. checks that ports 80/443 are free or already used by Caddy (it will NOT touch other web servers),
#   2. installs Caddy (a tiny web server that gets the HTTPS certificate by itself) if it is missing,
#   3. creates /var/www/updates/clipscript/files owned by the user who ran sudo,
#   4. ADDS a block for your address to /etc/caddy/Caddyfile (your other sites are kept; a backup is made),
#   5. opens ports 80/443 if ufw is active, validates the config and reloads Caddy.
#
# Set DRY=1 to only print what would be done.
set -euo pipefail

DOMAIN="${1:-}"
ROOT="/var/www/updates"
OWNER="${SUDO_USER:-${USER:-root}}"
DRY="${DRY:-0}"

say() { printf '\n== %s\n' "$*"; }
run() { if [ "$DRY" = "1" ]; then printf '[dry-run] %s\n' "$*"; else "$@"; fi; }

if [ -z "$DOMAIN" ] || ! printf '%s' "$DOMAIN" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)+$'; then
  echo "Usage: sudo bash vps-setup.sh updates.YOURDOMAIN.com" >&2
  exit 2
fi
if [ "$DRY" != "1" ] && [ "$(id -u)" -ne 0 ]; then
  echo "Run it with sudo:  sudo bash vps-setup.sh $DOMAIN" >&2
  exit 2
fi

say "1/5 Checking ports 80 and 443"
if command -v ss >/dev/null 2>&1; then
  BUSY="$(ss -ltnpH 2>/dev/null | awk '$4 ~ /:(80|443)$/ {print $0}' | grep -v 'caddy' || true)"
  if [ -n "$BUSY" ]; then
    echo "Another program already uses port 80 or 443:" >&2
    echo "$BUSY" >&2
    echo "Nothing was changed. Tell me what it shows and I will give you the matching setup (nginx / existing Caddy)." >&2
    exit 3
  fi
fi
echo "OK"

say "2/5 Installing Caddy (skipped if present)"
if command -v caddy >/dev/null 2>&1; then
  echo "Caddy is already installed: $(caddy version 2>/dev/null | head -n1)"
else
  run apt-get update
  run apt-get install -y debian-keyring debian-archive-keyring apt-transport-https curl gpg
  if [ "$DRY" = "1" ]; then
    echo "[dry-run] add the official Caddy apt repository, then: apt-get install -y caddy"
  else
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
    apt-get update
    apt-get install -y caddy
  fi
fi

say "3/5 Creating the update folder"
run mkdir -p "$ROOT/clipscript/files"
# Only our own sub-folder is touched: anything else already living in $ROOT keeps its owner and permissions.
run chown -R "$OWNER":"$OWNER" "$ROOT/clipscript"
run chmod a+rx "$ROOT"
run chmod -R a+rX "$ROOT/clipscript"
echo "Folder: $ROOT/clipscript  (owner: $OWNER)"

say "4/5 Adding the site to the Caddyfile"
CF="/etc/caddy/Caddyfile"
if [ "$DRY" != "1" ] && [ -f "$CF" ] && grep -Eq "^[[:space:]]*${DOMAIN//./\\.}[[:space:]]*(,|\{)" "$CF"; then
  echo "$DOMAIN is already in $CF - leaving it as it is."
else
  BLOCK="$(cat <<EOF

# --- Zimo Scribe updates (added by vps-setup.sh) ---
$DOMAIN {
    root * $ROOT
    file_server

    # The manifest must always be fresh. Update packages never change, so they can be cached for a long time.
    @manifest path /clipscript/manifest.json /clipscript/manifest.json.sig
    header @manifest Cache-Control "no-store, max-age=0"
    @packages path /clipscript/files/*
    header @packages Cache-Control "public, max-age=31536000, immutable"

    header X-Content-Type-Options nosniff
    encode zstd gzip
}
# --- end Zimo Scribe ---
EOF
)"
  if [ "$DRY" = "1" ]; then
    echo "[dry-run] back up $CF and append:"; echo "$BLOCK"
  else
    [ -f "$CF" ] && cp -a "$CF" "$CF.bak.$(date +%Y%m%d%H%M%S)"
    printf '%s\n' "$BLOCK" >> "$CF"
  fi
fi

say "5/5 Firewall, validate, reload"
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
  run ufw allow 80,443/tcp
fi
if [ "$DRY" = "1" ]; then
  echo "[dry-run] caddy validate --config $CF; systemctl enable --now caddy; systemctl reload caddy"
else
  caddy validate --config "$CF" --adapter caddyfile
  systemctl enable --now caddy
  systemctl reload caddy
fi

cat <<EOF

Done.
Test (from any computer, after the DNS record exists):  https://$DOMAIN/clipscript/manifest.json
It shows "404 / not found" until the first publish. That is correct: it proves HTTPS works.
EOF
