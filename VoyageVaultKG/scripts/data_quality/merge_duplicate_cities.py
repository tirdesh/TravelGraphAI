#!/usr/bin/env python3
"""
Merge duplicate city nodes in Neo4j
Keeps the node with more relationships and moves relationships from duplicates
"""
import sys
from pathlib import Path

script_dir = Path(__file__).parent
parent_dir = script_dir.parent
sys.path.insert(0, str(parent_dir))

from poi_relationship_extractor.utils.neo4j_utils import Neo4jConnection


def find_duplicate_cities(session):
    """Find duplicate city nodes (case-insensitive)"""
    query = """
    MATCH (city:City)
    WITH toLower(city.name) as name, toUpper(city.state) as state, 
         toUpper(city.country) as country, collect(city) as cities
    WHERE size(cities) > 1
    RETURN name, state, country, cities
    ORDER BY name, state
    """
    
    result = session.run(query)
    return list(result)


def get_relationship_count(session, city_id: str) -> int:
    """Get total relationship count for a city node"""
    query = """
    MATCH (city:City {id: $city_id})-[r]-(related)
    RETURN count(r) as rel_count
    """
    result = session.run(query, city_id=city_id)
    record = result.single()
    return record['rel_count'] if record else 0


def merge_city_duplicates(session, primary_id: str, secondary_id: str, city_name: str):
    """Merge secondary city node into primary"""
    print(f"  Merging {secondary_id} into {primary_id}...")
    
    # 1. Move all incoming LOCATED_IN relationships
    move_located_in = """
    MATCH (poi:Entity)-[r:LOCATED_IN]->(secondary:City {id: $secondary_id})
    MATCH (primary:City {id: $primary_id})
    MERGE (poi)-[:LOCATED_IN]->(primary)
    DELETE r
    RETURN count(r) as moved
    """
    
    result = session.run(move_located_in, primary_id=primary_id, secondary_id=secondary_id)
    record = result.single()
    moved_located = record['moved'] if record else 0
    print(f"    ✓ Moved {moved_located} LOCATED_IN relationships")
    
    # 2. Move all incoming SAME_AREA_AS relationships
    move_same_area = """
    MATCH (poi:Entity)-[r:SAME_AREA_AS]->(secondary:City {id: $secondary_id})
    MATCH (primary:City {id: $primary_id})
    MERGE (poi)-[:SAME_AREA_AS]->(primary)
    DELETE r
    RETURN count(r) as moved
    """
    
    result = session.run(move_same_area, primary_id=primary_id, secondary_id=secondary_id)
    record = result.single()
    moved_same_area = record['moved'] if record else 0
    if moved_same_area > 0:
        print(f"    ✓ Moved {moved_same_area} SAME_AREA_AS relationships")
    
    # 3. Move outgoing IN_STATE relationships (if any)
    move_in_state = """
    MATCH (secondary:City {id: $secondary_id})-[r:IN_STATE]->(state:State)
    MATCH (primary:City {id: $primary_id})
    MERGE (primary)-[:IN_STATE]->(state)
    DELETE r
    RETURN count(r) as moved
    """
    
    result = session.run(move_in_state, primary_id=primary_id, secondary_id=secondary_id)
    record = result.single()
    moved_in_state = record['moved'] if record else 0
    if moved_in_state > 0:
        print(f"    ✓ Moved {moved_in_state} IN_STATE relationships")
    
    # 4. Copy properties from secondary to primary (if primary is missing them)
    copy_properties = """
    MATCH (primary:City {id: $primary_id})
    MATCH (secondary:City {id: $secondary_id})
    SET primary.latitude = COALESCE(primary.latitude, secondary.latitude),
        primary.longitude = COALESCE(primary.longitude, secondary.longitude),
        primary.attractionCount = COALESCE(primary.attractionCount, secondary.attractionCount)
    RETURN primary
    """
    
    session.run(copy_properties, primary_id=primary_id, secondary_id=secondary_id)
    print(f"    ✓ Copied properties")
    
    # 5. Delete secondary node
    delete_secondary = """
    MATCH (secondary:City {id: $secondary_id})
    DETACH DELETE secondary
    RETURN count(secondary) as deleted
    """
    
    result = session.run(delete_secondary, secondary_id=secondary_id)
    record = result.single()
    deleted = record['deleted'] if record else 0
    print(f"    ✓ Deleted secondary node")
    
    return moved_located + moved_same_area + moved_in_state


def merge_all_duplicates(dry_run: bool = False):
    """Merge all duplicate city nodes"""
    print("=" * 80)
    print("MERGING DUPLICATE CITY NODES")
    print("=" * 80)
    print(f"Mode: {'DRY RUN' if dry_run else 'MERGE'}")
    print()
    
    with Neo4jConnection.get_session() as session:
        duplicates = find_duplicate_cities(session)
        
        if not duplicates:
            print("✅ No duplicate city nodes found!")
            return
        
        print(f"Found {len(duplicates)} duplicate city groups\n")
        
        total_merged = 0
        
        for record in duplicates:
            name = record['name']
            state = record['state']
            cities = record['cities']
            
            print(f"Processing: {name}, {state}")
            print("-" * 80)
            
            # Find city with most relationships (keep this one)
            city_rels = []
            for city in cities:
                city_id = city['id']
                rel_count = get_relationship_count(session, city_id)
                city_rels.append((city_id, rel_count, city))
            
            # Sort by relationship count (descending)
            city_rels.sort(key=lambda x: x[1], reverse=True)
            
            primary_id, primary_rels, primary_city = city_rels[0]
            print(f"  Primary node: {primary_id} ({primary_rels} relationships)")
            
            # Merge all others into primary
            for secondary_id, secondary_rels, secondary_city in city_rels[1:]:
                print(f"  Secondary node: {secondary_id} ({secondary_rels} relationships)")
                
                if dry_run:
                    print(f"    [DRY RUN] Would merge {secondary_id} into {primary_id}")
                    total_merged += 1
                else:
                    moved = merge_city_duplicates(session, primary_id, secondary_id, name)
                    total_merged += 1
                    print(f"    ✅ Merged successfully ({moved} relationships moved)")
            
            print()
        
        print("=" * 80)
        if dry_run:
            print(f"DRY RUN: Would merge {total_merged} duplicate city nodes")
            print("Run without --dry-run to perform the merge")
        else:
            print(f"✅ Merged {total_merged} duplicate city nodes")
            print("\nVerifying no duplicates remain...")
            
            # Verify
            remaining = find_duplicate_cities(session)
            if not remaining:
                print("✅ Verification: No duplicate city nodes remain!")
            else:
                print(f"⚠️  Warning: {len(remaining)} duplicate groups still exist")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Merge duplicate city nodes in Neo4j')
    parser.add_argument('--dry-run', action='store_true',
                       help='Dry run - show what would be merged without actually merging')
    
    args = parser.parse_args()
    
    merge_all_duplicates(dry_run=args.dry_run)


if __name__ == '__main__':
    main()

