# DCIM AI Assistant

**An AI-powered infrastructure assistant for Data Center Infrastructure Management (DCIM).**

Explore infrastructure and service dependencies through natural language, identify resources and services potentially affected by maintenance, and compare maintenance plans using traceable inventory data.

This repository is a **proof of concept for a future DCIM integration**. The current prototype runs as a plugin for NetBox Community 4.4.10, an open-source infrastructure management platform used here to validate the idea. It is not a production DCIM deployment.

![DCIM AI Assistant comparing maintenance scenarios](docs/netbox-3.png)

[Quick start](#run-with-docker-compose) · [Vietnamese setup guide](Huong-dan-chay-NetBox.md) · [Technical design](plugin/README.md) · [Operations guide](docs/OPERATIONS.md)

## Why DCIM needs an AI assistant

Infrastructure records are often distributed across devices, virtual machines, IP addresses and application services. Assessing the impact of a maintenance activity requires operators to trace these relationships, identify the responsible teams and verify whether alternative placements exist.

DCIM AI Assistant brings these queries into a conversational interface. Its objective is to reduce manual lookup and support evidence-based operational decisions, not to replace engineering judgment or execute maintenance automatically.

## Features

| Capability | What it does |
| --- | --- |
| Natural-language queries | Accepts English and Vietnamese questions; presents results in English. |
| Dependency tracing | Connects visible physical hosts, virtual machines and application services. |
| Maintenance impact analysis | Identifies service groups with no recorded alternate active host. |
| Scenario comparison | Compares simultaneous and sequential maintenance windows. |
| Conversational context | Reuses the latest selection and intent for follow-up questions. |
| Evidence and ownership | Shows linked inventory records, responsible teams and verification dates. |
| Access control and fallback | Applies NetBox object permissions; retains supported rule-based queries when the model is unavailable. |

The interactive assistant is read-only. It does not modify inventory, run infrastructure commands or schedule maintenance.

## Demo

The synthetic inventory contains three physical hosts, five virtual machines and three logical service groups.

| Service | Recorded host placements |
| --- | --- |
| S01 — Infrastructure monitoring | H01, H02 |
| S02 — Alert aggregation | H01 |
| S03 | H02, H03 |

Try the following questions in the same conversation:

1. "What would be affected if H01 went offline?"
2. "What if we took H02 down at the same time?"
3. "Would separate maintenance windows help?"
4. "Who owns the service still at risk?"

**Expected result:** simultaneous maintenance on H01 and H02 leaves S01 and S02 without a visible alternate host. Sequential maintenance preserves one recorded placement for S01, provided the first host has recovered before the next window. S02 still requires a separate plan.

![Dependency tracing and evidence links for a single device](docs/netbox-2.png)

A surviving placement is not proof that a service will remain available. Operators must verify live health, capacity, failover readiness and the completeness of the inventory before acting.

## Architecture

```mermaid
flowchart LR
    U[Operator] --> W[NetBox lab / DCIM Assistant plugin]
    W --> I[Intent and context handling]
    I <--> L[Ollama / Qwen3 4B]
    I --> Q[Permission-filtered inventory]
    Q --> D[(PostgreSQL)]
    Q --> P[Deterministic impact planner]
    P --> A[Evidence and response]
    A -. Optional wording generation .-> L
    A --> U
```

The language model interprets questions and may summarize the results. The plugin resolves object identities, checks permissions and computes maintenance impact from inventory relationships; the model does not have database access or write tools. If generation fails or a response is rejected, the plugin can display a data-derived summary.

| Layer | Technology |
| --- | --- |
| Prototype platform | NetBox Community 4.4.10, Python, Django |
| Data and background jobs | PostgreSQL 16, Redis 7, RQ |
| AI inference | Ollama, Qwen3 4B; optional approved compatible chat API |
| Deployment | Docker Compose; CPU by default, optional NVIDIA GPU |

See the [plugin design and inventory contract](plugin/README.md) for the implementation and limitations.

## Run with Docker Compose

Install Git and Docker Desktop (Linux containers) or Docker Engine with Compose v2. The first build requires Internet access and several GB of disk space. The default setup uses local CPU inference and does not require an API key.

```bash
git clone --recurse-submodules https://github.com/NPNLong/dcim-ai-mvp.git
cd dcim-ai-mvp
git submodule update --init --recursive
docker compose up -d --build
docker compose ps -a
```

For optional NVIDIA acceleration, use Compose 2.30 or newer with GPU support. Before starting, copy `compose.gpu.yaml` to `compose.override.yaml` if no custom override already exists. On Windows, use `Copy-Item compose.gpu.yaml compose.override.yaml`; on Linux, use `cp compose.gpu.yaml compose.override.yaml`.

Wait for `web` to become healthy and the one-time `model` job to finish successfully. Check progress using `docker compose logs --tail 40 web model`.

Open [DCIM AI Assistant](http://127.0.0.1:18080/plugins/dcim-assistant/) and sign in as `demo`. Read the generated password privately from `.local/demo-password.txt` (PowerShell: `Get-Content .local/demo-password.txt`; Linux: `cat .local/demo-password.txt`). A restored database retains its existing accounts and passwords.

You can also open a [device record](docs/netbox-1.png) and choose **Maintenance impact**. Use **Start over** to clear the current conversation.

On Windows, `.\netbox.ps1 start` is an alternative to the Compose startup commands. See the [Vietnamese setup guide](Huong-dan-chay-NetBox.md).

The lab uses synthetic data, the Django development server and loopback-only published ports. Do not expose it as a production service.

| Service | Purpose |
| --- | --- |
| `web`, `worker` | NetBox application, assistant plugin and background jobs |
| `db`, `redis` | PostgreSQL and queue/cache |
| `ollama` | Local model API at port 11434 |
| `init`, `model` | One-time setup and model initialization; Exited (0) is normal |

## Verify the installation

Run from the repository root:

```bash
docker compose exec web python manage.py check
docker compose exec web python manage.py test dcim_assistant.tests --noinput
docker compose exec -T web sh -c "python manage.py shell < /opt/experiments/live_chat.py"
```

The automated tests use a separate test database. The conversation check uses the seeded inventory and the local model; it checks selected records, calculated outcomes, follow-ups, unknown devices and unavailable inference. Review the generated wording separately.

The [recorded sample run](experiments/sample-run.jsonl) contains six live questions and two additional checks. The six live requests took 0.76–3.05 seconds with the model already loaded on the test machine. These are historical measurements on a small synthetic dataset, not a general accuracy or performance benchmark.

For browser verification, see the [optional Playwright instructions](runtime/README.md#optional-browser-check).

## Repository structure

| Path | Purpose |
| --- | --- |
| `plugin/dcim_assistant/` | Inventory retrieval, context handling, LLM client, planner, UI and tests |
| `netbox-core/` | Upstream NetBox source pinned as a Git submodule |
| `runtime/` | Local runtime configuration and optional Ubuntu/WSL scripts |
| `experiments/` | Conversation evaluation and browser checks |
| `docs/` | Screenshots and operational documentation |
| `compose.yaml`, `Dockerfile`, `netbox.ps1` | Container deployment and Windows helper |
| `.local/` | Private runtime data, excluded from Git |

## Roadmap

- Adapt inventory retrieval to the DCIM-specific data model, including Instance, service, module and database relationships.
- Extend dependency tracing and maintenance assessment with verified operational and monitoring data.
- Evaluate on representative, anonymized operational scenarios and expand independent test coverage.
- Prepare secure, permission-aware integration with the target DCIM environment and validate before production use.

These are planned improvements, not features already deployed in DCIM.

## Configuration and troubleshooting

The [operations guide](docs/OPERATIONS.md#configuration-and-troubleshooting) covers environment variables, local and optional hosted inference, GPU support, startup issues and model fallback. See the [native Ubuntu/WSL lab](runtime/README.md) for the alternative local runtime.

Local inference is the default. Enable external inference only for approved data: questions, inventory context and owner names may be sent to the provider. Never commit API keys, credentials or private inventory.

## Back up and restore

Follow the [backup and restore procedure](docs/OPERATIONS.md#back-up-and-restore). Keep the database dump and private runtime files securely; copying the repository alone does not include the database. Do not use `docker compose down -v` unless you intentionally want to remove the database and Redis volumes.

## Earlier experiments

The [standalone Naive Bayes baseline](BASELINE.md) documents the initial Vietnamese question-classification prototype. Its data and evaluation results are separate from the current NetBox-based AI assistant.

## Acknowledgements

The prototype builds on [NetBox Community](https://github.com/netbox-community/netbox) and uses [Ollama](https://github.com/ollama/ollama) for local inference. NetBox is retained as a pinned upstream submodule; the assistant is implemented separately as a plugin.
