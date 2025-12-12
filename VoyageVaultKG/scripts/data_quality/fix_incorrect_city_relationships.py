#!/usr/bin/env python3
"""
Fix incorrect LOCATED_IN relationships where POI's city property doesn't match
the city node it's connected to.

Example: Skaket Beach has city="Orleans" but is connected to Eastham city node.
"""
import sys
import os
from neo4j import GraphDatabase
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../'))
from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE


def find_incorrect_city_relationships(session):
    """Find POIs with LOCATED_IN relationships that don't match their city property"""
    
    query = """
    MATCH (poi:Entity)-[r:LOCATED_IN]->(city:City)
    WHERE poi.city IS NOT NULL OR poi.addrCity IS NOT NULL
    RETURN poi.id as poi_id,
           poi.name as poi_name,
           poi.city as poi_city,
           poi.addrCity as poi_addrCity,
           city.name as city_name,
           city.id as city_id
    """
    
    result = session.run(query)
    incorrect = []
    
    for record in result:
        poi_city = (record['poi_city'] or '').strip().lower()
        poi_addr_city = (record['poi_addrCity'] or '').strip().lower()
        city_name = (record['city_name'] or '').strip().lower()
        
        # Check if POI's city matches the city node
        poi_actual_city = poi_city or poi_addr_city
        
        if poi_actual_city and poi_actual_city != city_name:
            incorrect.append({
                'poi_id': record['poi_id'],
                'poi_name': record['poi_name'],
                'poi_city': poi_city or poi_addr_city,
                'city_name': city_name,
                'city_id': record['city_id']
            })
    
    return incorrect


def get_all_city_nodes(session):
    """Get all city nodes for better matching"""
    query = """
    MATCH (city:City)
    RETURN city.id as id, city.name as name, city.state as state
    ORDER BY city.name
    """
    result = session.run(query)
    cities = {}
    for record in result:
        city_name = (record['name'] or '').strip().lower()
        cities[city_name] = {
            'id': record['id'],
            'name': record['name'],
            'state': record['state']
        }
    return cities


def find_correct_city_node(session, city_name, state='Ma', all_cities=None):
    """Find the correct city node for a given city name (case-insensitive with fuzzy matching)"""
    if not city_name:
        return None, None
    
    city_name_clean = city_name.strip().lower()
    
    # Use pre-loaded city map if available
    if all_cities:
        # Exact match
        if city_name_clean in all_cities:
            return all_cities[city_name_clean]['id'], all_cities[city_name_clean]['name']
        
        # Try partial matches (e.g., "North Eastham" contains "Eastham")
        for city_key, city_data in all_cities.items():
            if city_name_clean in city_key or city_key in city_name_clean:
                # Prefer exact substring match
                if city_name_clean == city_key or city_key in city_name_clean:
                    return city_data['id'], city_data['name']
    
    # Fallback: Try exact match
    query = """
    MATCH (city:City {name: $city_name, state: $state})
    RETURN city.id as id, city.name as name
    LIMIT 1
    """
    
    result = session.run(query, city_name=city_name, state=state)
    record = result.single()
    
    if record:
        return record['id'], record['name']
    
    # Try case-insensitive match
    query2 = """
    MATCH (city:City)
    WHERE toLower(city.name) = toLower($city_name) AND city.state = $state
    RETURN city.id as id, city.name as name
    LIMIT 1
    """
    
    result2 = session.run(query2, city_name=city_name, state=state)
    record2 = result2.single()
    
    if record2:
        return record2['id'], record2['name']
    
    # Try partial match (city name contains or is contained in)
    query3 = """
    MATCH (city:City)
    WHERE (toLower(city.name) CONTAINS toLower($city_name) 
           OR toLower($city_name) CONTAINS toLower(city.name))
      AND city.state = $state
    RETURN city.id as id, city.name as name
    ORDER BY 
      CASE WHEN toLower(city.name) = toLower($city_name) THEN 0
           WHEN toLower(city.name) CONTAINS toLower($city_name) THEN 1
           ELSE 2 END
    LIMIT 1
    """
    
    result3 = session.run(query3, city_name=city_name, state=state)
    record3 = result3.single()
    
    if record3:
        return record3['id'], record3['name']
    
    return None, None


