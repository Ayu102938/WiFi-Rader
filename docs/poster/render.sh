#!/usr/bin/env bash
# Re-render the poster after dropping the photos into photos/.
#
#   ./render.sh        # A2 (420 x 594 mm) -> poster.pdf
#   SIZE=a3 ./render.sh  # A3 (297 x 420 mm) -> poster-a3.pdf
#
# The layout is built for A2. The A3 copy is the same sheet scaled by 1/sqrt(2),
# so every proportion (and every font size relative to the page) is preserved.
set -eu
cd "$(dirname "$0")"

size=${SIZE:-a2}
case "$(echo "$size" | tr 'A-Z' 'a-z')" in
  a2) page="420mm 594mm"; out=poster.pdf; html=poster.html ;;
  a3) page="297mm 420mm"; out=poster-a3.pdf; html=.poster-a3.html ;;
  *)  echo "SIZE must be a2 or a3" >&2; exit 2 ;;
esac

if [ "$html" != "poster.html" ]; then
  # zoom scales the layout too, so the sheet becomes 297 x 420 mm instead of
  # overflowing the page and spilling onto a second one.
  python3 - "$page" > "$html" <<'PY'
import sys, pathlib
page = sys.argv[1]
src = pathlib.Path('poster.html').read_text()
override = (
    "<style>\n"
    "  @page { size: %s; margin: 0; }\n"
    "  html, body { width: 297mm; height: 420mm; background: #fff; }\n"
    "  .sheet { zoom: 0.70710678; }\n"
    "</style>\n</head>" % page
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
