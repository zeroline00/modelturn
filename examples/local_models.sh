#!/bin/sh
# An LLM call and an image job on the same Mac, started at the same moment.
# Needs ollama (with a pulled model) and mflux. Change the names to what you use.
set -eu

modelturn run --shared --label summary -- \
  ollama run qwen3:14b "Summarize unified memory in two sentences." &

# The image job waits for the summary, then unloads the LLM so its memory is free.
modelturn run --exclusive --label image --wait 1800 -- sh -c '
  ollama stop qwen3:14b || true
  mflux-generate-z-image-turbo -q 4 --steps 8 --prompt "a lighthouse at dawn" --output lighthouse.png
'
wait
