# DCIM AI Assistant — Local lab operations

This guide covers the NetBox-based DCIM AI Assistant prototype. Start with the [project README](../README.md). All commands below target the isolated local lab, not a production DCIM system.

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

The [legacy native Ubuntu/WSL instructions](../runtime/README.md) remain available for existing installations. Stop that lab before starting Compose on the same ports. Its database is separate.
