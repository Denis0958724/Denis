#!/usr/bin/env bash
# Rebuild the D3 research set with the exact parameters used on 2026-12-03 (stdlib Python only).
# Every response is cached under data/_cache/schedule_images, so a re-run makes almost no network requests.
# Run from the project root:  bash ml/datasets/schedule_images/scripts/run_all.sh
# Add --fresh to wipe data/schedule_images/raw and the generated annotations first.
set -euo pipefail
PY="ml/.venv/Scripts/python.exe -I"
S="ml/datasets/schedule_images/scripts"

if [[ "${1:-}" == "--fresh" ]]; then
  rm -rf data/schedule_images/raw
  rm -f ml/datasets/schedule_images/annotations/*.json
fi

# Lvivoblenergo: archive with paired text (labels)
$PY $S/fetch_loe.py --since 2026-10-01
$PY $S/fetch_loe.py --since 2025-10-01 --until 2026-09-30 --date-every 5 --mobile-every 2
# Volynoblenergo: official archive (no labels)
$PY $S/fetch_voe.py --since 2026-10-01
$PY $S/fetch_voe.py --since 2025-09-01 --until 2026-09-30 --date-every 7 --first-every 2
# Zakarpattiaoblenergo: media list of the poweron API (no labels)
$PY $S/fetch_zakarpattia.py --since 2026-09-01 --older-every 8 --max 32
# Sumyoblenergo: news posts in category GPV (no labels)
$PY $S/fetch_sumy.py --since 2026-10-01 --max 30
# Chernihivoblenergo: official Telegram channel preview (no labels)
$PY $S/fetch_chernihiv.py --since 2026-10-01 --max 30
# Khmelnytskoblenergo: older news posts with body images (no labels)
$PY $S/fetch_hoe.py --max 25
# DTEK via uapowerguardkit/outage-data-ua (MIT): image + JSON of the same commit (labels)
# DTEK mirror disabled by D-013 (data obtained by passing bot protection), not run
# $PY $S/fetch_dtek_repo.py --since 2026-10-01 --every 6 --max-empty-per-region 1

# labels from paired machine-readable sources, then the manifest
$PY $S/pair_labels_loe.py
# $PY $S/pair_labels_dtek.py
$PY $S/build_manifest.py

# automatic cell labels for colour grids (claude-d7n4), checked by overlays in data/_review/schedule_images/
$PY $S/annotate_volyn.py --overlay
$PY $S/annotate_grid.py --provider khmelnytskoblenergo --overlay
$PY $S/annotate_grid.py --provider zakarpattiaoblenergo --overlay
# intervals read from Sumy and Chernihiv images (vision), see data/schedule_images/reading/*.jsonl
[ -f data/schedule_images/reading/sumy.jsonl ] && $PY $S/intervals_to_label.py data/schedule_images/reading/sumy.jsonl
[ -f data/schedule_images/reading/chernihiv.jsonl ] && $PY $S/intervals_to_label.py data/schedule_images/reading/chernihiv.jsonl
$PY $S/build_manifest.py
