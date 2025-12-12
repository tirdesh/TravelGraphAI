#!/usr/bin/env python3
"""
Populate missing coordinates for City nodes
Uses Nominatim/OpenStreetMap geocoding to find coordinates
"""
import sys
import os
import time
from pathlib import Path
from typing import Optional, Dict, Tuple

# Add travel_app to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir / "travel_app"))

from neo4j import GraphDatabase
from travel_app.config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE


class CityCoordinatePopulator:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        
    def check_cities_without_coordinates(self):
        """Check which cities are missing coordinates"""
        with self.driver.session(database=NEO4J_DATABASE) as session:
            result = session.run("""
                MATCH (c:City)
                RETURN 
                    count(c) as total_cities,
                    sum(CASE WHEN c.latitude IS NOT NULL AND c.longitude IS NOT NULL THEN 1 ELSE 0 END) as with_coords,
                    sum(CASE WHEN c.latitude IS NULL OR c.longitude IS NULL THEN 1 ELSE 0 END) as without_coords
            """)
            stats = result.single()
            
            print("\n" + "="*80)
            print("CITY COORDINATES STATE")
            print("="*80)
            print(f"Total cities: {stats['total_cities']:,}")
            print(f"Cities with coordinates: {stats['with_coords']:,}")
            print(f"Cities without coordinates: {stats['without_coords']:,}")
            
            # Show cities without coordinates
            result2 = session.run("""
                MATCH (c:City)
                WHERE c.latitude IS NULL OR c.longitude IS NULL
                RETURN c.name as name, c.state as state, c.country as country
                ORDER BY c.name
                LIMIT 20
            """)
            
            print("\nSample cities without coordinates:")
            cities = []
            for record in result2:
                city_info = {
                    'name': record['name'],
                    'state': record.get('state'),
                    'country': record.get('country', 'Us')
                }
                cities.append(city_info)
                print(f"  - {city_info['name']}, {city_info['state'] or 'N/A'}, {city_info['country']}")
            
            return stats, cities
    
    def geocode_city(self, city_name: str, state: Optional[str] = None, country: str = "US") -> Optional[Tuple[float, float]]:
        """
        Geocode a city name to get coordinates using Nominatim
        Rate limited: 1 request per second
        """
        try:
            import requests
        except ImportError:
            print("    ⚠️  Error: requests module not installed. Install with: pip install requests")
            return None
        
        # Build search query
        if state:
            query = f"{city_name}, {state}, {country}"
        else:
            query = f"{city_name}, {country}"
        
        url = "https://nominatim.openstreetmap.org/search"
        params = {
            "q": query,
            "format": "json",
            "addressdetails": 1,
            "limit": 1
        }
        headers = {
            "User-Agent": "WorldKG-Enrichment-Script/1.0"  # Required by Nominatim
        }
        
        try:
            time.sleep(1)  # Rate limiting: Nominatim requires 1 request per second
            response = requests.get(url, params=params, headers=headers, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            if data and len(data) > 0:
                lat = float(data[0]['lat'])
                lon = float(data[0]['lon'])
                return (lat, lon)
            
        except Exception as e:
            print(f"    ⚠️  Error geocoding {query}: {e}")
        
        return None
    
    def populate_coordinates(self, dry_run=True, limit=None):
        """
        Populate missing coordinates for cities
        
        Args:
            dry_run: If True, only show what would be updated
            limit: Maximum number of cities to process (None = all)
        """
        print("\n" + "="*80)
        print(f"POPULATING CITY COORDINATES {'(DRY RUN)' if dry_run else ''}")
        print("="*80)
        
        with self.driver.session(database=NEO4J_DATABASE) as session:
            # Get cities without coordinates
            query = """
                MATCH (c:City)
                WHERE c.latitude IS NULL OR c.longitude IS NULL
                RETURN c.id as city_id,
                       c.name as name,
                       c.state as state,
                       c.country as country
                ORDER BY c.name
            """
            
            if limit:
                query += f" LIMIT {limit}"
            
            result = session.run(query)
            cities = [dict(record) for record in result]
            
            if not cities:
                print("All cities already have coordinates!")
                return 0
            
            print(f"\nFound {len(cities)} cities to process")
            print("This will use Nominatim geocoding (1 request per second)")
            
            if dry_run:
                print("\nSample cities that would be geocoded:")
                for i, city in enumerate(cities[:10]):
                    print(f"  {i+1}. {city['name']}, {city.get('state', 'N/A')}")
                print(f"\n⚠️  DRY RUN: Would process {len(cities)} cities")
                print("Run with dry_run=False to apply changes")
                return len(cities)
            
            # Process cities
            updated = 0
            failed = 0
            
            for i, city in enumerate(cities):
                city_id = city['city_id']
                city_name = city['name']
                state = city.get('state')
                country = city.get('country', 'Us') or 'Us'
                
                print(f"\n[{i+1}/{len(cities)}] Processing: {city_name}, {state or 'N/A'}")
                
                # Geocode
                coords = self.geocode_city(city_name, state, country)
                
                if coords:
                    lat, lon = coords
                    
                    # Update city node
                    update_query = """
                        MATCH (c:City {id: $city_id})
                        SET c.latitude = $latitude,
                            c.longitude = $longitude
                        RETURN c.name as name, c.latitude as lat, c.longitude as lon
                    """
                    
                    session.run(update_query,
                              city_id=city_id,
                              latitude=lat,
                              longitude=lon)
                    
                    print(f"  ✅ Updated: {lat}, {lon}")
                    updated += 1
                else:
                    print(f"  ❌ Failed to geocode")
                    failed += 1
                
                # Progress update every 10 cities
                if (i + 1) % 10 == 0:
                    print(f"\nProgress: {i+1}/{len(cities)} processed, {updated} updated, {failed} failed")
            
            print("\n" + "="*80)
            print("COORDINATE POPULATION SUMMARY")
            print("="*80)
            print(f"Total processed: {len(cities)}")
            print(f"Successfully updated: {updated}")
            print(f"Failed: {failed}")
            
            return updated
    
    def verify_coordinates(self):
        """Verify coordinate population results"""
        with self.driver.session(database=NEO4J_DATABASE) as session:
            result = session.run("""
                MATCH (c:City)
                RETURN 
                    count(c) as total_cities,
                    sum(CASE WHEN c.latitude IS NOT NULL AND c.longitude IS NOT NULL THEN 1 ELSE 0 END) as with_coords
            """)
            stats = result.single()
            
            print("\n" + "="*80)
            print("VERIFICATION - After Population")
            print("="*80)
            print(f"Total cities: {stats['total_cities']:,}")
            print(f"Cities with coordinates: {stats['with_coords']:,}")
            print(f"Coverage: {(stats['with_coords'] / stats['total_cities'] * 100):.1f}%")
            
            # Show sample cities with coordinates
            result2 = session.run("""
                MATCH (c:City)
                WHERE c.latitude IS NOT NULL AND c.longitude IS NOT NULL
                RETURN c.name as name, c.state as state, c.latitude as lat, c.longitude as lon
                ORDER BY c.name
                LIMIT 10
            """)
            
            print("\nSample cities with coordinates:")
            for record in result2:
                print(f"  - {record['name']}, {record.get('state', 'N/A')}: ({record['lat']}, {record['lon']})")
    
    def close(self):
        if self.driver:
            self.driver.close()


def main():
    import sys
    
    populator = CityCoordinatePopulator()
    
    try:
        # Check current state
        stats, cities = populator.check_cities_without_coordinates()
        
        if stats['without_coords'] == 0:
            print("\n✅ All cities already have coordinates!")
            return
        
        # Check for non-interactive flag
        non_interactive = '--non-interactive' in sys.argv or '--yes' in sys.argv
        skip_dry_run = '--skip-dry-run' in sys.argv
        limit = None
        if '--limit' in sys.argv:
            idx = sys.argv.index('--limit')
            if idx + 1 < len(sys.argv):
                limit = int(sys.argv[idx + 1])
        
        if not skip_dry_run:
            # Run dry run first
            print("\n" + "="*80)
            print("STEP 1: Dry Run")
            print("="*80)
            preview_limit = limit if limit else 10
            count = populator.populate_coordinates(dry_run=True, limit=preview_limit)
        else:
            count = stats['without_coords']
        
        if count > 0:
            if non_interactive:
                # Non-interactive mode - process directly
                print("\n" + "="*80)
                print("STEP 2: Apply Changes (Non-Interactive Mode)")
                print("="*80)
                print("Note: This will use Nominatim API (rate limited to 1 req/sec)")
                if limit:
                    print(f"Processing {limit} cities...")
                    populator.populate_coordinates(dry_run=False, limit=limit)
                else:
                    print(f"Processing all {stats['without_coords']} remaining cities...")
                    estimated_minutes = stats['without_coords'] // 60
                    estimated_seconds = stats['without_coords'] % 60
                    print(f"This will take approximately {estimated_minutes} minutes {estimated_seconds} seconds")
                    populator.populate_coordinates(dry_run=False)
                populator.verify_coordinates()
            else:
                # Interactive mode
                print("\n" + "="*80)
                print("STEP 2: Apply Changes")
                print("="*80)
                print("Note: This will use Nominatim API (rate limited to 1 req/sec)")
                if limit:
                    print(f"Would process {limit} cities (~{limit} seconds)")
                else:
                    print(f"Would process {stats['without_coords']} cities (~{stats['without_coords']//60} minutes)")
                print("\nFor non-interactive mode, run with --non-interactive or --yes flag")
                print("Example: python3 populate_city_coordinates.py --non-interactive --limit 50")
                
                response = input(f"\nProcess cities? (yes/no): ").strip().lower()
                
                if response == 'yes':
                    populator.populate_coordinates(dry_run=False, limit=limit)
                    populator.verify_coordinates()
                else:
                    print("Coordinate population cancelled.")
    
    finally:
        populator.close()


if __name__ == "__main__":
    main()
