"""
Database Seed Script
Generates synthetic production data for Oil & Gas Research Agent
"""

import os
import random
import json
from datetime import date, timedelta
from decimal import Decimal

import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv


# Load environment variables
load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://oguser:ogpass@localhost:5432/og_production")


def create_schema(engine):
    """Create database schema from schema.sql"""
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r") as f:
        schema = f.read()
    with engine.connect() as conn:
        # Drop tables if exist for clean seed
        conn.execute("DROP TABLE IF EXISTS reservoir_pressure CASCADE")
        conn.execute("DROP TABLE IF EXISTS production_daily CASCADE")
        conn.execute("DROP TABLE IF EXISTS wells CASCADE")
        conn.execute("DROP TABLE IF EXISTS fields CASCADE")
        conn.commit()

        # Create tables
        conn.execute(schema)
        conn.commit()


def seed_fields(engine):
    """Seed fields table"""
    fields_data = [
        {
            "name": "Marlim",
            "basin": "Campos",
            "operator": "Petrobras",
            "country": "Brazil",
            "water_depth_m": Decimal("1023.50"),
        },
        {
            "name": "Tupi",
            "basin": "Santos",
            "operator": "Petrobras",
            "country": "Brazil",
            "water_depth_m": Decimal("2237.00"),
        },
    ]

    with engine.connect() as conn:
        for field in fields_data:
            conn.execute(
                "INSERT INTO fields (name, basin, operator, country, water_depth_m) "
                "VALUES (:name, :basin, :operator, :country, :water_depth_m)",
                field
            )
        conn.commit()

    return fields_data


def seed_wells(engine):
    """Seed wells table"""
    wells_data = [
        # Marlim wells (3 producers - mature field with declining production)
        {
            "well_name": "1-MLS-001",
            "field_name": "Marlim",
            "well_type": "producer",
            "completion_date": date(2005, 6, 15),
            "total_depth_m": Decimal("3250.00"),
            "reservoir": "Marlim Sul",
            "latitude": Decimal("-21.9234"),
            "longitude": Decimal("-40.1234"),
        },
        {
            "well_name": "2-MLS-002",
            "field_name": "Marlim",
            "well_type": "producer",
            "completion_date": date(2008, 3, 22),
            "total_depth_m": Decimal("3100.00"),
            "reservoir": "Marlim Sul",
            "latitude": Decimal("-21.9456"),
            "longitude": Decimal("-40.1456"),
        },
        {
            "well_name": "3-MLS-003",
            "field_name": "Marlim",
            "well_type": "injector",
            "completion_date": date(2010, 9, 10),
            "total_depth_m": Decimal("2800.00"),
            "reservoir": "Marlim Norte",
            "latitude": Decimal("-21.8678"),
            "longitude": Decimal("-40.1678"),
        },
        # Tupi wells (2 producers - pre-salt with stable production)
        {
            "well_name": "1-TUP-001",
            "field_name": "Tupi",
            "well_type": "producer",
            "completion_date": date(2017, 11, 28),
            "total_depth_m": Decimal("5730.00"),
            "reservoir": " Lula",
            "latitude": Decimal("-27.2845"),
            "longitude": Decimal("-44.5234"),
        },
        {
            "well_name": "2-TUP-002",
            "field_name": "Tupi",
            "well_type": "producer",
            "completion_date": date(2019, 7, 14),
            "total_depth_m": Decimal("5580.00"),
            "reservoir": "Lula",
            "latitude": Decimal("-27.3123"),
            "longitude": Decimal("-44.5012"),
        },
    ]

    # First get field IDs
    with engine.connect() as conn:
        result = conn.execute("SELECT id, name FROM fields")
        field_ids = {row["name"]: row["id"] for row in result}

        for well in wells_data:
            field_id = field_ids[well.pop("field_name")]
            well["field_id"] = field_id

            conn.execute(
                """INSERT INTO wells 
                   (well_name, field_id, well_type, completion_date, total_depth_m, reservoir, latitude, longitude)
                   VALUES (:well_name, :field_id, :well_type, :completion_date, :total_depth_m, :reservoir, :latitude, :longitude)
                   ON CONFLICT (well_name) DO NOTHING""",
                well
            )
        conn.commit()

    return wells_data


