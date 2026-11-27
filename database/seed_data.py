"""
database/seed_data.py
Popola il database SQLite con dati sintetici realistici usando Faker.
"""

import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import random
import datetime
from sqlalchemy.orm import sessionmaker
from database.models import (
    init_db, Courier, CourierName, Parcel, ParcelStatus,
    InventoryItem, InventoryCategory, PrintTariff, PrintServiceType
)
from faker import Faker

fake = Faker('it_IT')


def seed_database(db_url: str = "sqlite:///cartolibreria.db"):
    engine = init_db(db_url)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Pulisci i dati esistenti
    session.query(Parcel).delete()
    session.query(Courier).delete()
    session.query(InventoryItem).delete()
    session.query(PrintTariff).delete()
    session.commit()

    print("🌱 Avvio popolamento dati sintetici...")

    # 1. Popolamento Corrieri Partner
    courier_data = [
        (CourierName.AMAZON, "AMZ"),
        (CourierName.INPOST, "INP"),
        (CourierName.DHL, "DHL"),
        (CourierName.BRT, "BRT"),
    ]
    courier_objs = {}
    for c_name, prefix in courier_data:
        courier = Courier(name=c_name, code_prefix=prefix, active=True)
        session.add(courier)
        session.flush()
        courier_objs[c_name] = courier

    # 2. Popolamento Pacchi in Giacenza / Ritirati
    shelves = [f"Scaffale {letter}-{num}" for letter in ["A", "B", "C", "D"] for num in range(1, 6)]
    recipients = [fake.name() for _ in range(15)]

    # Nomi dei destinatari
    all_recipients = recipients

    for i, recipient in enumerate(all_recipients):
        courier_enum = random.choice(list(CourierName))
        courier_obj = courier_objs[courier_enum]
        tracking = f"{courier_obj.code_prefix}-{random.randint(100000, 999999)}"
        
        # 80% dei pacchi sono IN_STOCK, 20% PICKED_UP
        is_in_stock = random.random() < 0.8
        status = ParcelStatus.IN_STOCK if is_in_stock else ParcelStatus.PICKED_UP
        
        arrival = datetime.datetime.now() - datetime.timedelta(days=random.randint(0, 5))
        pickup = arrival + datetime.timedelta(hours=random.randint(2, 24)) if not is_in_stock else None

        parcel = Parcel(
            tracking_code=tracking,
            courier_id=courier_obj.id,
            recipient_name=recipient,
            recipient_phone=fake.phone_number(),
            shelf_location=random.choice(shelves),
            status=status,
            arrival_date=arrival,
            pickup_date=pickup,
            recipient_id_card=f"CA{random.randint(10000, 99999)}AA" if status == ParcelStatus.PICKED_UP else None,
            notes="Pacco fragile" if random.random() < 0.2 else None
        )
        session.add(parcel)

        # Pacchi deterministici usati dagli scenari di test
    now = datetime.datetime.now()
    fixed_parcels = [
        ("AMZ-458921", CourierName.AMAZON, "Mario Rossi", "Scaffale A-1", ParcelStatus.IN_STOCK),
        ("AMZ-123456", CourierName.AMAZON, "Luca Verdi", "Scaffale B-2", ParcelStatus.IN_STOCK),
        ("DHL-998877", CourierName.DHL, "Elena Neri", "Scaffale C-3", ParcelStatus.IN_STOCK),
        ("BRT-555001", CourierName.BRT, "Giulia Bianchi", "Scaffale D-4", ParcelStatus.IN_STOCK),
        ("AMZ-777002", CourierName.AMAZON, "Anna Rossi", "Scaffale E-5", ParcelStatus.IN_STOCK),
    ]
    for code, c_enum, name, shelf, st in fixed_parcels:
        session.add(Parcel(
            tracking_code=code, courier_id=courier_objs[c_enum].id, recipient_name=name,
            recipient_phone="333 0000000", shelf_location=shelf, status=st,
            arrival_date=now - datetime.timedelta(days=1),
        ))

    # 3. Popolamento Inventario Cartolibreria
    inventory_samples = [
        ("Risma Carta A4 80g Navigator 500 ff", InventoryCategory.CARTA_STAMPA, 5.50, 45, "Corsia 1, Ripiano A"),
        ("Risma Carta A3 80g Fabriano 500 ff", InventoryCategory.CARTA_STAMPA, 11.20, 15, "Corsia 1, Ripiano B"),
        ("Penna Sferica Bic Cristal Blu (Conf. 50)", InventoryCategory.CANCELLERIA, 15.00, 8, "Banco Principale"),
        ("Quaderno A4 Pigna Quadretti 5mm", InventoryCategory.CANCELLERIA, 1.80, 120, "Corsia 2, Ripiano C"),
        ("Quaderno A4 Pigna Righe A", InventoryCategory.CANCELLERIA, 1.80, 95, "Corsia 2, Ripiano C"),
        ("Evidenziatore Stabilo Boss Giallo", InventoryCategory.CANCELLERIA, 1.50, 60, "Corsia 2, Ripiano A"),
        ("Cartuccia Inchiostro HP 305 Nero", InventoryCategory.INCHIOSTRO, 14.90, 6, "Vetrina Cassa"),
        ("Cartuccia Inchiostro HP 305 Tricolore", InventoryCategory.INCHIOSTRO, 16.50, 4, "Vetrina Cassa"),
        ("Zaino Scolastico Eastpak Padded Pak'r Nero", InventoryCategory.PRODOTTI_SCUOLA, 49.90, 5, "Espositore Centrale"),
        ("Calcolatrice Scientifica Casio FX-991ES Plus", InventoryCategory.PRODOTTI_SCUOLA, 29.90, 12, "Corsia 3, Ripiano A"),
        ("Diario Scolastico Comix 16 Mesi 2026/2027", InventoryCategory.PRODOTTI_SCUOLA, 16.00, 18, "Espositore Ingresso"),
    ]

    for name, cat, price, qty, loc in inventory_samples:
        sku = f"SKU-{random.randint(1000, 9999)}"
        item = InventoryItem(
            sku=sku,
            name=name,
            category=cat,
            unit_price=price,
            quantity_in_stock=qty,
            reorder_threshold=5,
            location=loc
        )
        session.add(item)

    # 4. Popolamento Tariffe Stampa & Servizi
    tariffs = [
        (PrintServiceType.DOCUMENT_BW, "A4", 0.10, 0.15, "Stampa/fotocopia B/N singola pagina A4 (sconto 15% oltre 100 pag)"),
        (PrintServiceType.DOCUMENT_COLOR, "A4", 0.40, 0.20, "Stampa/fotocopia a colori singola pagina A4 (sconto 20% oltre 100 pag)"),
        (PrintServiceType.DOCUMENT_BW, "A3", 0.25, 0.10, "Stampa/fotocopia B/N A3"),
        (PrintServiceType.DOCUMENT_COLOR, "A3", 0.80, 0.15, "Stampa/fotocopia a colori A3"),
        (PrintServiceType.PASSPORT_PHOTO, "10x15", 8.00, 0.00, "Set 4 fototessere conformi ICAO per documenti"),
        (PrintServiceType.THESIS_BINDING, "A4", 15.00, 0.00, "Rilegatura tesi rigida con incisione oro/argento"),
        (PrintServiceType.FLYER, "A5", 0.20, 0.25, "Stampa volantino A5 a colori front/retro"),
    ]

    for stype, size, base_p, desc_tier, desc in tariffs:
        tariff = PrintTariff(
            service_type=stype,
            paper_size=size,
            base_price=base_p,
            tier_discount_100=desc_tier,
            description=desc
        )
        session.add(tariff)

    session.commit()
    print("✅ Database popolato con successo!")
    
    # Stampa riassuntiva
    p_count = session.query(Parcel).count()
    i_count = session.query(InventoryItem).count()
    t_count = session.query(PrintTariff).count()
    print(f"📊 Dati inseriti: {p_count} pacchi, {i_count} articoli di magazzino, {t_count} tariffe di stampa.")

    session.close()


if __name__ == "__main__":
    seed_database()