# Update server (your VPS)

Zimo Scribe finds updates by downloading two small files from **your own web address**:

```
https://updates.YOURDOMAIN.com/clipscript/manifest.json
https://updates.YOURDOMAIN.com/clipscript/manifest.json.sig
```

Everything is plain static files. There is no program running on the server, nothing for anyone to hack, and nothing to
break. Even if the server is down, the app keeps working; it just cannot learn about updates until it is back.

Safety: the app only accepts an update whose **signature** matches your public key (built into the app). The private key
never leaves your own PC, so even if someone took over the server they could not push a fake update.

---

## One-time setup

### 1. Cloudflare: make the address

Cloudflare dashboard → your domain → **DNS** → **Add record**

| Type | Name | Content | Proxy |
|---|---|---|---|
| A | `updates` | your VPS IP address | start with **DNS only** (grey cloud) |

That gives you `updates.YOURDOMAIN.com`. (Once everything works you may switch the cloud to orange. Then set
**SSL/TLS → Overview → Full (strict)**.)

### 2. VPS: one command (installs the web server and creates the folders)

**If the VPS already runs nginx** (check: `sudo ss -ltnp | grep -E ':(80|443) '` shows `nginx`), use `server/vps-setup-nginx.sh`. It adds one
file for one address, gets a free Let's Encrypt certificate with certbot, tests the config first and removes its own file
again if nginx does not accept it. From your PC: `scp server/vps-setup-nginx.sh root@YOUR_VPS_IP:~/`, then on the VPS:

```bash
bash vps-setup-nginx.sh clipscript.YOURDOMAIN.com
```

**On a fresh VPS with nothing on ports 80/443**, use `server/vps-setup.sh` (installs Caddy). Upload it the same way (or paste it with `nano vps-setup.sh`), then in PuTTY:

```bash
sudo bash vps-setup.sh updates.YOURDOMAIN.com
```

It is safe to run again. It checks that ports 80/443 are free (or already used by Caddy) and **never touches other web
servers or other sites already in your Caddyfile**: it only adds one block and keeps a backup. Add `DRY=1` in front to
see what it would do without changing anything.

Test from any computer: open `https://updates.YOURDOMAIN.com/clipscript/manifest.json`. "Not found" is the correct answer
until your first publish; it proves HTTPS works.

<details><summary>What the script does, if you prefer to do it by hand</summary>

```bash
sudo apt update
sudo apt install -y debian-keyring debian-archive-keyring apt-transport-https curl gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo apt update && sudo apt install -y caddy
sudo mkdir -p /var/www/updates/clipscript/files && sudo chown -R $USER:$USER /var/www/updates
```

Add this to `/etc/caddy/Caddyfile`, then `sudo systemctl reload caddy`:

```caddy
updates.YOURDOMAIN.com {
    root * /var/www/updates
    file_server
    @manifest path /clipscript/manifest.json /clipscript/manifest.json.sig
    header @manifest Cache-Control "no-store, max-age=0"
    @packages path /clipscript/files/*
    header @packages Cache-Control "public, max-age=31536000, immutable"
    header X-Content-Type-Options nosniff
    encode zstd gzip
}
```
</details>

### 3. Cloudflare cache (only if the orange cloud is on)

Cloudflare → **Caching → Cache Rules → Create rule**: *URI Path* **contains** `manifest.json` → **Bypass cache**.
(The app also adds `?t=…` to its requests, so this is a second safety net.)

### 4. Your PC: keys and address

On **your own PC** (not on the server), in the project folder:

```bash
python tools/release.py init
```

It asks for `https://updates.YOURDOMAIN.com/clipscript/`, creates your signing keys in `C:\Users\YOU\.zimo-scribe-keys\`
and writes the public key into `zimo_update_config.py`. **Back that folder up** (USB stick / password manager). If you lose
it, existing installs can no longer accept your updates. Never upload it anywhere.

Commit `zimo_update_config.py` before you build the app, because the address and public key must be inside the app.
Because that file is part of the code, **everyone who gets Zimo Scribe any way at all (installer, portable zip, a copy of the
source code, a fork) receives updates from your server, with no GitHub involved.** The public key is not a secret. Only
your private key can sign an update, so nobody else can send updates to those copies.

### 5. Let your PC upload (one time)

Create a **limited** Linux user on the VPS that can only write to the update folder (it has no password, no sudo, and no access to your other sites):

```bash
# on your PC (Git Bash):
ssh-keygen -t ed25519 -f ~/.ssh/clipscript_deploy -N "" -C "clipscript-deploy"
cat ~/.ssh/clipscript_deploy.pub                      # copy this one line

