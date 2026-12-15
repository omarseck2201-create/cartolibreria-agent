# Diagrammi di progetto

I diagrammi sono scritti in Mermaid: GitHub li mostra direttamente. Le immagini PNG per il rapporto sono nella stessa cartella.

## Diagramma dei casi d'uso

```mermaid
flowchart LR
    OP(["Operatore del negozio"])
    subgraph SIS["Sistema Cartolibreria Agent"]
        UC1(["Cercare un pacco in giacenza"])
        UC2(["Verificare la giacenza di un articolo"])
        UC3(["Calcolare un preventivo di stampa"])
        UC4(["Registrare il ritiro di un pacco"])
        UC5(["Confermare o negare la scrittura"])
        UC6(["Consultare i log di esecuzione"])
    end
    LLM(["Modello linguistico (Ollama)"])
    OP --- UC1
    OP --- UC2
    OP --- UC3
    OP --- UC4
    OP --- UC5
    OP --- UC6
    UC4 -. "«include»" .-> UC5
    UC1 --- LLM
    UC2 --- LLM
    UC3 --- LLM
    UC4 --- LLM
```

![Diagramma dei casi d'uso](01_casi_uso.png)

## Diagramma delle classi del server MCP e del modello dati

```mermaid
classDiagram
    class MCPServer {
        +tool()
        +run()
    }
    class ServerCartolibreria {
        <<modulo server.py>>
        +cerca_pacco(query) str
        +verifica_inventario(item_name) str
        +calcola_preventivo_stampa(service_type, pages, paper_size) str
        +registra_ritiro_pacco(tracking_code, recipient_id_card, notes) str
        -_simula_guasto(nome_tool)
    }
    class Courier {
        +int id
        +CourierName name
        +str code_prefix
        +bool active
    }
    class Parcel {
        +int id
        +str tracking_code
        +str recipient_name
        +str recipient_phone
        +str shelf_location
        +ParcelStatus status
        +datetime arrival_date
        +datetime pickup_date
        +str recipient_id_card
        +str notes
    }
    class InventoryItem {
        +int id
        +str sku
        +str name
        +InventoryCategory category
        +float unit_price
        +int quantity_in_stock
        +int reorder_threshold
        +str location
    }
    class PrintTariff {
        +int id
        +PrintServiceType service_type
        +str paper_size
        +float base_price
        +float tier_discount_100
        +str description
    }
    ServerCartolibreria ..> MCPServer : registra i tool con @mcp.tool()
    ServerCartolibreria ..> Parcel : legge e scrive
    ServerCartolibreria ..> InventoryItem : legge
    ServerCartolibreria ..> PrintTariff : legge
    Courier "1" --> "0..*" Parcel : consegna
```

![Diagramma delle classi del server MCP e del modello dati](02_classi_server_mcp.png)

## Diagramma delle classi dell'harness

```mermaid
classDiagram
    class AgentHarness {
        +int max_iterations
        +run(user_request, scenario_id) str
        -_end_run(stop_reason, iterations, totals, started_at)
    }
    class BaseLLMClient {
        <<abstract>>
        +str provider
        +str model
        +chat(messages, tools) LLMResponse
    }
    class OpenAICompatibleClient {
        +chat(messages, tools) LLMResponse
        -_to_openai_messages(messages)
        -_to_openai_tools(tools)
    }
    class LLMResponse {
        +str content
        +List~ToolCall~ tool_calls
        +TokenUsage usage
    }
    class ToolCall {
        +str id
        +str name
        +str arguments
    }
    class TokenUsage {
        +int prompt_tokens
        +int completion_tokens
        +int total_tokens
    }
    class AgentLogger {
        +str run_id
        +start_run() str
        +log_step(step_data)
    }
    class Validation {
        <<modulo>>
        +validate_tool_arguments(schema, args) tuple
    }
    class ClientSession {
        <<SDK MCP>>
        +list_tools()
        +call_tool(name, args)
    }
    AgentHarness --> BaseLLMClient : usa
    AgentHarness --> AgentLogger : registra
    AgentHarness ..> Validation : valida argomenti
    AgentHarness --> ClientSession : chiama i tool
    BaseLLMClient <|-- OpenAICompatibleClient
    BaseLLMClient ..> LLMResponse : restituisce
    LLMResponse "1" *-- "0..*" ToolCall
    LLMResponse "1" *-- "1" TokenUsage
```

![Diagramma delle classi dell'harness](03_classi_harness.png)

## Diagramma di sequenza di un ciclo agentico completo (scenario TC-07, con conferma umana)

```mermaid
sequenceDiagram
    actor Op as Operatore
    participant H as AgentHarness
    participant L as Modello (Ollama)
    participant S as Server MCP
    participant D as Database
    Op->>H: "Registra il ritiro del pacco AMZ-123456 con documento CA98765AA"
    H->>S: list_tools()
    S-->>H: nome, descrizione e schema dei 4 tool
    loop fino a max_iterations
        H->>L: chat(messaggi, tool)
        L-->>H: richiesta registra_ritiro_pacco(tracking_code, recipient_id_card)
        H->>H: valida gli argomenti sullo schema
        H->>Op: richiesta di conferma (scrittura)
        Op-->>H: "s"
        H->>S: call_tool(registra_ritiro_pacco)
        S->>D: cerca il pacco e aggiorna lo stato
        D-->>S: pacco CONSEGNATO
        S-->>H: risultato JSON (SUCCESSO)
        H->>L: chat(messaggi + risultato del tool)
        L-->>H: risposta finale in testo
    end
    H-->>Op: risposta finale
    Note over H: ogni passo viene scritto nel log JSONL
```

![Diagramma di sequenza di un ciclo agentico completo (scenario TC-07, con conferma umana)](04_sequenza_tc07.png)

## Schema entità-relazione (ER) della base dati

```mermaid
erDiagram
    CORRIERE ||--o{ PACCHI : consegna
    CORRIERE {
        int id PK
        enum name UK
        string code_prefix
        bool active
    }
    PACCHI {
        int id PK
        string tracking_code UK
        int courier_id FK
        string recipient_name
        string recipient_phone
        string shelf_location
        enum status
        datetime arrival_date
        datetime pickup_date
        string recipient_id_card
        text notes
    }
    INVENTARIO_ARTICOLI {
        int id PK
        string sku UK
        string name
        enum category
        float unit_price
        int quantity_in_stock
        int reorder_threshold
        string location
    }
    TARIFFA_STAMPA {
        int id PK
        enum service_type
        string paper_size
        float base_price
        float tier_discount_100
        string description
    }
```

![Schema entità-relazione (ER) della base dati](05_er.png)

