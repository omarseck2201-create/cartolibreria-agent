"""
database/models.py
Modelli SQLAlchemy per la gestione della Cartolibreria & Services.
"""

import datetime
from enum import Enum as PyEnum
from sqlalchemy import (
    Column, Integer, String, Float, DateTime, ForeignKey, Enum, Text, Boolean, create_engine
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class ParcelStatus(str, PyEnum):
    IN_STOCK = "IN_MAGAZZINO"     # In giacenza presso la cartolibreria
    PICKED_UP = "RITIRATO"        # Ritirato dal cliente
    RETURNED = "RESTITUITO"       # Restituito al corriere


class CourierName(str, PyEnum):
    AMAZON = "Amazon Hub"
    INPOST = "InPost"
    DHL = "DHL"
    BRT = "BRT"


class Courier(Base):
    __tablename__ = "corriere"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(Enum(CourierName), unique=True, nullable=False)
    code_prefix = Column(String(10), nullable=False)                # es. AMZ, INP, DHL, BRT
    active = Column(Boolean, default=True)

    # Relazione corretta con la classe Parcel e attributo back_populates='courier'
    parcels = relationship("Parcel", back_populates="courier")

    def __repr__(self):
        return f"<Corriere(nome='{self.name.value}')>"


class Parcel(Base):
    __tablename__ = "pacchi"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tracking_code = Column(String(50), unique=True, nullable=False, index=True)
    courier_id = Column(Integer, ForeignKey("corriere.id"), nullable=False)
    recipient_name = Column(String(100), nullable=False, index=True)
    recipient_phone = Column(String(20), nullable=True)
    shelf_location = Column(String(20), nullable=False)  # es. "Scaffale A-3"
    status = Column(Enum(ParcelStatus), default=ParcelStatus.IN_STOCK, nullable=False)
    arrival_date = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), nullable=False)
    pickup_date = Column(DateTime, nullable=True)
    recipient_id_card = Column(String(50), nullable=True)  # Documento al ritiro
    notes = Column(Text, nullable=True)

    # CORRETTO: punta alla classe 'Courier' e alla proprietà 'parcels'
    courier = relationship("Courier", back_populates="parcels")

    def __repr__(self):
        return f"<Parcel(tracciamento='{self.tracking_code}', ritirato_da='{self.recipient_name}', stato='{self.status}')>"


class InventoryCategory(str, PyEnum):
    CANCELLERIA = "Cancelleria"
    CARTA_STAMPA = "Carta e Stampe"
    INCHIOSTRO = "Inchiostri e Toner"
    PRODOTTI_SCUOLA = "Scuola e Ufficio"
    LIBRI = "Libri e Riviste"


class InventoryItem(Base):
    __tablename__ = "inventario_articoli"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sku = Column(String(30), unique=True, nullable=False, index=True)
    name = Column(String(150), nullable=False, index=True)
    category = Column(Enum(InventoryCategory), nullable=False)
    unit_price = Column(Float, nullable=False)  # Prezzo al pubblico (€)
    quantity_in_stock = Column(Integer, nullable=False, default=0)
    reorder_threshold = Column(Integer, default=5)
    location = Column(String(50), nullable=True)  # es. "Corsia 2, Ripiano B"

    def __repr__(self):
        return f"<Articolo(nome='{self.name}', quantità={self.quantity_in_stock}, prezzo=€{self.unit_price:.2f})>"


class PrintServiceType(str, PyEnum):
    DOCUMENT_BW = "Stampa Documento B/N"
    DOCUMENT_COLOR = "Stampa Documento Colore"
    PASSPORT_PHOTO = "Fototessera"
    THESIS_BINDING = "Rilegatura Tesi"
    FLYER = "Volantini / Brochure"


class PrintTariff(Base):
    __tablename__ = "tariffa_stampa"

    id = Column(Integer, primary_key=True, autoincrement=True)
    service_type = Column(Enum(PrintServiceType), nullable=False)
    paper_size = Column(String(10), nullable=False, default="A4")  # A4, A3, Photo 10x15
    base_price = Column(Float, nullable=False)  # Prezzo fisso o prezzo per singola pagina/unità
    tier_discount_100 = Column(Float, default=0.0)  # Sconto percentuale per oltre 100 pag.
    description = Column(String(255), nullable=True)

    def __repr__(self):
        return f"<TariffaStampa(servizio='{self.service_type.value}', formato='{self.paper_size}', prezzo=€{self.base_price})>"


def init_db(db_url: str = "sqlite:///cartolibreria.db"):
    """Inizializza il database e crea tutte le tabelle."""
    engine = create_engine(db_url, echo=False)
    Base.metadata.create_all(engine)
    return engine