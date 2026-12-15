# Documentazione dei tool MCP

Il server `mcp_server/server.py` espone 4 tool (3 di lettura, 1 di scrittura). Ogni tool restituisce **una stringa JSON**; il campo `stato` indica l'esito. Gli schemi di ingresso sono generati automaticamente dall'SDK MCP a partire da firma e docstring.

| Tool | Tipo | Modifica i dati | Conferma umana (HITL) |
|---|---|---|---|
| `cerca_pacco` | lettura | no | no |
| `verifica_inventario` | lettura | no | no |
| `calcola_preventivo_stampa` | lettura/calcolo | no | no |
| `registra_ritiro_pacco` | **scrittura** | sì (tabella `pacchi`) | **sì** |

Stati comuni: `SUCCESSO`, `NON_TROVATO`, `ERRORE` (eccezione interna). Stati specifici: `PARAMETRO_NON_VALIDO`, `PACCO_GIA_CONSEGNATO`.
Prima dell'esecuzione l'harness valida gli argomenti sullo schema (`harness/validation.py`): valori segnaposto (`"null"`, `"none"`, `""`, `"n/a"`) sugli opzionali vengono scartati, sui obbligatori generano `INVALID_ARGUMENTS`.

---

## 1. `cerca_pacco`

**Descrizione.** Cerca lo stato e la posizione di un pacco tramite codice di tracciamento o nome/cognome del destinatario (ricerca parziale, case-insensitive).

**Input**
| Parametro | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `query` | string | sì | Codice di tracciamento o nome/cognome del destinatario |

**Output (SUCCESSO)**
```json
{
  "stato": "SUCCESSO",
  "quantità": 1,
  "pacchi": [{
    "id": 1, "codice_tracciamento": "AMZ-123456", "corriere": "Amazon Hub",
    "nome_destinatario": "...", "telefono_destinatario": "...",
    "posizione_scaffale": "...", "stato": "IN_MAGAZZINO",
    "data_arrivo": "YYYY-MM-DD HH:MM", "data_ritiro": null
  }]
}
```
**Altri esiti:** `{"stato":"NON_TROVATO","messaggio":"..."}`; `{"stato":"ERRORE","messaggio":"..."}` (es. guasto DB, simulabile con `FAULT_INJECT=cerca_pacco`).

**Effetti sui dati.** Nessuno (sola lettura su `pacchi` + `corriere`).

**Esempio**
```json
// richiesta
{"name": "cerca_pacco", "arguments": {"query": "AMZ-458921"}}
```

---

## 2. `verifica_inventario`

**Descrizione.** Restituisce giacenza, prezzo unitario e collocazione degli articoli il cui nome contiene la parola chiave.

**Input**
| Parametro | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `item_name` | string | sì | Nome o parola chiave (es. `Risma Carta A4`); includere formato/tipo se indicato |

**Output (SUCCESSO)**
```json
{
  "stato": "SUCCESSO",
  "numero_articoli_trovati": 1,
  "articoli": [{
    "codice": "...", "nome": "...", "categoria": "...",
    "prezzo_unitario_€": 5.5, "quantita_in_magazzino": 45,
    "disponibile": true, "posizione": "..."
  }]
}
```
**Altri esiti:** `NON_TROVATO`, `ERRORE`.

**Effetti sui dati.** Nessuno (sola lettura su `inventario_articoli`).

**Esempio**
```json
{"name": "verifica_inventario", "arguments": {"item_name": "Risma Carta A4"}}
```
*Nota di progetto:* il campo del conteggio è `numero_articoli_trovati` (in origine `quantità`): il modello lo interpretava come numero di risme (vedi analisi critica, TC-03).

---

## 3. `calcola_preventivo_stampa`

**Descrizione.** Calcola il preventivo di un servizio di stampa, applicando lo sconto per quantità (≥ 100 unità addebitate, se previsto dalla tariffa). Le fototessere sono vendute in set da 4 (`ceil(pages/4)`).

**Input**
| Parametro | Tipo | Obbligatorio | Default | Descrizione |
|---|---|---|---|---|
| `service_type` | string | sì | – | `DOCUMENT_BW`, `DOCUMENT_COLOR`, `PASSPORT_PHOTO`, `THESIS_BINDING`, `FLYER` |
| `pages` | integer | no | 1 | Pagine/copie (≥ 1); per `PASSPORT_PHOTO` numero di fototessere |
| `paper_size` | string | no | `"A4"` | `A4`/`A3` documenti, `10x15` fototessere, `A5` volantini |

**Output (SUCCESSO)**
```json
{
  "stato": "SUCCESSO", "servizio": "Fototessera", "dimensione_carta": "10x15",
  "quantita_pagine": 5, "unita_di_vendita": "set da 4 fototessere",
  "unita_addebitate": 2, "prezzo_unitario_€": 8.0,
  "sconto_applicato_percentuale": "0%", "totale_finale_€": 16.0,
  "descrizione": "..."
}
```
**Altri esiti:** `PARAMETRO_NON_VALIDO` (servizio sconosciuto, con elenco dei valori ammessi); `NON_TROVATO` (formato non disponibile, con elenco dei formati validi); `ERRORE`.

**Effetti sui dati.** Nessuno (sola lettura su `tariffa_stampa`).

**Esempio**
```json
{"name": "calcola_preventivo_stampa",
 "arguments": {"service_type": "PASSPORT_PHOTO", "pages": 5, "paper_size": "10x15"}}
```

---

## 4. `registra_ritiro_pacco` (scrittura)

**Descrizione.** Registra il ritiro di un pacco: stato → `RITIRATO` (`PICKED_UP`), data di ritiro, numero del documento del ritirante e note opzionali.

**Input**
| Parametro | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `tracking_code` | string | sì | Codice univoco del pacco |
| `recipient_id_card` | string | sì | Numero del documento mostrato al ritiro |
| `notes` | string | no | Note sulla consegna; vuoto se non fornite |

**Output (SUCCESSO)**
```json
{
  "stato": "SUCCESSO",
  "messaggio": "Pacco AMZ-123456 registrato con successo come CONSEGNATO.",
  "dettagli": {
    "codice_tracciamento": "AMZ-123456", "nome_destinatario": "...",
    "carta_id_destinatario": "CA98765AA", "data_ritiro": "YYYY-MM-DD HH:MM:SS"
  }
}
```
**Altri esiti:** `NON_TROVATO` (codice inesistente); `PACCO_GIA_CONSEGNATO` (idempotenza: nessuna modifica); `ERRORE` (con `rollback`).
Se l'operatore nega la conferma, l'harness **non** invoca il tool e risponde al modello `{"status":"REJECTED_BY_USER","executed":false,...}`.

**Effetti sui dati.** `UPDATE pacchi SET status='RITIRATO', pickup_date=<ora UTC>, recipient_id_card=<...>` e, se presenti, accoda le note al campo `notes`. Operazione transazionale (`commit`/`rollback`).

**Esempio**
```json
{"name": "registra_ritiro_pacco",
 "arguments": {"tracking_code": "AMZ-123456", "recipient_id_card": "CA98765AA"}}
```
