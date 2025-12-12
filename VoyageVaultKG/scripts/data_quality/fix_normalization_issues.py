#!/usr/bin/env python3
"""
Fix city and state normalization issues in Neo4j database
- Normalizes state values to uppercase
- Fixes POI state property mismatches
- Fixes city name issues
"""
import sys
import os
from pathlib import Path
from typing import Dict

# Add parent directory to path
script_dir = Path(__file__).parent
parent_dir = script_dir.parent
sys.path.insert(0, str(parent_dir))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase


class NormalizationFixer:
    """Fix normalization issues in Neo4j database"""
    
    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run
        self.driver = GraphDatabase.driver(
            NEO4J_URI,
            auth=(NEO4J_USER, NEO4J_PASSWORD)
        )
        self.session = self.driver.session(database=NEO4J_DATABASE)
        self.results = []
    
    def close(self):
        """Close database connection"""
        if self.session:
            self.session.close()
        if self.driver:
            self.driver.close()
    
    def normalize_city_states(self) -> Dict:
        """Normalize all city state values to uppercase"""
        print(f"\n{'[DRY RUN] ' if self.dry_run else ''}Normalizing city state values...")
        print("-" * 80)
        
        # Get current state distribution
        query = """
        MATCH (c:City)
        WHERE c.state IS NOT NULL
        WITH c.state as state, count(c) as count
        RETURN state, count
        ORDER BY count DESC
        """
        result = self.session.run(query)
        before = {record['state']: record['count'] for record in result}
        
        print("Before normalization:")
        for state, count in sorted(before.items()):
            print(f"  {state}: {count:,} cities")
        
        if not self.dry_run:
            # Normalize all states to uppercase
            query = """
            MATCH (c:City)
            WHERE c.state IS NOT NULL AND c.state <> toUpper(c.state)
            SET c.state = toUpper(c.state)
            RETURN count(c) as updated
            """
            result = self.session.run(query)
            updated = result.single()['updated']
            print(f"\n✓ Updated {updated:,} city state values to uppercase")
            
            # Verify
            query = """
            MATCH (c:City)
            WHERE c.state IS NOT NULL
            WITH c.state as state, count(c) as count
            RETURN state, count
            ORDER BY count DESC
            """
            result = self.session.run(query)
            after = {record['state']: record['count'] for record in result}
            
            print("\nAfter normalization:")
            for state, count in sorted(after.items()):
                print(f"  {state}: {count:,} cities")
            
            return {
                'action': 'normalize_city_states',
                'updated': updated,
                'before': before,
                'after': after,
                'success': True
            }
        else:
            # Count what would be updated
            query = """
            MATCH (c:City)
            WHERE c.state IS NOT NULL AND c.state <> toUpper(c.state)
            RETURN count(c) as would_update
            """
            result = self.session.run(query)
            would_update = result.single()['would_update']
            print(f"\n[DRY RUN] Would update {would_update:,} city state values")
            
            return {
                'action': 'normalize_city_states',
                'updated': would_update,
                'before': before,
                'after': before,  # Same in dry run
                'success': True
            }
    
    def fix_poi_state_mismatches(self) -> Dict:
        """Fix POI state properties to match their city's state"""
        print(f"\n{'[DRY RUN] ' if self.dry_run else ''}Fixing POI state property mismatches...")
        print("-" * 80)
        
        # Count mismatches
        query = """
        MATCH (poi:Entity)-[:LOCATED_IN]->(city:City)
        WHERE poi.state IS NOT NULL AND poi.state <> city.state
        RETURN count(poi) as mismatch_count
        """
        result = self.session.run(query)
        mismatch_count = result.single()['mismatch_count']
        
        print(f"POIs with state mismatches: {mismatch_count:,}")
        
        if mismatch_count == 0:
            print("✅ No mismatches found")
            return {
                'action': 'fix_poi_state_mismatches',
                'updated': 0,
                'success': True
            }
        
        if not self.dry_run:
            # Update POI state to match city state
            query = """
            MATCH (poi:Entity)-[:LOCATED_IN]->(city:City)
            WHERE poi.state IS NOT NULL AND poi.state <> city.state
            SET poi.state = city.state
            RETURN count(poi) as updated
            """
            result = self.session.run(query)
            updated = result.single()['updated']
            print(f"✓ Updated {updated:,} POI state properties")
            
            # Verify
            query = """
            MATCH (poi:Entity)-[:LOCATED_IN]->(city:City)
            WHERE poi.state IS NOT NULL AND poi.state <> city.state
            RETURN count(poi) as remaining
            """
            result = self.session.run(query)
            remaining = result.single()['remaining']
            
            if remaining == 0:
                print("✅ All mismatches fixed")
            else:
                print(f"⚠️  {remaining:,} mismatches still remain")
            
            return {
                'action': 'fix_poi_state_mismatches',
                'updated': updated,
                'remaining': remaining,
                'success': remaining == 0
            }
        else:
            print(f"[DRY RUN] Would update {mismatch_count:,} POI state properties")
            return {
                'action': 'fix_poi_state_mismatches',
                'updated': mismatch_count,
                'success': True
            }
    
    def fix_city_name_issues(self) -> Dict:
        """Fix city name normalization issues"""
        print(f"\n{'[DRY RUN] ' if self.dry_run else ''}Fixing city name issues...")
        print("-" * 80)
        
        # Find cities with issues
        query = """
        MATCH (c:City)
        WHERE c.name IS NOT NULL
        AND (c.name <> trim(c.name) OR '  ' IN c.name)
        RETURN c.name as name, c.state as state, elementId(c) as element_id
        """
        result = self.session.run(query)
        issues = list(result)
        
        if not issues:
            print("✅ No city name issues found")
            return {
                'action': 'fix_city_name_issues',
                'updated': 0,
                'success': True
            }
        
        print(f"Found {len(issues)} cities with name issues:")
        for record in issues[:10]:
            print(f"  - \"{record['name']}\" ({record['state']})")
        if len(issues) > 10:
            print(f"  ... and {len(issues) - 10} more")
        
        if not self.dry_run:
            # Fix leading/trailing spaces
            query = """
            MATCH (c:City)
            WHERE c.name IS NOT NULL AND c.name <> trim(c.name)
            SET c.name = trim(c.name)
            RETURN count(c) as updated
            """
            result = self.session.run(query)
            updated_trim = result.single()['updated']
            
            # Fix multiple spaces
            query = """
            MATCH (c:City)
            WHERE c.name IS NOT NULL AND '  ' IN c.name
            SET c.name = replace(replace(c.name, '  ', ' '), '  ', ' ')
            RETURN count(c) as updated
            """
            result = self.session.run(query)
            updated_spaces = result.single()['updated']
            
            total_updated = updated_trim + updated_spaces
            print(f"✓ Fixed {total_updated:,} city names (trim: {updated_trim}, spaces: {updated_spaces})")
            
            return {
                'action': 'fix_city_name_issues',
                'updated': total_updated,
                'updated_trim': updated_trim,
                'updated_spaces': updated_spaces,
                'success': True
            }
        else:
            print(f"[DRY RUN] Would fix {len(issues)} city names")
            return {
                'action': 'fix_city_name_issues',
                'updated': len(issues),
                'success': True
            }
    
    def execute_fixes(self):
        """Execute all normalization fixes"""
        print("=" * 80)
        print(f"{'DRY RUN MODE' if self.dry_run else 'EXECUTING FIXES'}")
        print("=" * 80)
        
        # 1. Normalize city states
        result1 = self.normalize_city_states()
        self.results.append(result1)
        
        # 2. Fix POI state mismatches
        result2 = self.fix_poi_state_mismatches()
        self.results.append(result2)
        
        # 3. Fix city name issues
        result3 = self.fix_city_name_issues()
        self.results.append(result3)
        
        # Summary
        print("\n" + "=" * 80)
        print("SUMMARY")
        print("=" * 80)
        total_updated = sum(r.get('updated', 0) for r in self.results)
        print(f"Total items updated: {total_updated:,}")
        for result in self.results:
            print(f"  - {result['action']}: {result.get('updated', 0):,}")


def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Fix city and state normalization issues')
    parser.add_argument('--execute', action='store_true',
                       help='Execute fixes (default is dry-run)')
    args = parser.parse_args()
    
    dry_run = not args.execute
    
    if dry_run:
        print("⚠️  DRY RUN MODE - No changes will be made")
        print("   Use --execute flag to perform actual fixes")
        print()
    else:
        print("⚠️  EXECUTE MODE - Changes will be made to the database")
        response = input("Are you sure you want to proceed? (yes/no): ")
        if response.lower() != 'yes':
            print("Aborted.")
            return
    
    fixer = NormalizationFixer(dry_run=dry_run)
    
    try:
        fixer.execute_fixes()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        fixer.close()


if __name__ == '__main__':
    main()

