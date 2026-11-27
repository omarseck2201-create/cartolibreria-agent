"""
report_scenari.py
Riepiloga i log di esecuzione (logs/agent_execution.jsonl) per scenario di test.

Ogni richiesta e' associata allo scenario confrontando il testo della richiesta
con il prompt definito in tests/test_scenarios.py. Se uno scenario e' stato eseguito
piu' volte viene usata l'ultima esecuzione.
"""

import csv
import json
import sys
from collections import OrderedDict

sys.path.insert(0, ".")
from tests.test_scenarios import TEST_SCENARIOS

LOG_PATH = "logs/agent_execution.jsonl"
CSV_PATH = "risultati_scenari.csv"


def carica_run():
    runs = OrderedDict()
    with open(LOG_PATH, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                step = json.loads(line)
                runs.setdefault(step.get("run_id"), []).append(step)
    return runs


def ultima_run_per_scenario(runs):
    prompt_to_ids = {}
    for sc in TEST_SCENARIOS:
        prompt_to_ids.setdefault(sc["prompt"], []).append(sc["id"])

    per_scenario = {}
    # 1) Esecuzioni senza etichetta: associate per testo della richiesta,
    #    ma solo se quel testo appartiene a un unico scenario.
    for run_id, steps in runs.items():
        start = steps[0]
        if start.get("type") != "run_start" or start.get("scenario_id"):
            continue
        ids = prompt_to_ids.get(start.get("user_request"), [])
        if len(ids) == 1:
            per_scenario[ids[0]] = (run_id, steps)
    # 2) Le esecuzioni etichettate con scenario_id hanno sempre la precedenza.
    for run_id, steps in runs.items():
        start = steps[0]
        if start.get("type") == "run_start" and start.get("scenario_id"):
            per_scenario[start["scenario_id"]] = (run_id, steps)
    return per_scenario


def riassumi(run_id, steps):
    end = next((s for s in reversed(steps) if s["type"] == "run_end"), {})
    tokens = end.get("tokens_total", {})
    tipi = [s["type"] for s in steps]
    if "hitl_approved" in tipi:
        hitl = "approvata"
    elif "hitl_rejected" in tipi:
        hitl = "negata"
    else:
        hitl = "-"
    return {
        "run_id": run_id,
        "iterazioni": end.get("iterations", ""),
        "tool_eseguiti": ", ".join(s["tool"] for s in steps if s["type"] == "tool_execution") or "-",
        "hitl": hitl,
        "arg_non_validi": tipi.count("invalid_arguments"),
        "stop": end.get("stop_reason", "n/d"),
        "prompt_tokens": tokens.get("prompt_tokens", 0),
        "completion_tokens": tokens.get("completion_tokens", 0),
        "total_tokens": tokens.get("total_tokens", 0),
        "durata_ms": end.get("duration_ms", ""),
    }


def tabella():
    per_scenario = ultima_run_per_scenario(carica_run())
    righe = []
    for sc in TEST_SCENARIOS:
        if sc["id"] in per_scenario:
            run_id, steps = per_scenario[sc["id"]]
            r = riassumi(run_id, steps)
            r.update({"id": sc["id"], "categoria": sc["category"]})
            righe.append(r)
        else:
            print(f"[!] Nessuna esecuzione trovata nel log per {sc['id']}")

    print(f"\n{'ID':6} {'Iter':>4} {'HITL':10} {'NonVal':>6} {'Stop':16} {'Token':>6} {'ms':>7}  Tool eseguiti")
    print("-" * 90)
    for r in righe:
        print(f"{r['id']:6} {r['iterazioni']:>4} {r['hitl']:10} {r['arg_non_validi']:>6} {r['stop']:16} "
              f"{r['total_tokens']:>6} {r['durata_ms']:>7}  {r['tool_eseguiti']}")
    if righe:
        tot = sum(r["total_tokens"] for r in righe)
        print("-" * 90)
        print(f"Scenari: {len(righe)} | token totali: {tot} | media per scenario: {tot / len(righe):.0f}")

        campi = ["id", "categoria", "run_id", "iterazioni", "tool_eseguiti", "hitl", "arg_non_validi",
                 "stop", "prompt_tokens", "completion_tokens", "total_tokens", "durata_ms"]
        with open(CSV_PATH, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=campi, delimiter=";")
            w.writeheader()
            w.writerows(righe)
        print(f"CSV salvato in {CSV_PATH} (apribile con Excel)")


def dettaglio(scenario_id):
    per_scenario = ultima_run_per_scenario(carica_run())
    if scenario_id not in per_scenario:
        print(f"Nessuna esecuzione trovata per {scenario_id}")
        return
    run_id, steps = per_scenario[scenario_id]
    print(f"# Estratto di log - {scenario_id} (run_id {run_id})")
    for s in steps:
        s = dict(s)
        if s["type"] == "llm_request":
            s["messages"] = f"<{len(s['messages'])} messaggi>"   # accorcia lo storico per leggibilita'
        print(json.dumps(s, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--dettaglio":
        dettaglio(sys.argv[2].upper())
    else:
        tabella()