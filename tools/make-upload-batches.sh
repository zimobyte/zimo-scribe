#!/usr/bin/env bash
# Copies the project into numbered folders of at most 90 files each, so you can upload them on github.com
# with "Add file > Upload files" (the website accepts at most 100 files at a time). No git push is involved.
# Files that .gitignore excludes (your keys, build output, test environment) are never copied.
#
#   bash tools/make-upload-batches.sh            # creates ~/Downloads/zimo-scribe-upload/
#   bash tools/make-upload-batches.sh /some/dir  # or another folder
#
# Upload order: the numbered folders first (01, 02, ...), the folder named zz-last-github-workflows LAST.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="${1:-$HOME/Downloads/zimo-scribe-upload}"
MAX=90

[ -d .git ] || { echo "Run this inside the project folder (the one that has .git)." >&2; exit 2; }
if [ -e "$OUT" ] && [ -n "$(ls -A "$OUT" 2>/dev/null)" ]; then
  echo "The folder $OUT already exists and is not empty. Move or delete it first, then run again." >&2
  exit 2
fi
mkdir -p "$OUT"

LIST="$(mktemp)"
git ls-files -co --exclude-standard -z | tr '\0' '\n' | LC_ALL=C sort > "$LIST"

# the private key must never be in the list, whatever .gitignore says
if grep -Eqi '(^|/)(\.clipscript-keys|\.zimo-scribe-keys|update_.*private\.key)|\.private\.key$' "$LIST"; then
  echo "STOP: a private key file is in the project folder list. Remove it from the project and run again." >&2
  exit 3
fi

n=0; batch=1; count=0; last=0
dest() { printf '%s/%02d' "$OUT" "$1"; }
while IFS= read -r f; do
  [ -f "$f" ] || continue                       # listed in git but already deleted from disk
  case "$f" in
    .github/*) target="$OUT/zz-last-github-workflows" ;;
    *) if [ "$count" -ge "$MAX" ]; then batch=$((batch + 1)); count=0; fi
       count=$((count + 1)); target="$(dest "$batch")" ;;
  esac
  mkdir -p "$target/$(dirname "$f")"
  cp -p "$f" "$target/$f"
  n=$((n + 1))
done < "$LIST"
rm -f "$LIST"

echo
echo "Done: $n files copied to $OUT"
for d in "$OUT"/*/; do printf '  %-32s %s files\n' "$(basename "$d")" "$(find "$d" -type f | wc -l)"; done
echo
echo "Upload on github.com in this order: 01, 02, ... and zz-last-github-workflows at the very end."
