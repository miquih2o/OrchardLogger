#!/usr/bin/env python3
"""
SpeciesCollector - Robust data ingestion for agricultural species
Integrated into huertimulator package
"""

import sqlite3
import pandas as pd
import json
import os
import re
from pathlib import Path
from typing import Dict, List, Any, Optional

# Import from same package
from .data_mappers.csv_mapper import CSVMapper
from .data_mappers.json_mapper import JSONMapper
from .data_mappers.excel_mapper import ExcelMapper
from .validation_rules import SpeciesValidator

class SpeciesCollector:
    def __init__(self, species_db_path: str = "data/species.db"):
        self.species_db_path = species_db_path
        self.ensure_schema_compatibility()
    
    def ensure_schema_compatibility(self):
        """Ensure database schema supports all required fields"""
        required_fields = [
            # Core identification
            ("latin_name", "TEXT NOT NULL"),
            ("common_name_en", "TEXT NOT NULL"), 
            ("common_name_es", "TEXT NOT NULL"),
            
            # Temporal core fields (for calculations)
            ("days_to_first_harvest", "INTEGER"),
            ("harvest_interval_days", "INTEGER"),
            ("yield_per_harvest_kg", "REAL"),
            ("plant_spacing_cm2", "REAL"),
            ("harvest_duration_days", "INTEGER"),
            
            # Enhanced fields
            ("species_type", "TEXT"),
            ("spacing", "TEXT"),
            ("max_height", "REAL"),
            ("growth_days", "INTEGER"),
            ("productive_time", "INTEGER"),
            ("yield_estimate", "TEXT"),
            ("altitude_range", "TEXT"),
            ("frost_tolerant", "BOOLEAN"),
            ("shade_tolerant", "BOOLEAN"),
            ("companion_level", "INTEGER"),
            ("companion_plants", "TEXT"),
            ("needs_nursery", "BOOLEAN"),
            ("maintenance_requirements", "TEXT"),
            ("additional_functions", "TEXT")
        ]
        
        Path("data").mkdir(exist_ok=True)
        
        try:
            with sqlite3.connect(self.species_db_path) as conn:
                # Check existing columns
                existing_columns = conn.execute(
                    "PRAGMA table_info(species)"
                ).fetchall()
                existing_names = [col[1] for col in existing_columns]
                
                # Add missing columns
                for field_name, field_type in required_fields:
                    if field_name not in existing_names:
                        conn.execute(f"ALTER TABLE species ADD COLUMN {field_name} {field_type}")
                        print(f"✅ Added missing column: {field_name}")
                
                conn.commit()
                
        except sqlite3.Error as e:
            print(f"❌ Schema compatibility error: {e}")
    
    def import_from_csv(self, csv_path: str, mapping: Dict[str, str]) -> Dict[str, Any]:
        """Import species data from CSV with field mapping"""
        if not os.path.exists(csv_path):
            return {"error": f"CSV file not found: {csv_path}"}
        
        try:
            df = pd.read_csv(csv_path)
            results = {
                "total_rows": len(df),
                "imported": 0,
                "updated": 0,
                "errors": [],
                "duplicates": 0
            }
            
            with sqlite3.connect(self.species_db_path) as conn:
                for index, row in df.iterrows():
                    try:
                        species_data = self._map_row_to_species(row, mapping)
                        validation = SpeciesValidator.validate_all(species_data)
                        
                        if validation["is_valid"]:
                            success = self._insert_or_update_species(conn, species_data)
                            if success == "inserted":
                                results["imported"] += 1
                            elif success == "updated":
                                results["updated"] += 1
                            elif success == "duplicate":
                                results["duplicates"] += 1
                            
                            # Add warnings if any
                            results["errors"].extend(validation["warnings"])
                        else:
                            results["errors"].append(f"Row {index}: Validation failed - {', '.join(validation['errors'])}")
                    except Exception as e:
                        results["errors"].append(f"Row {index}: {str(e)}")
            
            return results
            
        except Exception as e:
            return {"error": f"CSV import failed: {str(e)}"}
    
    def import_from_json(self, json_path: str) -> Dict[str, Any]:
        """Import species data from JSON file"""
        if not os.path.exists(json_path):
            return {"error": f"JSON file not found: {json_path}"}
        
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            results = {
                "total_items": len(data),
                "imported": 0,
                "updated": 0,
                "errors": [],
                "duplicates": 0
            }
            
            with sqlite3.connect(self.species_db_path) as conn:
                for item in data:
                    try:
                        species_data = self._map_json_to_species(item)
                        validation = SpeciesValidator.validate_all(species_data)
                        
                        if validation["is_valid"]:
                            success = self._insert_or_update_species(conn, species_data)
                            if success == "inserted":
                                results["imported"] += 1
                            elif success == "updated":
                                results["updated"] += 1
                            elif success == "duplicate":
                                results["duplicates"] += 1
                            
                            results["errors"].extend(validation["warnings"])
                        else:
                            results["errors"].append(f"Item validation failed: {species_data.get('latin_name', 'Unknown')} - {', '.join(validation['errors'])}")
                    except Exception as e:
                        results["errors"].append(f"Item error: {str(e)}")
            
            return results
            
        except Exception as e:
            return {"error": f"JSON import failed: {str(e)}"}
    
    def manual_entry(self, species_data: Dict[str, Any]) -> Dict[str, Any]:
        """Manual species entry with validation"""
        try:
            validation = SpeciesValidator.validate_all(species_data)
            
            if validation["is_valid"]:
                with sqlite3.connect(self.species_db_path) as conn:
                    success = self._insert_or_update_species(conn, species_data)
                    
                    result = {
                        "status": "success", 
                        "action": success, 
                        "latin_name": species_data["latin_name"],
                        "warnings": validation["warnings"]
                    }
                    
                    if success == "inserted":
                        result["message"] = "Species added successfully"
                    elif success == "updated":
                        result["message"] = "Species updated successfully"
                    else:
                        result["status"] = "duplicate"
                        result["message"] = "Species already exists"
                    
                    return result
            else:
                return {
                    "status": "error", 
                    "message": "Data validation failed", 
                    "errors": validation["errors"]
                }
                
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def _map_row_to_species(self, row: pd.Series, mapping: Dict[str, str]) -> Dict[str, Any]:
        """Map CSV row to species schema"""
        species_data = {}
        
        for field, source in mapping.items():
            if source in row and pd.notna(row[source]):
                species_data[field] = row[source]
        
        return self._apply_data_transformations(species_data)
    
    def _map_json_to_species(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Map JSON item to species schema"""
        return CSVMapper.map_generic_json([item])[0] if item else {}
    
    def _apply_data_transformations(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Apply data cleaning and transformations"""
        transformed = data.copy()
        
        # Ensure latin_name is properly formatted
        if 'latin_name' in transformed:
            transformed['latin_name'] = transformed['latin_name'].strip()
        
        # Convert string booleans to actual booleans
        bool_fields = ['frost_tolerant', 'shade_tolerant', 'needs_nursery']
        for field in bool_fields:
            if field in transformed:
                if isinstance(transformed[field], str):
                    transformed[field] = transformed[field].lower() in ('true', 'yes', '1', 'y')
        
        # Ensure numeric fields are properly typed
        numeric_fields = [
            'days_to_first_harvest', 'harvest_interval_days', 'yield_per_harvest_kg',
            'plant_spacing_cm2', 'harvest_duration_days', 'max_height', 'growth_days',
            'productive_time', 'companion_level'
        ]
        
        for field in numeric_fields:
            if field in transformed and transformed[field] is not None:
                try:
                    transformed[field] = float(transformed[field])
                    if field in ['days_to_first_harvest', 'harvest_interval_days', 
                               'harvest_duration_days', 'growth_days', 'productive_time',
                               'companion_level']:
                        transformed[field] = int(transformed[field])
                except (ValueError, TypeError):
                    transformed[field] = None
        
        return transformed
    
    def _insert_or_update_species(self, conn: sqlite3.Connection, data: Dict[str, Any]) -> str:
        """Insert or update species record, return action taken"""
        latin_name = data['latin_name']
        
        # Check if species exists
        existing = conn.execute(
            "SELECT id FROM species WHERE latin_name = ?", (latin_name,)
        ).fetchone()
        
        if existing:
            # Update existing record
            set_clause = ", ".join([f"{key} = ?" for key in data.keys()])
            values = list(data.values()) + [latin_name]
            
            conn.execute(
                f"UPDATE species SET {set_clause} WHERE latin_name = ?",
                values
            )
            return "updated"
        else:
            # Insert new record
            columns = ", ".join(data.keys())
            placeholders = ", ".join(["?"] * len(data))
            
            conn.execute(
                f"INSERT INTO species ({columns}) VALUES ({placeholders})",
                list(data.values())
            )
            return "inserted"
    
    def export_species_template(self, output_path: str = "species_template.csv"):
        """Export CSV template for data entry"""
        template_fields = [
            'latin_name', 'common_name_en', 'common_name_es',
            'days_to_first_harvest', 'harvest_interval_days', 
            'yield_per_harvest_kg', 'plant_spacing_cm2', 'harvest_duration_days',
            'species_type', 'max_height', 'growth_days', 'productive_time',
            'yield_estimate', 'altitude_range', 'frost_tolerant', 'shade_tolerant',
            'companion_level', 'companion_plants', 'needs_nursery',
            'maintenance_requirements', 'additional_functions'
        ]
        
        df = pd.DataFrame(columns=template_fields)
        df.to_csv(output_path, index=False)
        return output_path
    
    def get_import_statistics(self) -> Dict[str, Any]:
        """Get statistics about current species database"""
        try:
            with sqlite3.connect(self.species_db_path) as conn:
                total_species = conn.execute("SELECT COUNT(*) FROM species").fetchone()[0]
                
                # Count species with temporal data
                temporal_count = conn.execute("""
                    SELECT COUNT(*) FROM species 
                    WHERE days_to_first_harvest IS NOT NULL 
                    AND harvest_interval_days IS NOT NULL
                    AND yield_per_harvest_kg IS NOT NULL
                """).fetchone()[0]
                
                # Species types distribution
                types = conn.execute("""
                    SELECT species_type, COUNT(*) 
                    FROM species 
                    WHERE species_type IS NOT NULL
                    GROUP BY species_type
                """).fetchall()
                
                return {
                    "total_species": total_species,
                    "with_temporal_data": temporal_count,
                    "species_types": dict(types),
                    "temporal_coverage": f"{(temporal_count/total_species*100):.1f}%" if total_species > 0 else "0%"
                }
                
        except sqlite3.Error as e:
            return {"error": str(e)}


def interactive_species_collector():
    """Interactive command-line interface for SpeciesCollector"""
    collector = SpeciesCollector()
    
    print("🌱 SPECIES COLLECTOR - Data Ingestion System")
    print("=" * 50)
    
    while True:
        print(f"\nCurrent database: {collector.get_import_statistics()}")
        print("\n1. Import from CSV")
        print("2. Import from JSON") 
        print("3. Manual entry")
        print("4. Export template CSV")
        print("5. View current species")
        print("6. Exit")
        
        choice = input("\nChoose option (1-6): ").strip()
        
        if choice == "1":
            csv_path = input("CSV file path: ").strip()
            if not csv_path:
                continue
                
            print("Available fields: latin_name, common_name_en, common_name_es, days_to_first_harvest, harvest_interval_days, yield_per_harvest_kg, plant_spacing_cm2, etc.")
            mapping_input = input("Field mapping (format: target_field=source_field, ...): ").strip()
            
            if mapping_input:
                mapping = {}
                for pair in mapping_input.split(','):
                    if '=' in pair:
                        target, source = pair.split('=')
                        mapping[target.strip()] = source.strip()
                
                result = collector.import_from_csv(csv_path, mapping)
                print(f"📊 Import result: {result}")
        
        elif choice == "2":
            json_path = input("JSON file path: ").strip()
            if json_path:
                result = collector.import_from_json(json_path)
                print(f"📊 Import result: {result}")
        
        elif choice == "3":
            print("\n📝 Manual Species Entry")
            species_data = {}
            species_data['latin_name'] = input("Latin name: ").strip()
            species_data['common_name_en'] = input("English common name: ").strip()
            species_data['common_name_es'] = input("Spanish common name: ").strip()
            
            # Temporal fields
            days = input("Days to first harvest (optional): ").strip()
            if days:
                species_data['days_to_first_harvest'] = int(days)
            
            interval = input("Harvest interval days (optional): ").strip()
            if interval:
                species_data['harvest_interval_days'] = int(interval)
            
            yield_kg = input("Yield per harvest kg (optional): ").strip()
            if yield_kg:
                species_data['yield_per_harvest_kg'] = float(yield_kg)
            
            spacing = input("Plant spacing cm² (optional): ").strip()
            if spacing:
                species_data['plant_spacing_cm2'] = float(spacing)
            
            result = collector.manual_entry(species_data)
            print(f"📊 Manual entry result: {result}")
        
        elif choice == "4":
            template_path = collector.export_species_template()
            print(f"✅ Template exported: {template_path}")
        
        elif choice == "5":
            stats = collector.get_import_statistics()
            print(f"📊 Database statistics: {stats}")
            
            with sqlite3.connect(collector.species_db_path) as conn:
                species = conn.execute(
                    "SELECT id, latin_name, common_name_en FROM species ORDER BY id"
                ).fetchall()
                
                print(f"\n📋 Current species ({len(species)} total):")
                for species_id, latin, english in species[:20]:  # Show first 20
                    print(f"  {species_id}: {english} ({latin})")
                
                if len(species) > 20:
                    print(f"  ... and {len(species) - 20} more")
        
        elif choice == "6":
            print("👋 Exiting SpeciesCollector")
            break
        
        else:
            print("❌ Invalid choice")


if __name__ == "__main__":
    interactive_species_collector()
