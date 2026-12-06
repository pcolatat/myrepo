# Working in a Codespace (iPad-friendly)

The `.devcontainer/` folder sets up Python 3 + uv, R (with the packages used by `R/*.R`), Node, the Claude Code CLI (`claude`) and the OpenAI Codex CLI (`codex`).

## 1. One-time: add your API keys as Codespaces secrets
On github.com: **Settings → Codespaces → Secrets → New secret** (your personal settings, not the repo's).

| Name | Value |
|---|---|
| `ANTHROPIC_API_KEY` | your Anthropic API key |
| `OPENAI_API_KEY` | your OpenAI API key |

Give each secret access to this repository. Nothing is stored in the repo itself. If you skip this, Codespaces prompts for them when you create the codespace.

## 2. Open it from the iPad
1. In Safari, go to the repo on github.com → **Code → Codespaces → Create codespace on main**.
2. Wait for the first build (several minutes; later opens are fast). It runs in the browser as VS Code for the Web.
3. Open a terminal: **☰ menu → Terminal → New Terminal**.

Tip: Share → Add to Home Screen gives the codespace more screen space.

## 3. Sign in to the CLIs
- **Claude Code**: run `claude`. It picks up `ANTHROPIC_API_KEY`; the first time it asks whether to use that key, so answer yes.
- **Codex**: signed in during setup if `OPENAI_API_KEY` was set. If not (or you added the secret later), run
  `printenv OPENAI_API_KEY | codex login --with-api-key`, then `codex`.

If you add or change a secret after the codespace exists, stop and reopen the codespace (**☰ → Codespaces → Stop current codespace**) so it loads the new value.

## Housekeeping
- Added R packages to scripts in `R/`? Run `bash .devcontainer/post-create.sh` to install them.
- Python: `uv sync` / `uv run …` as usual.
- Stop idle codespaces at github.com/codespaces to save your free hours.
