#!/usr/bin/env bash
# Send an update to every user, from your own server.   (Git Bash, inside the project folder)
#
#   bash tools/send-update.sh "Short title" "One sentence: why users should update"
#   bash tools/send-update.sh "Short title" "Why" --optional      # no 10-day deadline, only a friendly notice
#
# Before you run it:
#   1. raise the number in zimo_scribe/version.py (for example 1.0.0 -> 1.0.1)
#   2. write the new features in tools/whats-new.txt, one line each:   Short title | One sentence
#      They appear in the box users see ("What's new"). Empty file = the box shows only the title and the reason.
#
# What happens for users: every copy of the program (installed, portable, or run from the source code) checks your server.
# A copy with an older version shows a dialog once a day for 10 days (counted from the day THAT user first sees the update).
# After the 10 days the program asks for the update before it can be used. With --optional there is no deadline.
set -euo pipefail
cd "$(dirname "$0")/.."

TITLE="${1:-}"; WHY="${2:-}"; MODE="${3:-}"
TARGET="${SEND_TARGET:-clipscript-vps:/var/www/updates/clipscript/}"
if [ -z "$TITLE" ] || [ -z "$WHY" ]; then
  echo 'Usage: bash tools/send-update.sh "Short title" "One sentence: why users should update" [--optional]' >&2
  exit 2
fi

if [ -n "${PY:-}" ]; then :
elif [ -f .venv-test/Scripts/python.exe ]; then PY=.venv-test/Scripts/python.exe
elif command -v py >/dev/null 2>&1; then PY="py -3.12"
else PY=python3; fi

VERSION="$(grep -oE '__version__ = "[0-9]+\.[0-9]+\.[0-9]+"' zimo_scribe/version.py | grep -oE '[0-9]+\.[0-9]+\.[0-9]+')"
[ -n "$VERSION" ] || { echo "Could not read the version from zimo_scribe/version.py" >&2; exit 2; }

echo "About to send version $VERSION to all users."
echo "  Title : $TITLE"
echo "  Why   : $WHY"
if [ "$MODE" = "--optional" ]; then echo "  Mode  : optional (no deadline)"; else echo "  Mode  : required after 10 days"; fi
if [ "${ASSUME_YES:-}" != "1" ]; then
  read -r -p "Type yes to send: " ANSWER
  [ "$ANSWER" = "yes" ] || { echo "Cancelled. Nothing was sent."; exit 1; }
fi

if [ "${SKIP_TESTS:-}" != "1" ]; then
  echo; echo "== 1/4 Running the tests (about a minute) =="
  $PY -m pytest -q -x
fi

echo; echo "== 2/4 Packing version $VERSION =="
$PY tools/release.py pack-app

echo; echo "== 3/4 Signing and uploading to your server =="
ARGS=(--title "$TITLE" --why "$WHY" --upload "$TARGET" --whats-new tools/whats-new.txt)
[ "$MODE" = "--optional" ] || ARGS+=(--min-version "$VERSION")
$PY tools/release.py publish "${ARGS[@]}"

echo; echo "== 4/4 Checking what an old copy of the program will see =="
if [ "${SKIP_LIVE:-}" = "1" ]; then echo "(skipped)"; else $PY tools/release.py check-live; fi

echo; echo "Done. Version $VERSION is on your server."
