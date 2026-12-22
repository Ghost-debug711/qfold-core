#!/bin/bash
# Install or update QFold on an Ubuntu 24.04 server. Safe to run again.
#   sudo bash install.sh qfold.example.com
# Keeps an existing .env (keys, passphrase) and state (posts, accounts).
set -euo pipefail
umask 022

app=/opt/desk
python="${PYTHON:-/usr/bin/python3}"  # The desk user must be able to run it.
domain="${1:-}"
source_dir="$(cd "$(dirname "$0")" && pwd)"
say() { printf '\n==> %s\n' "$*"; }
die() { printf '\nStopped: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || die "run with sudo."
[[ "$domain" =~ ^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$ ]] ||
  die "give your web address in lowercase, without https://. Example: sudo bash install.sh qfold.example.com"
[ "$source_dir" != "$app" ] || die "run this from a fresh download, not from $app."
command -v apt-get >/dev/null || die "this script needs Ubuntu or Debian."
if [ -f "$app/.env" ] && ! grep -qxF "ORIGIN=https://$domain" "$app/.env"; then
  die "$app is already set up for another address. Change ORIGIN in $app/.env first."
fi

say "Installing system packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q python3 python3-venv ffmpeg tzdata caddy curl
"$python" -c 'import sys; sys.exit(sys.version_info < (3, 12))' || die "Python 3.12 or newer is required. Use Ubuntu 24.04."

say "Copying QFold to $app"
id desk >/dev/null 2>&1 || useradd --system --home-dir "$app/state" --shell /usr/sbin/nologin desk
mkdir -p "$app"
tar -C "$source_dir" --exclude=./state --exclude=./.env --exclude=./.venv --exclude=__pycache__ -cf - . |
  tar -C "$app" --no-same-owner -xf -
find "$app" -path "$app/state" -prune -o -path "$app/.venv" -prune -o ! -name .env -exec chmod u+rwX,go+rX,go-w {} +
chmod 755 "$app/run"
install -d -o desk -g desk -m 700 "$app/state"

say "Installing Python packages"
[ -x "$app/.venv/bin/python" ] || "$python" -m venv "$app/.venv"
"$app/.venv/bin/python" -m pip install -q --disable-pip-version-check -r "$app/requirements.txt"

if [ ! -f "$app/.env" ]; then
  say "Choose the passphrase you will use to sign in"
  (cd "$app" && .venv/bin/python init.py)
  sed -i "s|^ORIGIN=.*|ORIGIN=https://$domain|" "$app/.env"
fi
chown desk:desk "$app/.env"
chmod 600 "$app/.env"

say "Setting up HTTPS for $domain"
sed "s/^desk\.example\.org/$domain/" "$app/Caddyfile.example" > /etc/caddy/qfold.caddy
chmod 644 /etc/caddy/qfold.caddy
touch /etc/caddy/Caddyfile
grep -qxF 'import /etc/caddy/qfold.caddy' /etc/caddy/Caddyfile ||
  printf '\nimport /etc/caddy/qfold.caddy\n' >> /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1 ||
  die "Caddy rejected its settings. Run: caddy validate --config /etc/caddy/Caddyfile"
if command -v ufw >/dev/null && ufw status | grep -q '^Status: active'; then
  ufw allow 80/tcp
  ufw allow 443/tcp
fi

say "Starting the website and the worker"
install -m 644 "$app/desk@.service" /etc/systemd/system/desk@.service
systemctl daemon-reload
systemctl enable caddy desk@web desk@worker
systemctl restart desk@web desk@worker
systemctl reload-or-restart caddy

for _ in $(seq 20); do
  if curl -fs -o /dev/null http://127.0.0.1:8000/login; then ready=yes; break; fi
  sleep 1
done
[ "${ready:-}" = yes ] || die "the website did not start. Run: journalctl -u desk@web -n 50"
sleep 2
systemctl is-active --quiet desk@worker || die "the worker did not start. Run: journalctl -u desk@worker -n 50"

getent hosts "$domain" >/dev/null ||
  printf '\nNote: %s does not point anywhere yet. Add a DNS A record with this server'"'"'s IP address.\n' "$domain"
mode=$(sed -n 's/^PUBLISH=//p' "$app/.env")
printf '\nDone. Open https://%s and sign in.\nMode: %s\n' "$domain" "$mode"
[ "$mode" = live ] || printf 'Nothing is posted for real in this mode. See "Go live" in README.md.\n'
