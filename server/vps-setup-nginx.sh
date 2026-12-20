#!/usr/bin/env bash
# Zimo Scribe update server for a VPS that ALREADY runs nginx (Debian/Ubuntu).
#
#   sudo bash vps-setup-nginx.sh clipscript.YOURDOMAIN.com
#
# It adds ONE new file for ONE new address. Your other sites are not edited. What it does (safe to run again):
#   1. checks that the address already points to this server (so the certificate request cannot fail),
#   2. creates /var/www/updates/clipscript/files (owned by the user who ran sudo),
#   3. adds a small HTTP site for the address, asks Let's Encrypt for a free HTTPS certificate (installs certbot if needed),
#   4. switches the site to HTTPS with the right cache rules,
#   5. tests the nginx config first; if the test fails it removes its own file again and changes nothing else.
#
# Set DRY=1 to only print what would be done. Set EMAIL=you@example.com for Let's Encrypt expiry mails (optional).
set -euo pipefail

DOMAIN="${1:-}"
ROOT="${ROOT_DIR:-/var/www/updates}"
NGX="${NGINX_DIR:-/etc/nginx}"          # (the last three can be changed for testing only)
LE="${LE_DIR:-/etc/letsencrypt}"
OWNER="${SUDO_USER:-${USER:-root}}"
DRY="${DRY:-0}"
EMAIL="${EMAIL:-}"
NAME="zimo-scribe-updates"

say() { printf '\n== %s\n' "$*"; }
run() { if [ "$DRY" = "1" ]; then printf '[dry-run] %s\n' "$*"; else "$@"; fi; }
die() { printf '\nSTOP: %s\n' "$*" >&2; exit 3; }

if [ -z "$DOMAIN" ] || ! printf '%s' "$DOMAIN" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)+$'; then
  echo "Usage: sudo bash vps-setup-nginx.sh clipscript.YOURDOMAIN.com" >&2
  exit 2
fi
if [ "$DRY" != "1" ] && [ "$(id -u)" -ne 0 ]; then
  echo "Run it with sudo:  sudo bash vps-setup-nginx.sh $DOMAIN" >&2
  exit 2
fi

say "1/5 Checking nginx and the DNS record"
command -v nginx >/dev/null 2>&1 || die "nginx is not installed here. Use vps-setup.sh (Caddy) instead."
MYIP="$(curl -s4 --max-time 8 https://ifconfig.me 2>/dev/null || true)"
DNSIP="$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk 'NR==1{print $1}' || true)"
echo "This server: ${MYIP:-unknown}    $DOMAIN points to: ${DNSIP:-nothing yet}"
if [ "$DRY" != "1" ]; then
  [ -n "$DNSIP" ] || die "$DOMAIN has no DNS record yet. In Cloudflare add an A record (DNS only) to ${MYIP:-the IP of this server}, wait a minute, then run this again."
  if [ -n "$MYIP" ] && [ "$DNSIP" != "$MYIP" ]; then
    die "$DOMAIN points to $DNSIP but this server is $MYIP. Make the Cloudflare record 'DNS only' (grey cloud) with IP $MYIP, then run this again."
  fi
fi

# where does nginx read site files from?
CONF=""; LINK=""
if grep -Eq 'include[[:space:]]+.*conf\.d/\*\.conf' "$NGX/nginx.conf" 2>/dev/null; then
  CONF="$NGX/conf.d/$NAME.conf"
elif grep -Eq 'include[[:space:]]+.*sites-enabled/' "$NGX/nginx.conf" 2>/dev/null; then
  CONF="$NGX/sites-available/$NAME"; LINK="$NGX/sites-enabled/$NAME"
elif [ "$DRY" = "1" ]; then
  CONF="$NGX/conf.d/$NAME.conf"
else
  die "I could not see where nginx loads site files from. Send me the output of:  grep -n include $NGX/nginx.conf"
fi
echo "Config file: $CONF"

say "2/5 Creating the update folder"
run mkdir -p "$ROOT/clipscript/files"
# Only our own sub-folder is touched: anything else already living in $ROOT keeps its owner and permissions.
run chown -R "$OWNER":"$OWNER" "$ROOT/clipscript"
run chmod a+rx "$ROOT"
run chmod -R a+rX "$ROOT/clipscript"

