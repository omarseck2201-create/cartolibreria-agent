"""
harness/agent_loop.py
Ciclo di esecuzione ReAct personalizzato con HITL, gestione errori e log strutturati.
"""

import asyncio
import json
import os
import sys
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Aggiunge la radice al path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from harness.llm_client import create_llm_client
from harness.validation import validate_tool_arguments
from harness.logger import AgentLogger


class AgentHarness:
    def __init__(self, max_iterations: int = 5):
        self.max_iterations = max_iterations
        self.llm = create_llm_client()
        self.logger = AgentLogger()

    def _end_run(self, stop_reason: str, iterations: int, totals: dict, started_at: float):
        """Registra la chiusura di una richiesta con il motivo di arresto e i token totali."""
        self.logger.log_step({
            "type": "run_end",
            "stop_reason": stop_reason,
            "iterations": iterations,
            "tokens_total": totals,
            "duration_ms": round((time.perf_counter() - started_at) * 1000)
        })

    async def run(self, user_request: str, scenario_id: str = None):
        self.logger.start_run()
        totals = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        started_at = time.perf_counter()
        iteration = 0
        self.logger.log_step({
            "type": "run_start",
            "user_request": user_request,
            "scenario_id": scenario_id,
            "provider": self.llm.provider,
            "model": self.llm.model,
            "max_iterations": self.max_iterations
        })
        print(f"\n🤖 [Agente] Avvio elaborazione richiesta: '{user_request}'")
        
        # Configurazione del server MCP da avviare in background tramite stdio
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        server_script = os.path.join(project_root, "mcp_server", "server.py")

        # Crea una copia dell'ambiente e forza il PYTHONPATH sulla radice del progetto
        env_vars = os.environ.copy()
        env_vars["PYTHONPATH"] = project_root

        server_params = StdioServerParameters(
            command=sys.executable,
            args=[server_script],
            env=env_vars
        )

        try:
            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()

                    # 1. Recupera i tool disponibili dal server MCP e convertili nel formato neutro dell’harness
                    mcp_tools_response = await session.list_tools()
                    tools_def = []
                    mcp_tool_map = {}

                    for tool in mcp_tools_response.tools:
                        mcp_tool_map[tool.name] = tool
                        tools_def.append({
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": tool.input_schema
                        })

                    # Prompt di sistema per guidare il comportamento della cartolibreria
                    system_prompt = (
                        "Sei l'assistente IA della 'Cartolibreria & Services'. "
                        "Aiuti gli operatori a gestire pacchi in giacenza (4 corrieri), verificare l'inventario "
                        "e calcolare preventivi di stampa. Usa i tool a disposizione quando necessario. "
                        "Regole: 1) Basa le risposte solo sui risultati dei tool, senza inventare nulla. "
                        "2) Se un tool segnala un errore o un'operazione negata dall'operatore, riferisci "
                        "chiaramente che l'operazione NON è stata eseguita. "
                        "3) Usa solo i valori forniti dall'utente: non inventare mai codici, documenti o note. "
                        "4) Se la richiesta è ambigua o mancano dati obbligatori (per esempio codice di "
                        "tracciamento o documento), chiedi chiarimenti all'utente prima di usare un tool di scrittura. "
                        "Sii conciso, professionale e chiaro."
                        "5) Se un'operazione dipende dal risultato di un'altra, chiama un solo tool alla volta e attendi il risultato prima di procedere."
                    )

                    messages = [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_request}
                    ]

                    iteration = 0
                    while iteration < self.max_iterations:
                        iteration += 1
                        print(f"\n🔄 --- Iterazione ReAct #{iteration}/{self.max_iterations} ---")

                        # Chiamata al LLM
                        self.logger.log_step({
                            "iteration": iteration,
                            "type": "llm_request",
                            "model": self.llm.model,
                            "messages": messages,
                            "tools_available": list(mcp_tool_map.keys())
                        })
                        t0 = time.perf_counter()

                        try:
                            response = self.llm.chat(messages=messages, tools=tools_def if tools_def else None)
                        except Exception as e:
                            err_msg = f"Errore di comunicazione con il LLM: {str(e)}"
                            print(f"❌ {err_msg}")
                            self.logger.log_step({"iteration": iteration, "type": "llm_error", "error": err_msg})
                            self._end_run("llm_error", iteration, totals, started_at)
                            return f"Errore critico del modello: {err_msg}"

                        latency_ms = round((time.perf_counter() - t0) * 1000)

                        # Traccia token consumati
                        token_info = {
                            "prompt_tokens": response.usage.prompt_tokens,
                            "completion_tokens": response.usage.completion_tokens,
                            "total_tokens": response.usage.total_tokens
                        }

                        for key in totals:
                            totals[key] += token_info[key]

                        self.logger.log_step({
                            "iteration": iteration,
                            "type": "llm_response",
                            "latency_ms": latency_ms,
                            "content": response.content,
                            "tool_calls_requested": [
                                {"name": tc.name, "arguments": tc.arguments}
                                for tc in response.tool_calls
                            ],
                            "tokens": token_info
                        })                        

                        # Caso A: Il modello risponde con testo normale (Fine ciclo)
                        if not response.tool_calls:
                            content = response.content or ""
                            print(f"💬 [Risposta Finale]:\n{content}")
                            
                            messages.append({"role": "assistant", "content": content})
                            self.logger.log_step({
                                "iteration": iteration,
                                "type": "final_answer",
                                "content": content,
                            })
                            self._end_run("final_answer", iteration, totals, started_at)
                            return content

                        # Caso B: Il modello richiede l'esecuzione di uno o più tool
                        messages.append({
                            "role": "assistant",
                            "content": response.content or "",
                            "tool_calls": [
                                {"id": tc.id, "name": tc.name, "arguments": tc.arguments}
                                for tc in response.tool_calls
                            ]
                        })
                        
                        for tool_call in response.tool_calls:
                            tool_name = tool_call.name
                            try:
                                tool_args = json.loads(tool_call.arguments or "{}")
                                if not isinstance(tool_args, dict):
                                    raise ValueError("gli argomenti devono essere un oggetto JSON")
                            except (json.JSONDecodeError, ValueError) as e:
                                error_result = json.dumps({
                                    "status": "INVALID_ARGUMENTS",
                                    "message": f"Argomenti non validi per il tool '{tool_name}': {e}"
                                }, ensure_ascii=False)
                                print(f"❌ {error_result}")
                                self.logger.log_step({
                                    "iteration": iteration,
                                    "type": "invalid_arguments",
                                    "tool": tool_name,
                                    "raw_arguments": tool_call.arguments,
                                    "error": str(e)
                                })
                                messages.append({
                                    "role": "tool",
                                    "tool_call_id": tool_call.id,
                                    "name": tool_name,
                                    "content": error_result
                                })
                                continue

                            print(f"🛠️ [Tool Invocato]: {tool_name}")
                            print(f"📦 [Parametri]: {tool_args}")

                            # Gestione tool non disponibile
                            if tool_name not in mcp_tool_map:
                                error_result = json.dumps({"status": "ERROR", "message": f"Tool '{tool_name}' non disponibile nel server MCP."})
                                print(f"❌ {error_result}")
                                self.logger.log_step({
                                    "iteration": iteration,
                                    "type": "tool_not_found",
                                    "tool": tool_name,
                                    "arguments": tool_args
                                })
                                messages.append({
                                    "role": "tool",
                                    "tool_call_id": tool_call.id,
                                    "name": tool_name,
                                    "content": error_result
                                })
                                continue

                            # Validazione degli argomenti sullo schema del tool (prima della conferma umana)
                            tool_args, problems = validate_tool_arguments(mcp_tool_map[tool_name].input_schema, tool_args)
                            if problems:
                                error_result = json.dumps({
                                    "status": "INVALID_ARGUMENTS",
                                    "message": "Parametri non validi: " + "; ".join(problems) +
                                               ". Chiedi all'utente i dati mancanti senza inventarli."
                                }, ensure_ascii=False)
                                print(f"❌ {error_result}")
                                self.logger.log_step({
                                    "iteration": iteration,
                                    "type": "invalid_arguments",
                                    "tool": tool_name,
                                    "errors": problems
                                })
                                messages.append({
                                    "role": "tool",
                                    "tool_call_id": tool_call.id,
                                    "name": tool_name,
                                    "content": error_result
                                })
                                continue

                            # HUMAN-IN-THE-LOOP (HITL) per i tool di scrittura con effetti sui dati
                            write_tools = ["registra_ritiro_pacco"]
                            if tool_name in write_tools:
                                print("\n🚨 [ATTENZIONE - HITL] L'agente richiede l'esecuzione di un'operazione di SCRITTURA.")
                                print(f"Tool: {tool_name} con argomenti: {tool_args}")
                                self.logger.log_step({
                                    "iteration": iteration,
                                    "type": "hitl_requested",
                                    "tool": tool_name,
                                    "arguments": tool_args
                                })
                                confirmation = input("Vuoi autorizzare l'esecuzione di questa operazione? (s/N): ").strip().lower()
                                
                                if confirmation not in ['s', 'si', 'y', 'yes']:
                                    rejection_msg = json.dumps({
                                        "status": "REJECTED_BY_USER",
                                        "executed": False,
                                        "message": "OPERAZIONE NON ESEGUITA: l'operatore ha negato l'autorizzazione. "
                                                "Nessuna modifica è stata fatta ai dati. Comunica all'utente che l'operazione "
                                                "è stata annullata e che il pacco risulta ancora in giacenza."
                                    }, ensure_ascii=False)                                    
                                    print(f"⛔ Operazione bloccata dall'utente.")
                                    messages.append({
                                        "role": "tool",
                                        "tool_call_id": tool_call.id,
                                        "name": tool_name,
                                        "content": rejection_msg
                                    })
                                    self.logger.log_step({
                                        "iteration": iteration,
                                        "type": "hitl_rejected",
                                        "tool": tool_name,
                                        "arguments": tool_args
                                    })
                                    continue

                                self.logger.log_step({
                                    "iteration": iteration,
                                    "type": "hitl_approved",
                                    "tool": tool_name,
                                    "arguments": tool_args
                                })

                            # Esecuzione effettiva del tool tramite il client MCP
                            t_tool = time.perf_counter()
                            is_error = False
                            try:
                                tool_result = await session.call_tool(tool_name, tool_args)
                                result_text = "".join([content.text for content in tool_result.content if hasattr(content, "text")])
                                if tool_result.is_error:
                                    is_error = True
                                    result_text = json.dumps({"status": "TOOL_ERROR", "message": result_text}, ensure_ascii=False)
                                print(f"✅ [Risultato Tool]: {result_text}")
                            except Exception as e:
                                is_error = True
                                result_text = json.dumps({"status": "TOOL_EXECUTION_ERROR", "message": str(e)})
                                print(f"❌ [Errore Tool]: {result_text}")

                            self.logger.log_step({
                                "iteration": iteration,
                                "type": "tool_execution",
                                "tool": tool_name,
                                "arguments": tool_args,
                                "result": result_text,
                                "is_error": is_error,
                                "latency_ms": round((time.perf_counter() - t_tool) * 1000)
                            })

                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "name": tool_name,
                                "content": result_text
                            })

                    limit_msg = "Raggiunto il numero massimo di iterazioni senza completare la richiesta."
                    print(f"⚠️ {limit_msg}")
                    self.logger.log_step({"type": "max_iterations_reached", "limit": self.max_iterations})
                    self._end_run("max_iterations", iteration, totals, started_at)
                    return limit_msg

        except Exception as e:
            self.logger.log_step({"type": "unexpected_error", "error": f"{type(e).__name__}: {e}"})
            self._end_run("unexpected_error", iteration, totals, started_at)
            print(f"\n❌ [ERRORE DI AVVIO SERVER MCP DETTAGLIATO]: {type(e).__name__}: {e}")
            if hasattr(e, 'exceptions'):
                for idx, sub_e in enumerate(e.exceptions):
                    print(f"   -> Sotto-eccezione #{idx+1}: {type(sub_e).__name__}: {sub_e}")
            raise e


if __name__ == "__main__":
    import sys
    query = "Verifica se c'è un pacco per Mario Rossi" if len(sys.argv) < 2 else sys.argv[1]
    harness = AgentHarness()
    asyncio.run(harness.run(query))