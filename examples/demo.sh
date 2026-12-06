#!/usr/bin/env bash
# Runs the full SentinelFIM flow on a throw-away copy of examples/sample_target.
set -e
cd "$(dirname "$0")/.."
WORK="$(mktemp -d)"
cp -r examples/sample_target "$WORK/target"

python -m sentinelfim init "$WORK/target" -b "$WORK/baseline.json"
echo "--- simulating an intruder ---"
echo "backdoor=enabled" >> "$WORK/target/config/app.conf"
echo "stolen" > "$WORK/target/notes/loot.txt"
rm "$WORK/target/data/users.csv"
python -m sentinelfim check "$WORK/target" -b "$WORK/baseline.json" -r "$WORK/report.html" || true
echo "report: $WORK/report.html"
