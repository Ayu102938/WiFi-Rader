#!/usr/bin/env bash
# Re-render the poster after dropping the photos into photos/.
#
#   ./render.sh            # A3 landscape (420 x 297 mm) -> poster-a3.pdf
#   SIZE=a2 ./render.sh    # A2 landscape (594 x 420 mm) -> poster.pdf
#
# The sheet is laid out for A3; the A2 copy is the same sheet scaled by sqrt(2)
# (zoom scales the layout too), so proportions and line breaks are identical.
set -eu
cd "$(dirname "$0")"

size=$(echo "${SIZE:-a3}" | tr 'A-Z' 'a-z')
case "$size" in
  a3) page="420mm 297mm"; out=poster-a3.pdf; zoom=1; html=poster.html ;;
  a2) page="594mm 420mm"; out=poster.pdf;    zoom=1.41421356; html=.poster-a2.html ;;
  *)  echo "SIZE must be a3 or a2" >&2; exit 2 ;;
esac

if [ "$html" != "poster.html" ]; then
  python3 - "$page" "$zoom" > "$html" <<'PY'
import sys, pathlib
page, zoom = sys.argv[1], sys.argv[2]
src = pathlib.Path('poster.html').read_text()
override = (
    "<style>\n"
    "  @page { size: %s; margin: 0; }\n"
    "  html, body { width: 594mm; height: 420mm; background: #fff; }\n"
    "  .sheet { zoom: %s; }\n"
    "</style>\n</head>" % (page, zoom)
)
print(src.replace("</head>", override, 1))
PY
  trap 'rm -f "$html"' EXIT
fi

google-chrome-stable --headless --disable-gpu --no-sandbox \
    --no-pdf-header-footer --virtual-time-budget=4000 \
    --print-to-pdf="$out" "file://$PWD/$html" >/dev/null 2>&1

pages=$(pdfinfo "$out" 2>/dev/null | awk '/^Pages:/ {print $2}')
box=$(pdfinfo "$out" 2>/dev/null | awk '/^Page size:/ {print $3, $4, $5}')
echo "wrote $(pwd)/$out ($(du -h "$out" | cut -f1), pages=$pages, ${box:-unknown})"
if [ "$pages" != "1" ]; then
  echo "ERROR: expected 1 page" >&2
  exit 1
fi
