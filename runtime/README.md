# DCIM AI Assistant — Optional native Ubuntu / WSL2 lab

This is an alternative development environment for the NetBox-based proof of concept, not a production DCIM installation.

Use the [Docker Compose guide](../README.md) for the default installation. The following scripts run services directly on Linux and keep separate data. Stop any Compose stack using the same ports before starting the native lab.

## Host requirements

Use Ubuntu 24.04 x86-64 or that distribution inside WSL2. Open Bash in the repository root. Use a regular Linux account for all project scripts. On a fresh Ubuntu installation, install prerequisites once with your usual package administrator.

```bash
sudo apt update
sudo apt install git curl ca-certificates python3 python3-venv zstd
```

Allow several GB of disk space for the runtime, model, database and Python packages. Model loading needs additional RAM or VRAM. Initial setup downloads packages from Ubuntu, GitHub, PyPI and the Ollama model registry.

By default the lab lives under `$HOME/.local/share/dcim-assistant-lab`. To change it, set `DCIM_LAB` in **every** terminal before running commands. Use a short absolute Linux path without spaces, owned by your account and accessible only to it (mode 700). On WSL2, keep the database on the Linux filesystem.

## Start the local API

**Terminal A** installs the pinned Linux Ollama archive, checks its SHA-256 digest and serves only on loopback. Leave it open.

```bash
bash runtime/ollama.sh install
bash runtime/ollama.sh serve
```

**Terminal B** downloads the model, checks structured output using a Vietnamese question, then provisions NetBox. Keep the web process running.

```bash
bash runtime/ollama.sh pull
bash runtime/ollama.sh check
bash runtime/demo.sh setup
cat "${DCIM_LAB:-$HOME/.local/share/dcim-assistant-lab}/demo-password.txt"
bash runtime/demo.sh serve
```