def generate_production_data(engine, wells_data, start_date, num_days=180):
    """
    Generate 6 months of daily production data

    Marlim wells: declining production curve (mature field), high WCT (0.6-0.85)
    Tupi wells: stable/growing production (pre-salt), low WCT (0.1-0.3)
    """

    # Get well IDs and field info
    with engine.connect() as conn:
        result = conn.execute(
            """SELECT w.id, w.well_name, f.name as field_name 
               FROM wells w JOIN fields f ON w.field_id = f.id"""
        )
        well_info = {row["well_name"]: {"id": row["id"], "field": row["field_name"]}
                     for row in result}

    end_date = start_date + timedelta(days=num_days - 1)

    production_records = []

    for well_name, info in well_info.items():
        field = info["field"]
        is_marlim = field == "Marlim"

        # Initial production parameters based on field
        if is_marlim:
            # Mature field - declining production
            initial_oil = random.uniform(2500, 4000)  # bbl/day
            initial_gas = initial_oil * random.uniform(500, 800) / 1000  # Mcf
            initial_wct = random.uniform(0.60, 0.75)
            decline_rate = random.uniform(0.002, 0.005)  # daily decline
            gor_trend = random.uniform(5, 15)  # GOR increase per month
            base_pressure = random.uniform(1800, 2200)
        else:
            # Pre-salt Tupi - stable/growing
            initial_oil = random.uniform(15000, 25000)  # bbl/day
            initial_gas = initial_oil * random.uniform(300, 500) / 1000  # Mcf
            initial_wct = random.uniform(0.10, 0.20)
            decline_rate = random.uniform(0.0005, 0.001)  # slower decline
            gor_trend = random.uniform(-2, 5)  # slight GOR change
            base_pressure = random.uniform(3500, 4500)

        current_oil = initial_oil
        current_gas = initial_gas
        current_wct = initial_wct
        current_gor = initial_gas * 1000 / initial_oil if initial_oil > 0 else 0

        for day in range(num_days):
            current_date = start_date + timedelta(days=day)

            # Apply decline curve
            current_oil = initial_oil * ((1 - decline_rate) ** day)
            current_gas = initial_gas * ((1 - decline_rate * 0.8) ** day)

            # Update GOR (increasing for Marlim, stable for Tupi)
            current_gor = current_gor + gor_trend * (day / 30)
            current_gor = max(current_gor, 200)  # minimum GOR

            # Update WCT (increasing faster for Marlim)
            if is_marlim:
                current_wct = min(initial_wct + (day / num_days) * 0.15, 0.92)
            else:
                current_wct = min(initial_wct + (day / num_days) * 0.08, 0.35)

            # Random shut-in event (5% chance)
            is_shut_in = random.random() < 0.05

            if is_shut_in:
                oil_bbl = 0
                gas_mcf = 0
                water_bbl = 0
                status = "shut-in"
                pressure = 0
                choke = 0
            else:
                # Add some daily variation
                oil_bbl = max(0, current_oil * random.uniform(0.92, 1.08))
                gas_mcf = max(0, current_gas * random.uniform(0.90, 1.10))
                water_bbl = oil_bbl * current_wct / \
                    (1 - current_wct) if current_wct < 1 else 0
                status = "flowing"
                pressure = base_pressure * \
                    random.uniform(0.85, 1.0) * (1 - day / num_days * 0.15)
                choke = random.uniform(24, 64)

            production_records.append({
                "well_id": info["id"],
                "date": current_date,
                "oil_bbl": round(oil_bbl, 2),
                "gas_mcf": round(gas_mcf, 2),
                "water_bbl": round(water_bbl, 2),
                "gor_scf_bbl": round(current_gor, 2),
                "wct_fraction": round(current_wct, 4),
                "wellhead_pressure_psi": round(pressure, 2),
                "choke_size_in": round(choke, 2),
                "status": status,
            })

    # Batch insert production data
    with engine.connect() as conn:
        for record in production_records:
            conn.execute(
                """INSERT INTO production_daily 
                   (well_id, date, oil_bbl, gas_mcf, water_bbl, gor_scf_bbl, 
                    wct_fraction, wellhead_pressure_psi, choke_size_in, status)
                   VALUES (:well_id, :date, :oil_bbl, :gas_mcf, :water_bbl, :gor_scf_bbl,
                           :wct_fraction, :wellhead_pressure_psi, :choke_size_in, :status)""",
                record
            )
        conn.commit()

    return len(production_records)


