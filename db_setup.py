#!/usr/bin/env python3
"""
Database Setup - Many-to-many group relationships are
challenging for clean data modeling
"""

import sqlite3
import csv
import os
from pathlib import Path

def create_enhanced_species_database():
    """Create species database from hortalizasbasicas.csv"""
    db_path = "data/species.db"
    csv_path = "hortalizasbasicas.csv"
    
    # Remove old database if it exists
    if os.path.exists(db_path):
        os.remove(db_path)
        print("🔄 Removed old species database")
    
    Path("data").mkdir(exist_ok=True)
    
    if not os.path.exists(csv_path):
        print(f"❌ CSV file not found: {csv_path}")
        return False
    
    try:
        with sqlite3.connect(db_path) as conn:
            # Create species table with all temporal fields
            conn.execute("""
                CREATE TABLE species (
                    id INTEGER PRIMARY KEY,
                    latin_name TEXT NOT NULL,
                    common_name_en TEXT NOT NULL,
                    common_name_es TEXT NOT NULL,
                    days_to_first_harvest INTEGER,
                    harvest_interval_days INTEGER,
                    yield_per_harvest_kg REAL,
                    plant_spacing_cm2 REAL,
                    species_type TEXT,
                    max_height REAL,
                    growth_days INTEGER,
                    productive_time INTEGER,
                    yield_estimate TEXT,
                    altitude_range TEXT,
                    frost_tolerant BOOLEAN,
                    shade_tolerant BOOLEAN,
                    companion_level INTEGER,
                    companion_plants TEXT,
                    needs_nursery BOOLEAN,
                    maintenance_requirements TEXT,
                    additional_functions TEXT
                )
            """)
            
            # Insert all data from CSV
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                
                for row in reader:
                    conn.execute("""
                        INSERT INTO species VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        int(row['id']),
                        row['latin_name'],
                        row['common_name_en'],
                        row['common_name_es'],
                        int(row['days_to_first_harvest']),
                        int(row['harvest_interval_days']),
                        float(row['yield_per_harvest_kg']),
                        float(row['plant_spacing_cm2']),
                        row['species_type'],
                        float(row['max_height']),
                        int(row['growth_days']),
                        int(row['productive_time']),
                        row['yield_estimate'],
                        row['altitude_range'],
                        bool(int(row['frost_tolerant'])),
                        bool(int(row['shade_tolerant'])),
                        int(row['companion_level']),
                        row['companion_plants'],
                        bool(int(row['needs_nursery'])),
                        row['maintenance_requirements'],
                        row['additional_functions']
                    ))
            
            conn.commit()
        
        print(f"✅ Created enhanced species database: {db_path}")
        
        # Verify
        with sqlite3.connect(db_path) as conn:
            count = conn.execute("SELECT COUNT(*) FROM species").fetchone()[0]
            print(f"📊 Database contains {count} plants from CSV")
                    
        return True
        
    except Exception as e:
        print(f"❌ Error creating enhanced species database: {e}")
        return False

def create_farmer_database_template(self) -> None:
    """Create farmer database with denormalized plant data"""
    try:
        with sqlite3.connect(self.farmer_db_path) as conn:
            # Create farmer_plants table with ESSENTIAL SPECIES DATA
            conn.execute("""
                CREATE TABLE farmer_plants (
                    farmer_plant_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    species_id INTEGER NOT NULL,
                    common_name_en TEXT NOT NULL,
                    common_name_es TEXT NOT NULL,
                    days_to_first_harvest INTEGER,
                    harvest_interval_days INTEGER,
                    yield_per_harvest_kg REAL,
                    plant_spacing_cm2 REAL,
                    species_type TEXT,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create plant_groups table with proper IDs
            conn.execute("""
                CREATE TABLE plant_groups (
                    group_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_name TEXT UNIQUE NOT NULL,
                    description TEXT,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create junction table for many-to-many relationships
            conn.execute("""
                CREATE TABLE plant_group_assignments (
                    farmer_plant_id INTEGER NOT NULL,
                    group_id INTEGER NOT NULL,
                    assigned_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (farmer_plant_id, group_id),
                    FOREIGN KEY (farmer_plant_id) REFERENCES farmer_plants(farmer_plant_id),
                    FOREIGN KEY (group_id) REFERENCES plant_groups(group_id)
                )
            """)
            
            # Insert default groups with explicit IDs
            default_groups = [
                (1, "companion_vegetables", "Companion vegetable group"),
                (2, "herb_circle", "Medicinal and culinary herbs"),
                (3, "root_crops", "Root vegetables and tubers"),
                (4, "leafy_greens", "Salads and cooking greens")
            ]
            
            conn.executemany(
                "INSERT INTO plant_groups (group_id, group_name, description) VALUES (?, ?, ?)",
                default_groups
            )
            
            conn.commit()
        
        print(f"✅ Created farmer database template with proper group relationships: {db_path}")
        return True
        
    except sqlite3.Error as e:
        print(f"❌ Error creating farmer database template: {e}")
        return False

def main():
    print("🌱 ENHANCED DATABASE SETUP - Proper Group Relationships")
    print("=" * 60)
    print("🔄 Creating fresh databases with many-to-many group design")
    print("=" * 60)
    
    if create_enhanced_species_database():
        create_farmer_database_template()
    
    print("\n🎉 Setup complete! Ready for integer-based group management")
    print("\n⚠️  BREAKING CHANGES:")
    print("   • All group operations now use integer IDs")
    print("   • UI layer needs significant refactoring") 
    print("   • PlantLibrary group API completely changed")

if __name__ == "__main__":
    main()