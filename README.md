# NetBox maintenance assistant

Ask which services depend on a device, compare two maintenance windows, and open the NetBox records behind each answer. The plugin runs inside **NetBox Community 4.4.10**. It accepts English or Vietnamese questions and presents results in English.

![Comparing simultaneous and staggered maintenance on H01 and H02](docs/netbox-3.png)

**Try a conversation.** Ask “What would be affected if we took H01 offline tonight?” Then ask “What if we took H02 down at the same time?” and “Would separate maintenance windows help?”

In the sample inventory, S01 has placements on H01 and H02. If you take both offline together, neither placement remains. Restoring and checking the first host before stopping the second preserves one recorded placement for S01. S02 still needs a separate plan. Open the linked records and check live capacity and failover before acting.

## Run the demo

Use Ubuntu 24.04 x86-64, either directly or inside WSL2. Run the following commands as a regular user. You need Git, curl, Python 3.12 with venv, current APT indexes, and Internet access for the first setup. The local model and runtime require several GB of free space. No hosted API key is required.

**Terminal 1** clones the project, installs the local Ollama runtime and starts its API. Leave this terminal open.

```bash
git clone https://github.com/NPNLong/dcim-ai-mvp.git
cd dcim-ai-mvp
bash runtime/ollama.sh install
bash runtime/ollama.sh serve
```

**Terminal 2** starts in the same repository directory. Wait for the API to listen before downloading the model. The setup script fetches the pinned NetBox source, starts a private PostgreSQL and Redis instance, installs the plugin, seeds synthetic records, and creates a read-only account.

```bash
bash runtime/ollama.sh pull
bash runtime/ollama.sh check
bash runtime/demo.sh setup
cat "${DCIM_LAB:-$HOME/.local/share/dcim-assistant-lab}/demo-password.txt"
bash runtime/demo.sh serve
```

Open [Maintenance assistant](http://127.0.0.1:18080/plugins/dcim-assistant/) and sign in as `demo` with the password displayed locally. Keep it private. You can also open [a device](docs/netbox-1.png) and select **Maintenance impact**.

Already running Ollama on the same machine? Pull `qwen3:4b` with your existing installation and skip the bundled Ollama installation and server. For prerequisites, a hosted API, upgrades, stopping and troubleshooting, see the [runtime guide](runtime/README.md).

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

The default endpoint is local Ollama at `http://127.0.0.1:11434/api/chat`. A compatible hosted endpoint is optional and requires explicit configuration. If the model is unavailable, the plugin can still use local rules, a small Vietnamese classifier and direct inventory summaries. The UI identifies the source. See the [plugin guide](plugin/README.md) for the data model, scope and limitations.

## Verify the installation

Run from the repository root in a third terminal after setup.

```bash
bash runtime/demo.sh manage check
bash runtime/demo.sh manage test dcim_assistant.tests --noinput
bash runtime/demo.sh manage shell < experiments/live_chat.py
```

The last command exercises actual local inference on the seeded database. It checks the selected records and computed outcomes, including follow-ups, an unknown device and a simulated unavailable endpoint. Read the printed answers separately to assess their wording.

The [sample run](experiments/sample-run.jsonl) records six questions answered with Qwen3 4B and two checks for missing data and API failure. On the test laptop, the six requests took 0.76–3.05 seconds with the model already loaded. These timings exclude startup. The small synthetic set illustrates behavior and cannot establish general accuracy.

In an earlier run the model incorrectly said that separate windows would not help. The plugin now computes the schedule recommendation and outstanding risks from NetBox, checks generated wording and shows the affected service IDs next to the answer. Verify the linked records before acting.

The [standalone baseline](BASELINE.md) preserves the original Vietnamese Python demo, its smaller graph and the classifier experiments. Its evaluation scores describe that baseline only. You do not need to start it to use the NetBox plugin.
