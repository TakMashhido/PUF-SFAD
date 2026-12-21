#!/usr/bin/env bash
# Proves every Tamarin model in parallel and writes the proofs and a summary to results/tamarin/.
set -euo pipefail
T="${PUFSFAD_TOOLS:-$HOME/.local/share/pufsfad-tools}"; cd "$(dirname "$0")/.."; mkdir -p results/tamarin
export PATH="$T/maude:$PATH" MAUDE_LIB="$T/maude"
for f in formal/*.spthy; do n=$(basename "$f" .spthy)
  "$T/tamarin/tamarin-prover" --prove --derivcheck-timeout=0 "$f" --output="results/tamarin/proof_$n.spthy" +RTS -N3 -M3G -RTS > "results/tamarin/$n.log" 2>&1 & done; wait
for f in formal/*.spthy; do n=$(basename "$f" .spthy); sed -n '/summary of summaries/,/^=====/p' "results/tamarin/$n.log" | grep -vE '^\s*$|processing time|output:'; done > results/tamarin/summary.txt
cat results/tamarin/summary.txt