# on the VPS (PuTTY, as root), paste your line between the quotes:
adduser --disabled-password --gecos "" clipdeploy
install -d -m 700 -o clipdeploy -g clipdeploy /home/clipdeploy/.ssh
echo 'PASTE-THE-LINE-HERE' > /home/clipdeploy/.ssh/authorized_keys
chown clipdeploy:clipdeploy /home/clipdeploy/.ssh/authorized_keys && chmod 600 /home/clipdeploy/.ssh/authorized_keys
chown -R clipdeploy:clipdeploy /var/www/updates/clipscript

# on your PC: a short name for the server
cat >> ~/.ssh/config <<'EOF'
Host clipscript-vps
    HostName YOUR_VPS_IP
    User clipdeploy
    IdentityFile ~/.ssh/clipscript_deploy
    IdentitiesOnly yes
EOF
ssh clipscript-vps "echo CONNECTED"
```

Even if this key were stolen, nobody could send a fake update: updates must be signed with the private key in `.zimo-scribe-keys`.

---

## Sending an update (every time)

**The easy way** (Git Bash, inside the project folder):

1. Raise the number in `zimo_scribe/version.py` (for example `1.0.0` to `1.0.1`).
2. Run:

```bash
bash tools/send-update.sh "Faster start" "Fixes and a faster start"
```

It shows what it is about to send and waits for you to type `yes`. Then it runs the tests, packs the app, signs it, uploads it
to the server and asks the real server what an old copy of the program will see. At the end it prints `OK`.
Add `--optional` at the end for an update without a deadline.

* The program checks your server about once a day, whether it was installed with the Setup file, unzipped from the portable
  zip, or started from a copy of the source code.
* Every older copy shows a friendly box once a day for **10 days**, counted from the day *that user* first sees the update.
* After 10 days downloading from video sites is switched off until the update is installed.
* You can check the server at any time: `python tools/release.py check-live`.

**The manual way** (what the script does):

```bash
python tools/release.py pack-app
python tools/release.py publish --min-version 1.0.1 --upload clipscript-vps:/var/www/updates/clipscript/
python tools/release.py check-live
```

(Without `--upload`, copy the contents of the `release/` folder to `/var/www/updates/clipscript/` by hand.)

### Making an update **required** (starts the 10-day clock)

```bash
python tools/release.py publish --min-version 1.0.1 --grace-days 10 \
  --notes-file tools/release-notes.example.json --upload user@YOUR_VPS_IP:/var/www/updates/clipscript/
```

* Every copy older than 1.0.1 now has to update.
* **The 10 days start separately for every user, the first time their copy sees this update.** Nobody is cut off in one go.
* Once a day the app shows a friendly box that explains *why* (your `why` text and notes) with a countdown.
* After 10 days only downloading from video sites is switched off. Transcribing files from the PC, the editor and the library keep working.
* People who cannot reach your server can use the **offline file** `release/offline/ZimoScribe-update-X.Y.Z.zimoscribeupdate`: send it by Telegram and they install it from Settings → Updates → *Install from a file*.

### Changing the app's *launcher* or the installer

Most updates (new screens, fixes, new download engine) are delivered **without** reinstalling. Only changes to `app.py`,
`zimo_boot.py`, `zimo_updater.py` or Python itself need a new setup file: build it with GitHub Actions, then
`publish --installer path\to\ZimoScribe-Setup-1.1.0.exe --min-shell 1.1.0`.

---

## Checking that everything is healthy

```bash
python tools/healthcheck.py --telegram
```

It checks the server, the signature, and that the newest download engine can still read sample links. Run it from your PC or
the VPS (GitHub's servers are often blocked by video sites). Put it in a daily scheduled task / cron job:

```cron
17 6 * * *  cd /home/YOU/zimo-scribe && ZIMO_SCRIBE_TG_TOKEN=xxx ZIMO_SCRIBE_TG_CHAT=yyy python3 tools/healthcheck.py --telegram
```

If a site breaks, run `pack-engine` + `publish`: all users get the fix silently in the background within a day.

## Backups

Copy the folder `C:\Users\YOU\.zimo-scribe-keys\` to a safe place now. That is the one thing that cannot be recreated.
