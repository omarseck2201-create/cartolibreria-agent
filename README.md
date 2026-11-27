# $\color{#2f81f7}{\text{Cartolibreria Agent}}$

Agente AI per la gestione operativa di una cartolibreria multifunzionale, sviluppato come project work di tesi universitaria.

L'agente aiuta gli operatori del negozio a svolgere quattro compiti, esposti come tool da un server MCP (Model Context Protocol):
- ricerca dei pacchi in giacenza (negozio punto di ritiro per i corrieri);
- registrazione del ritiro di un pacco da parte del destinatario (operazione di scrittura);
- verifica delle giacenze di cancelleria;
- calcolo di preventivi per i servizi di stampa.

Il ciclo agentico è implementato direttamente nel progetto, senza framework agentici esterni (LangChain, LangGraph, CrewAI, AutoGen...). Si usano soltanto l'SDK ufficiale MCP e la libreria client `openai`, che parla sia con OpenAI sia con Ollama (modelli in locale).

> Tutti i dati contenuti nel database sono sintetici (generati con Faker). Non sono presenti dati personali reali né dati aziendali riservati.

# $\color{#2f81f7}{\text{Architettura}}$

```
Utente (riga di comando)
        |
        v
  Harness agentico  -----------------> Logger (JSONL)
  harness/agent_loop.py                logs/agent_execution.jsonl
        |            |
        |            |---> Livello di astrazione LLM
        |                   harness/llm_client.py  ---> Ollama / OpenAI
        v
  Server MCP (stdio)
  mcp_server/server.py
        |
        v
  Database SQLite (SQLAlchemy)
  cartolibreria.db
```

Caratteristiche dell'harness:

