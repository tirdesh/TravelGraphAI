#!/usr/bin/env python3
"""
Search for restaurants from data_gen.txt in the graph
Find matches by name similarity and coordinates
"""
import sys
import json
import re
from pathlib import Path
from typing import Dict, List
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


def find_restaurants_in_graph():
    """Find restaurants from data_gen.txt in the graph"""
    
    # Parse restaurants from file
    data_file = script_dir / "travel_app" / "data_gen.txt"
    with open(data_file, 'r') as f:
        content = f.read()
    
    # Fix JSON issues
    content = re.sub(r'"price_range_usd":\s*(\d+)-(\d+)', r'"price_range_usd": "\1-\2"', content)
    content = re.sub(r',(\s*[}\]])', r'\1', content)
    
    data = json.loads(content)
    restaurants_data = []
    
    if 'boston_restaurants_underrated' in data:
        for category, items in data['boston_restaurants_underrated'].items():
            for item in items:
                restaurants_data.append({
                    'name': item['name'],
                    'lat': item.get('coordinates', {}).get('lat'),
                    'lon': item.get('coordinates', {}).get('lng'),
                    'neighborhood': item.get('neighborhood'),
                    'description': item.get('description')
                })
    
    print(f"\n{'='*80}")
    print(f"SEARCHING FOR {len(restaurants_data)} RESTAURANTS IN GRAPH")
    print(f"{'='*80}\n")
    
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    
    try:
        with driver.session(database=NEO4J_DATABASE) as session:
            # Get all restaurants
            query = """
                MATCH (r:Restaurant)
                WHERE r.name IS NOT NULL
                RETURN r.id as id, r.name as name, r.latitude as lat, r.longitude as lon,
                       r.description as description, labels(r) as labels
                LIMIT 1000
            """
            result = session.run(query)
            all_restaurants = []
            for record in result:
                name = record['name']
                if isinstance(name, list):
                    name = name[0] if name else None
                if name:
                    all_restaurants.append({
                        'id': record['id'],
                        'name': name,
                        'lat': record.get('lat'),
                        'lon': record.get('lon'),
                        'description': record.get('description'),
                        'labels': record.get('labels', [])
                    })
            
            print(f"Found {len(all_restaurants)} restaurants in graph\n")
            
            # Search for each restaurant
            found_matches = []
            no_matches = []
            
            for i, search_rest in enumerate(restaurants_data, 1):
                search_name = search_rest['name']
                print(f"[{i}/{len(restaurants_data)}] Searching: {search_name}")
                
                matches = []
                
                # Search by name similarity
                for graph_rest in all_restaurants:
                    sim = similarity_score(search_name, graph_rest['name'])
                    distance = None
                    
                    if search_rest.get('lat') and graph_rest.get('lat'):
                        distance = haversine_distance(
                            search_rest['lat'], search_rest['lon'],
                            graph_rest['lat'], graph_rest['lon']
                        )
                    
                    # If high similarity or close distance, add as match
                    if sim >= 0.7 or (distance is not None and distance <= 0.5):
                        matches.append({
                            **graph_rest,
                            'similarity': sim,
                            'distance_km': distance
                        })
                
                # Sort by similarity and distance
                matches.sort(key=lambda x: (-x['similarity'], x.get('distance_km') or float('inf')))
                
                if matches:
                    best = matches[0]
                    print(f"  ✓ MATCH FOUND:")
                    print(f"    Name: {best['name']}")
                    print(f"    Similarity: {best['similarity']:.2%}")
                    if best.get('distance_km'):
                        print(f"    Distance: {best['distance_km']:.3f} km")
                    print(f"    ID: {best['id']}")
                    found_matches.append({
                        'search': search_rest,
                        'match': best,
                        'all_matches': matches[:3]
                    })
                else:
                    print(f"  ✗ No match found")
                    no_matches.append(search_rest)
                print()
            
            # Summary
            print(f"\n{'='*80}")
            print("SUMMARY")
            print(f"{'='*80}\n")
            print(f"Total searched: {len(restaurants_data)}")
            print(f"Matches found: {len(found_matches)}")
            print(f"No matches: {len(no_matches)}")
            
            if found_matches:
                print(f"\n{'='*80}")
                print("MATCHES FOUND")
                print(f"{'='*80}\n")
                for item in found_matches:
                    print(f"✓ {item['search']['name']} → {item['match']['name']}")
                    print(f"  Similarity: {item['match']['similarity']:.2%}, "
                          f"Distance: {item['match'].get('distance_km', 'N/A')}")
                    print(f"  ID: {item['match']['id']}\n")
            
            if no_matches:
                print(f"\n{'='*80}")
                print("NO MATCHES FOUND")
                print(f"{'='*80}\n")
                for rest in no_matches:
                    coords = f"({rest.get('lat')}, {rest.get('lon')})" if rest.get('lat') else "No coords"
                    print(f"  - {rest['name']} {coords}")
            
    finally:
        driver.close()


if __name__ == "__main__":
    find_restaurants_in_graph()
