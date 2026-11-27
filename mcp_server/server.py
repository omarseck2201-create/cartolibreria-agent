"""
mcp_server/server.py
Server MCP (Model Context Protocol) per la Cartolibreria & Services.
Espone 4 tool per interagire con la base dati SQLite.
"""

import sys
import os
import json
import math
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from pydantic import Field
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker

# Aggiunge la directory radice al path per importare i modelli del database
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database.models import (
    Parcel, ParcelStatus, Courier, 
    InventoryItem, InventoryCategory, 
    PrintTariff, PrintServiceType
)

from mcp.server.mcpserver import MCPServer

# Inizializzazione Server MCPServer (MCP v2.x)
mcp = MCPServer("Cartolibreria MCP Server")

# Connessione al database SQLite
DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "cartolibreria.db"))
if not os.path.exists(DB_PATH):
    print(f"[ERRORE] Database non trovato: {DB_PATH}. Esegui: python database/seed_data.py", file=sys.stderr)
    sys.exit(1)
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
SessionLocal = sessionmaker(bind=engine)

def _simula_guasto(nome_tool: str):
    """
    Solo per i test: se la variabile d'ambiente FAULT_INJECT contiene il nome del tool
    (elenco separato da virgole), simula un guasto del database.
    """
    tool_guasti = os.environ.get("FAULT_INJECT", "").split(",")
    if nome_tool in tool_guasti:
        raise RuntimeError("Connessione al database non riuscita (guasto simulato per test)")


# ==============================================================================
# STRUMENTI MCP (TOOLS)
# ==============================================================================

