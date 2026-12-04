"""Check local inference and structured output independently of NetBox."""
import json
import os
import time
import urllib.request

model = os.environ.get("DCIM_LLM_MODEL", "qwen3:4b")
payload = {
    "model": model,
    "stream": False,
    "think": False,
    "options": {"temperature": 0, "num_predict": 80},
    "messages": [
        {"role": "system", "content": "Extract the requested server IDs in order, as uppercase strings in a JSON array named hosts."},
        {"role": "user", "content": "Nếu dừng h01 rồi mới bảo trì h02 thì sao?"},
    ],
    "format": {
        "type": "object",
        "properties": {"hosts": {"type": "array", "items": {"type": "string"}}},
        "required": ["hosts"],
        "additionalProperties": False,
    },
}
req = urllib.request.Request(
    "http://127.0.0.1:11434/api/chat", json.dumps(payload).encode(),
    {"Content-Type": "application/json"},
)
start = time.monotonic()
with urllib.request.urlopen(req, timeout=180) as response:
    result = json.load(response)
data = json.loads(result["message"]["content"])
if not result["done"] or data != {"hosts": ["H01", "H02"]}:
    raise SystemExit(f"Unexpected model response: {data!r}")
print(f'{result["model"]} returned {data} in {time.monotonic()-start:.2f} s')
