#!/usr/bin/env python3
"""
Find unmatched attractions in the graph - check if they exist with different names
or similar names/coordinates for manual review
"""
import sys
import json
from pathlib import Path
from typing import Dict, List, Optional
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


class UnmatchedAttractionFinder:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        
    def find_in_graph(self, attr_name: str, lat: Optional[float] = None, lon: Optional[float] = None) -> List[Dict]:
        """Find potential matches in graph using multiple strategies"""
        results = []
        
        with self.driver.session(database=NEO4J_DATABASE) as session:
            # Strategy 1: Exact name match - handle array properties in Python
            query1 = """
                MATCH (e:Entity)
                WHERE e.name IS NOT NULL
                RETURN e.id as id, e.name as name, e.latitude as lat, e.longitude as lon,
                       labels(e) as labels, e.website as website
                LIMIT 100
            """
            result1 = session.run(query1)
            for record in result1:
                # Handle array properties
                node_name = record['name']
                if isinstance(node_name, list):
                    node_name = node_name[0] if node_name else None
                if not node_name or node_name != attr_name:
                    continue
                
                distance = None
                if lat and lon and record.get('lat') and record.get('lon'):
                    distance = haversine_distance(lat, lon, record['lat'], record['lon'])
                results.append({
                    'type': 'exact_name',
                    'id': record['id'],
                    'name': node_name,
                    'similarity': 1.0,
                    'distance_km': distance,
                    'lat': record.get('lat'),
                    'lon': record.get('lon'),
                    'labels': record.get('labels', []),
                    'website': record.get('website')
                })
            
            # Strategy 2: Contains match - handle array properties in Python
            query2 = """
                MATCH (e:Entity)
                WHERE e.name IS NOT NULL
                RETURN e.id as id, e.name as name, e.latitude as lat, e.longitude as lon,
                       labels(e) as labels, e.website as website
                LIMIT 500
            """
            # Try full name first
            result2 = session.run(query2)
            for record in result2:
                # Skip if already found
                if any(r['id'] == record['id'] for r in results):
                    continue
                
                # Handle array properties
                node_name = record['name']
                if isinstance(node_name, list):
                    node_name = node_name[0] if node_name else None
                if not node_name:
                    continue
                    
                node_name_str = str(node_name).lower()
                search_term = attr_name.lower()
                
                # Check contains match
                if search_term in node_name_str or node_name_str in search_term:
                    sim = similarity_score(attr_name, node_name)
                    distance = None
                    if lat and lon and record.get('lat') and record.get('lon'):
                        distance = haversine_distance(lat, lon, record['lat'], record['lon'])
                    
                    results.append({
                        'type': 'contains_match',
                        'id': record['id'],
                        'name': node_name,
                        'similarity': sim,
                        'distance_km': distance,
                        'lat': record.get('lat'),
                        'lon': record.get('lon'),
                        'labels': record.get('labels', []),
                        'website': record.get('website')
                    })
            
            # Strategy 3: Keyword matching (split name into words)
            keywords = attr_name.lower().split()
            if len(keywords) > 1:
                # Use same query as strategy 2, filter by keywords
                result3 = session.run(query2)
                for record in result3:
                    # Skip if already found
                    if any(r['id'] == record['id'] for r in results):
                        continue
                    
                    # Handle array properties
                    node_name = record['name']
                    if isinstance(node_name, list):
                        node_name = node_name[0] if node_name else None
                    if not node_name:
                        continue
                    
                    node_name_str = str(node_name).lower()
                    # Check if key keywords match
                    search_keywords = ' '.join(keywords[:3])
                    if search_keywords in node_name_str:
                        sim = similarity_score(attr_name, node_name)
                        distance = None
                        if lat and lon and record.get('lat') and record.get('lon'):
                            distance = haversine_distance(lat, lon, record['lat'], record['lon'])
                        
                        results.append({
                            'type': 'keyword_match',
                            'id': record['id'],
                            'name': node_name,
                            'similarity': sim,
                            'distance_km': distance,
                            'lat': record.get('lat'),
                            'lon': record.get('lon'),
                            'labels': record.get('labels', []),
                            'website': record.get('website')
                        })
            
            # Strategy 4: Coordinate proximity (if coordinates available)
            if lat and lon:
                query4 = """
                    MATCH (e:Entity)
                    WHERE e.latitude IS NOT NULL AND e.longitude IS NOT NULL
                    WITH e,
                         6371 * 2 * atan2(
                           sqrt(
                             sin(radians($lat - e.latitude) / 2) ^ 2 +
                             cos(radians(e.latitude)) *
                             cos(radians($lat)) *
                             sin(radians($lon - e.longitude) / 2) ^ 2
                           ),
                           sqrt(1 - (
                             sin(radians($lat - e.latitude) / 2) ^ 2 +
                             cos(radians(e.latitude)) *
                             cos(radians($lat)) *
                             sin(radians($lon - e.longitude) / 2) ^ 2
                           ))
                         ) AS distance_km
                    WHERE distance_km <= 1.0
                    RETURN e.id as id, e.name as name,
                           e.latitude as lat, e.longitude as lon,
                           labels(e) as labels, e.website as website, distance_km
                    ORDER BY distance_km
                    LIMIT 10
                """
                result4 = session.run(query4, lat=lat, lon=lon)
                for record in result4:
                    # Skip if already found
                    if any(r['id'] == record['id'] for r in results):
                        continue
                    
                    # Handle array properties
                    node_name = record.get('name')
                    if isinstance(node_name, list):
                        node_name = node_name[0] if node_name else 'Unknown'
                    name = node_name if node_name else 'Unknown'
                    sim = similarity_score(attr_name, name)
                    
                    results.append({
                        'type': 'coordinate_proximity',
                        'id': record['id'],
                        'name': name,
                        'similarity': sim,
                        'distance_km': record.get('distance_km'),
                        'lat': record.get('lat'),
                        'lon': record.get('lon'),
                        'labels': record.get('labels', []),
                        'website': record.get('website')
                    })
        
        # Sort by similarity and distance
        results.sort(key=lambda x: (
            -x.get('similarity', 0),  # Higher similarity first
            x.get('distance_km') if x.get('distance_km') is not None else float('inf')
        ))
        
        return results[:10]  # Return top 10 matches
    
    def analyze_unmatched(self, unmatched_attractions: List[Dict]) -> Dict:
        """Analyze all unmatched attractions"""
        print(f"\n{'='*80}")
        print(f"ANALYZING {len(unmatched_attractions)} UNMATCHED ATTRACTIONS")
        print(f"{'='*80}\n")
        
        analysis = {
            'found_exact': [],
            'found_similar': [],
            'not_found': [],
            'all_results': []
        }
        
        for i, attr in enumerate(unmatched_attractions, 1):
            name = attr['name']
            lat = attr.get('latitude')
            lon = attr.get('longitude')
            
            print(f"[{i}/{len(unmatched_attractions)}] Analyzing: {name}")
            if lat and lon:
                print(f"  Coordinates: ({lat}, {lon})")
            
            matches = self.find_in_graph(name, lat, lon)
            
            result_entry = {
                'search_name': name,
                'search_coords': {'lat': lat, 'lon': lon},
                'matches': matches
            }
            analysis['all_results'].append(result_entry)
            
            if not matches:
                print(f"  ❌ NOT FOUND in graph")
                analysis['not_found'].append(attr)
            else:
                # Check for exact or very similar matches
                best_match = matches[0]
                if best_match['similarity'] >= 0.9 or best_match.get('distance_km', float('inf')) < 0.2:
                    print(f"  ✅ LIKELY MATCH FOUND:")
                    analysis['found_exact'].append({
                        'search': attr,
                        'match': best_match
                    })
                else:
                    print(f"  ⚠️  SIMILAR NODES FOUND:")
                    analysis['found_similar'].append({
                        'search': attr,
                        'matches': matches[:3]  # Top 3 matches
                    })
                
                # Print top matches
                for j, match in enumerate(matches[:3], 1):
                    sim_str = f"{match['similarity']:.2%}"
                    dist_str = f"{match['distance_km']:.3f} km" if match.get('distance_km') else "N/A"
                    print(f"    {j}. {match['name']}")
                    print(f"       Type: {match['type']}, Similarity: {sim_str}, Distance: {dist_str}")
                    print(f"       Labels: {match.get('labels', [])}")
                    if match.get('website'):
                        print(f"       Website: {match['website']}")
                print()
        
        return analysis
    
    def generate_report(self, analysis: Dict, output_file: str):
        """Generate a detailed report"""
        report = []
        report.append("# Unmatched Attractions Analysis Report\n")
        report.append(f"**Date**: 2025-12-10\n")
        report.append(f"**Total Unmatched**: {len(analysis['all_results'])}\n\n")
        
        report.append("---\n\n")
        report.append("## ✅ Likely Matches Found (High Similarity/Close Distance)\n\n")
        
        if analysis['found_exact']:
            for item in analysis['found_exact']:
                search = item['search']
                match = item['match']
                report.append(f"### {search['name']}\n\n")
                report.append(f"**Search**: {search['name']}\n")
                if search.get('latitude'):
                    report.append(f"**Coordinates**: ({search['latitude']}, {search['longitude']})\n\n")
                report.append(f"**✅ MATCH FOUND**:\n")
                report.append(f"- **Name**: {match['name']}\n")
                report.append(f"- **Similarity**: {match['similarity']:.2%}\n")
                if match.get('distance_km'):
                    report.append(f"- **Distance**: {match['distance_km']:.3f} km\n")
                report.append(f"- **Labels**: {', '.join(match.get('labels', []))}\n")
                if match.get('website'):
                    report.append(f"- **Website**: {match['website']}\n")
                report.append(f"- **Node ID**: `{match['id']}`\n\n")
        else:
            report.append("None found.\n\n")
        
        report.append("---\n\n")
        report.append("## ⚠️ Similar Nodes Found (Manual Review Needed)\n\n")
        
        if analysis['found_similar']:
            for item in analysis['found_similar']:
                search = item['search']
                matches = item['matches']
                report.append(f"### {search['name']}\n\n")
                report.append(f"**Search**: {search['name']}\n")
                if search.get('latitude'):
                    report.append(f"**Coordinates**: ({search['latitude']}, {search['longitude']})\n\n")
                report.append(f"**Possible Matches**:\n\n")
                for i, match in enumerate(matches, 1):
                    report.append(f"{i}. **{match['name']}**\n")
                    report.append(f"   - Similarity: {match['similarity']:.2%}\n")
                    if match.get('distance_km'):
                        report.append(f"   - Distance: {match['distance_km']:.3f} km\n")
                    report.append(f"   - Type: {match['type']}\n")
                    report.append(f"   - Labels: {', '.join(match.get('labels', []))}\n")
                    if match.get('website'):
                        report.append(f"   - Website: {match['website']}\n")
                    report.append(f"   - Node ID: `{match['id']}`\n\n")
        else:
            report.append("None found.\n\n")
        
        report.append("---\n\n")
        report.append("## ❌ Not Found in Graph\n\n")
        
        if analysis['not_found']:
            for attr in analysis['not_found']:
                report.append(f"- **{attr['name']}**")
                if attr.get('latitude'):
                    report.append(f" - Coordinates: ({attr['latitude']}, {attr['longitude']})")
                report.append("\n")
        else:
            report.append("All attractions found!\n")
        
        report.append("\n---\n\n")
        report.append("## Summary\n\n")
        report.append(f"- **Likely Matches**: {len(analysis['found_exact'])}\n")
        report.append(f"- **Similar Nodes (Review)**: {len(analysis['found_similar'])}\n")
        report.append(f"- **Not Found**: {len(analysis['not_found'])}\n")
        
        with open(output_file, 'w') as f:
            f.write(''.join(report))
        
        print(f"\n{'='*80}")
        print(f"REPORT GENERATED: {output_file}")
        print(f"{'='*80}\n")
    
    def close(self):
        if self.driver:
            self.driver.close()


