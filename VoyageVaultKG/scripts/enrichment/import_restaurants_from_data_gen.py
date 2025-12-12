#!/usr/bin/env python3
"""
Import restaurants from data_gen.txt as new Restaurant nodes
Creates nodes with properties and relationships (LOCATED_IN, SERVES_CUISINE, NEARBY)
"""
import sys
import json
import re
import uuid
from pathlib import Path
from typing import Dict, List, Optional

# Add travel_app to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir / "travel_app"))

from neo4j import GraphDatabase
from travel_app.config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE


class RestaurantImporter:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        self.stats = {
            'created': 0,
            'relationships_created': 0,
            'skipped': 0
        }
        
    def parse_restaurant_data(self, file_path: str) -> List[Dict]:
        """Parse restaurant data from data_gen.txt"""
        print(f"\n{'='*80}")
        print("PARSING RESTAURANT DATA FROM DATA_GEN.TXT")
        print(f"{'='*80}\n")
        
        restaurants = []
        
        with open(file_path, 'r') as f:
            content = f.read()
        
        # Fix JSON syntax issues
        content = re.sub(r'"price_range_usd":\s*(\d+)-(\d+)', r'"price_range_usd": "\1-\2"', content)
        content = re.sub(r',(\s*[}\]])', r'\1', content)
        
        try:
            data = json.loads(content)
            
            if 'boston_restaurants_underrated' in data:
                for category, items in data['boston_restaurants_underrated'].items():
                    for item in items:
                        rest = self._extract_restaurant_data(item)
                        if rest:
                            restaurants.append(rest)
        except json.JSONDecodeError as e:
            print(f"Error parsing JSON: {e}")
            return []
        
        print(f"Parsed {len(restaurants)} restaurants from data_gen.txt")
        return restaurants
    
    def _extract_restaurant_data(self, item: Dict) -> Optional[Dict]:
        """Extract restaurant data from item"""
        if 'name' not in item:
            return None
            
        coords = item.get('coordinates', {})
        props = item.get('properties', {})
        
        return {
            'name': item['name'],
            'latitude': coords.get('lat'),
            'longitude': coords.get('lng'),
            'description': item.get('description'),
            'openingHours': props.get('hours'),
            'neighborhood': item.get('neighborhood'),
            'city': item.get('city', 'Boston'),
            'category': item.get('category'),
            'type': item.get('type'),
            'signature_dishes': props.get('signature_dishes', []),
            'price_range_usd': props.get('price_range_usd'),
            'relations': item.get('relations', [])
        }
    
    def find_or_create_city(self, session, city_name: str, state: str = 'MA', country: str = 'Us') -> Optional[str]:
        """Find existing City node or return None (cities should already exist)"""
        query = """
            MATCH (c:City)
            WHERE toLower(c.name) = toLower($city_name)
              AND toLower(c.state) = toLower($state)
              AND toLower(c.country) = toLower($country)
            RETURN c.id as id
            LIMIT 1
        """
        result = session.run(query, city_name=city_name, state=state, country=country)
        record = result.single()
        return record['id'] if record else None
    
    def find_neighborhood_entity(self, session, neighborhood_name: str, city_id: str = None) -> Optional[str]:
        """Find neighborhood Entity node (might exist as Entity with neighborhood name)"""
        # Get all entities and filter in Python to handle arrays
        query = """
            MATCH (e:Entity)
            WHERE e.name IS NOT NULL
            RETURN e.id as id, e.name as name
            LIMIT 500
        """
        result = session.run(query)
        for record in result:
            name = record['name']
            if isinstance(name, list):
                name = name[0] if name else ''
            if str(name).lower() == neighborhood_name.lower():
                return record['id']
        return None
    
    def find_cuisine_node(self, session, cuisine_name: str) -> Optional[str]:
        """Find existing cuisine Entity node or create it"""
        # Clean cuisine name
        cuisine_clean = cuisine_name.replace('_', ' ').title()
        
        # Get all entities and filter in Python
        query = """
            MATCH (c:Entity)
            WHERE c.name IS NOT NULL
            RETURN c.id as id, c.name as name, labels(c) as labels
            LIMIT 500
        """
        result = session.run(query)
        for record in result:
            name = record['name']
            if isinstance(name, list):
                name = name[0] if name else ''
            labels = record.get('labels', [])
            if str(name).lower() == cuisine_clean.lower() and ('Cuisine' in labels or any('cuisine' in str(l).lower() for l in labels)):
                return record['id']
        
        # If not found, we can create it or skip - for now skip
        return None
    
    def find_nearby_attraction(self, session, attraction_name: str, rest_lat: float, rest_lon: float, max_distance_km: float = 2.0) -> Optional[str]:
        """Find nearby attraction by name and proximity"""
        # Clean attraction name
        search_term = attraction_name.replace('_', ' ').lower()
        
        # Get nearby entities by coordinate first, then filter by name in Python
        query = """
            MATCH (a:Entity)
            WHERE a.latitude IS NOT NULL AND a.longitude IS NOT NULL
            WITH a,
                 6371 * 2 * atan2(
                   sqrt(
                     sin(radians($lat - a.latitude) / 2) ^ 2 +
                     cos(radians(a.latitude)) *
                     cos(radians($lat)) *
                     sin(radians($lon - a.longitude) / 2) ^ 2
                   ),
                   sqrt(1 - (
                     sin(radians($lat - a.latitude) / 2) ^ 2 +
                     cos(radians(a.latitude)) *
                     cos(radians($lat)) *
                     sin(radians($lon - a.longitude) / 2) ^ 2
                   ))
                 ) AS distance_km
            WHERE distance_km <= $max_distance
            RETURN a.id as id, a.name as name, distance_km
            ORDER BY distance_km
            LIMIT 50
        """
        
        result = session.run(query, 
                           lat=rest_lat,
                           lon=rest_lon,
                           max_distance=max_distance_km)
        
        # Filter by name match
        for record in result:
            name = record['name']
            if isinstance(name, list):
                name = name[0] if name else ''
            if search_term in str(name).lower() or str(name).lower() in search_term:
                return record['id']
        
        return None
    
    def create_restaurant_node(self, session, rest: Dict, dry_run: bool = True) -> Optional[str]:
        """Create a new Restaurant node"""
        node_id = f"rest_{uuid.uuid4().hex[:12]}"
        
        # Build properties
        properties = {
            'id': node_id,
            'name': rest['name']
        }
        
        if rest.get('latitude'):
            properties['latitude'] = float(rest['latitude'])
        if rest.get('longitude'):
            properties['longitude'] = float(rest['longitude'])
        if rest.get('description'):
            properties['description'] = rest['description']
        if rest.get('openingHours'):
            properties['openingHours'] = rest['openingHours']
        if rest.get('neighborhood'):
            properties['neighborhood'] = rest['neighborhood']
        if rest.get('category'):
            properties['category'] = rest['category']
        if rest.get('type'):
            properties['type'] = rest['type']
        if rest.get('price_range_usd'):
            properties['price_range_usd'] = str(rest['price_range_usd'])
        
        if dry_run:
            print(f"  [DRY RUN] Would create Restaurant node: {rest['name']}")
            print(f"    Properties: {len(properties)}")
            return node_id
        
        # Create node
        query = """
            CREATE (r:Restaurant:Entity:Attraction {
                id: $id,
                name: $name,
                latitude: $latitude,
                longitude: $longitude,
                description: $description,
                openingHours: $openingHours,
                neighborhood: $neighborhood,
                category: $category,
                type: $type,
                price_range_usd: $price_range_usd,
                city: $city
            })
            RETURN r.id as id
        """
        
        result = session.run(query,
                           id=properties['id'],
                           name=properties['name'],
                           latitude=properties.get('latitude'),
                           longitude=properties.get('longitude'),
                           description=properties.get('description'),
                           openingHours=properties.get('openingHours'),
                           neighborhood=properties.get('neighborhood'),
                           category=properties.get('category'),
                           type=properties.get('type'),
                           price_range_usd=properties.get('price_range_usd'),
                           city=rest.get('city', 'Boston'))
        
        record = result.single()
        if record:
            self.stats['created'] += 1
            return record['id']
        
        return None
    
    def create_relationships(self, session, restaurant_id: str, rest: Dict, dry_run: bool = True) -> List[str]:
        """Create relationships for restaurant"""
        relationships_created = []
        relations = rest.get('relations', [])
        
        if not relations:
            return relationships_created
        
        for relation_str in relations:
            if ':' not in relation_str:
                continue
            
            rel_type, target_name = relation_str.split(':', 1)
            rel_type = rel_type.upper().replace(' ', '_')
            
            if rel_type == 'LOCATED_IN':
                # Try to find city or neighborhood
                city_id = self.find_or_create_city(session, rest.get('city', 'Boston'))
                neighborhood_id = None
                
                if target_name in ['North_End', 'South_End', 'Chinatown', 'Cambridge', 'Brookline', 'Roxbury', 'Jamaica_Plain', 'Porter_Square', 'Government_Center']:
                    # Try to find as neighborhood entity
                    neighborhood_id = self.find_neighborhood_entity(session, target_name.replace('_', ' '))
                
                target_id = neighborhood_id or city_id
                
                if target_id and not dry_run:
                    # Check if relationship exists
                    check_query = """
                        MATCH (r:Restaurant {id: $rest_id})-[rel:LOCATED_IN]->(target {id: $target_id})
                        RETURN count(rel) as exists
                    """
                    result = session.run(check_query, rest_id=restaurant_id, target_id=target_id)
                    if result.single()['exists'] == 0:
                        create_query = """
                            MATCH (r:Restaurant {id: $rest_id})
                            MATCH (target {id: $target_id})
                            MERGE (r)-[:LOCATED_IN]->(target)
                            RETURN target.name as target_name
                        """
                        result = session.run(create_query, rest_id=restaurant_id, target_id=target_id)
                        if result.single():
                            relationships_created.append(f"LOCATED_IN -> {target_name}")
                            self.stats['relationships_created'] += 1
                elif target_id and dry_run:
                    relationships_created.append(f"LOCATED_IN -> {target_name} (would create)")
            
            elif rel_type == 'NEARBY':
                # Find nearby attraction
                if rest.get('latitude') and rest.get('longitude'):
                    target_id = self.find_nearby_attraction(
                        session, 
                        target_name.replace('_', ' '),
                        rest['latitude'],
                        rest['longitude']
                    )
                    
                    if target_id and not dry_run:
                        check_query = """
                            MATCH (r:Restaurant {id: $rest_id})-[rel:NEARBY]->(target {id: $target_id})
                            RETURN count(rel) as exists
                        """
                        result = session.run(check_query, rest_id=restaurant_id, target_id=target_id)
                        if result.single()['exists'] == 0:
                            create_query = """
                                MATCH (r:Restaurant {id: $rest_id})
                                MATCH (target {id: $target_id})
                                MERGE (r)-[:NEARBY]->(target)
                                RETURN target.name as target_name
                            """
                            result = session.run(create_query, rest_id=restaurant_id, target_id=target_id)
                            if result.single():
                                relationships_created.append(f"NEARBY -> {target_name}")
                                self.stats['relationships_created'] += 1
                    elif target_id and dry_run:
                        relationships_created.append(f"NEARBY -> {target_name} (would create)")
            
            elif rel_type == 'CUISINE':
                # Create SERVES_CUISINE relationship
                cuisine_id = self.find_cuisine_node(session, target_name)
                
                if not cuisine_id and not dry_run:
                    # Create cuisine node if it doesn't exist
                    cuisine_name = target_name.replace('_', ' ').title()
                    cuisine_id_temp = f"cuisine_{uuid.uuid4().hex[:12]}"
                    create_cuisine_query = """
                        CREATE (c:Entity:Cuisine {
                            id: $id,
                            name: $name
                        })
                        RETURN c.id as id
                    """
                    result = session.run(create_cuisine_query, id=cuisine_id_temp, name=cuisine_name)
                    record = result.single()
                    if record:
                        cuisine_id = record['id']
                
                if cuisine_id and not dry_run:
                    check_query = """
                        MATCH (r:Restaurant {id: $rest_id})-[rel:SERVES_CUISINE]->(c {id: $cuisine_id})
                        RETURN count(rel) as exists
                    """
                    result = session.run(check_query, rest_id=restaurant_id, cuisine_id=cuisine_id)
                    if result.single()['exists'] == 0:
                        create_query = """
                            MATCH (r:Restaurant {id: $rest_id})
                            MATCH (c {id: $cuisine_id})
                            MERGE (r)-[:SERVES_CUISINE]->(c)
                            RETURN c.name as cuisine_name
                        """
                        result = session.run(create_query, rest_id=restaurant_id, cuisine_id=cuisine_id)
                        if result.single():
                            relationships_created.append(f"SERVES_CUISINE -> {target_name}")
                            self.stats['relationships_created'] += 1
                elif cuisine_id and dry_run:
                    relationships_created.append(f"SERVES_CUISINE -> {target_name} (would create)")
        
        return relationships_created
    
    def import_all(self, data_file: str, dry_run: bool = True):
        """Import all restaurants from data_gen.txt"""
        print(f"\n{'='*80}")
        print(f"IMPORTING RESTAURANTS FROM DATA_GEN.TXT {'(DRY RUN)' if dry_run else ''}")
        print(f"{'='*80}\n")
        
        # Parse data
        restaurants = self.parse_restaurant_data(data_file)
        
        if not restaurants:
            print("No restaurants found in data file!")
            return
        
        imported = []
        skipped = []
        
        with self.driver.session(database=NEO4J_DATABASE) as session:
            for i, rest in enumerate(restaurants, 1):
                name = rest['name']
                print(f"[{i}/{len(restaurants)}] Importing: {name}")
                
                # Check if already exists (by name and coordinates) - handle array properties
                if rest.get('latitude') and rest.get('longitude'):
                    check_query = """
                        MATCH (r:Restaurant)
                        WHERE r.name IS NOT NULL
                          AND r.latitude IS NOT NULL AND r.longitude IS NOT NULL
                          AND abs(r.latitude - $lat) < 0.001
                          AND abs(r.longitude - $lon) < 0.001
                        RETURN r.id as id, r.name as name
                        LIMIT 20
                    """
                    result = session.run(check_query,
                                       lat=rest['latitude'],
                                       lon=rest['longitude'])
                    existing = None
                    for record in result:
                        node_name = record['name']
                        if isinstance(node_name, list):
                            node_name = node_name[0] if node_name else ''
                        if str(node_name) == name:
                            existing = record
                            break
                    if existing:
                        print(f"  ⚠️  Restaurant already exists: {existing['id']}")
                        skipped.append(rest)
                        self.stats['skipped'] += 1
                        continue
                
                # Create restaurant node
                node_id = self.create_restaurant_node(session, rest, dry_run)
                
                if not node_id:
                    print(f"  ❌ Failed to create restaurant node")
                    skipped.append(rest)
                    continue
                
                # Create relationships
                rels = self.create_relationships(session, node_id, rest, dry_run)
                
                if rels:
                    print(f"  ✓ Created {len(rels)} relationship(s)")
                    for rel in rels[:3]:  # Show first 3
                        print(f"    - {rel}")
                    if len(rels) > 3:
                        print(f"    ... and {len(rels) - 3} more")
                else:
                    print(f"  ⚠️  No relationships created")
                
                imported.append({
                    'name': name,
                    'node_id': node_id,
                    'relationships': rels
                })
                print()
        
        # Summary
        print(f"\n{'='*80}")
        print("IMPORT SUMMARY")
        print(f"{'='*80}\n")
        print(f"Total restaurants processed: {len(restaurants)}")
        print(f"Created: {self.stats['created']}")
        print(f"Relationships created: {self.stats['relationships_created']}")
        print(f"Skipped (already exist): {self.stats['skipped']}")
        
        if imported:
            print(f"\n{'='*80}")
            print("IMPORTED RESTAURANTS")
            print(f"{'='*80}\n")
            for item in imported:
                print(f"✓ {item['name']}")
                print(f"  ID: {item['node_id']}")
                if item['relationships']:
                    print(f"  Relationships: {len(item['relationships'])}")
                print()
        
        if skipped:
            print(f"\n{'='*80}")
            print("SKIPPED (ALREADY EXIST)")
            print(f"{'='*80}\n")
            for rest in skipped:
                print(f"  - {rest['name']}")
        
        return {
            'imported': imported,
            'skipped': skipped,
            'stats': self.stats
        }
    
    def close(self):
        if self.driver:
            self.driver.close()


def main():
    import sys
    
    data_file = script_dir / "travel_app" / "data_gen.txt"
    
    if not data_file.exists():
        print(f"Error: {data_file} not found!")
        return
    
    importer = RestaurantImporter()
    
    try:
        # Check for dry-run flag (defaults to dry-run for safety)
        dry_run = '--apply' not in sys.argv
        
        if dry_run:
            print("\n⚠️  DRY RUN MODE - No changes will be made")
            print("Run with --apply to create restaurant nodes\n")
        
        # Run import
        results = importer.import_all(str(data_file), dry_run=dry_run)
        
    finally:
        importer.close()


if __name__ == "__main__":
    main()
