#!/usr/bin/env python3
"""
Check for city and state normalization issues in Neo4j database
Identifies inconsistencies in state codes, city names, and missing values
"""
import sys
import os
from pathlib import Path
from typing import Dict, List, Tuple
from collections import defaultdict, Counter

# Add parent directory to path
script_dir = Path(__file__).parent
parent_dir = script_dir.parent
sys.path.insert(0, str(parent_dir))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase


class NormalizationChecker:
    """Check city and state normalization issues"""
    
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
    
    def check_state_normalization(self) -> Dict:
        """Check for state normalization issues"""
        query = """
        MATCH (c:City)
        WHERE c.state IS NOT NULL
        RETURN c.state as state, count(c) as count
        ORDER BY count DESC, state
        """
        
        result = self.session.run(query)
        state_counts = {}
        state_variations = defaultdict(list)
        
        for record in result:
            state = record['state']
            count = record['count']
            state_counts[state] = count
            
            # Normalize for grouping
            normalized = state.upper().strip()
            state_variations[normalized].append((state, count))
        
        # Find variations
        variations = {}
        for normalized, states in state_variations.items():
            if len(states) > 1:
                variations[normalized] = states
        
        return {
            'state_counts': state_counts,
            'variations': variations,
            'total_states': len(state_counts),
            'unique_normalized': len(state_variations)
        }
    
    def check_city_name_issues(self) -> Dict:
        """Check for city name normalization issues"""
        query = """
        MATCH (c:City)
        WHERE c.name IS NOT NULL
        RETURN c.name as name, c.state as state, count(c) as count
        ORDER BY count DESC, name
        """
        
        result = self.session.run(query)
        issues = {
            'leading_trailing_spaces': [],
            'multiple_spaces': [],
            'inconsistent_casing': [],
            'special_characters': []
        }
        
        city_names = []
        for record in result:
            name = record['name']
            state = record['state']
            count = record['count']
            city_names.append((name, state, count))
            
            # Check for leading/trailing spaces
            if name != name.strip():
                issues['leading_trailing_spaces'].append((name, state, count))
            
            # Check for multiple consecutive spaces
            if '  ' in name:
                issues['multiple_spaces'].append((name, state, count))
            
            # Check for special characters (excluding common ones like hyphens, apostrophes)
            import re
            if re.search(r'[^\w\s\-\'\.]', name):
                issues['special_characters'].append((name, state, count))
        
        # Check for inconsistent casing (same name, different case)
        name_variations = defaultdict(list)
        for name, state, count in city_names:
            normalized = name.lower().strip()
            name_variations[normalized].append((name, state, count))
        
        for normalized, variations in name_variations.items():
            if len(set(v[0] for v in variations)) > 1:  # Different casings
                issues['inconsistent_casing'].append(variations)
        
        return issues
    
    def check_missing_values(self) -> Dict:
        """Check for missing city/state values"""
        query = """
        MATCH (c:City)
        RETURN 
            sum(CASE WHEN c.name IS NULL THEN 1 ELSE 0 END) as missing_name,
            sum(CASE WHEN c.state IS NULL THEN 1 ELSE 0 END) as missing_state,
            sum(CASE WHEN c.country IS NULL THEN 1 ELSE 0 END) as missing_country,
            count(c) as total_cities
        """
        
        result = self.session.run(query)
        record = result.single()
        
        return {
            'missing_name': record['missing_name'],
            'missing_state': record['missing_state'],
            'missing_country': record['missing_country'],
            'total_cities': record['total_cities']
        }
    
    def check_poi_city_state_consistency(self) -> Dict:
        """Check if POI city/state properties match their LOCATED_IN relationship"""
        query = """
        MATCH (poi:Entity)-[:LOCATED_IN]->(city:City)
        WHERE poi.city IS NOT NULL OR poi.state IS NOT NULL
        RETURN 
            sum(CASE WHEN poi.city IS NOT NULL AND poi.city <> city.name THEN 1 ELSE 0 END) as city_mismatch,
            sum(CASE WHEN poi.state IS NOT NULL AND poi.state <> city.state THEN 1 ELSE 0 END) as state_mismatch,
            count(poi) as total_pois_with_relationship
        """
        
        result = self.session.run(query)
        record = result.single()
        
        return {
            'city_mismatch': record['city_mismatch'],
            'state_mismatch': record['state_mismatch'],
            'total_pois_with_relationship': record['total_pois_with_relationship']
        }
    
    def generate_report(self) -> str:
        """Generate comprehensive normalization report"""
        report = []
        report.append("=" * 80)
        report.append("CITY AND STATE NORMALIZATION ANALYSIS")
        report.append("=" * 80)
        report.append("")
        
        # 1. State normalization
        report.append("=" * 80)
        report.append("1. STATE NORMALIZATION")
        report.append("=" * 80)
        report.append("")
        
        state_data = self.check_state_normalization()
        report.append(f"Total unique state values: {state_data['total_states']}")
        report.append(f"Unique normalized states: {state_data['unique_normalized']}")
        report.append("")
        
        if state_data['variations']:
            report.append("⚠️  STATE VARIATIONS FOUND (same state, different formats):")
            report.append("-" * 80)
            for normalized, variations in sorted(state_data['variations'].items()):
                report.append(f"\n  Normalized: {normalized}")
                for state, count in variations:
                    report.append(f"    - \"{state}\": {count:,} cities")
            report.append("")
        else:
            report.append("✅ No state variations found (all states use consistent format)")
            report.append("")
        
        report.append("All state values and counts:")
        report.append("-" * 80)
        for state, count in sorted(state_data['state_counts'].items(), key=lambda x: x[1], reverse=True):
            report.append(f"  {state:<20} {count:>5,} cities")
        report.append("")
        
        # 2. City name issues
        report.append("=" * 80)
        report.append("2. CITY NAME NORMALIZATION")
        report.append("=" * 80)
        report.append("")
        
        city_issues = self.check_city_name_issues()
        
        total_issues = sum(len(v) for v in city_issues.values() if isinstance(v, list))
        
        if total_issues == 0:
            report.append("✅ No city name normalization issues found")
            report.append("")
        else:
            if city_issues['leading_trailing_spaces']:
                report.append(f"⚠️  Cities with leading/trailing spaces: {len(city_issues['leading_trailing_spaces'])}")
                for name, state, count in city_issues['leading_trailing_spaces'][:10]:
                    report.append(f"    - \"{name}\" ({state}) - {count} nodes")
                report.append("")
            
            if city_issues['multiple_spaces']:
                report.append(f"⚠️  Cities with multiple consecutive spaces: {len(city_issues['multiple_spaces'])}")
                for name, state, count in city_issues['multiple_spaces'][:10]:
                    report.append(f"    - \"{name}\" ({state}) - {count} nodes")
                report.append("")
            
            if city_issues['inconsistent_casing']:
                report.append(f"⚠️  Cities with inconsistent casing: {len(city_issues['inconsistent_casing'])}")
                for variations in city_issues['inconsistent_casing'][:5]:
                    report.append(f"    Variations found:")
                    for name, state, count in variations:
                        report.append(f"      - \"{name}\" ({state}) - {count} nodes")
                report.append("")
            
            if city_issues['special_characters']:
                report.append(f"⚠️  Cities with unusual special characters: {len(city_issues['special_characters'])}")
                for name, state, count in city_issues['special_characters'][:10]:
                    report.append(f"    - \"{name}\" ({state}) - {count} nodes")
                report.append("")
        
        # 3. Missing values
        report.append("=" * 80)
        report.append("3. MISSING VALUES")
        report.append("=" * 80)
        report.append("")
        
        missing = self.check_missing_values()
        report.append(f"Total cities: {missing['total_cities']:,}")
        report.append(f"Missing name: {missing['missing_name']:,} ({missing['missing_name']/missing['total_cities']*100:.2f}%)")
        report.append(f"Missing state: {missing['missing_state']:,} ({missing['missing_state']/missing['total_cities']*100:.2f}%)")
        report.append(f"Missing country: {missing['missing_country']:,} ({missing['missing_country']/missing['total_cities']*100:.2f}%)")
        report.append("")
        
        if missing['missing_name'] == 0 and missing['missing_state'] == 0:
            report.append("✅ No missing critical values")
        else:
            report.append("⚠️  Some cities have missing values")
        report.append("")
        
        # 4. POI consistency
        report.append("=" * 80)
        report.append("4. POI CITY/STATE CONSISTENCY")
        report.append("=" * 80)
        report.append("")
        
        consistency = self.check_poi_city_state_consistency()
        report.append(f"Total POIs with LOCATED_IN relationship: {consistency['total_pois_with_relationship']:,}")
        report.append(f"City property mismatch: {consistency['city_mismatch']:,} POIs")
        report.append(f"State property mismatch: {consistency['state_mismatch']:,} POIs")
        report.append("")
        
        if consistency['city_mismatch'] == 0 and consistency['state_mismatch'] == 0:
            report.append("✅ All POI properties match their city relationships")
        else:
            mismatch_pct = (consistency['city_mismatch'] + consistency['state_mismatch']) / consistency['total_pois_with_relationship'] * 100
            report.append(f"⚠️  {mismatch_pct:.2f}% of POIs have mismatched city/state properties")
        report.append("")
        
        # Summary
        report.append("=" * 80)
        report.append("SUMMARY")
        report.append("=" * 80)
        report.append("")
        
        issues_found = []
        if state_data['variations']:
            issues_found.append(f"State variations: {len(state_data['variations'])}")
        if total_issues > 0:
            issues_found.append(f"City name issues: {total_issues}")
        if missing['missing_name'] > 0 or missing['missing_state'] > 0:
            issues_found.append(f"Missing values: {missing['missing_name'] + missing['missing_state']}")
        if consistency['city_mismatch'] > 0 or consistency['state_mismatch'] > 0:
            issues_found.append(f"POI mismatches: {consistency['city_mismatch'] + consistency['state_mismatch']}")
        
        if issues_found:
            report.append("⚠️  Issues found:")
            for issue in issues_found:
                report.append(f"  - {issue}")
        else:
            report.append("✅ No normalization issues found!")
        
        report.append("")
        
        return "\n".join(report)


def main():
    """Main function"""
    checker = NormalizationChecker()
    
    try:
        print("🔍 Checking city and state normalization...")
        report = checker.generate_report()
        print(report)
        
        # Save report
        report_file = script_dir / "city_state_normalization_report.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"✓ Report saved to: {report_file}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        checker.close()


if __name__ == '__main__':
    main()

