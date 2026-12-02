#!/bin/bash
cd -- "$(dirname -- "$0")" || exit 1
export PYTHONUTF8=1
if [ -z "$EXHIBITION_ARCHIVE" ]; then
  EXHIBITION_ARCHIVE=$(/usr/bin/osascript -e 'POSIX path of (choose folder with prompt "Choose the local OneDrive exhibition archive folder")') || exit 1
  export EXHIBITION_ARCHIVE
fi
for candidate in .runtime/darwin-arm64/bin/python .runtime/darwin-x86_64/bin/python .venv-mac/bin/python /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 python3.12 python3.11; do
  if "$candidate" -c 'import sys; from PIL import Image; sys.exit(0 if sys.version_info[:2] in ((3,11),(3,12)) else 1)' >/dev/null 2>&1; then
    "$candidate" -m exhibition.launch "$@"
    result=$?
    if [ "$result" -ne 0 ]; then read -r -p "Press Return to close..."; fi
    exit "$result"
  fi
done
echo 'Prepare the original AI Telephone model environment first (see exhibition/README.md).'
read -r -p 'Press Return to close...'
exit 1
