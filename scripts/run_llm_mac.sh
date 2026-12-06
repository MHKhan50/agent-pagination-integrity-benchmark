#!/bin/bash
# v0.2: five local models page through a cursor API (120 episodes each, up to 12 calls; about 2-4 hours on an M4),
# next to the four fixed rules. Resumable; commits and pushes outputs_llm when done.
set -e
cd "$(dirname "$0")/.."
curl -s http://localhost:11434/api/tags >/dev/null || { echo "Start Ollama first (open the Ollama app)."; exit 1; }
python3 -m unittest discover -s tests
python3 -m llm_study.run
git add outputs_llm && git commit -qm "v0.2 results: five local models on cursor pagination" && (git push -q || (git pull --rebase -q && git push -q)) && echo "Pushed."