def fix_incorrect_relationships(session, incorrect_rels, all_cities=None, dry_run=True):
    """Fix incorrect LOCATED_IN relationships"""
    
    fixed = []
    not_found = []
    errors = []
    
    for rel in incorrect_rels:
        poi_id = rel['poi_id']
        poi_name = rel['poi_name']
        poi_city = rel['poi_city']
        wrong_city_id = rel['city_id']
        wrong_city_name = rel['city_name']
        
        # Find correct city node
        correct_city_id, correct_city_name = find_correct_city_node(session, poi_city, state='Ma', all_cities=all_cities)
        
        if not correct_city_id:
            not_found.append({
                'poi': poi_name,
                'poi_id': poi_id,
                'poi_city': poi_city,
                'wrong_city': wrong_city_name
            })
            continue
        
        # Skip if correct city is the same as wrong city (normalized)
        if correct_city_name and correct_city_name.strip().lower() == wrong_city_name.strip().lower():
            continue
        
        if dry_run:
            print(f"  Would fix: {poi_name}")
            print(f"    Remove: LOCATED_IN -> {wrong_city_name}")
            print(f"    Add: LOCATED_IN -> {correct_city_name}")
            fixed.append(rel)
        else:
            # Delete incorrect relationship
            delete_query = """
            MATCH (poi:Entity {id: $poi_id})-[r:LOCATED_IN]->(city:City {id: $city_id})
            DELETE r
            RETURN count(r) as deleted
            """
            
            try:
                result = session.run(delete_query, poi_id=poi_id, city_id=wrong_city_id)
                deleted = result.single()['deleted']
                
                # Create correct relationship
                create_query = """
                MATCH (poi:Entity {id: $poi_id})
                MATCH (city:City {id: $city_id})
                MERGE (poi)-[r:LOCATED_IN]->(city)
                RETURN r
                """
                
                result = session.run(create_query, poi_id=poi_id, city_id=correct_city_id)
                result.consume()
                
                fixed.append({
                    'poi': poi_name,
                    'poi_id': poi_id,
                    'from': wrong_city_name,
                    'to': correct_city_name
                })
                
            except Exception as e:
                errors.append({
                    'poi': poi_name,
                    'poi_id': poi_id,
                    'error': str(e)
                })
    
    return fixed, not_found, errors


def main():
    print("=" * 80)
    print("FIXING INCORRECT CITY RELATIONSHIPS")
    print("=" * 80)
    
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        with driver.session(database=NEO4J_DATABASE) as session:
            # Get all city nodes for better matching
            print("\n1. Loading all city nodes...")
            all_cities = get_all_city_nodes(session)
            print(f"   ✓ Loaded {len(all_cities)} city nodes")
            
            # Find incorrect relationships
            print("\n2. Finding incorrect LOCATED_IN relationships...")
            incorrect = find_incorrect_city_relationships(session)
            
            print(f"   Found {len(incorrect)} potentially incorrect relationships")
            
            if not incorrect:
                print("   ✓ No incorrect relationships found!")
                return
            
            # Group by wrong city
            by_wrong_city = defaultdict(list)
            for rel in incorrect:
                by_wrong_city[rel['city_name']].append(rel)
            
            print(f"\n3. Breakdown by wrong city:")
            for city, rels in sorted(by_wrong_city.items()):
                print(f"   {city}: {len(rels)} POIs")
            
            # Show samples
            print(f"\n4. Sample incorrect relationships (first 15):")
            for i, rel in enumerate(incorrect[:15], 1):
                print(f"\n   {i}. {rel['poi_name'] or 'Unnamed'} (ID: {rel['poi_id']})")
                print(f"      POI city: '{rel['poi_city']}'")
                print(f"      Connected to: '{rel['city_name']}'")
            
            # Dry run
            print(f"\n5. DRY RUN - Analyzing what would be fixed:")
            print("-" * 80)
            fixed, not_found, errors = fix_incorrect_relationships(session, incorrect, all_cities=all_cities, dry_run=True)
            
            print(f"\n   ✓ Can fix: {len(fixed)} relationships")
            if not_found:
                print(f"   ⚠ Cannot fix: {len(not_found)} POIs (correct city node not found)")
                print(f"\n   Sample unfixable (first 10):")
                for nf in not_found[:10]:
                    print(f"      - {nf['poi'] or 'Unnamed'}: city='{nf['poi_city']}' (no city node found)")
            
            # Ask for confirmation
            print(f"\n6. Ready to fix {len(fixed)} relationships")
            print("   Run with --execute to apply changes")
            
            import sys
            if '--execute' in sys.argv:
                print("\n7. EXECUTING FIXES...")
                print("-" * 80)
                fixed, not_found, errors = fix_incorrect_relationships(session, incorrect, all_cities=all_cities, dry_run=False)
                
                print(f"\n   ✓ Fixed: {len(fixed)} relationships")
                if fixed:
                    print(f"\n   Sample fixes (first 10):")
                    for fix in fixed[:10]:
                        print(f"      - {fix['poi'] or 'Unnamed'}: {fix['from']} → {fix['to']}")
                
                if not_found:
                    print(f"\n   ⚠ Not found: {len(not_found)} (correct city node doesn't exist)")
                if errors:
                    print(f"\n   ✗ Errors: {len(errors)}")
                    for err in errors[:5]:
                        print(f"      - {err['poi']}: {err['error']}")
            else:
                print("\n   (Dry run only - use --execute to apply changes)")
            
    finally:
        driver.close()
    
    print("\n" + "=" * 80)
    print("COMPLETE")
    print("=" * 80)


if __name__ == '__main__':
    main()