def seed_reservoir_pressure(engine, wells_data, start_date, num_days=180):
    """Seed reservoir pressure data - tests every 30 days"""

    # Get well IDs
    with engine.connect() as conn:
        result = conn.execute("SELECT id, well_name FROM wells")
        well_ids = {row["well_name"]: row["id"] for row in result}

    pressure_records = []
    test_types = ["PBU", "DST", "RFT"]

    for well_name, well_id in well_ids.items():
        is_marlim = "MLS" in well_name

        # Initial pressure
        if is_marlim:
            initial_bhp = random.uniform(2200, 2800)
            initial_bht = random.uniform(140, 180)
        else:
            initial_bhp = random.uniform(4000, 5500)
            initial_bht = random.uniform(180, 220)

        # Tests every 30 days
        for month in range(num_days // 30 + 1):
            test_date = start_date + timedelta(days=month * 30)
            if test_date > start_date + timedelta(days=num_days - 1):
                break

            # Pressure decline over time
            bhp = initial_bhp * (1 - month * 0.03)
            bht = initial_bht * (1 - month * 0.01)

            test_type = test_types[month % len(test_types)]

            pressure_records.append({
                "well_id": well_id,
                "date": test_date,
                "bhp_psi": round(bhp, 2),
                "bht_f": round(bht, 2),
                "test_type": test_type,
            })

    with engine.connect() as conn:
        for record in pressure_records:
            conn.execute(
                """INSERT INTO reservoir_pressure 
                   (well_id, date, bhp_psi, bht_f, test_type)
                   VALUES (:well_id, :date, :bhp_psi, :bht_f, :test_type)""",
                record
            )
        conn.commit()

    return len(pressure_records)


def verify_data(engine):
    """Verify seeded data"""
    with engine.connect() as conn:
        fields_count = conn.execute("SELECT COUNT(*) FROM fields").scalar()
        wells_count = conn.execute("SELECT COUNT(*) FROM wells").scalar()
        prod_count = conn.execute(
            "SELECT COUNT(*) FROM production_daily").scalar()
        pressure_count = conn.execute(
            "SELECT COUNT(*) FROM reservoir_pressure").scalar()

        print("\n" + "="*50)
        print("DATABASE SEED VERIFICATION")
        print("="*50)
        print(f"Fields:        {fields_count}")
        print(f"Wells:         {wells_count}")
        print(f"Production:     {prod_count} daily records")
        print(f"Pressure:      {pressure_count} test records")

        # Show sample data
        print("\n" + "-"*50)
        print("Sample Production Data:")
        print("-"*50)
        result = conn.execute("""
            SELECT w.well_name, f.name as field_name, pd.date, pd.oil_bbl, 
                   pd.gas_mcf, pd.wct_fraction, pd.status
            FROM production_daily pd
            JOIN wells w ON pd.well_id = w.id
            JOIN fields f ON w.field_id = f.id
            ORDER BY pd.date DESC
            LIMIT 5
        """)
        for row in result:
            print(f"  {row['well_name']} ({row['field_name']}): {row['date']} - "
                  f"Oil: {row['oil_bbl']:.0f} bbl, WCT: {row['wct_fraction']:.1%}, Status: {row['status']}")


def main():
    """Main seeding function"""
    print("Creating database engine...")
    engine = create_engine(DATABASE_URL)

    print("Creating schema...")
    create_schema(engine)

    print("Seeding fields...")
    fields = seed_fields(engine)
    print(f"  Created {len(fields)} fields: {[f['name'] for f in fields]}")

    print("Seeding wells...")
    wells = seed_wells(engine)
    print(f"  Created {len(wells)} wells")

    # Start date: 6 months ago
    start_date = date.today() - timedelta(days=180)

    print(f"Generating production data (6 months from {start_date})...")
    prod_count = generate_production_data(
        engine, wells, start_date, num_days=180)
    print(f"  Created {prod_count} production records")

    print("Generating reservoir pressure data...")
    pressure_count = seed_reservoir_pressure(
        engine, wells, start_date, num_days=180)
    print(f"  Created {pressure_count} pressure test records")

    verify_data(engine)

    print("\n✓ Database seeding complete!")


if __name__ == "__main__":
    main()
