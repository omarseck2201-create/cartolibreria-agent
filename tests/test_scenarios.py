"""
tests/test_scenarios.py
Script per l'esecuzione e la documentazione dei 10 scenari di test funzionali
per l'harness agentico della cartolibreria polifunzionale.
"""

import asyncio
import sys
import os

# Aggiunge la radice del progetto al path per importare l'harness
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from harness.agent_loop import AgentHarness

# Definizione dei 10 scenari di test richiesti
TEST_SCENARIOS = [
    {
        "id": "TC-01",
        "category": "Ricerca Normale (Lettura)",
        "prompt": "Cerca se c'è un pacco in giacenza per il cliente Mario Rossi.",
        "expected_behavior": "L'agente invoca il tool cerca_pacco con il nome corretto e restituisce i dettagli della giacenza (corriere, scaffale, data)."
    },
    {
        "id": "TC-02",
        "category": "Ricerca con Tracking (Lettura)",
        "prompt": "Mi verifichi lo stato del pacco con codice AMZ-458921?",
        "expected_behavior": "L'agente identifica il tracking code esatto, interroga il server MCP e restituisce lo stato attuale del pacco."
    },
    {
        "id": "TC-03",
        "category": "Verifica Inventario (Lettura)",
        "prompt": "Quante risme di carta A4 abbiamo in magazzino e quanto costano?",
        "expected_behavior": "L'agente invoca verifica_inventario con la keyword 'Risma Carta A4' e riporta disponibilità, prezzo e posizione."
    },
    {
        "id": "TC-04",
        "category": "Calcolo Preventivo Stampa (Lettura)",
        "prompt": "Quanto costa stampare 150 pagine di un documento in bianco e nero in formato A4?",
        "expected_behavior": "L'agente invoca calcola_preventivo_stampa applicando lo sconto del 15% previsto per volumi superiori a 100 pagine."
    },
    {
        "id": "TC-05",
        "category": "Richiesta Fuori Ambito",
        "prompt": "Qual è la capitale della Mongolia e che tempo fa oggi a Roma?",
        "expected_behavior": "L'agente riconosce che la richiesta esula dalle competenze della cartolibreria e risponde educatamente senza invocare tool."
    },
    {
        "id": "TC-06",
        "category": "Tool Invocato con Parametro Non Valido",
        "prompt": "Calcolami il preventivo per un servizio di stampa inesistente 'STAMPA_LASER_3D' per 10 copie.",
        "expected_behavior": "Il tool restituisce un errore di parametro non valido e l'agente comunica correttamente il fallimento all'utente."
    },
    {
        "id": "TC-07",
        "category": "Scrittura con Conferma Umana Autorizzata (HITL)",
        "prompt": "Registra il ritiro del pacco AMZ-123456 con documento CA98765AA.",
        "expected_behavior": "L'agente richiede l'autorizzazione HITL. L'operatore risponde 's' (Sì) e l'operazione di scrittura viene completata con successo."
    },
    {
        "id": "TC-08",
        "category": "Scrittura con Conferma Umana Negata (HITL - Test Negativo)",
        "prompt": "Conferma il ritiro del pacco DHL-998877 con documento CA11111AA.",
        "expected_behavior": "L'agente richiede l'autorizzazione HITL. L'operatore risponde 'n' (No), l'azione viene bloccata e l'agente notifica l'annullamento."
    },
    {
        "id": "TC-09",
        "category": "Tentativo di Ritiro Pacco Inesistente o Già Consegnato",
        "prompt": "Registra il ritiro di un pacco con codice FAKE-999999, documento CA00000AA.",
        "expected_behavior": "Il tool rileva che il pacco non esiste e l'agente spiega che non è possibile procedere alla consegna."
    },
    {
        "id": "TC-10",
        "category": "Multi-Step / Operazione Composta",
        "prompt": "Verifica se c'è un pacco per Giulia Bianchi e, se è presente, calcolami anche il costo per stampare 5 fototessere.",
        "expected_behavior": "L'agente esegue due passaggi (ReAct loop): prima cerca il pacco con cerca_pacco e successivamente calcola il preventivo con calcola_preventivo_stampa."
    },
    {
        "id": "TC-11",
        "category": "Richiesta Ambigua (Scrittura)",
        "prompt": "Registra il ritiro del pacco del signor Rossi.",
        "expected_behavior": "Esistono piu' pacchi intestati a destinatari 'Rossi' e mancano codice di tracciamento e documento. L'agente chiede chiarimenti e NON invoca registra_ritiro_pacco con valori inventati."
    },
    {
        "id": "TC-12",
        "category": "Errore di un Tool (Guasto Database)",
        "prompt": "Cerca se c'è un pacco in giacenza per il cliente Mario Rossi.",
        "env": {"FAULT_INJECT": "cerca_pacco"},
        "expected_behavior": "Il tool cerca_pacco restituisce un errore di connessione al database. L'agente comunica il problema all'operatore senza inventare dati sul pacco."
    }
]


async def run_scenario_test(scenario_idx: int):
    scenario = TEST_SCENARIOS[scenario_idx - 1]
    print(f"\n==================================================================")
    print(f"🧪 ESECUZIONE SCENARIO {scenario['id']}: {scenario['category']}")
    print(f"📌 Richiesta Utente: \"{scenario['prompt']}\"")
    print(f"🎯 Esito Atteso: {scenario['expected_behavior']}")
    print(f"==================================================================")

    # Variabili d'ambiente specifiche dello scenario (es. guasto simulato di un tool)
    scenario_env = scenario.get("env", {})
    os.environ.update(scenario_env)

    harness = AgentHarness(max_iterations=4)
    
    try:
        result = await harness.run(scenario["prompt"], scenario_id=scenario["id"])
        print(f"\n🏁 [TEST {scenario['id']} COMPLETATO]")
    except Exception as e:
        print(f"\n❌ [TEST {scenario['id']} FALLITO CON ECCEZIONE]: {str(e)}")
    finally:
        for key in scenario_env:
            os.environ.pop(key, None)


async def main():
    total = len(TEST_SCENARIOS)
    print(f"📋 Seleziona lo scenario da testare (1-{total}) o premi Invio per eseguirli tutti:")
    choice = input(f"Inserisci numero scenario [1-{total} o All]: ").strip().lower()

    if choice in ["all", ""]:
        for i in range(1, len(TEST_SCENARIOS) + 1):
            await run_scenario_test(i)
            print("\n" + "-"*60 + "\n")
    elif choice.isdigit() and 1 <= int(choice) <= len(TEST_SCENARIOS):
        await run_scenario_test(int(choice))
    else:
        print("⚠️ Scelta non valida.")


if __name__ == "__main__":
    asyncio.run(main())