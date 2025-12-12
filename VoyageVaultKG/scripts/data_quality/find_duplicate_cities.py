#!/usr/bin/env python3
"""
Find all duplicate city nodes in Neo4j database
Identifies cities with the same name but different nodes
"""
import sys
import os
from pathlib import Path
from typing import Dict, List, Tuple
from collections import defaultdict

# Add parent directory to path
script_dir = Path(__file__).parent
parent_dir = script_dir.parent
sys.path.insert(0, str(parent_dir))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase


class DuplicateCityFinder:
    """Find duplicate city nodes in Neo4j database"""
    
    def __init__(self):
        self.driver = GraphDatabase.driver(
            NEO4J_URI,
            auth=(NEO4J_USER, NEO4J_PASSWORD)
        )
        self.session = self.driver.session(database=NEO4J_DATABASE)
    
    def close(self):
        """Close database connection"""
        if self.session:
            self.session.close()
        if self.driver:
            self.driver.close()
    
    def find_duplicate_cities(self) -> Dict[str, List[Dict]]:
        """Find all cities with duplicate names AND states (true duplicates)"""
        query = """
        MATCH (c:City)
        WITH c.name as city_name, c.state as state, collect(c) as cities
        WHERE size(cities) > 1
        RETURN city_name, state, cities
        ORDER BY city_name, state
        """
        
        result = self.session.run(query)
        duplicates = {}
        
        for record in result:
            city_name = record['city_name']
            state = record['state']
            cities = record['cities']
            
            # Create a key that includes both name and state
            key = f"{city_name}, {state}" if state else city_name
            
            # Get details for each city node
            city_details = []
            for city in cities:
                # Get element ID (internal Neo4j ID)
                element_id = city.element_id if hasattr(city, 'element_id') else None
                
                # Get properties
                props = dict(city)
                
                # Get node ID from properties
                node_id = props.get('id', 'N/A')
                
                # Count POIs connected to this city
                count_query = """
                MATCH (c)
                WHERE elementId(c) = $element_id
                OPTIONAL MATCH (poi:Entity)-[:LOCATED_IN]->(c)
                RETURN count(poi) as poi_count
                """
                count_result = self.session.run(count_query, element_id=element_id)
                count_record = count_result.single()
                poi_count = count_record['poi_count'] if count_record else 0
                
                # Get labels
                labels_query = """
                MATCH (c)
                WHERE elementId(c) = $element_id
                RETURN labels(c) as labels
                """
                labels_result = self.session.run(labels_query, element_id=element_id)
                labels_record = labels_result.single()
                labels = labels_record['labels'] if labels_record else []
                
                city_details.append({
                    'element_id': element_id,
                    'id': props.get('id', 'N/A'),
                    'name': props.get('name', 'N/A'),
                    'state': props.get('state', 'N/A'),
                    'country': props.get('country', 'N/A'),
                    'poi_count': poi_count,
                    'labels': labels,
                    'properties': props
                })
            
            # Sort by POI count (descending) to identify primary node
            city_details.sort(key=lambda x: x['poi_count'], reverse=True)
            duplicates[key] = city_details
        
        return duplicates
    
    def generate_report(self, duplicates: Dict[str, List[Dict]]) -> str:
        """Generate detailed report of duplicate cities"""
        report = []
        report.append("=" * 80)
        report.append("DUPLICATE CITY NODES ANALYSIS")
        report.append("=" * 80)
        report.append("")
        report.append(f"Total cities with duplicates: {len(duplicates)}")
        report.append(f"Total duplicate nodes: {sum(len(cities) for cities in duplicates.values())}")
        report.append("")
        
        if not duplicates:
            report.append("✅ No duplicate cities found!")
            return "\n".join(report)
        
        # Summary table
        report.append("SUMMARY")
        report.append("-" * 80)
        report.append(f"{'City Name':<30} {'Duplicate Count':<20} {'Total POIs':<15} {'Primary Node POIs':<20}")
        report.append("-" * 80)
        
        for city_key, cities in sorted(duplicates.items()):
            total_pois = sum(c['poi_count'] for c in cities)
            primary_pois = cities[0]['poi_count'] if cities else 0
            report.append(f"{city_key:<30} {len(cities):<20} {total_pois:<15} {primary_pois:<20}")
        
        report.append("")
        
        # Detailed information
        report.append("=" * 80)
        report.append("DETAILED INFORMATION")
        report.append("=" * 80)
        report.append("")
        
        for city_key, cities in sorted(duplicates.items()):
            report.append(f"City: {city_key}")
            report.append("-" * 80)
            report.append(f"Number of duplicate nodes: {len(cities)}")
            report.append("")
            
            for i, city in enumerate(cities, 1):
                report.append(f"  Node {i} (Primary: {'✓' if i == 1 else '✗'}):")
                report.append(f"    Element ID: {city['element_id']}")
                report.append(f"    ID Property: {city['id']}")
                report.append(f"    State: {city['state']}")
                report.append(f"    Country: {city['country']}")
                report.append(f"    Labels: {', '.join(city['labels'])}")
                report.append(f"    POIs connected: {city['poi_count']:,}")
                
                # Show key properties
                props = city['properties']
                key_props = ['latitude', 'longitude', 'attractionCount', 'createdAt', 'updatedAt']
                shown_props = []
                for prop in key_props:
                    if prop in props and props[prop] is not None:
                        shown_props.append(f"{prop}={props[prop]}")
                if shown_props:
                    report.append(f"    Properties: {', '.join(shown_props)}")
                
                report.append("")
            
            # Recommendation
            primary = cities[0]
            others = cities[1:]
            total_other_pois = sum(c['poi_count'] for c in others)
            
            report.append(f"  Recommendation:")
            report.append(f"    Keep: Node 1 (Element ID: {primary['element_id']})")
            report.append(f"      - Has {primary['poi_count']:,} POIs")
            report.append(f"      - Labels: {', '.join(primary['labels'])}")
            report.append(f"    Merge: {len(others)} other node(s) with {total_other_pois:,} total POIs")
            report.append("")
            report.append("=" * 80)
            report.append("")
        
        return "\n".join(report)
    
    def generate_merge_queries(self, duplicates: Dict[str, List[Dict]]) -> str:
        """Generate Cypher queries to merge duplicate cities"""
        queries = []
        queries.append("-- Merge Duplicate City Nodes")
        queries.append("-- Generated automatically")
        queries.append("")
        
        for city_key, cities in sorted(duplicates.items()):
            if len(cities) < 2:
                continue
            
            primary = cities[0]
            others = cities[1:]
            
            queries.append(f"-- Merge duplicate cities for: {city_key}")
            queries.append(f"-- Primary node: {primary['element_id']} ({primary['poi_count']} POIs)")
            
            for other in others:
                queries.append("")
                queries.append(f"-- Moving relationships from node {other['element_id']} to primary node")
                queries.append("BEGIN")
                
                # Move LOCATED_IN relationships
                queries.append(f"""
// Move LOCATED_IN relationships
MATCH (poi:Entity)-[r:LOCATED_IN]->(c2:City)
WHERE elementId(c2) = '{other['element_id']}'
MATCH (c1:City)
WHERE elementId(c1) = '{primary['element_id']}'
MERGE (poi)-[:LOCATED_IN]->(c1)
DELETE r
""")
                
                # Move IN_STATE relationships
                queries.append(f"""
// Move IN_STATE relationships
MATCH (c2:City)-[r:IN_STATE]->(state:State)
WHERE elementId(c2) = '{other['element_id']}'
MATCH (c1:City)
WHERE elementId(c1) = '{primary['element_id']}'
WITH c1, state, r
WHERE NOT EXISTS {{ (c1)-[:IN_STATE]->(state) }}
MERGE (c1)-[:IN_STATE]->(state)
DELETE r
""")
                
                # Move IN_COUNTRY relationships
                queries.append(f"""
// Move IN_COUNTRY relationships
MATCH (c2:City)-[r:IN_COUNTRY]->(country:Country)
WHERE elementId(c2) = '{other['element_id']}'
MATCH (c1:City)
WHERE elementId(c1) = '{primary['element_id']}'
WITH c1, country, r
WHERE NOT EXISTS {{ (c1)-[:IN_COUNTRY]->(country) }}
MERGE (c1)-[:IN_COUNTRY]->(country)
DELETE r
""")
                
                # Copy properties from other to primary if primary is missing them
                queries.append(f"""
// Copy missing properties
MATCH (c2:City)
WHERE elementId(c2) = '{other['element_id']}'
MATCH (c1:City)
WHERE elementId(c1) = '{primary['element_id']}'
SET c1 += apoc.map.clean(c2, [], ['id'])
""")
                
                # Delete the duplicate node
                queries.append(f"""
// Delete duplicate node
MATCH (c2:City)
WHERE elementId(c2) = '{other['element_id']}'
DETACH DELETE c2
""")
                
                queries.append("COMMIT")
                queries.append("")
        
        return "\n".join(queries)


def main():
    """Main function"""
    finder = DuplicateCityFinder()
    
    try:
        print("🔍 Finding duplicate city nodes...")
        duplicates = finder.find_duplicate_cities()
        
        print(f"✓ Found {len(duplicates)} cities with duplicates")
        print(f"✓ Total duplicate nodes: {sum(len(cities) for cities in duplicates.values())}")
        print()
        
        # Generate report
        report = finder.generate_report(duplicates)
        print(report)
        
        # Save report
        report_file = script_dir / "duplicate_cities_report.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"\n✓ Report saved to: {report_file}")
        
        # Generate merge queries
        if duplicates:
            merge_queries = finder.generate_merge_queries(duplicates)
            merge_file = script_dir / "merge_duplicate_cities.cypher"
            with open(merge_file, 'w', encoding='utf-8') as f:
                f.write(merge_queries)
            print(f"✓ Merge queries saved to: {merge_file}")
            print("\n⚠️  Review the merge queries before executing!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        finder.close()


if __name__ == '__main__':
    main()