PHASE_A='server {
    listen 80;
    listen [::]:80;
    server_name __DOMAIN__;
    root __ROOT__;
    location ^~ /.well-known/acme-challenge/ { default_type "text/plain"; }
    location / { return 404; }
}
'
PHASE_B='server {
    listen 80;
    listen [::]:80;
    server_name __DOMAIN__;
    root __ROOT__;
    location ^~ /.well-known/acme-challenge/ { default_type "text/plain"; }
    location / { return 301 https://$host$request_uri; }
}

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name __DOMAIN__;

    ssl_certificate     __LE__/live/__DOMAIN__/fullchain.pem;
    ssl_certificate_key __LE__/live/__DOMAIN__/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    root __ROOT__;
    autoindex off;
    add_header X-Content-Type-Options nosniff always;

    # The manifest must always be fresh. Update packages never change, so they can be cached for a long time.
    location = /clipscript/manifest.json {
        add_header Cache-Control "no-store, max-age=0" always;
        add_header X-Content-Type-Options nosniff always;
    }
    location = /clipscript/manifest.json.sig {
        default_type text/plain;
        add_header Cache-Control "no-store, max-age=0" always;
        add_header X-Content-Type-Options nosniff always;
    }
    location /clipscript/files/ {
        add_header Cache-Control "public, max-age=31536000, immutable" always;
        add_header X-Content-Type-Options nosniff always;
    }
    location / {
        limit_except GET HEAD { deny all; }
        try_files $uri =404;
    }
}
'

write_conf() {   # $1 = text
  local text="${1//__DOMAIN__/$DOMAIN}"; text="${text//__ROOT__/$ROOT}"; text="${text//__LE__/$LE}"
  if [ "$DRY" = "1" ]; then printf '[dry-run] write %s:\n%s\n' "$CONF" "$text"; return; fi
  printf '%s' "$text" > "$CONF"
  [ -n "$LINK" ] && ln -sf "$CONF" "$LINK"
  return 0
}
rollback() {
  [ "$DRY" = "1" ] && return 0
  rm -f "$CONF" ${LINK:+"$LINK"}
  nginx -t >/dev/null 2>&1 && systemctl reload nginx || true
}
test_and_reload() {
  if [ "$DRY" = "1" ]; then echo "[dry-run] nginx -t && systemctl reload nginx"; return 0; fi
  if ! nginx -t; then
    rollback
    die "nginx did not accept the new file, so I removed it. Nothing else was changed. Send me the message above."
  fi
  systemctl reload nginx
}

say "3/5 HTTP site and free HTTPS certificate"
if [ "$DRY" != "1" ] && [ -f "$LE/live/$DOMAIN/fullchain.pem" ]; then
  echo "A certificate for $DOMAIN already exists - skipping the request."
else
  write_conf "$PHASE_A"
  test_and_reload
  if ! command -v certbot >/dev/null 2>&1; then
    run apt-get update
    run apt-get install -y certbot
  fi
  MAIL_ARGS=(--register-unsafely-without-email)
  [ -n "$EMAIL" ] && MAIL_ARGS=(-m "$EMAIL")
  if [ "$DRY" = "1" ]; then
    echo "[dry-run] certbot certonly --webroot -w $ROOT -d $DOMAIN --non-interactive --agree-tos ${MAIL_ARGS[*]} --deploy-hook 'systemctl reload nginx'"
  else
    certbot certonly --webroot -w "$ROOT" -d "$DOMAIN" --non-interactive --agree-tos "${MAIL_ARGS[@]}" \
      --deploy-hook "systemctl reload nginx" || { rollback; die "Let's Encrypt refused. Send me the message above. (Nothing else was changed.)"; }
  fi
fi

say "4/5 Switching to HTTPS"
write_conf "$PHASE_B"
test_and_reload

say "5/5 Checking"
if [ "$DRY" != "1" ]; then
  CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 "https://$DOMAIN/clipscript/manifest.json" || true)"
  echo "https://$DOMAIN/clipscript/manifest.json  ->  HTTP $CODE (404 is correct until the first publish)"
  systemctl is-active --quiet certbot.timer 2>/dev/null && echo "Certificate renewal: automatic (certbot.timer is active)." \
    || echo "Note: certbot.timer is not active; the certificate renews through cron if certbot installed it."
fi

cat <<EOF

Done.  Update address for the app:  https://$DOMAIN/clipscript/
EOF
