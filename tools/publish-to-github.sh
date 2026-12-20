#!/usr/bin/env bash
# Put Zimo Scribe on GitHub.   (Git Bash, inside the project folder)
#
#   bash tools/publish-to-github.sh
#
# It asks for your GitHub user name and your token. The token is typed hidden, is used for this one upload and is never saved.
# What it does, in order:
#   1. checks the token and the user name
#   2. writes your user name into the README, the website page and the links (they hold a placeholder until now)
#   3. creates the public repository "zimo-scribe" if it does not exist, with description and topics
#   4. commits everything and uploads it (this does NOT start any GitHub build)
#   5. turns on the GitHub Pages website (best effort)
#   6. asks if you want to start the one build that makes the installer and the public release
#
# Token: GitHub > Settings > Developer settings > Personal access tokens > Tokens (classic) > scopes "repo" and "workflow".
set -euo pipefail
cd "$(dirname "$0")/.."

REPO="zimo-scribe"
API="${ZS_GH_API:-https://api.github.com}"
GIT_BASE="${ZS_GH_GIT:-https://github.com}"
PH="ZIMO_GH""_USER"      # the placeholder (written in two pieces so this script does not rewrite itself)
DESC="Free Windows app: paste a YouTube, Instagram, TikTok or X link and get a transcript, SRT/VTT subtitles, AI summary and translation. Offline Whisper, no account."
TOPICS='["video-to-text","youtube-transcript","transcription","speech-to-text","whisper","faster-whisper","subtitles","srt","vtt","instagram","tiktok","twitter","yt-dlp","windows","desktop-app","offline","privacy","ai-summary","translation","transcript-generator"]'

die() { echo; echo "STOP: $*" >&2; exit 1; }
json_field() { grep -o "\"$1\" *: *\"[^\"]*\"" | head -1 | sed 's/.*: *"\(.*\)"/\1/'; }

command -v git >/dev/null || die "Git is not installed."
command -v curl >/dev/null || die "curl is not available."

GH_USER="${GH_USER:-}"; GH_TOKEN="${GH_TOKEN:-}"
[ -n "$GH_USER" ] || read -r -p "GitHub user name of the NEW account: " GH_USER
[ -n "$GH_TOKEN" ] || { read -r -s -p "Token (nothing is shown while you paste; press Enter): " GH_TOKEN; echo; }
GH_USER="$(echo "$GH_USER" | tr -d '[:space:]')"; GH_TOKEN="$(echo "$GH_TOKEN" | tr -d '[:space:]')"
[ -n "$GH_USER" ] && [ -n "$GH_TOKEN" ] || die "User name and token are both needed."

gh_api() {   # method path [json-body]  -> prints body, then a last line with the HTTP code
  local m="$1" p="$2" b="${3:-}"
  if [ -n "$b" ]; then
    curl -sS -X "$m" -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" -H "Content-Type: application/json" -d "$b" -w '\n%{http_code}' "$API$p"
  else
    curl -sS -X "$m" -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" -w '\n%{http_code}' "$API$p"
  fi
}
code_of() { tail -n1 <<<"$1"; }
body_of() { sed '$d' <<<"$1"; }

echo; echo "== 1/6 Checking the token =="
R="$(gh_api GET /user)" || die "No connection to GitHub. Check the internet or VPN and run again."
[ "$(code_of "$R")" = "200" ] || die "GitHub did not accept the token (code $(code_of "$R")). Make a new token and run again."
REAL_USER="$(body_of "$R" | json_field login)"
if [ "$(echo "$REAL_USER" | tr 'A-Z' 'a-z')" != "$(echo "$GH_USER" | tr 'A-Z' 'a-z')" ]; then
  die "This token belongs to the account \"$REAL_USER\", not \"$GH_USER\". Use the right token or the right name."
fi
GH_USER="$REAL_USER"
echo "OK, signed in as $GH_USER"

echo; echo "== 2/6 Writing your user name into the links =="
FILES="$(grep -rIl "$PH" . --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv-test --exclude-dir=__pycache__ || true)"
if [ -n "$FILES" ]; then
  while IFS= read -r f; do sed -i "s|$PH|$GH_USER|g" "$f"; done <<<"$FILES"
  echo "Updated $(echo "$FILES" | wc -l | tr -d ' ') files"
else
  echo "Nothing to change (already done)"
fi

echo; echo "== 3/6 The repository =="
R="$(gh_api GET "/repos/$GH_USER/$REPO")"
if [ "$(code_of "$R")" = "200" ]; then
  echo "The repository $GH_USER/$REPO already exists. It will be used."
