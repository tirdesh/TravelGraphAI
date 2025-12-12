#!/usr/bin/env python3
"""
Enrich specific nodes: Museum of Science and Symphony Hall
"""
import sys
from pathlib import Path

# Add travel_app to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir / "travel_app"))

from neo4j import GraphDatabase
from travel_app.config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE


class SpecificNodeEnricher:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        
    def enrich_museum_of_science(self, dry_run=True):
        """Enrich Museum of Science node"""
        print("\n" + "="*80)
        print("ENRICHING: Museum of Science")
        print("="*80)
        
        # Data from data_gen.txt
        enrichment_data = {
            'full_name': 'Museum of Science, Boston',
            'description': 'Large science museum with interactive exhibits, planetarium, and IMAX theater.',
            'website': 'https://www.mos.org',
            'openingHours': '09:00-17:00',
            'estimatedVisitDuration': 'PT3H',
            'sameAs': 'https://en.wikipedia.org/wiki/Museum_of_Science_(Boston)',
            'coordinates': {'lat': 42.367, 'lon': -71.071}
        }
        
        with self.driver.session(database=NEO4J_DATABASE) as session:
            # Find the node by website first (most reliable)
            query = """
                MATCH (e:Entity)
                WHERE e.website IS NOT NULL AND e.website CONTAINS 'mos.org'
                RETURN e.id as id, e.name as name, e.latitude as lat, e.longitude as lon,
                       e.description as description, e.website as website,
                       e.openingHours as openingHours, e.estimatedVisitDuration as estimatedVisitDuration,
                       e.sameAs as sameAs, labels(e) as labels
                LIMIT 5
            """
            
            result = session.run(query)
            node = None
            for record in result:
                # Check if name matches
                name = record['name']
                if isinstance(name, list):
                    name = name[0] if name else ''
                if 'Museum of Science' in str(name):
                    node = dict(record)
                    break
            
            if not node:
                print("⚠️  Node not found with mos.org website, trying name search...")
                query2 = """
                    MATCH (e:Entity)
                    WHERE e.name IS NOT NULL AND e.latitude IS NOT NULL
                    RETURN e.id as id, e.name as name, e.latitude as lat, e.longitude as lon,
                           e.description as description, e.website as website,
                           e.openingHours as openingHours, e.estimatedVisitDuration as estimatedVisitDuration,
                           e.sameAs as sameAs, labels(e) as labels
                    LIMIT 100
                """
                result2 = session.run(query2)
                for record in result2:
                    name = record['name']
                    if isinstance(name, list):
                        name = name[0] if name else ''
                    if str(name) == 'Museum of Science':
                        node = dict(record)
                        break
            
            if not node:
                print("❌ Museum of Science node not found!")
                return False
            
            # Handle array properties
            node_name = node['name']
            if isinstance(node_name, list):
                node_name = node_name[0] if node_name else 'Museum of Science'
            
            node_id = node['id']
            print(f"Found node: {node_name} (ID: {node_id})")
            print(f"Current properties:")
            print(f"  Description: {node.get('description', 'None')}")
            print(f"  Website: {node.get('website', 'None')}")
            print(f"  Opening Hours: {node.get('openingHours', 'None')}")
            print(f"  Visit Duration: {node.get('estimatedVisitDuration', 'None')}")
            print(f"  SameAs: {node.get('sameAs', 'None')}")
            
            # Build update query
            updates = []
            if not node.get('description'):
                updates.append("e.description = $description")
            if not node.get('website') or 'mos.org' not in str(node.get('website', '')).lower():
                updates.append("e.website = $website")
            if not node.get('openingHours'):
                updates.append("e.openingHours = $openingHours")
            if not node.get('estimatedVisitDuration'):
                updates.append("e.estimatedVisitDuration = $estimatedVisitDuration")
            if not node.get('sameAs'):
                updates.append("e.sameAs = $sameAs")
            
            # Optionally add full name as alternative name
            # We'll add it as a property if name doesn't already have it
            if 'Boston' not in str(node_name):
                updates.append("e.altName = $full_name")
            
            if updates:
                print(f"\nProperties to add/update:")
                for update in updates:
                    prop = update.split('=')[0].strip().replace('e.', '')
                    print(f"  - {prop}")
                
                if not dry_run:
                    query = f"""
                        MATCH (e:Entity {{id: $node_id}})
                        SET {', '.join(updates)}
                        RETURN e.name as name, e.description as description, e.website as website
                    """
                    params = {
                        'node_id': node_id,
                        'description': enrichment_data['description'],
                        'website': enrichment_data['website'],
                        'openingHours': enrichment_data['openingHours'],
                        'estimatedVisitDuration': enrichment_data['estimatedVisitDuration'],
                        'sameAs': enrichment_data['sameAs'],
                        'full_name': enrichment_data['full_name']
                    }
                    session.run(query, **params)
                    print(f"\n✅ Successfully enriched Museum of Science!")
                else:
                    print(f"\n⚠️  DRY RUN - Would update {len(updates)} properties")
            else:
                print("\n✅ All properties already exist, no update needed")
            
            return True
    
    def enrich_symphony_hall(self, dry_run=True):
        """Enrich Symphony Hall node"""
        print("\n" + "="*80)
        print("ENRICHING: Symphony Hall")
        print("="*80)
        
        # Data from data_gen.txt
        enrichment_data = {
            'full_name': 'Boston Symphony Hall',
            'description': 'Concert hall home to the Boston Symphony Orchestra and Boston Pops.',
            'website': 'https://www.bso.org',
            'openingHours': '10:00-22:30',
            'estimatedVisitDuration': 'PT3H',
            'sameAs': 'https://en.wikipedia.org/wiki/Symphony_Hall,_Boston',
            'coordinates': {'lat': 42.343, 'lon': -71.085}
        }
        
        with self.driver.session(database=NEO4J_DATABASE) as session:
            # Try by known node ID first (from analysis)
            query_by_id = """
                MATCH (e:Entity {id: 'way_29560864'})
                RETURN e.id as id, e.name as name, e.latitude as lat, e.longitude as lon,
                       e.description as description, e.website as website,
                       e.openingHours as openingHours, e.estimatedVisitDuration as estimatedVisitDuration,
                       e.sameAs as sameAs, labels(e) as labels
            """
            result = session.run(query_by_id)
            node = None
            record = result.single()
            if record:
                node = dict(record)
            
            if not node:
                # Try by coordinates (very close to known location)
                query_by_coords = """
                    MATCH (e:Entity)
                    WHERE e.latitude >= 42.34 AND e.latitude <= 42.35
                      AND e.longitude >= -71.09 AND e.longitude <= -71.08
                    RETURN e.id as id, e.name as name, e.latitude as lat, e.longitude as lon,
                           e.description as description, e.website as website,
                           e.openingHours as openingHours, e.estimatedVisitDuration as estimatedVisitDuration,
                           e.sameAs as sameAs, labels(e) as labels
                    LIMIT 20
                """
                result2 = session.run(query_by_coords)
                for record in result2:
                    name = record['name']
                    if isinstance(name, list):
                        name = name[0] if name else ''
                    if 'Symphony' in str(name) or 'Hall' in str(name):
                        node = dict(record)
                        break
            
            if not node:
                print("❌ Symphony Hall node not found!")
                return False
            
            # Handle array properties
            node_name = node['name']
            if isinstance(node_name, list):
                node_name = node_name[0] if node_name else 'Symphony Hall'
            
            node_id = node['id']
            print(f"Found node: {node_name} (ID: {node_id})")
            print(f"Current properties:")
            print(f"  Description: {node.get('description', 'None')}")
            print(f"  Website: {node.get('website', 'None')}")
            print(f"  Opening Hours: {node.get('openingHours', 'None')}")
            print(f"  Visit Duration: {node.get('estimatedVisitDuration', 'None')}")
            print(f"  SameAs: {node.get('sameAs', 'None')}")
            
            # Build update query
            updates = []
            if not node.get('description'):
                updates.append("e.description = $description")
            if not node.get('website') or 'bso.org' not in str(node.get('website', '')).lower():
                updates.append("e.website = $website")
            if not node.get('openingHours'):
                updates.append("e.openingHours = $openingHours")
            if not node.get('estimatedVisitDuration'):
                updates.append("e.estimatedVisitDuration = $estimatedVisitDuration")
            if not node.get('sameAs'):
                updates.append("e.sameAs = $sameAs")
            
            # Add full name as alternative if needed
            if 'Boston' not in str(node_name):
                updates.append("e.altName = $full_name")
            
            if updates:
                print(f"\nProperties to add/update:")
                for update in updates:
                    prop = update.split('=')[0].strip().replace('e.', '')
                    print(f"  - {prop}")
                
                if not dry_run:
                    query = f"""
                        MATCH (e:Entity {{id: $node_id}})
                        SET {', '.join(updates)}
                        RETURN e.name as name, e.description as description, e.website as website
                    """
                    params = {
                        'node_id': node_id,
                        'description': enrichment_data['description'],
                        'website': enrichment_data['website'],
                        'openingHours': enrichment_data['openingHours'],
                        'estimatedVisitDuration': enrichment_data['estimatedVisitDuration'],
                        'sameAs': enrichment_data['sameAs'],
                        'full_name': enrichment_data['full_name']
                    }
                    session.run(query, **params)
                    print(f"\n✅ Successfully enriched Symphony Hall!")
                else:
                    print(f"\n⚠️  DRY RUN - Would update {len(updates)} properties")
            else:
                print("\n✅ All properties already exist, no update needed")
            
            return True
    
    def close(self):
        if self.driver:
            self.driver.close()


def main():
    import sys
    
    enricher = SpecificNodeEnricher()
    
    try:
        dry_run = '--apply' not in sys.argv
        
        if dry_run:
            print("\n⚠️  DRY RUN MODE - No changes will be made")
            print("Run with --apply to make changes\n")
        
        # Enrich both nodes
        success1 = enricher.enrich_museum_of_science(dry_run=dry_run)
        success2 = enricher.enrich_symphony_hall(dry_run=dry_run)
        
        print("\n" + "="*80)
        print("SUMMARY")
        print("="*80)
        print(f"Museum of Science: {'✅ Enriched' if success1 else '❌ Failed'}")
        print(f"Symphony Hall: {'✅ Enriched' if success2 else '❌ Failed'}")
        
    finally:
        enricher.close()


if __name__ == "__main__":
    main()