@mcp.tool()
def cerca_pacco(query: str) -> str:
    """
    Cerca lo stato e la posizione di un pacco nel punto ritiro mediante codice di tracciamento o nome del destinatario.
    
    Args:
        query: Codice di tracciamento o nome/cognome del destinatario del pacco.
    """
    session = SessionLocal()
    try:
        _simula_guasto("cerca_pacco")
        q = query.strip()
        parcels = session.query(Parcel).filter(
            (Parcel.tracking_code.ilike(f"%{q}%")) | 
            (Parcel.recipient_name.ilike(f"%{q}%"))
        ).all()

        if not parcels:
            return json.dumps({
                "stato": "NON_TROVATO",
                "messaggio": f"Nessun pacco trovato corrispondente alla ricerca '{q}'."
            }, ensure_ascii=False)

        results = []
        for p in parcels:
            results.append({
                "id": p.id,
                "codice_tracciamento": p.tracking_code,
                "corriere": p.courier.name.value,
                "nome_destinatario": p.recipient_name,
                "telefono_destinatario": p.recipient_phone,
                "posizione_scaffale": p.shelf_location,
                "stato": p.status.value,
                "data_arrivo": p.arrival_date.strftime("%Y-%m-%d %H:%M"),
                "data_ritiro": p.pickup_date.strftime("%Y-%m-%d %H:%M") if p.pickup_date else None
            })

        return json.dumps({
            "stato": "SUCCESSO",
            "quantità": len(results),
            "pacchi": results
        }, ensure_ascii=False, indent=2)

    except Exception as e:
        return json.dumps({"stato": "ERRORE", "messaggio": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@mcp.tool()
def verifica_inventario(item_name: str) -> str:
    """
    Verifica la giacenza in magazzino, il prezzo unitario e la collocazione di un articolo di cartoleria.
    
    Args:
        item_name: Nome o parola chiave del prodotto da cercare nell'inventario (es. 'Risma', 'Bic', 'Quaderno').
                   Se l'utente indica formato o tipo (es. A4), includili nella ricerca (es. 'Risma Carta A4').
                   Il risultato contiene, per ogni articolo, prezzo, giacenza e posizione.
    """
    session = SessionLocal()
    try:
        q = item_name.strip()
        items = session.query(InventoryItem).filter(
            InventoryItem.name.ilike(f"%{q}%")
        ).all()

        if not items:
            return json.dumps({
                "stato": "NON_TROVATO",
                "messaggio": f"Nessun articolo trovato in magazzino con il nome '{q}'."
            }, ensure_ascii=False)

        results = []
        for item in items:
            results.append({
                "codice": item.sku,
                "nome": item.name,
                "categoria": item.category.value,
                "prezzo_unitario_€": item.unit_price,
                "quantita_in_magazzino": item.quantity_in_stock,
                "disponibile": item.quantity_in_stock > 0,
                "posizione": item.location
            })

        return json.dumps({
            "stato": "SUCCESSO",
            "numero_articoli_trovati": len(results),
            "articoli": results
        }, ensure_ascii=False, indent=2)

    except Exception as e:
        return json.dumps({"stato": "ERRORE", "messaggio": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@mcp.tool()
def calcola_preventivo_stampa(service_type: str, pages: int = 1, paper_size: str = "A4") -> str:
    """
    Calcola il preventivo per i servizi di stampa del negozio, applicando eventuali sconti per quantità.

    Scegli service_type in base a ciò che chiede il cliente:
      - 'DOCUMENT_BW': fotocopie e stampe di documenti in bianco e nero (formati A4, A3).
        È il valore da usare per "fotocopie" quando il cliente non parla di colore.
      - 'DOCUMENT_COLOR': fotocopie e stampe di documenti a colori (formati A4, A3).
      - 'PASSPORT_PHOTO': SOLO fototessere per documenti d'identità (formato 10x15).
        Non usarlo per fotocopie o stampe di documenti.
      - 'THESIS_BINDING': rilegatura della tesi (formato A4).
      - 'FLYER': volantini e brochure (formato A5).

    Args:
        service_type: Uno tra 'DOCUMENT_BW', 'DOCUMENT_COLOR', 'PASSPORT_PHOTO', 'THESIS_BINDING', 'FLYER'.
        pages: Numero di pagine o copie richieste (>= 1). Per 'PASSPORT_PHOTO' indica il numero di
               fototessere desiderate: vengono vendute in set da 4 e il tool calcola i set necessari.
        paper_size: Formato carta: 'A4' o 'A3' per i documenti, '10x15' per le fototessere, 'A5' per i volantini.
                    Se il cliente non lo specifica, usa 'A4' per i documenti.
    """
    session = SessionLocal()
    try:
        service_str = service_type.upper().strip()
        
        matched_enum = None
        for enum_item in PrintServiceType:
            if enum_item.name == service_str or enum_item.value.upper() == service_str:
                matched_enum = enum_item
                break

        if not matched_enum:
            valid_types = [e.name for e in PrintServiceType]
            return json.dumps({
                "stato": "PARAMETRO_NON_VALIDO",
                "messaggio": f"Tipo servizio '{service_type}' non valido. Valori ammessi: {valid_types}"
            }, ensure_ascii=False)

        tariff = session.query(PrintTariff).filter(
            PrintTariff.service_type == matched_enum,
            func.lower(PrintTariff.paper_size) == paper_size.strip().lower()
        ).first()

        if not tariff:
            formati = [t.paper_size for t in session.query(PrintTariff).filter(
                PrintTariff.service_type == matched_enum).all()]
            return json.dumps({
                "stato": "NON_TROVATO",
                "messaggio": f"Nessuna tariffa trovata per il servizio '{matched_enum.value}' in formato '{paper_size}'. "
                             f"Formati disponibili per questo servizio: {formati}."
            }, ensure_ascii=False)

        pages_count = max(1, pages)
        unit_price = tariff.base_price
        discount_applied = 0.0

        # Le fototessere si vendono in set da 4: si calcolano i set necessari (per eccesso)
        if matched_enum == PrintServiceType.PASSPORT_PHOTO:
            units_to_charge = math.ceil(pages_count / 4)
            unit_label = "set da 4 fototessere"
        else:
            units_to_charge = pages_count
            unit_label = "pagina/copia"

        if units_to_charge >= 100 and tariff.tier_discount_100 > 0:
            discount_applied = tariff.tier_discount_100
            unit_price = unit_price * (1.0 - discount_applied)

        total_price = round(unit_price * units_to_charge, 2)

        return json.dumps({
            "stato": "SUCCESSO",
            "servizio": tariff.service_type.value,
            "dimensione_carta": tariff.paper_size,
            "quantita_pagine": pages_count,
            "unita_di_vendita": unit_label,
            "unita_addebitate": units_to_charge,
            "prezzo_unitario_€": tariff.base_price,
            "sconto_applicato_percentuale": f"{discount_applied * 100:.0f}%",
            "totale_finale_€": total_price,
            "descrizione": tariff.description
        }, ensure_ascii=False, indent=2)

    except Exception as e:
        return json.dumps({"stato": "ERRORE", "messaggio": str(e)}, ensure_ascii=False)
    finally:
        session.close()


@mcp.tool()
def registra_ritiro_pacco(tracking_code: str, recipient_id_card: str, notes: Optional[str] = None) -> str:
    """
    Registra l'avvenuto ritiro di un pacco cambiando lo stato in PICKED_UP e inserendo i dettagli del documento.
    
    Args:
        tracking_code: Codice identificativo univoco del pacco da consegnare.
        recipient_id_card: Numero del documento di identità mostrato dal cliente al ritiro.
        notes: Note opzionali sulla consegna. Lasciare vuoto se l'utente non le ha fornite.
    """
    session = SessionLocal()
    try:
        if notes is not None and notes.strip().lower() in ("", "null", "none", "n/a"):
            notes = None
        tracking = tracking_code.strip()
        parcel = session.query(Parcel).filter(Parcel.tracking_code == tracking).first()

        if not parcel:
            return json.dumps({
                "stato": "NON_TROVATO",
                "messaggio": f"Impossibile completare la consegna. Pacco con tracking '{tracking}' non trovato."
            }, ensure_ascii=False)

        if parcel.status == ParcelStatus.PICKED_UP:
            return json.dumps({
                "stato": "PACCO_GIA_CONSEGNATO",
                "messaggio": f"Il pacco {tracking} è già stato consegnato in data {parcel.pickup_date.strftime('%Y-%m-%d %H:%M') if parcel.pickup_date else 'N/D'}."
            }, ensure_ascii=False)

        # Aggiornamento stato
        now = datetime.now(timezone.utc)
        parcel.status = ParcelStatus.PICKED_UP
        parcel.pickup_date = now
        parcel.recipient_id_card = recipient_id_card
        if notes:
            parcel.notes = f"{parcel.notes or ''} | Note ritiro: {notes}"

        session.commit()

        return json.dumps({
            "stato": "SUCCESSO",
            "messaggio": f"Pacco {tracking} registrato con successo come CONSEGNATO.",
            "dettagli": {
                "codice_tracciamento": parcel.tracking_code,
                "nome_destinatario": parcel.recipient_name,
                "carta_id_destinatario": parcel.recipient_id_card,
                "data_ritiro": now.strftime("%Y-%m-%d %H:%M:%S")
            }
        }, ensure_ascii=False, indent=2)

    except Exception as e:
        session.rollback()
        return json.dumps({"stato": "ERRORE", "messaggio": str(e)}, ensure_ascii=False)
    finally:
        session.close()


# ==============================================================================
# MAIN ENTRYPOINT
# ==============================================================================

if __name__ == "__main__":
    # Avvia il server MCP su stdio per la connessione dall'harness
    mcp.run()