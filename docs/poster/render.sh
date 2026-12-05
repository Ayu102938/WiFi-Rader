#!/usr/bin/env bash
# Re-render poster.pdf after dropping the photos into photos/.
set -eu
cd "$(dirname "$0")"
google-chrome-stable --headless --disable-gpu --no-sandbox \
    --no-pdf-header-footer --virtual-time-budget=4000 \
    --print-to-pdf=poster.pdf "file://$PWD/poster.html" >/dev/null 2>&1
echo "wrote $(pwd)/poster.pdf ($(du -h poster.pdf | cut -f1))"
