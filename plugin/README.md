# DCIM AI Assistant — Plugin design

This plugin implements the current proof of concept on NetBox Community 4.4.10. Its target is a future DCIM integration; the inventory contract below describes the lab implementation, not the complete DCIM production data model.

Open **Plugins → Maintenance assistant** or choose **Maintenance impact** on a device. Use the device selectors for a direct simulation, or ask a question in English or Vietnamese. Start with a visible device name or service code. Follow-ups can reuse the last selection.

See the [project overview and Docker Compose setup](../README.md) or the [optional native Ubuntu/WSL setup](../runtime/README.md).

## How a question becomes an answer

1. [Inventory](dcim_assistant/inventory.py) reads devices, VMs and application services through NetBox's permission-filtered ORM. A path must have visible endpoints. Access to a service alone does not imply access to its host.
2. [The view](dcim_assistant/views.py) matches explicit object names and validates the previous selection. A signed context carries the user, selected IDs or service code, and last intent for up to 30 minutes. Each request checks the current scope again. The interface can show the six preceding exchanges. Only the latest selection and intent provide context to the model. Leaving the page or selecting **Start over** clears the displayed history.
3. [The API adapter](dcim_assistant/llm.py) asks the model for a structured intent and whether to combine two devices. Supported questions concern impact, owners, VM placement on devices and host placement for services. The model has no database connection or write tools.
4. [The planner](dcim_assistant/planning.py) compares simultaneous and separate windows. For each visible service group, it counts distinct active hosts outside the proposed window. Several VMs on one physical host count once. Separate windows assume full recovery between stops.
5. The plugin can ask the model to express the computed facts in English. It checks the response format and rejects some unsupported identifiers or claims. These checks cannot guarantee factual accuracy. Use the linked records as evidence. A direct summary remains available if generation fails. If the first API call fails, local rules and the Vietnamese classifier handle supported questions.

## Inventory contract

A placement is a NetBox `ipam.Service` with a device or VM parent. For a VM, set `virtualization.VirtualMachine.device` explicitly. Sharing a cluster does not establish placement. A surviving placement requires an active device and, where applicable, an active VM.

The optional JSON custom field `dcim_assistant` on each service describes its logical grouping. A sample value follows.

```json
{
  "code": "S01",
  "module": "M01",
  "title": "Infrastructure monitoring",
  "owner": "Monitoring team",
  "verified": "2026-12-03"
}
```

- Reuse the same `code` and `module` across equivalent deployments. If either is missing, the record is treated as a separate service.
- `verified` is an inventory review date in YYYY-MM-DD format. Missing, invalid, future or old dates require review. The default age limit is seven days. A missing owner or conflicting names or owners also triggers review.
- A missing alternate may reflect incomplete records or limited permissions. An active status does not measure live health, capacity or failover readiness.

The [seed command](dcim_assistant/management/commands/seed_dcim_assistant.py) creates three hosts, five VMs and five service records in three logical groups. H01 hosts VM01 and VM02, H02 hosts VM03 and VM04, and H03 hosts VM05. S02 starts with a verification date 15 days before seeding. Rerunning the seed preserves existing dates, so more records will eventually need review.

## Install in an existing isolated NetBox 4.4.10 lab

The [Compose setup](../README.md) already performs these steps. For manual installation, activate NetBox's Python environment, then install the plugin from the repository root.

```bash
python -m pip install -e ./plugin
```

Merge the following settings into the lab configuration, preserving any existing plugins and their settings.

```python
PLUGINS = ["dcim_assistant"]
PLUGINS_CONFIG = {"dcim_assistant": {"max_age_days": 7}}
```

From the directory containing NetBox's `manage.py`, run `python manage.py check` and restart the web process with the intended API environment. Grant the lab user view permissions on the sample devices, VMs and services. The menu checks device and service view permissions. Object restrictions still apply.

Only on an isolated test database, run `python manage.py seed_dcim_assistant` if you want the sample data. This command writes inventory and creates the custom field. The interactive planner itself is read-only.

## Data handling

The question form and suggested prompts use POST. Recent exchanges stay in the current page. The plugin has no persistent chat archive. Legacy GET links with a `q` parameter still work and can expose the question and selection context in browser history or web logs. A signature protects integrity. It does not encrypt the selection. Keep secrets and sensitive inventory out of the demo. A configured remote provider receives the question, selected names and prior scope, then a summary that can include identifiers and owners. Review the [provider settings](../README.md#configuration-and-troubleshooting) before enabling one.