- ciclo di esecuzione con numero massimo di iterazioni e condizioni di arresto registrate nel log (`final_answer`, `max_iterations`, `llm_error`, `unexpected_error`);
- gestione di tool non disponibili, falliti o invocati con parametri non validi (validazione sullo schema del tool prima dell'esecuzione);
- human-in-the-loop: prima di ogni tool con effetti di scrittura viene chiesta conferma all'operatore;
- log strutturato (JSONL) di ogni passo: giorno e ora, richieste al modello, tool invocati, parametri, risultati, latenze e token consumati;
- astrazione del modello: l'harness usa solo i tipi neutri di `harness/llm_types.py`; per supportare un nuovo fornitore basta una nuova sottoclasse di `BaseLLMClient`.

# $\color{#2f81f7}{\text{Struttura del progetto}}$

```
cartolibreria_agent/
├── database/
│   ├── models.py            # Modelli SQLAlchemy (schema relazionale)
│   └── seed_data.py         # Popolamento con dati sintetici
├── mcp_server/
│   └── server.py            # Server MCP con i tool
├── harness/
│   ├── agent_loop.py        # Ciclo agentico e interfaccia a riga di comando
│   ├── llm_client.py        # Astrazione del modello (Ollama / OpenAI)
│   ├── llm_types.py         # Tipi neutri (ToolCall, LLMResponse, TokenUsage)
│   ├── logger.py            # Logging strutturato JSONL
│   └── validation.py        # Validazione degli argomenti dei tool
├── tests/
│   └── test_scenarios.py    # 12 scenari di test funzionale
├── .env.example
├── analizza_log.py          # Sequenza degli eventi per ogni richiesta
├── report_scenari.py        # Riepilogo per scenario (token, tool, esito) + CSV
├── requirements.txt
└── README.md
```

# $\color{#2f81f7}{\text{Requisiti}}$

- Python 3.10 o superiore (sviluppato e provato con Python 3.13)
- [Ollama](https://ollama.com) installato e in esecuzione (per usare un modello locale)
- Un modello con supporto al *tool calling*, ad esempio `llama3.2`

# $\color{#2f81f7}{\text{Installazione}}$

Dalla cartella radice del progetto.

*Windows (PowerShell)*
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*Linux / macOS*
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

# $\color{#2f81f7}{\text{Configurazione}}$

Copia il file di esempio e adattalo se necessario:

*copy .env.example .env*        (Windows)  
*cp .env.example .env*          (Linux / macOS)

|    Variabile     |                 Descrizione                     |         Default          |
|------------------|-------------------------------------------------|--------------------------|
| `LLM_PROVIDER`   | `ollama` (locale) oppure `openai`               | `ollama`                 |
| `OLLAMA_HOST`    | Indirizzo del server Ollama                     | `http://localhost:11434` |
| `OLLAMA_MODEL`   | Modello Ollama da usare                         | `llama3.2`               |
| `OPENAI_API_KEY` | Chiave API (solo con `LLM_PROVIDER=openai`)     | ------------------------ |
| `OPENAI_MODEL`   | Modello OpenAI (solo con `LLM_PROVIDER=openai`) | `gpt-4o-mini`            |

-Scarica il modello locale:

*ollama pull llama3.2*

# $\color{#2f81f7}{\text{Preparazione del database}}$

-Il database SQLite viene creato e popolato con dati sintetici:

*python database/seed_data.py*

-Il comando va eseguito dalla cartella radice del progetto. Rieseguirlo riporta i dati allo stato iniziale (utile dopo i test che modificano i pacchi).

# $\color{#2f81f7}{\text{Esecuzione}}$

-Una richiesta in linguaggio naturale

*python harness/agent_loop.py "Verifica se c'è un pacco per Mario Rossi"*

-Le operazioni di scrittura (registrazione del ritiro) richiedono una conferma dell'operatore (`s` per autorizzare, `n` per negare).

-Scenari di test funzionale

*python tests/test_scenarios.py*

-Il programma chiede quale scenario eseguire (da 1 a 12, oppure `all`). Nello scenario TC-07 va confermata l'operazione (`s`), nello scenario TC-08 negata (`n`). Gli scenari che modificano i dati (TC-07) richiedono di rieseguire `python database/seed_data.py` prima di una nuova esecuzione.

Analisi dei log  
*python analizza_log.py*                       $\color{#2da44e}{\text{\# sequenza di eventi per ogni richiesta}}$  
*python report_scenari.py*                     $\color{#2da44e}{\text{\# tabella per scenario + risultati\_scenari.csv}}$  
*python report_scenari.py --dettaglio TC-07*   $\color{#2da44e}{\text{\# estratto di log di uno scenario}}$

# $\color{#2f81f7}{\text{Tool esposti dal server MCP}}$

|            Tool             |   Tipo    |                                        Descrizione                                                    |
|-----------------------------|-----------|-------------------------------------------------------------------------------------------------------|
| `cerca_pacco`               | Lettura   | Cerca pacchi per codice di tracciamento o nome del destinatario                                       |
| `verifica_inventario`       | Lettura   | Mostra giacenza e prezzo degli articoli di cancelleria                                                |
| `calcola_preventivo_stampa` | Lettura   | Calcola il costo di un servizio di stampa                                                             |
| `registra_ritiro_pacco`     | Scrittura | Registra la consegna di un pacco al destinatario (stato `CONSEGNATO`, con documento e data di ritiro) |

Parametri, descrizioni e schemi completi sono definiti nelle funzioni di `mcp_server/server.py` (la docstring di ogni tool è la descrizione vista dal modello).

# $\color{#2f81f7}{\text{Base dati}}$

Database relazionale SQLite con le tabelle `corriere`, `pacchi`, `inventario_articoli` e `tariffa_stampa` (modelli in `database/models.py`).

# $\color{#2f81f7}{\text{Formato del log}}$

Ogni riga di `logs/agent_execution.jsonl` è un evento JSON con `timestamp` e `run_id` (identificativo della richiesta). Tipi di evento principali:

|                        Evento                        |                                    Significato                                      |
|------------------------------------------------------|-------------------------------------------------------------------------------------|
| `run_start` / `run_end`                              | Inizio e fine della richiesta (motivo di arresto, iterazioni, token totali, durata) |
| `llm_request` / `llm_response`                       | Richiesta al modello e sua risposta (latenza, token, tool richiesti)                |
| `tool_execution`                                     | Tool eseguito (parametri, risultato, esito, latenza)                                |
| `invalid_arguments`                                  | Parametri non validi: il tool non viene eseguito                                    |
| `tool_not_found`                                     | Il modello ha richiesto un tool inesistente                                         |
| `hitl_requested` / `hitl_approved` / `hitl_rejected` | Conferma dell'operatore per le scritture                                            |
| `final_answer`                                       | Risposta finale all'utente                                                          |

# $\color{#2f81f7}{\text{Limiti noti}}$

I modelli locali di piccole dimensioni possono inventare valori per i parametri, ignorare il risultato di un tool o rispondere in modo non fedele. Per questo l'harness valida gli argomenti sullo schema del tool, chiede conferma per le scritture e registra ogni passo nel log. I risultati dei test e l'analisi degli errori osservati sono riportati nel rapporto di tesi.

# $\color{#2f81f7}{\text{Autore}}$

NOME:                   Omar Soce Seck
CORSO DI LAUREA:        Laurea Triennale in Informatica per le aziende digitali
UNIVERSITÀ:             Università Telematica Pegaso
ANNO ACCADEMICO:        2025/2026