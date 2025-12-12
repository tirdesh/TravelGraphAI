#!/usr/bin/env python3
"""
Enrich restaurants from updated data_gen.txt
Matches existing restaurant nodes and adds properties/relationships
"""
import sys
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from math import radians, cos, sin, asin, sqrt
from difflib import SequenceMatcher

# Add travel_app to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir / "travel_app"))

from neo4j import GraphDatabase
from travel_app.config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE


def similarity_score(str1: str, str2: str) -> float:
    """Calculate similarity score between two strings (0-1)"""
    return SequenceMatcher(None, str1.lower(), str2.lower()).ratio()


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two coordinates in kilometers"""
    R = 6371  # Earth radius in km
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    return R * c


class RestaurantEnricher:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        self.stats = {
            'matched': 0,
            'enriched_properties': 0,
            'created_relationships': 0,
            'new_nodes': 0,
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
        
        # Fix invalid JSON issues
        import re
        # Fix price_range_usd values that are expressions (e.g., 10-20 should be "10-20")
        content = re.sub(r'"price_range_usd":\s*(\d+)-(\d+)', r'"price_range_usd": "\1-\2"', content)
        # Remove trailing commas before closing braces/brackets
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
            print(f"Attempting manual parsing...")
            # Try to extract data manually if JSON parsing fails
            return self._parse_manually(content)
        
        print(f"Parsed {len(restaurants)} restaurants from data_gen.txt")
        return restaurants
    
    def _parse_manually(self, content: str) -> List[Dict]:
        """Manually parse restaurant data if JSON parsing fails"""
        restaurants = []
        # This is a fallback - for now just return empty list
        return restaurants
    
    def _extract_restaurant_data(self, item: Dict) -> Optional[Dict]:
        """Extract restaurant data from item"""
        if 'name' not in item:
            return None
            
        coords = item.get('coordinates', {})
        props = item.get('properties', {})
        
        # Extract hours
        hours = props.get('hours')
        
        return {
            'name': item['name'],
            'latitude': coords.get('lat'),
            'longitude': coords.get('lng'),
            'description': item.get('description'),
            'openingHours': hours,
            'neighborhood': item.get('neighborhood'),
            'city': item.get('city', 'Boston'),
            'category': item.get('category'),
            'signature_dishes': props.get('signature_dishes', []),
            'price_range_usd': props.get('price_range_usd'),
            'relations': item.get('relations', [])
        }
    
    def find_matching_restaurant(self, rest: Dict, distance_threshold: float = 0.5) -> Optional[Tuple[str, float]]:
        """Find matching restaurant in graph by name and coordinates"""
        with self.driver.session(database=NEO4J_DATABASE) as session:
            name = rest['name']
            lat = rest.get('latitude')
            lon = rest.get('longitude')
            
            # Get all restaurants to match (handle array properties)
            query = """
                MATCH (r:Restaurant)
                WHERE r.name IS NOT NULL
                RETURN r.id as id, r.name as name, r.latitude as lat, r.longitude as lon
                LIMIT 500
            """
            
            result = session.run(query)
            candidates = []
            
            for record in result:
                node_name = record['name']
                if isinstance(node_name, list):
                    node_name = node_name[0] if node_name else None
                if not node_name:
                    continue
                
                # Check name similarity
                sim = similarity_score(name, str(node_name))
                if sim >= 0.7 or name.lower() in str(node_name).lower() or str(node_name).lower() in name.lower():
                    candidates.append({
                        'id': record['id'],
                        'name': node_name,
                        'lat': record.get('lat'),
                        'lon': record.get('lon'),
                        'similarity': sim
                    })
            
            # If we have coordinates, find closest match
            if lat and lon and candidates:
                best_match = None
                best_score = 0
                best_distance = float('inf')
                
                for candidate in candidates:
                    c_lat = candidate.get('lat')
                    c_lon = candidate.get('lon')
                    
                    distance = None
                    if c_lat and c_lon:
                        distance = haversine_distance(lat, lon, c_lat, c_lon)
                    
                    # Score: similarity weighted more than distance
                    if distance is not None:
                        score = candidate['similarity'] * 0.7 + (1 / (1 + distance)) * 0.3
                        if score > best_score and (distance is None or distance <= distance_threshold):
                            best_score = score
                            best_match = candidate['id']
                            best_distance = distance
                    elif candidate['similarity'] >= 0.9:
                        # High similarity without coordinates - use it
                        best_match = candidate['id']
                        best_distance = 0
                        break
                
                if best_match:
                    return (best_match, best_distance)
            
            # Return highest similarity match if no coordinates
            if candidates and not (lat and lon):
                candidates.sort(key=lambda x: x['similarity'], reverse=True)
                if candidates[0]['similarity'] >= 0.8:
                    return (candidates[0]['id'], 0.0)
            
            return None
    
    def enrich_restaurant_properties(self, node_id: str, rest: Dict, dry_run: bool = True) -> Dict:
        """Enrich restaurant properties (only add if missing)"""
        updates = {}
        properties_added = []
        
        # Properties to potentially add
        props_to_add = {
            'description': rest.get('description'),
            'openingHours': rest.get('openingHours'),
            'neighborhood': rest.get('neighborhood'),
            'category': rest.get('category')
        }
        
        # Check what exists and what's missing
        with self.driver.session(database=NEO4J_DATABASE) as session:
            query = """
                MATCH (r:Restaurant {id: $node_id})
                RETURN 
                    COALESCE(r.description, null) as description,
                    COALESCE(r.openingHours, null) as openingHours,
                    COALESCE(r.neighborhood, null) as neighborhood,
                    COALESCE(r.category, null) as category
            """
            result = session.run(query, node_id=node_id)
            existing = result.single() or {}
            
            # Build update query for missing properties
            set_clauses = []
            for prop, value in props_to_add.items():
                if value and existing.get(prop) is None:
                    set_clauses.append(f"r.{prop} = ${prop}")
                    updates[prop] = value
                    properties_added.append(prop)
            
            if set_clauses and not dry_run:
                query = f"""
                    MATCH (r:Restaurant {{id: $node_id}})
                    SET {', '.join(set_clauses)}
                    RETURN r.name as name
                """
                session.run(query, node_id=node_id, **updates)
                self.stats['enriched_properties'] += len(properties_added)
        
        return {
            'properties_added': properties_added,
            'updates': updates
        }
    
    def create_relationships(self, node_id: str, rest: Dict, dry_run: bool = True) -> List[str]:
        """Create relationships from relations data"""
        relationships_created = []
        relations = rest.get('relations', [])
        
        if not relations:
            return relationships_created
        
        with self.driver.session(database=NEO4J_DATABASE) as session:
            # Handle relations array (format: "relation_type:target_name")
            for relation_str in relations:
                if ':' not in relation_str:
                    continue
                
                rel_type, target_name = relation_str.split(':', 1)
                rel_type = rel_type.upper().replace(' ', '_')
                
                # Special handling for LOCATED_IN (neighborhood/city)
                if rel_type == 'LOCATED_IN':
                    # Find city or neighborhood node
                    target_query = """
                        MATCH (target)
                        WHERE (target:City OR target:Entity)
                          AND target.name IS NOT NULL
                        RETURN target.id as id, target.name as name
                        LIMIT 50
                    """
                    target_result = session.run(target_query)
                    target_id = None
                    for record in target_result:
                        name = record['name']
                        if isinstance(name, list):
                            name = name[0] if name else ''
                        if target_name.lower() in str(name).lower() or str(name).lower() in target_name.lower():
                            target_id = record['id']
                            break
                    
                    if target_id and not dry_run:
                        # Check if relationship already exists
                        check_query = """
                            MATCH (r:Restaurant {id: $source_id})-[rel:LOCATED_IN]->(target {id: $target_id})
                            RETURN count(rel) as exists
                        """
                        result = session.run(check_query, source_id=node_id, target_id=target_id)
                        if result.single()['exists'] == 0:
                            create_query = """
                                MATCH (r:Restaurant {id: $source_id})
                                MATCH (target {id: $target_id})
                                MERGE (r)-[:LOCATED_IN]->(target)
                                RETURN target.name as target_name
                            """
                            result = session.run(create_query, source_id=node_id, target_id=target_id)
                            if result.single():
                                relationships_created.append(f"LOCATED_IN -> {target_name}")
                    elif target_id:
                        relationships_created.append(f"LOCATED_IN -> {target_name} (would create)")
                
                # Handle NEARBY relationships
                elif rel_type == 'NEARBY' and not dry_run:
                    # Try to find target entity
                    target_query = """
                        MATCH (target:Entity)
                        WHERE target.name IS NOT NULL
                        RETURN target.id as id, target.name as name
                        LIMIT 100
                    """
                    target_result = session.run(target_query)
                    target_id = None
                    for record in target_result:
                        name = record['name']
                        if isinstance(name, list):
                            name = name[0] if name else ''
                        if target_name.replace('_', ' ').lower() in str(name).lower():
                            target_id = record['id']
                            break
                    
                    if target_id:
                        check_query = """
                            MATCH (r:Restaurant {id: $source_id})-[rel:NEARBY]->(target {id: $target_id})
                            RETURN count(rel) as exists
                        """
                        result = session.run(check_query, source_id=node_id, target_id=target_id)
                        if result.single()['exists'] == 0:
                            create_query = """
                                MATCH (r:Restaurant {id: $source_id})
                                MATCH (target {id: $target_id})
                                MERGE (r)-[:NEARBY]->(target)
                                RETURN target.name as target_name
                            """
                            result = session.run(create_query, source_id=node_id, target_id=target_id)
                            if result.single():
                                relationships_created.append(f"NEARBY -> {target_name}")
                elif not dry_run:
                    relationships_created.append(f"{rel_type} -> {target_name} (would create)")
        
        if not dry_run:
            self.stats['created_relationships'] += len(relationships_created)
        
        return relationships_created
    
    def enrich_all(self, data_file: str, dry_run: bool = True, match_distance: float = 0.5):
        """Enrich all restaurants from data_gen.txt"""
        print(f"\n{'='*80}")
        print(f"ENRICHING RESTAURANTS FROM DATA_GEN.TXT {'(DRY RUN)' if dry_run else ''}")
        print(f"{'='*80}\n")
        
        # Parse data
        restaurants = self.parse_restaurant_data(data_file)
        
        if not restaurants:
            print("No restaurants found in data file!")
            return
        
        enriched_nodes = []
        unmatched_restaurants = []
        
        for i, rest in enumerate(restaurants, 1):
            name = rest['name']
            print(f"[{i}/{len(restaurants)}] Processing: {name}")
            
            # Find matching node
            match = self.find_matching_restaurant(rest, match_distance)
            
            if match:
                node_id, distance = match
                print(f"  ✓ Matched (distance: {distance:.3f} km)")
                self.stats['matched'] += 1
                
                # Enrich properties
                props_result = self.enrich_restaurant_properties(node_id, rest, dry_run)
                if props_result['properties_added']:
                    print(f"  ✓ Added properties: {', '.join(props_result['properties_added'])}")
                
                # Create relationships
                rels_result = self.create_relationships(node_id, rest, dry_run)
                if rels_result:
                    for rel in rels_result[:3]:  # Show first 3
                        print(f"  ✓ Created relationship: {rel}")
                    if len(rels_result) > 3:
                        print(f"  ... and {len(rels_result) - 3} more relationships")
                
                enriched_nodes.append({
                    'name': name,
                    'node_id': node_id,
                    'properties_added': props_result['properties_added'],
                    'relationships_created': rels_result
                })
            else:
                print(f"  ✗ No match found")
                unmatched_restaurants.append(rest)
                self.stats['skipped'] += 1
        
        # Summary
        print(f"\n{'='*80}")
        print("ENRICHMENT SUMMARY")
        print(f"{'='*80}\n")
        print(f"Total restaurants processed: {len(restaurants)}")
        print(f"Matched nodes: {self.stats['matched']}")
        print(f"Properties enriched: {self.stats['enriched_properties']}")
        print(f"Relationships created: {self.stats['created_relationships']}")
        print(f"Unmatched (skipped): {self.stats['skipped']}")
        
        if enriched_nodes:
            print(f"\n{'='*80}")
            print("ENRICHED RESTAURANTS")
            print(f"{'='*80}\n")
            for node in enriched_nodes[:10]:  # Show first 10
                print(f"✓ {node['name']}")
                if node['properties_added']:
                    print(f"  Properties: {', '.join(node['properties_added'])}")
                if node['relationships_created']:
                    print(f"  Relationships: {len(node['relationships_created'])}")
                print()
        
        if unmatched_restaurants:
            print(f"\n{'='*80}")
            print("UNMATCHED RESTAURANTS")
            print(f"{'='*80}\n")
            for rest in unmatched_restaurants:
                coords = f"({rest.get('latitude')}, {rest.get('longitude')})" if rest.get('latitude') else "No coords"
                print(f"  - {rest['name']} {coords}")
        
        return {
            'enriched_nodes': enriched_nodes,
            'unmatched': unmatched_restaurants,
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
    
    enricher = RestaurantEnricher()
    
    try:
        # Check for dry-run flag (defaults to dry-run for safety)
        dry_run = '--apply' not in sys.argv
        match_distance = 0.5  # km
        
        if '--distance' in sys.argv:
            idx = sys.argv.index('--distance')
            if idx + 1 < len(sys.argv):
                match_distance = float(sys.argv[idx + 1])
        
        if dry_run:
            print("\n⚠️  DRY RUN MODE - No changes will be made")
            print("Run with --apply to make changes\n")
        
        # Run enrichment
        results = enricher.enrich_all(str(data_file), dry_run=dry_run, match_distance=match_distance)
        
    finally:
        enricher.close()


if __name__ == "__main__":
    main()
