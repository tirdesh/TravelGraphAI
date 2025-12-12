#!/usr/bin/env python3
"""
Fix city name issues:
1. Fix "Rowely" to "Rowley"
2. Remove "Campus Dining Services/starbucks Coffee" city node
3. Fix "Green Harbor-cedar Crest" to "Cedar Crest"
"""
import sys
import os
from pathlib import Path

# Add travel_app to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir / "travel_app"))

from neo4j import GraphDatabase
from travel_app.config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE


class CityNameFixer:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        
    def check_nodes(self):
        """Check the nodes that need fixing"""
        with self.driver.session(database=NEO4J_DATABASE) as session:
            print("\n" + "="*80)
            print("CHECKING NODES TO FIX")
            print("="*80)
            
            # Check Rowely
            result = session.run("""
                MATCH (c:City {name: 'Rowely'})
                OPTIONAL MATCH (c)<-[r]-()
                RETURN c.id as id, c.name as name, c.state as state, 
                       c.country as country, count(r) as relationships
            """)
            rowely = result.single()
            if rowely:
                print(f"\n1. Rowely:")
                print(f"   ID: {rowely['id']}")
                print(f"   Name: {rowely['name']}")
                print(f"   State: {rowely.get('state')}")
                print(f"   Relationships: {rowely['relationships']}")
            
            # Check Campus Dining
            result2 = session.run("""
                MATCH (c:City)
                WHERE c.name CONTAINS 'Campus Dining' OR c.name CONTAINS 'starbucks'
                OPTIONAL MATCH (c)<-[r]-()
                RETURN c.id as id, c.name as name, c.state as state,
                       c.country as country, count(r) as relationships
            """)
            campus = result2.single()
            if campus:
                print(f"\n2. Campus Dining:")
                print(f"   ID: {campus['id']}")
                print(f"   Name: {campus['name']}")
                print(f"   State: {campus.get('state')}")
                print(f"   Relationships: {campus['relationships']}")
            
            # Check Green Harbor
            result3 = session.run("""
                MATCH (c:City)
                WHERE c.name CONTAINS 'Green Harbor' OR (c.name CONTAINS 'cedar' AND c.name CONTAINS 'Crest')
                OPTIONAL MATCH (c)<-[r]-()
                RETURN c.id as id, c.name as name, c.state as state,
                       c.country as country, count(r) as relationships
            """)
            green = result3.single()
            if green:
                print(f"\n3. Green Harbor-cedar Crest:")
                print(f"   ID: {green['id']}")
                print(f"   Name: {green['name']}")
                print(f"   State: {green.get('state')}")
                print(f"   Relationships: {green['relationships']}")
            
            # Check if Rowley already exists
            result4 = session.run("""
                MATCH (c:City {name: 'Rowley'})
                RETURN c.id as id, c.name as name, c.state as state
            """)
            rowley = result4.single()
            print(f"\n4. Rowley (target name) already exists:")
            if rowley:
                print(f"   ID: {rowley['id']}")
                print(f"   Name: {rowley['name']}")
            else:
                print("   Does not exist - will create new node")
            
            # Check if Cedar Crest already exists
            result5 = session.run("""
                MATCH (c:City {name: 'Cedar Crest'})
                RETURN c.id as id, c.name as name, c.state as state
            """)
            cedar = result5.single()
            print(f"\n5. Cedar Crest (target name) already exists:")
            if cedar:
                print(f"   ID: {cedar['id']}")
                print(f"   Name: {cedar['name']}")
            else:
                print("   Does not exist - will create/rename node")
            
            return rowely, campus, green, rowley, cedar
    
    def fix_rowely_to_rowley(self, rowely_data, rowley_exists, dry_run=True):
        """Fix Rowely to Rowley"""
        if not rowely_data:
            print("\n⚠️  Rowely node not found, skipping...")
            return False
        
        print("\n" + "="*80)
        print(f"FIX 1: Rowely → Rowley {'(DRY RUN)' if dry_run else ''}")
        print("="*80)
        
        with self.driver.session(database=NEO4J_DATABASE) as session:
            rowely_id = rowely_data['id']
            relationships = rowely_data['relationships']
            
            if relationships > 0:
                print(f"⚠️  Warning: Rowely has {relationships} relationships. They will be moved to Rowley.")
            
            if rowley_exists:
                # Rowley exists - merge relationships and delete Rowely
                print("Rowley already exists. Will merge relationships and delete Rowely node.")
                
                if not dry_run:
                    # Move relationships from Rowely to Rowley (only if entity doesn't already have relationship to Rowley)
                    result = session.run("""
                        MATCH (rowely:City {id: $rowely_id})<-[r:LOCATED_IN]-(e:Entity)
                        MATCH (rowley:City {name: 'Rowley'})
                        WHERE NOT (e)-[:LOCATED_IN]->(rowley)
                        MERGE (e)-[:LOCATED_IN]->(rowley)
                        DELETE r
                        RETURN count(r) as moved
                    """, rowely_id=rowely_id)
                    moved = result.single()['moved']
                    
                    # Delete any remaining relationships and the Rowely node
                    result = session.run("""
                        MATCH (rowely:City {id: $rowely_id})
                        DETACH DELETE rowely
                        RETURN count(rowely) as deleted
                    """, rowely_id=rowely_id)
                    
                    print(f"✅ Moved {moved} relationship(s) to Rowley and deleted Rowely node")
            else:
                # Rowley doesn't exist - just rename
                print("Rowley does not exist. Will rename Rowely to Rowley.")
                
                if not dry_run:
                    result = session.run("""
                        MATCH (c:City {id: $rowely_id})
                        SET c.name = 'Rowley'
                        RETURN c.name as new_name
                    """, rowely_id=rowely_id)
                    print(f"✅ Renamed Rowely to Rowley")
            
            # Geocode Rowley to get coordinates
            if not dry_run and not rowley_exists:
                print("Geocoding Rowley to get coordinates...")
                import requests
                import time
                url = "https://nominatim.openstreetmap.org/search"
                params = {"q": "Rowley, MA, US", "format": "json", "limit": 1}
                headers = {"User-Agent": "WorldKG-CityFixer/1.0"}
                try:
                    time.sleep(1)
                    response = requests.get(url, params=params, headers=headers, timeout=10)
                    data = response.json()
                    if data:
                        lat, lon = float(data[0]['lat']), float(data[0]['lon'])
                        result = session.run("""
                            MATCH (c:City {name: 'Rowley'})
                            SET c.latitude = $lat, c.longitude = $lon
                            RETURN c.name as name
                        """, lat=lat, lon=lon)
                        print(f"✅ Added coordinates: ({lat}, {lon})")
                except Exception as e:
                    print(f"⚠️  Failed to geocode: {e}")
            
            return True
    
    def remove_campus_dining(self, campus_data, dry_run=True):
        """Remove Campus Dining Services/starbucks Coffee city node"""
        if not campus_data:
            print("\n⚠️  Campus Dining node not found, skipping...")
            return False
        
        print("\n" + "="*80)
        print(f"FIX 2: Remove Campus Dining City Node {'(DRY RUN)' if dry_run else ''}")
        print("="*80)
        
        campus_id = campus_data['id']
        relationships = campus_data['relationships']
        
        print(f"Node: {campus_data['name']}")
        print(f"Relationships: {relationships}")
        
        if relationships > 0:
            print(f"⚠️  Warning: This node has {relationships} relationships.")
            print("They will be deleted. Consider reassigning entities to proper cities first.")
        
        if not dry_run:
            with self.driver.session(database=NEO4J_DATABASE) as session:
                # Delete all relationships and the node
                result = session.run("""
                    MATCH (c:City {id: $campus_id})
                    DETACH DELETE c
                    RETURN count(c) as deleted
                """, campus_id=campus_id)
                print(f"✅ Deleted Campus Dining city node and all relationships")
        
        return True
    
    def fix_green_harbor_to_cedar_crest(self, green_data, cedar_exists, dry_run=True):
        """Fix Green Harbor-cedar Crest to Cedar Crest"""
        if not green_data:
            print("\n⚠️  Green Harbor-cedar Crest node not found, skipping...")
            return False
        
        print("\n" + "="*80)
        print(f"FIX 3: Green Harbor-cedar Crest → Cedar Crest {'(DRY RUN)' if dry_run else ''}")
        print("="*80)
        
        with self.driver.session(database=NEO4J_DATABASE) as session:
            green_id = green_data['id']
            relationships = green_data['relationships']
            
            if relationships > 0:
                print(f"⚠️  Warning: Has {relationships} relationships. They will be moved to Cedar Crest.")
            
            if cedar_exists:
                # Cedar Crest exists - merge relationships and delete old node
                print("Cedar Crest already exists. Will merge relationships and delete old node.")
                
                if not dry_run:
                    # Move relationships to Cedar Crest (only if entity doesn't already have relationship)
                    result = session.run("""
                        MATCH (old:City {id: $green_id})<-[r:LOCATED_IN]-(e:Entity)
                        MATCH (cedar:City {name: 'Cedar Crest'})
                        WHERE NOT (e)-[:LOCATED_IN]->(cedar)
                        MERGE (e)-[:LOCATED_IN]->(cedar)
                        DELETE r
                        RETURN count(r) as moved
                    """, green_id=green_id)
                    moved = result.single()['moved']
                    
                    # Delete remaining relationships and old node
                    result = session.run("""
                        MATCH (old:City {id: $green_id})
                        DETACH DELETE old
                        RETURN count(old) as deleted
                    """, green_id=green_id)
                    print(f"✅ Moved {moved} relationship(s) to Cedar Crest and deleted old node")
            else:
                # Cedar Crest doesn't exist - rename
                print("Cedar Crest does not exist. Will rename to Cedar Crest.")
                
                if not dry_run:
                    result = session.run("""
                        MATCH (c:City {id: $green_id})
                        SET c.name = 'Cedar Crest'
                        RETURN c.name as new_name
                    """, green_id=green_id)
                    print(f"✅ Renamed to Cedar Crest")
                    
                    # Try to geocode
                    print("Geocoding Cedar Crest to get coordinates...")
                    import requests
                    import time
                    url = "https://nominatim.openstreetmap.org/search"
                    params = {"q": "Cedar Crest, MA, US", "format": "json", "limit": 1}
                    headers = {"User-Agent": "WorldKG-CityFixer/1.0"}
                    try:
                        time.sleep(1)
                        response = requests.get(url, params=params, headers=headers, timeout=10)
                        data = response.json()
                        if data:
                            lat, lon = float(data[0]['lat']), float(data[0]['lon'])
                            result = session.run("""
                                MATCH (c:City {name: 'Cedar Crest'})
                                SET c.latitude = $lat, c.longitude = $lon
                                RETURN c.name as name
                            """, lat=lat, lon=lon)
                            print(f"✅ Added coordinates: ({lat}, {lon})")
                    except Exception as e:
                        print(f"⚠️  Failed to geocode: {e}")
            
            return True
    
    def verify_fixes(self):
        """Verify all fixes"""
        with self.driver.session(database=NEO4J_DATABASE) as session:
            print("\n" + "="*80)
            print("VERIFICATION")
            print("="*80)
            
            # Check Rowely (should not exist)
            result = session.run("MATCH (c:City {name: 'Rowely'}) RETURN count(c) as count")
            rowely_count = result.single()['count']
            print(f"Rowely nodes remaining: {rowely_count} (should be 0)")
            
            # Check Rowley (should exist)
            result = session.run("MATCH (c:City {name: 'Rowley'}) RETURN c.name as name, c.latitude as lat, c.longitude as lon")
            rowley = result.single()
            if rowley:
                print(f"Rowley exists: ✅ (lat: {rowley.get('lat')}, lon: {rowley.get('lon')})")
            else:
                print("Rowley exists: ❌")
            
            # Check Campus Dining (should not exist)
            result = session.run("""
                MATCH (c:City)
                WHERE c.name CONTAINS 'Campus Dining' OR c.name CONTAINS 'starbucks'
                RETURN count(c) as count
            """)
            campus_count = result.single()['count']
            print(f"Campus Dining nodes remaining: {campus_count} (should be 0)")
            
            # Check Green Harbor (should not exist)
            result = session.run("""
                MATCH (c:City)
                WHERE c.name CONTAINS 'Green Harbor'
                RETURN count(c) as count
            """)
            green_count = result.single()['count']
            print(f"Green Harbor nodes remaining: {green_count} (should be 0)")
            
            # Check Cedar Crest (should exist)
            result = session.run("MATCH (c:City {name: 'Cedar Crest'}) RETURN c.name as name, c.latitude as lat, c.longitude as lon")
            cedar = result.single()
            if cedar:
                print(f"Cedar Crest exists: ✅ (lat: {cedar.get('lat')}, lon: {cedar.get('lon')})")
            else:
                print("Cedar Crest exists: ❌")
            
            # Final count of cities without coordinates
            result = session.run("""
                MATCH (c:City)
                WHERE c.latitude IS NULL OR c.longitude IS NULL
                RETURN count(c) as count
            """)
            without_coords = result.single()['count']
            print(f"\nCities without coordinates: {without_coords}")
    
    def close(self):
        if self.driver:
            self.driver.close()


def main():
    import sys
    
    fixer = CityNameFixer()
    
    try:
        # Check nodes
        rowely, campus, green, rowley, cedar = fixer.check_nodes()
        
        # Check for apply flag (defaults to dry-run for safety)
        dry_run = '--apply' not in sys.argv
        
        if dry_run:
            print("\n" + "="*80)
            print("DRY RUN MODE - No changes will be made")
            print("Run with --apply to make changes")
            print("="*80)
        
        # Apply fixes
        if rowely:
            fixer.fix_rowely_to_rowley(rowely, rowley is not None, dry_run=dry_run)
        
        if campus:
            fixer.remove_campus_dining(campus, dry_run=dry_run)
        
        if green:
            fixer.fix_green_harbor_to_cedar_crest(green, cedar is not None, dry_run=dry_run)
        
        if not dry_run:
            fixer.verify_fixes()
    
    finally:
        fixer.close()


if __name__ == "__main__":
    main()
