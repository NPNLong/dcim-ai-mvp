# NetBox maintenance assistant

Ask which services depend on a device, compare two maintenance windows, and open the NetBox records behind each answer. The plugin runs inside **NetBox Community 4.4.10**. It accepts English or Vietnamese questions and presents results in English.

![Comparing simultaneous and staggered maintenance on H01 and H02](docs/netbox-3.png)

**Try a conversation.** Ask “What would be affected if we took H01 offline tonight?” Then ask “What if we took H02 down at the same time?” and “Would separate maintenance windows help?”

In the sample inventory, S01 has placements on H01 and H02. If you take both offline together, neither placement remains. Restoring and checking the first host before stopping the second preserves one recorded placement for S01. S02 still needs a separate plan. Open the linked records and check live capacity and failover before acting.

[Windows guide in Vietnamese](Huong-dan-chay-NetBox.md) · [Plugin design](plugin/README.md) · [Backup and restore](#back-up-and-restore)

## Run with Docker Compose

Install Git and Docker Desktop with Linux containers, or Docker Engine with the Compose v2 plugin on Linux. Use Compose 2.30 or newer for the optional GPU override. Allow several GB of disk space for images and model weights. The first build needs Internet access. The default CPU setup runs Qwen3 4B locally and needs no API key.

Clone the repository **with its submodule**. If you already have the project, skip the clone, open a terminal in its root and run the submodule command.

```powershell
git clone --recurse-submodules https://github.com/NPNLong/dcim-ai-mvp.git netbox
cd netbox
git submodule update --init --recursive
```

For an NVIDIA GPU supported by Docker Desktop's WSL2 backend or NVIDIA Container Toolkit, copy the GPU override before starting. Skip this step for CPU. Preserve any existing custom override.

```powershell
Copy-Item compose.gpu.yaml compose.override.yaml
```

Windows users can run `.\netbox.ps1 start` in place of the startup commands below. On Linux the equivalent GPU copy command is `cp compose.gpu.yaml compose.override.yaml`. Run the following from the directory containing `compose.yaml`.

```powershell
docker compose up -d --build
docker compose ps -a
docker compose logs --tail 40 web model
```

Open **[Maintenance assistant](http://127.0.0.1:18080/plugins/dcim-assistant/)** when `web` is healthy. Sign in as **demo**. Read the generated password privately with `Get-Content .local/demo-password.txt` in PowerShell or `cat .local/demo-password.txt` on Linux. A restored database keeps its existing accounts and passwords. You can also open [a device](docs/netbox-1.png) and choose **Maintenance impact**.

Docker Desktop groups the services under **netbox**. This is a local demonstration using the Django development server and synthetic inventory. Keep both published ports on loopback.

| Service | Role | Access |
| --- | --- | --- |
| `web` | NetBox, plugin, migrations and initial demo setup | [localhost:18080](http://127.0.0.1:18080/) |
| `worker` | NetBox background jobs | Internal |
| `db` | PostgreSQL 16 | Internal |
| `redis` | Job queue and cache | Internal |
| `ollama` | Model API | [localhost:11434/api/tags](http://127.0.0.1:11434/api/tags) |
| `init`, `model` | Prepare local settings, obtain missing model weights and load the model | One-time jobs. Exited (0) is normal. |

The web page can open while Ollama downloads or loads the model. Wait for `model` to exit successfully before testing AI answers. After an idle period, you can warm up the model again with `docker compose exec ollama ollama run qwen3:4b "Say ready"`. Check `docker compose exec ollama ollama ps` for CPU/GPU use after a question. The first request can take longer than later requests.

## Read an answer

![Single-device analysis with links to NetBox records](docs/netbox-2.png)

| Ask | Expected result on the seeded data |
| --- | --- |
| What would be affected if H01 went offline? | S01 also has a placement on H02. S02 has no visible alternate. |
| What if H02 goes down at the same time? | With H01 still selected, S01 and S02 have no visible alternate. S03 still has H03. |
| Would separate maintenance windows help? | One placement remains for S01 during each window, provided recovery is verified between windows. S02 still needs a plan. |
| Who owns the service still at risk? | The assistant resolves the remaining group to S02 and identifies the Alert response team. The verification date needs review. |
| Where is S01 deployed? | VM01 on H01 and VM03 on H02. |
| H02 đang chạy những máy ảo nào? | VM03 and VM04. |

The page shows up to six preceding exchanges. Follow-ups use the most recent selection and intent. Use **Start over** to clear the conversation. An explicit device selection works without a model. This demo never schedules work or changes infrastructure.

## What the model does

The plugin calls a chat API to interpret a question and its previous selection. NetBox checks access and computes the impact from visible devices, VMs and application services. A second API call can turn that result into a short answer. Check the diagram and records if the wording is incomplete or misleading.

Inside Compose, NetBox calls `http://ollama:11434/api/chat`. It also accepts `http://ollama:11434/v1/chat/completions`. If the model is unavailable, local rules, a small Vietnamese classifier and inventory summaries remain available. The UI identifies the source.

## Verify the installation

Run these commands in the repository root. The Django tests use a separate test database. Run the live conversation checks with the seeded inventory and the local model.

```powershell
docker compose exec web python manage.py check
docker compose exec web python manage.py test dcim_assistant.tests --noinput
docker compose exec -T web sh -c "python manage.py shell < /opt/experiments/live_chat.py"
```

The last command exercises actual local inference on the seeded database. It checks the selected records and computed outcomes, including follow-ups, an unknown device and a simulated unavailable endpoint. Read the printed answers separately to assess their wording.

The [pre-Compose sample run](experiments/sample-run.jsonl) records six questions answered with Qwen3 4B and two checks for missing data and API failure. On the test laptop, the six requests took 0.76–3.05 seconds with the model already loaded. These timings exclude startup. The small synthetic set illustrates behavior and cannot establish general accuracy.

In an earlier run the model incorrectly said that separate windows would not help. The plugin now computes the schedule recommendation and outstanding risks from NetBox, checks generated wording and shows the affected service IDs next to the answer. Verify the linked records before acting.

For an optional browser check on port 18080, install Node.js, Playwright and Chromium as described in the [browser instructions](runtime/README.md#optional-browser-check). Run `node experiments/browser-check.cjs`. Unset any legacy `DCIM_LAB` override so the script uses the project password.

## Project layout

| Path | What to edit or inspect |
| --- | --- |
| `netbox-core/` | Official NetBox source pinned by Git submodule. Run `git submodule update --init --recursive` after changing revisions. |
| `plugin/dcim_assistant/` | Maintenance logic, model client, pages, sample inventory command and tests |
| `runtime/` | Container settings, first startup and optional legacy WSL scripts |
| `experiments/` | Conversation and browser checks |
| `compose.yaml`, `Dockerfile`, `netbox.ps1` | Service definitions, application image and Windows commands |
| `.local/` | Private local state and backups, excluded from Git |

## Daily use

On Windows, `.\netbox.ps1 start` fetches a missing submodule, builds the application image if absent, starts the stack and prints status. Use the same script with `status`, `logs`, `test`, `backup`, `restore` or `stop`. Plain Compose works on both Windows and Linux.

| Task | Command |
| --- | --- |
| Follow startup | `docker compose logs -f web worker model ollama` |
| Stop without removing containers | `docker compose stop` |
| Resume or apply changed settings | `docker compose up -d` |
| Reload edits under `plugin/` or `runtime/` | `docker compose restart web worker` |
| Rebuild after changing the pinned `netbox-core/` source or dependencies | `docker compose up -d --build` |

PostgreSQL and Redis use Docker named volumes. Uploaded files, model weights and private settings live under `.local/`. Keep that directory private and retain it when moving the project. Copying the project folder alone excludes the database. Ordinary `docker compose down` retains volumes. **Adding `-v` deletes the database and Redis volumes.** Startup seeds only an empty lab.

## Configuration and troubleshooting

For overrides, copy `.env.example` to `.env` if absent. Apply edits with `docker compose up -d`.

- **Port busy** — Stop the old WSL lab or native Ollama, or change `NETBOX_PORT` and `OLLAMA_PORT`. Update the browser URL accordingly. The internal hostname and port remain `ollama:11434`.
- **Missing source** — Run `git submodule update --init --recursive` after cloning or pulling and rebuild.
- **Web still starting** — Inspect `docker compose logs init db web`. First boot runs migrations and collects static files.
- **Fallback answers** — Inspect `docker compose logs model ollama` and `docker compose exec ollama ollama list`. Retry a failed download with `docker compose up -d model`. Warm the model or raise `DCIM_LLM_TIMEOUT` (default 90 seconds). Set `DCIM_LLM_MODEL` to choose another installed or downloadable model.
- **GPU unavailable** — Disable the local GPU override by renaming `compose.override.yaml` and recreate with `docker compose up -d`.
- **Optional hosted inference** — Set `DCIM_LLM_ALLOW_EXTERNAL=1`, a compatible HTTPS `DCIM_LLM_URL` ending in `/v1/chat/completions`, the provider's model and `DCIM_LLM_API_KEY`. Questions, selection context, inventory summaries and owner names may leave the machine. Use only approved data. Keep keys out of Git and shared logs.

## Back up and restore

On Windows, restore a trusted archive **before the first web startup** with `.\netbox.ps1 restore -Dump .local/db.dump`, then run `.\netbox.ps1 start`. The helper starts PostgreSQL, checks for an empty public schema and imports in a single transaction. Use the same private files described below.

Startup never imports a dump automatically. For a consistent copy, pause changes and stop `web worker` with `docker compose stop web worker`. Leave `db` running. On Windows, run `.\netbox.ps1 backup` for a timestamped database archive in `.local/backups/`. Alternatively use a fresh filename with these portable commands.

```sh
docker compose exec -T db pg_dump -U netbox -d netbox_lab -Fc --no-owner --no-acl -f /tmp/netbox.dump
docker compose cp db:/tmp/netbox.dump .local/netbox.dump
docker compose exec -T db unlink /tmp/netbox.dump
```

Store the dump, `.local/auth/`, `.local/demo-password.txt`, `.local/media/` and any private `.env` securely off the machine. Model weights can be downloaded again. Resume with `docker compose start web worker`.

Restore a trusted archive in a **fresh checkout** of the same revision. Stop the old stack to free the ports. Before starting, copy the saved private files and media back to their original paths and place the chosen archive at `.local/netbox.dump`. Use an unused Compose project name for empty volumes. Wait for `db` to become healthy before importing, and proceed only if the import succeeds.

```sh
docker compose -p netbox-restore up -d db
docker compose -p netbox-restore ps
docker compose -p netbox-restore cp .local/netbox.dump db:/tmp/netbox.dump
docker compose -p netbox-restore exec -T db pg_restore -U netbox -d netbox_lab --single-transaction --no-owner --no-acl /tmp/netbox.dump
docker compose -p netbox-restore exec -T db unlink /tmp/netbox.dump
docker compose -p netbox-restore up -d --build
```

Keep using `-p netbox-restore` for that stack. Sign in with a restored account and verify records and uploaded files before retiring the original. The backup does not include queued Redis jobs.

The [legacy native Ubuntu/WSL instructions](runtime/README.md) remain available for existing installations. Stop that lab before starting Compose on the same ports. Its database is separate.

## Earlier experiments

The [standalone baseline](BASELINE.md) preserves the original Vietnamese Python demo, its smaller graph and the classifier experiments. Its evaluation scores describe that baseline only. You do not need to start it to use the NetBox plugin.
