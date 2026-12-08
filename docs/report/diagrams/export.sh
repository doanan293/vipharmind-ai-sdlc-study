#!/usr/bin/env bash
# Export every diagram: cropped PDF for the report, 2x PNG for the slides.
# Output: docs/report/generated/figures/diagram_<name>.{pdf,png}
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="$here/../generated/figures"
mkdir -p "$out"
drawio=(drawio --no-sandbox)
# headless: drawio (Electron) needs a display
if [[ -z "${DISPLAY:-}" ]] && command -v xvfb-run >/dev/null; then
  drawio=(xvfb-run -a drawio --no-sandbox)
fi
for f in "$here"/*.drawio; do
  name="$(basename "$f" .drawio)"
  "${drawio[@]}" -x -f pdf --crop -o "$out/diagram_$name.pdf" "$f" >/dev/null 2>&1
  "${drawio[@]}" -x -f png -s 2 -b 20 -o "$out/diagram_$name.png" "$f" >/dev/null 2>&1
  echo "diagram_$name: pdf + png"
done