else
  R="$(gh_api POST /user/repos "{\"name\":\"$REPO\",\"description\":\"$DESC\",\"private\":false,\"has_issues\":true,\"has_wiki\":false,\"has_projects\":false}")"
  case "$(code_of "$R")" in
    201) echo "Created $GH_USER/$REPO" ;;
    *) die "Could not create the repository (code $(code_of "$R")). Create an EMPTY public repository named $REPO on github.com yourself (no README, no .gitignore, no license), then run this again." ;;
  esac
fi
gh_api PATCH "/repos/$GH_USER/$REPO" "{\"description\":\"$DESC\",\"homepage\":\"https://$GH_USER.github.io/$REPO/\"}" >/dev/null || true
T="$(gh_api PUT "/repos/$GH_USER/$REPO/topics" "{\"names\":$TOPICS}")" || true
[ "$(code_of "$T")" = "200" ] && echo "Topics set" || echo "(Topics could not be set. Add them later by hand, see docs/GITHUB_SETTINGS.md.)"

echo; echo "== 4/6 Uploading the files =="
[ -d .git ] || git init -q
git checkout -q -B main
git config user.name "$GH_USER"
git config user.email "$GH_USER@users.noreply.github.com"
git add -A
if git ls-files | grep -Eqi '(^|/)(\.clipscript-keys|\.zimo-scribe-keys|update_.*private\.key)|\.private\.key$'; then
  die "A private signing key is in the file list. Nothing was uploaded. Move it out of this folder."
fi
if git diff --cached --quiet; then echo "No new changes to save"; else git commit -q -m "Zimo Scribe $(grep -oE '[0-9]+\.[0-9]+\.[0-9]+' zimo_scribe/version.py | head -1)"; fi
PUSH_URL="$GIT_BASE/$GH_USER/$REPO.git"
case "$GIT_BASE" in https://*) PUSH_URL="https://$GH_USER:$GH_TOKEN@${GIT_BASE#https://}/$GH_USER/$REPO.git" ;; esac
# credential.helper= : do not use (or fill) the Windows saved logins, so the other account can never be used by mistake
PUSHED=no
if OUT="$(git -c credential.helper= push -u "$PUSH_URL" main 2>&1)"; then PUSHED=yes
elif echo "$OUT" | grep -qiE "rejected|fetch first|non-fast-forward"; then
  # the repository already has older files: replace them completely with this version
  echo "The repository already has older files. Replacing them with the new version."
  if OUT="$(git -c credential.helper= push -f -u "$PUSH_URL" main 2>&1)"; then PUSHED=yes; fi
fi
if [ "$PUSHED" != "yes" ]; then
  OUT="${OUT//$GH_TOKEN/***}"
  echo "$OUT"
  if echo "$OUT" | grep -qi "workflow"; then die "The token needs the \"workflow\" permission. Make a new token with the boxes repo AND workflow ticked."; fi
  die "The upload failed (see above)."
fi
git remote remove origin 2>/dev/null || true
# the user name inside the address makes Git use THIS account for every later push
git remote add origin "https://$GH_USER@github.com/$GH_USER/$REPO.git"
git branch -q --set-upstream-to=origin/main main 2>/dev/null || true
echo "Uploaded."

echo; echo "== 5/6 The website (GitHub Pages) =="
P="$(gh_api POST "/repos/$GH_USER/$REPO/pages" '{"source":{"branch":"main","path":"/docs"}}')" || true
case "$(code_of "$P")" in
  201|409) echo "Website is on: https://$GH_USER.github.io/$REPO/ (it appears in a few minutes)" ;;
  *) echo "(Could not turn the website on by itself. Settings > Pages > Deploy from a branch > main > /docs > Save.)" ;;
esac

echo; echo "== 6/6 The installer =="
VER="$(grep -oE '__version__ = "[0-9]+\.[0-9]+\.[0-9]+"' zimo_scribe/version.py | grep -oE '[0-9]+\.[0-9]+\.[0-9]+')"
echo "Nothing is building yet. To build the Windows installer and publish the public release v$VER there is ONE build (about 30 to 40 minutes)."
if [ "${START_BUILD:-}" = "yes" ]; then A=y; else read -r -p "Start that build now? (y/N): " A; fi
if [ "$A" = "y" ] || [ "$A" = "Y" ]; then
  git tag -f "v$VER" >/dev/null
  if ! OUT="$(git -c credential.helper= push -f "$PUSH_URL" "v$VER" 2>&1)"; then echo "${OUT//$GH_TOKEN/***}"; die "Could not push the tag."; fi
  echo "Started. Watch it at: https://github.com/$GH_USER/$REPO/actions"
  echo "When it turns green, the installer is at: https://github.com/$GH_USER/$REPO/releases/latest"
else
  echo "Skipped. Later, to start it:  git tag v$VER && git push origin v$VER"
fi

echo; echo "Done. Your page: https://github.com/$GH_USER/$REPO"
