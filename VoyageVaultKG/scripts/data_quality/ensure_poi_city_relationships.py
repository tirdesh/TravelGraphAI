#!/usr/bin/env python3
"""
Ensure all POIs with city property also have LOCATED_IN relationship
Finds POIs with city property but missing relationship and creates them
"""
import sys
import os
from pathlib import Path
from typing import Dict, List

# Add parent directory to path
script_dir = Path(__file__).parent
parent_dir = script_dir.parent
sys.path.insert(0, str(parent_dir))

from config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE
from neo4j import GraphDatabase


class POICityRelationshipFixer:
    """Fix missing LOCATED_IN relationships for POIs with city property"""
    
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
    
    def find_pois_missing_relationship(self) -> Dict:
        """Find POIs with city property but no LOCATED_IN relationship"""
        print(f"\n{'[DRY RUN] ' if self.dry_run else ''}Finding POIs with city property but missing LOCATED_IN relationship...")
        print("-" * 80)
        
        # Find POIs with city property but no relationship
        query = """
        MATCH (poi:Entity)
        WHERE poi.city IS NOT NULL
        AND NOT EXISTS {
            (poi)-[:LOCATED_IN]->(:City)
        }
        RETURN count(poi) as missing_count
        """
        result = self.session.run(query)
        missing_count = result.single()['missing_count']
        
        print(f"POIs with city property but no LOCATED_IN relationship: {missing_count:,}")
        
        if missing_count == 0:
            print("✅ All POIs with city property already have LOCATED_IN relationship")
            return {
                'missing_count': 0,
                'created': 0,
                'failed': 0,
                'success': True
            }
        
        # Get sample of missing POIs
        query = """
        MATCH (poi:Entity)
        WHERE poi.city IS NOT NULL
        AND NOT EXISTS {
            (poi)-[:LOCATED_IN]->(:City)
        }
        RETURN poi.name as name, poi.city as city, poi.state as state, labels(poi) as labels
        LIMIT 10
        """
        result = self.session.run(query)
        samples = list(result)
        
        print("\nSample POIs missing relationships:")
        for i, record in enumerate(samples, 1):
            print(f"  {i}. {record['name'] or 'Unnamed'} - City: {record['city']}, State: {record['state']}")
            print(f"     Labels: {', '.join(record['labels'])}")
        
        if missing_count > 10:
            print(f"  ... and {missing_count - 10:,} more")
        
        return {
            'missing_count': missing_count,
            'samples': samples
        }
    
    def create_missing_relationships(self) -> Dict:
        """Create LOCATED_IN relationships for POIs with city property"""
        print(f"\n{'[DRY RUN] ' if self.dry_run else ''}Creating missing LOCATED_IN relationships...")
        print("-" * 80)
        
        # Find and create relationships
        # Match POI with city property, find matching city node, create relationship
        if not self.dry_run:
            query = """
            MATCH (poi:Entity)
            WHERE poi.city IS NOT NULL
            AND NOT EXISTS {
                (poi)-[:LOCATED_IN]->(:City)
            }
            MATCH (city:City {name: poi.city})
            WHERE (poi.state IS NULL OR poi.state = city.state)
            MERGE (poi)-[:LOCATED_IN]->(city)
            SET poi.state = city.state
            RETURN count(poi) as created
            """
            result = self.session.run(query)
            created = result.single()['created']
            print(f"✓ Created {created:,} LOCATED_IN relationships")
            
            # Check for POIs that still couldn't be matched
            query = """
            MATCH (poi:Entity)
            WHERE poi.city IS NOT NULL
            AND NOT EXISTS {
                (poi)-[:LOCATED_IN]->(:City)
            }
            RETURN count(poi) as remaining
            """
            result = self.session.run(query)
            remaining = result.single()['remaining']
            
            if remaining > 0:
                print(f"⚠️  {remaining:,} POIs still missing relationships (city name doesn't match any City node)")
                
                # Get details of unmatched POIs
                query = """
                MATCH (poi:Entity)
                WHERE poi.city IS NOT NULL
                AND NOT EXISTS {
                    (poi)-[:LOCATED_IN]->(:City)
                }
                WITH poi.city as city_name, collect(poi.name)[0..5] as sample_names, count(poi) as count
                RETURN city_name, sample_names, count
                ORDER BY count DESC
                LIMIT 10
                """
                result = self.session.run(query)
                unmatched = list(result)
                
                print("\nUnmatched city names (no matching City node found):")
                for record in unmatched:
                    print(f"  - \"{record['city_name']}\": {record['count']} POIs")
                    print(f"    Examples: {', '.join([n or 'Unnamed' for n in record['sample_names']])}")
            
            return {
                'created': created,
                'remaining': remaining,
                'success': remaining == 0
            }
        else:
            # Dry run - first get total missing
            query_total = """
            MATCH (poi:Entity)
            WHERE poi.city IS NOT NULL
            AND NOT EXISTS {
                (poi)-[:LOCATED_IN]->(:City)
            }
            RETURN count(poi) as total_missing
            """
            result_total = self.session.run(query_total)
            total_missing = result_total.single()['total_missing']
            
            # Count what would be created (can be matched)
            query = """
            MATCH (poi:Entity)
            WHERE poi.city IS NOT NULL
            AND NOT EXISTS {
                (poi)-[:LOCATED_IN]->(:City)
            }
            MATCH (city:City {name: poi.city})
            WHERE (poi.state IS NULL OR poi.state = city.state)
            RETURN count(poi) as would_create
            """
            result = self.session.run(query)
            record = result.single()
            would_create = record['would_create'] if record else 0
            
            # Unmatched = total missing - can be matched
            would_fail = total_missing - would_create
            
            print(f"[DRY RUN] Would create {would_create:,} relationships")
            if would_fail > 0:
                print(f"[DRY RUN] {would_fail:,} POIs would remain unmatched (no matching City node)")
            
            return {
                'created': would_create,
                'remaining': would_fail,
                'success': would_fail == 0
            }
    
    def verify_results(self) -> Dict:
        """Verify that relationships were created correctly"""
        print(f"\n{'[DRY RUN] ' if self.dry_run else ''}Verifying results...")
        print("-" * 80)
        
        # Count POIs with city property
        query = """
        MATCH (poi:Entity)
        WHERE poi.city IS NOT NULL
        RETURN count(poi) as total_with_city
        """
        result = self.session.run(query)
        total_with_city = result.single()['total_with_city']
        
        # Count POIs with city property AND relationship
        query = """
        MATCH (poi:Entity)
        WHERE poi.city IS NOT NULL
        AND EXISTS {
            (poi)-[:LOCATED_IN]->(:City)
        }
        RETURN count(poi) as with_relationship
        """
        result = self.session.run(query)
        with_relationship = result.single()['with_relationship']
        
        # Count POIs with city property but NO relationship
        query = """
        MATCH (poi:Entity)
        WHERE poi.city IS NOT NULL
        AND NOT EXISTS {
            (poi)-[:LOCATED_IN]->(:City)
        }
        RETURN count(poi) as missing_relationship
        """
        result = self.session.run(query)
        missing_relationship = result.single()['missing_relationship']
        
        coverage = (with_relationship / total_with_city * 100) if total_with_city > 0 else 0
        
        print(f"Total POIs with city property: {total_with_city:,}")
        print(f"POIs with LOCATED_IN relationship: {with_relationship:,} ({coverage:.2f}%)")
        print(f"POIs missing relationship: {missing_relationship:,}")
        
        if missing_relationship == 0:
            print("✅ All POIs with city property now have LOCATED_IN relationship")
        else:
            print(f"⚠️  {missing_relationship:,} POIs still missing relationships")
        
        return {
            'total_with_city': total_with_city,
            'with_relationship': with_relationship,
            'missing_relationship': missing_relationship,
            'coverage': coverage
        }
    
    def execute_fixes(self):
        """Execute all fixes"""
        print("=" * 80)
        print(f"{'DRY RUN MODE' if self.dry_run else 'EXECUTING FIXES'}")
        print("=" * 80)
        
        # 1. Find missing relationships
        missing = self.find_pois_missing_relationship()
        self.results.append(missing)
        
        if missing['missing_count'] > 0:
            # 2. Create missing relationships
            created = self.create_missing_relationships()
            self.results.append(created)
        
        # 3. Verify results
        verification = self.verify_results()
        self.results.append(verification)
        
        # Summary
        print("\n" + "=" * 80)
        print("SUMMARY")
        print("=" * 80)
        if 'created' in self.results[1]:
            print(f"Relationships created: {self.results[1]['created']:,}")
            if self.results[1]['remaining'] > 0:
                print(f"Unmatched POIs: {self.results[1]['remaining']:,}")
        print(f"Final coverage: {verification['coverage']:.2f}%")


def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Ensure POIs with city property have LOCATED_IN relationship')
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
    
    fixer = POICityRelationshipFixer(dry_run=dry_run)
    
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

