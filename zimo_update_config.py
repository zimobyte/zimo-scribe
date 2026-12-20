# Update settings for the installed app (the "shell").
#
# Easiest way to fill this in:   python tools/release.py init
# That command asks for your update address, creates your signing keys, and writes this file for you.
#
# UPDATE_URLS : where the app looks for updates. Must end with "/". The first one is the main address;
#               the others are backups. Each one must serve manifest.json and manifest.json.sig.
# PUBLIC_KEYS : public signing keys (safe to publish). The app trusts only updates signed by these keys.
#               The private key never leaves your computer.

UPDATE_URLS = ["https://clipscript.nettfreedaily.xyz/clipscript/"]
PUBLIC_KEYS = ["Xi0Rk9MAE77RchBaIJFj6ILN7zHBs3zenXVriGb42ks=", "5LmL/LEDIAKi+MArw4XrM8LqL0o6Unnf0yh2oROPkHY="]
