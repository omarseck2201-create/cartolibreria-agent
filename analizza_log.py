import json
from collections import defaultdict

runs = defaultdict(list)
for line in open("logs/agent_execution.jsonl", encoding="utf-8"):
    r = json.loads(line)
    runs[r["run_id"]].append(r)

for run_id, steps in runs.items():
    end = steps[-1]
    print(f"\n{run_id} | {steps[0].get('user_request')}")
    print("  ", " -> ".join(s["type"] for s in steps))
    print("   stop:", end.get("stop_reason"), "| token:", end.get("tokens_total", {}).get("total_tokens"))