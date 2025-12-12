#!/usr/bin/env python3
"""
Enrich WorldKG Knowledge Graph from data_gen.txt
- Matches existing nodes by name + coordinates
- Adds missing properties safely (doesn't overwrite existing)
- Creates relationships (IS_PART_OF, NEARBY, etc.)
- Reports on what was enriched
"""
import sys
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from math import radians, cos, sin, asin, sqrt

# Add travel_app to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir / "travel_app"))

from neo4j import GraphDatabase
from travel_app.config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two coordinates in kilometers"""
    R = 6371  # Earth radius in km
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    return R * c


class DataGenEnricher:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        self.stats = {
            'matched': 0,
            'enriched_properties': 0,
            'created_relationships': 0,
            'new_nodes': 0,
            'skipped': 0
        }
        
    def parse_data_gen_file(self, file_path: str) -> List[Dict]:
        """Parse data_gen.txt and extract attraction data"""
        print(f"\n{'='*80}")
        print("PARSING DATA_GEN.TXT")
        print(f"{'='*80}\n")
        
        attractions = []
        
        with open(file_path, 'r') as f:
            content = f.read()
        
        # Split by double newlines (JSON sections)
        sections = content.split('\n\n')
        
        for section in sections:
            if not section.strip():
                continue
                
            try:
                data = json.loads(section)
                
                # Parse Schema.org format (first section)
                if 'categories' in data:
                    for cat in data.get('categories', []):
                        for place in cat.get('places', []):
                            attr = self._extract_attraction_schema(place)
                            if attr:
                                attractions.append(attr)
                
                # Parse underrated attractions
                if 'boston_attractions_underrated' in data:
                    for cat_type, items in data['boston_attractions_underrated'].items():
                        for item in items:
                            attr = self._extract_attraction_alt(item)
                            if attr:
                                attractions.append(attr)
                
                # Parse alternative format
                if 'boston_attractions' in data:
                    for cat_type, items in data['boston_attractions'].items():
                        for item in items:
                            attr = self._extract_attraction_alt(item)
                            if attr:
                                attractions.append(attr)
                                
            except json.JSONDecodeError as e:
                continue
        
        print(f"Parsed {len(attractions)} attractions from data_gen.txt")
        return attractions
    
    def _extract_attraction_schema(self, place: Dict) -> Optional[Dict]:
        """Extract attraction data from Schema.org format"""
        if 'name' not in place:
            return None
            
        geo = place.get('geo', {})
        address = place.get('address', {})
        hours = place.get('openingHoursSpecification', {})
        
        # Convert opening hours to OSM format
        opening_hours = None
        if hours:
            opens = hours.get('opens', '')
            closes = hours.get('closes', '')
            if opens and closes:
                opening_hours = f"{opens}-{closes}"
        
        return {
            'name': place['name'],
            'latitude': geo.get('latitude'),
            'longitude': geo.get('longitude'),
            'website': place.get('url'),
            'description': place.get('description'),
            'openingHours': opening_hours,
            'estimatedVisitDuration': place.get('estimatedVisitDuration'),
            'isPartOf': place.get('isPartOf'),
            'sameAs': place.get('sameAs'),
            'address': {
                'streetAddress': address.get('streetAddress'),
                'city': address.get('addressLocality'),
                'state': address.get('addressRegion'),
                'postalCode': address.get('postalCode')
            },
            'relations': place.get('relations', [])
        }
    
    def _extract_attraction_alt(self, item: Dict) -> Optional[Dict]:
        """Extract attraction data from alternative format"""
        if 'name' not in item:
            return None
            
        coords = item.get('coordinates', {})
        props = item.get('properties', {})
        
        return {
            'name': item['name'],
            'latitude': coords.get('lat'),
            'longitude': coords.get('lng'),
            'website': props.get('url'),
            'description': item.get('description'),
            'openingHours': props.get('open_hours'),
            'estimatedVisitDuration': None,
            'isPartOf': None,
            'sameAs': None,
            'address': {
                'streetAddress': None,
                'city': item.get('city'),
                'state': None,
                'postalCode': None
            },
            'relations': item.get('relations', [])
        }
    
    def find_matching_node(self, attr: Dict, distance_threshold: float = 0.5) -> Optional[Tuple[str, float]]:
        """Find matching node in graph by name and coordinates
        
        Returns: (node_id, distance_km) if found, None otherwise
        """
        with self.driver.session(database=NEO4J_DATABASE) as session:
            name = attr['name']
            lat = attr.get('latitude')
            lon = attr.get('longitude')
            
            # Try exact name match first
            query = """
                MATCH (e:Entity)
                WHERE toString(e.name) = $name
                AND e.latitude IS NOT NULL AND e.longitude IS NOT NULL
                RETURN e.id as id, e.name as name, e.latitude as lat, e.longitude as lon
                LIMIT 10
            """
            
            result = session.run(query, name=name)
            candidates = list(result)
            
            if not candidates and lat and lon:
                # Try fuzzy name match if we have coordinates
                query = """
                    MATCH (e:Entity)
                    WHERE toString(e.name) CONTAINS $name_search
                    AND e.latitude IS NOT NULL AND e.longitude IS NOT NULL
                    RETURN e.id as id, e.name as name, e.latitude as lat, e.longitude as lon
                    LIMIT 20
                """
                # Use key words from name
                name_words = name.split()[:2]  # First 2 words
                name_search = ' '.join(name_words)
                
                result = session.run(query, name_search=name_search)
                candidates = list(result)
            
            # If we have coordinates, find closest match
            if lat and lon and candidates:
                best_match = None
                best_distance = float('inf')
                
                for candidate in candidates:
                    c_lat = candidate.get('lat')
                    c_lon = candidate.get('lon')
                    
                    if c_lat and c_lon:
                        distance = haversine_distance(lat, lon, c_lat, c_lon)
                        if distance < best_distance and distance <= distance_threshold:
                            best_distance = distance
                            best_match = candidate['id']
                
                if best_match:
                    return (best_match, best_distance)
            
            # Return first exact name match if no coordinates
            if candidates and not (lat and lon):
                return (candidates[0]['id'], 0.0)
            
            return None
    
    def enrich_node_properties(self, node_id: str, attr: Dict, dry_run: bool = True) -> Dict:
        """Enrich node properties (only add if missing)"""
        updates = {}
        properties_added = []
        
        # Properties to potentially add
        props_to_add = {
            'website': attr.get('website'),
            'description': attr.get('description'),
            'openingHours': attr.get('openingHours'),
            'estimatedVisitDuration': attr.get('estimatedVisitDuration'),
            'sameAs': attr.get('sameAs')
        }
        
        # Check what exists and what's missing
        with self.driver.session(database=NEO4J_DATABASE) as session:
            # Use COALESCE to avoid warnings for non-existent properties
            query = """
                MATCH (e:Entity {id: $node_id})
                RETURN 
                    COALESCE(e.website, null) as website,
                    COALESCE(e.description, null) as description,
                    COALESCE(e.openingHours, null) as openingHours,
                    COALESCE(e.estimatedVisitDuration, null) as estimatedVisitDuration,
                    COALESCE(e.sameAs, null) as sameAs
            """
            result = session.run(query, node_id=node_id)
            existing = result.single() or {}
            
            # Build update query for missing properties
            set_clauses = []
            for prop, value in props_to_add.items():
                if value and existing.get(prop) is None:
                    set_clauses.append(f"e.{prop} = ${prop}")
                    updates[prop] = value
                    properties_added.append(prop)
            
            if set_clauses and not dry_run:
                query = f"""
                    MATCH (e:Entity {{id: $node_id}})
                    SET {', '.join(set_clauses)}
                    RETURN e.name as name
                """
                session.run(query, node_id=node_id, **updates)
                self.stats['enriched_properties'] += len(properties_added)
        
        return {
            'properties_added': properties_added,
            'updates': updates
        }
    
    def create_relationships(self, node_id: str, attr: Dict, dry_run: bool = True) -> List[str]:
        """Create relationships from relations data"""
        relationships_created = []
        relations = attr.get('relations', [])
        is_part_of = attr.get('isPartOf')
        
        if not relations and not is_part_of:
            return relationships_created
        
        with self.driver.session(database=NEO4J_DATABASE) as session:
            # Handle isPartOf
            if is_part_of and not dry_run:
                # Try to find target node (handle array properties)
                query = """
                    MATCH (e:Entity {id: $source_id})
                    MATCH (target:Entity)
                    WHERE (CASE 
                        WHEN target.name IS NOT NULL THEN 
                            CASE WHEN type(target.name) = 'STRING' THEN toString(target.name)
                                 ELSE target.name[0]
                            END
                        ELSE null
                    END) CONTAINS $target_name
                    AND NOT (e)-[:IS_PART_OF]->(target)
                    MERGE (e)-[:IS_PART_OF]->(target)
                    RETURN 
                        CASE 
                            WHEN type(target.name) = 'STRING' THEN toString(target.name)
                            ELSE target.name[0]
                        END as target_name
                    LIMIT 1
                """
                try:
                    result = session.run(query, source_id=node_id, target_name=is_part_of)
                    if result.single():
                        relationships_created.append(f"IS_PART_OF -> {is_part_of}")
                except:
                    pass  # Skip if query fails
            
            # Handle relations array (format: "relation_type:target_name")
            for relation_str in relations:
                if ':' not in relation_str:
                    continue
                
                rel_type, target_name = relation_str.split(':', 1)
                rel_type = rel_type.upper().replace(' ', '_')
                
                # Skip if relationship already exists
                if not dry_run:
                    try:
                        check_query = """
                            MATCH (e:Entity {id: $source_id})-[r]->(target:Entity)
                            WHERE (CASE 
                                WHEN target.name IS NOT NULL THEN 
                                    CASE WHEN type(target.name) = 'STRING' THEN toString(target.name)
                                         ELSE target.name[0]
                                    END
                                ELSE null
                            END) CONTAINS $target_name
                            AND type(r) = $rel_type
                            RETURN count(r) as exists
                        """
                        result = session.run(check_query, source_id=node_id, target_name=target_name, rel_type=rel_type)
                        if result.single()['exists'] > 0:
                            continue
                        
                        # Create relationship (handle array properties)
                        create_query = f"""
                            MATCH (e:Entity {{id: $source_id}})
                            MATCH (target:Entity)
                            WHERE (CASE 
                                WHEN target.name IS NOT NULL THEN 
                                    CASE WHEN type(target.name) = 'STRING' THEN toString(target.name)
                                         ELSE target.name[0]
                                    END
                                ELSE null
                            END) CONTAINS $target_name
                            MERGE (e)-[:{rel_type}]->(target)
                            RETURN 
                                CASE 
                                    WHEN type(target.name) = 'STRING' THEN toString(target.name)
                                    ELSE target.name[0]
                                END as target_name
                            LIMIT 1
                        """
                        result = session.run(create_query, source_id=node_id, target_name=target_name)
                        if result.single():
                            relationships_created.append(f"{rel_type} -> {target_name}")
                    except Exception as e:
                        # Skip if query fails (likely due to array type issues)
                        pass
        
        if not dry_run:
            self.stats['created_relationships'] += len(relationships_created)
        
        return relationships_created
    
    def enrich_all(self, data_file: str, dry_run: bool = True, match_distance: float = 0.5):
        """Enrich all attractions from data_gen.txt"""
        print(f"\n{'='*80}")
        print(f"ENRICHING GRAPH FROM DATA_GEN.TXT {'(DRY RUN)' if dry_run else ''}")
        print(f"{'='*80}\n")
        
        # Parse data
        attractions = self.parse_data_gen_file(data_file)
        
        if not attractions:
            print("No attractions found in data file!")
            return
        
        enriched_nodes = []
        unmatched_attractions = []
        
        for i, attr in enumerate(attractions, 1):
            name = attr['name']
            print(f"[{i}/{len(attractions)}] Processing: {name}")
            
            # Find matching node
            match = self.find_matching_node(attr, match_distance)
            
            if match:
                node_id, distance = match
                print(f"  ✓ Matched (distance: {distance:.3f} km)")
                self.stats['matched'] += 1
                
                # Enrich properties
                props_result = self.enrich_node_properties(node_id, attr, dry_run)
                if props_result['properties_added']:
                    print(f"  ✓ Added properties: {', '.join(props_result['properties_added'])}")
                
                # Create relationships
                rels_result = self.create_relationships(node_id, attr, dry_run)
                if rels_result:
                    for rel in rels_result:
                        print(f"  ✓ Created relationship: {rel}")
                
                enriched_nodes.append({
                    'name': name,
                    'node_id': node_id,
                    'properties_added': props_result['properties_added'],
                    'relationships_created': rels_result
                })
            else:
                print(f"  ✗ No match found")
                unmatched_attractions.append(attr)
                self.stats['skipped'] += 1
        
        # Summary
        print(f"\n{'='*80}")
        print("ENRICHMENT SUMMARY")
        print(f"{'='*80}\n")
        print(f"Total attractions processed: {len(attractions)}")
        print(f"Matched nodes: {self.stats['matched']}")
        print(f"Properties enriched: {self.stats['enriched_properties']}")
        print(f"Relationships created: {self.stats['created_relationships']}")
        print(f"Unmatched (skipped): {self.stats['skipped']}")
        
        if enriched_nodes:
            print(f"\n{'='*80}")
            print("ENRICHED NODES")
            print(f"{'='*80}\n")
            for node in enriched_nodes[:10]:  # Show first 10
                print(f"✓ {node['name']}")
                if node['properties_added']:
                    print(f"  Properties: {', '.join(node['properties_added'])}")
                if node['relationships_created']:
                    print(f"  Relationships: {len(node['relationships_created'])}")
                print()
        
        if unmatched_attractions and len(unmatched_attractions) <= 20:
            print(f"\n{'='*80}")
            print("UNMATCHED ATTRACTIONS")
            print(f"{'='*80}\n")
            for attr in unmatched_attractions:
                print(f"  - {attr['name']} ({attr.get('latitude')}, {attr.get('longitude')})")
        
        return {
            'enriched_nodes': enriched_nodes,
            'unmatched': unmatched_attractions,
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
    
    enricher = DataGenEnricher()
    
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
