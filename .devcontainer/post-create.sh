#!/usr/bin/env bash
# Runs once when the codespace is created. Safe to re-run by hand.
set -euo pipefail

echo "==> Installing OpenAI Codex CLI"
npm install -g @openai/codex

echo "==> Installing R packages used by scripts in R/"
python3 .devcontainer/r_packages.py | xargs -r sudo Rscript -e '
  pkgs <- commandArgs(trailingOnly = TRUE)
  missing <- setdiff(pkgs, rownames(installed.packages()))
  if (length(missing)) install.packages(missing) else message("All R packages already installed.")
'

echo "==> Signing Codex in with OPENAI_API_KEY (if the secret is set)"
if [ -n "${OPENAI_API_KEY:-}" ]; then
  printenv OPENAI_API_KEY | codex login --with-api-key || echo "Codex login failed; run it manually (see CODESPACE.md)."
else
  echo "OPENAI_API_KEY not set; skipping. See CODESPACE.md."
fi

[ -n "${ANTHROPIC_API_KEY:-}" ] || echo "ANTHROPIC_API_KEY not set; Claude Code will ask you to log in. See CODESPACE.md."

echo "==> Done"