Sign in at [NetBox](http://127.0.0.1:18080/plugins/dcim-assistant/) as `demo`. The password is generated locally. Keep the file outside the repository. Ask “Where is S01 deployed?” to exercise the model. Simply opening the page or choosing **Simulate** uses NetBox directly.

If a local Ollama service already owns port 11434, use that service instead. Run `ollama pull qwen3:4b` and `python3 runtime/check_ollama.py` in the same environment as NetBox. The bundled runtime keeps its model files separately under the lab directory.

### What setup installs

- [NetBox v4.4.10](https://github.com/netbox-community/netbox/tree/v4.4.10) at commit `fa8a9ef9de35b349d3ecd3c25ef98ba08a0a67c3`, a Python 3.12 virtual environment, binary psycopg and the editable plugin.
- PostgreSQL 16 over a private Unix socket and Redis 7 on loopback port 56441 with a generated password. Ubuntu supplies patch versions. NetBox runs its development server on loopback port 18080.
- A separate database named `netbox_lab`, synthetic inventory and a read-only user. This setup is for an isolated demonstration. Keep the services on loopback.

## Configure a different API

Set variables in the **NetBox web process environment** before starting it. Restart that process after any change. The adapter sends non-streaming chat requests and expects structured JSON. Compatibility depends on the server and model supporting the exact request format in [llm.py](../plugin/dcim_assistant/llm.py).

| Variable | Default | Purpose |
| --- | --- | --- |
| `DCIM_LLM_URL` | `http://127.0.0.1:11434/api/chat` | Full endpoint, including the path. Local HTTP also accepts `/v1/chat/completions`. |
| `DCIM_LLM_MODEL` | `qwen3:4b` | Model identifier. For the bundled runtime, set the same value before pull, check and serve. |
| `DCIM_LLM_TIMEOUT` | `45` | Socket timeout in seconds per API request, clamped to 1–120. One question can make two requests. |
| `DCIM_LLM_ALLOW_EXTERNAL` | unset | Set to `1` only for an approved external HTTPS endpoint. |
| `DCIM_LLM_API_KEY` | unset | Server-side bearer key for that external endpoint. |

### Local Chat Completions example

When an existing loopback server supports strict JSON schema responses, provide its actual port and model name. The following example uses Ollama's compatible endpoint.

```bash
export DCIM_LLM_URL=http://127.0.0.1:11434/v1/chat/completions
export DCIM_LLM_MODEL=qwen3:4b
bash runtime/demo.sh serve
```

### Optional hosted API

Only enable this for data approved for that provider. The provider receives question text, selected identifiers and prior scope. A second call may include the computed inventory summary and team names. API charges may apply. Keep keys out of source files, screenshots, browser settings and shell history.

Use a provider supporting HTTPS, bearer authentication, `/v1/chat/completions`, strict JSON schema output, `temperature` and `max_tokens`. Replace the two example values before running these commands in Bash. The hostname below is intentionally a placeholder.

```bash
export DCIM_LLM_URL=https://provider.example/v1/chat/completions
export DCIM_LLM_MODEL=your-model-id
export DCIM_LLM_ALLOW_EXTERNAL=1
read -rsp "Provider API key: " DCIM_LLM_API_KEY
printf '\n'
export DCIM_LLM_API_KEY
bash runtime/demo.sh serve
```

After stopping the server, run the following before restarting to return to the local defaults.

```bash
unset DCIM_LLM_URL DCIM_LLM_MODEL DCIM_LLM_ALLOW_EXTERNAL DCIM_LLM_API_KEY DCIM_LLM_TIMEOUT
```

The adapter rejects redirects, embedded URL credentials and query parameters. No hosted subscription is needed for the local test. The bundled API check always targets local Ollama.

## Verification

From the same repository and lab environment, run the checks below. Use the seeded local setup for the live conversation script.

```bash
bash runtime/demo.sh manage check
bash runtime/demo.sh manage test dcim_assistant.tests --noinput
bash runtime/demo.sh manage shell < experiments/live_chat.py
```

The Django suite uses a test database and controlled API responses. The conversation script uses the real local model through the Django view with the demo user's permissions. It prints question-level results, timing and answer text. Inspect generated wording separately. A successful routing check does not establish answer quality. The script also checks an unknown device and simulates an unavailable API.

### Optional browser check

The check targets port 18080. It reads the password from `DCIM_LAB` when set, then prefers the Compose project’s `.local/demo-password.txt` if present, otherwise the default Linux lab. For the native lab, explicitly export `DCIM_LAB` if both installations exist.

With the seeded web server running, use a recent Node.js LTS release and npm in the same Linux account. From the repository root, install Playwright in a temporary directory. The browser binary normally goes to Playwright's user cache.

```bash
pw_dir="$(mktemp -d)"
npm install --prefix "$pw_dir" playwright
(cd "$pw_dir" && npx playwright install chromium)
NODE_PATH="$pw_dir/node_modules" node experiments/browser-check.cjs
```

If Chromium reports missing system libraries, follow its Ubuntu dependency instructions. To use an installed Chrome instead, skip the browser download and run the final command with `DCIM_BROWSER=chrome` alongside `NODE_PATH`.

The check signs in using `demo-password.txt` under `DCIM_LAB` or the default lab directory. It exercises device navigation, POST questions, Ctrl+Enter, a two-host comparison, the 390-pixel layout, a suggested follow-up and reset. This checks the interface even when local rules answer a question. Use the conversation script above to verify model routing.

## Stop, restart and upgrade

- Stop the web process with Ctrl+C. Run `bash runtime/demo.sh stop` to stop the lab web server, Redis and PostgreSQL. The data directory remains.
- To release model memory while keeping the API running, use `bash runtime/ollama.sh unload`. To stop the bundled API, press Ctrl+C in Terminal A.
- For a normal restart, run `bash runtime/ollama.sh serve` in Terminal A and `bash runtime/demo.sh serve` in Terminal B. Reuse the same lab directory. Installation and pull are only needed again if files are missing or versions change.
- Upgrading from the earlier Vietnamese demo? Stop the lab, update the checkout, run `bash runtime/demo.sh setup` on the **same synthetic lab**, and restart. The seed upgrades labels from the earlier fixture and preserves verification dates. Do the same after moving the checkout so Python can find the editable plugin.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Missing Ubuntu packages or an expired package index | Refresh APT indexes, confirm Ubuntu 24.04 x86-64 and rerun setup. |
| Port already in use | Reuse the intended local service or stop the previous lab instance before starting another. |
| Offline rules appear | Check the API process, model name and endpoint. Run the local model check and retry after loading. For a slow first request, raise the timeout before restarting NetBox. |
| Model identified but direct summary shown | Interpretation succeeded. The second response was unavailable or failed validation. Check the records and simplify the question. |
| Empty or incomplete results | Check view permissions, VM device assignments, service parents and grouping fields. |
| Expired follow-up | Start over and include a device name or service code in the first question. |