def get_unmatched_attractions():
    """Get list of unmatched attractions from ENRICHMENT_RESULTS.md or hardcoded"""
    # From the enrichment results
    unmatched = [
        {"name": "Freedom Trail", "latitude": 42.355, "longitude": -71.063},
        {"name": "Old North Church", "latitude": 42.366, "longitude": -71.054},
        {"name": "Museum of Fine Arts, Boston", "latitude": 42.339, "longitude": -71.094},
        {"name": "Isabella Stewart Gardner Museum", "latitude": 42.338, "longitude": -71.099},
        {"name": "Museum of Science, Boston", "latitude": 42.367, "longitude": -71.07},
        {"name": "Harvard University (Campus Visit)", "latitude": 42.377, "longitude": -71.116},
        {"name": "Charles River Esplanade", "latitude": 42.357, "longitude": -71.074},
        {"name": "Castle Island & Fort Independence", "latitude": 42.337, "longitude": -71.012},
        {"name": "Beacon Hill", "latitude": 42.358, "longitude": -71.067},
        {"name": "Fenway Park", "latitude": 42.346, "longitude": -71.098},
        {"name": "Boston Symphony Hall", "latitude": 42.343, "longitude": -71.085},
        {"name": "Boston Harborwalk", "latitude": 42.36, "longitude": -71.047},
        {"name": "Harvard Museum of Natural History - Glass Flowers", "latitude": 42.3739, "longitude": -71.1154},
        {"name": "Fenway Victory Gardens", "latitude": 42.3445, "longitude": -71.097},
        {"name": "Jamaica Plain", "latitude": 42.3097, "longitude": -71.1203},
        {"name": "Chinatown Gate & Paifang", "latitude": 42.3505, "longitude": -71.0625},
        {"name": "Reading Street (Jamaica Plain)", "latitude": 42.312, "longitude": -71.109},
        {"name": "Prudential Center Skywalk Observatory", "latitude": 42.347, "longitude": -71.0754},
    ]
    return unmatched


def main():
    finder = UnmatchedAttractionFinder()
    
    try:
        # Get unmatched attractions
        unmatched = get_unmatched_attractions()
        
        # Analyze
        analysis = finder.analyze_unmatched(unmatched)
        
        # Generate report
        output_file = script_dir / "UNMATCHED_ATTRACTIONS_ANALYSIS.md"
        finder.generate_report(analysis, str(output_file))
        
        # Print summary
        print(f"\n{'='*80}")
        print("ANALYSIS SUMMARY")
        print(f"{'='*80}\n")
        print(f"Total analyzed: {len(unmatched)}")
        print(f"✅ Likely matches found: {len(analysis['found_exact'])}")
        print(f"⚠️  Similar nodes (review needed): {len(analysis['found_similar'])}")
        print(f"❌ Not found: {len(analysis['not_found'])}")
        print(f"\nDetailed report: {output_file}")
        
    finally:
        finder.close()


if __name__ == "__main__":
    main()
