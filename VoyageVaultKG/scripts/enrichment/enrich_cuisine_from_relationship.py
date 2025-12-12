#!/usr/bin/env python3
"""
Enrich cuisine property on Restaurant nodes from SERVES_CUISINE relationships
"""
import sys
import os
from pathlib import Path

# Add travel_app to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir / "travel_app"))

from neo4j import GraphDatabase
from travel_app.config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE


class CuisineEnricher:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        
    def check_current_state(self):
        """Check current state of cuisine data"""
        with self.driver.session(database=NEO4J_DATABASE) as session:
            # Check restaurants with cuisine property
            result = session.run("""
                MATCH (r:Restaurant)
                RETURN 
                    count(r) as total_restaurants,
                    sum(CASE WHEN r.cuisine IS NOT NULL THEN 1 ELSE 0 END) as with_cuisine_property,
                    sum(CASE WHEN EXISTS {
                        MATCH (r)-[:SERVES_CUISINE]->()
                    } THEN 1 ELSE 0 END) as with_cuisine_relationship
            """)
            stats = result.single()
            
            print("\n" + "="*80)
            print("CURRENT CUISINE DATA STATE")
            print("="*80)
            print(f"Total restaurants: {stats['total_restaurants']:,}")
            print(f"Restaurants with cuisine property: {stats['with_cuisine_property']:,}")
            print(f"Restaurants with SERVES_CUISINE relationship: {stats['with_cuisine_relationship']:,}")
            print(f"Restaurants missing cuisine property but have relationship: "
                  f"{stats['with_cuisine_relationship'] - stats['with_cuisine_property']:,}")
            
            return stats
    
    def enrich_cuisine_property(self, dry_run=True, batch_size=100):
        """
        Copy cuisine data from SERVES_CUISINE relationship to cuisine property
        
        Args:
            dry_run: If True, only show what would be updated
            batch_size: Number of restaurants to update per batch
        """
        print("\n" + "="*80)
        print(f"ENRICHING CUISINE PROPERTY {'(DRY RUN)' if dry_run else ''}")
        print("="*80)
        
        with self.driver.session(database=NEO4J_DATABASE) as session:
            # Find restaurants that have SERVES_CUISINE relationship but missing cuisine property
            # Also check for restaurants where property exists but might need updating from relationship
            query = """
                MATCH (r:Restaurant)-[:SERVES_CUISINE]->(cuisine)
                WHERE r.cuisine IS NULL OR r.cuisine = '' OR r.cuisine <> cuisine.name
                WITH r, collect(DISTINCT cuisine.name) as cuisine_names
                WHERE size(cuisine_names) > 0
                RETURN r.id as restaurant_id, 
                       r.name as restaurant_name,
                       r.cuisine as current_cuisine,
                       cuisine_names[0] as primary_cuisine,
                       cuisine_names as all_cuisines
                LIMIT $limit
            """
            
            result = session.run(query, limit=batch_size * 10)  # Get more for preview
            restaurants = [dict(record) for record in result]
            
            if not restaurants:
                print("No restaurants found that need enrichment.")
                return 0
            
            print(f"\nFound {len(restaurants)} restaurants to update")
            print("\nSample restaurants to be updated:")
            for i, r in enumerate(restaurants[:10]):
                print(f"  {i+1}. {r['restaurant_name']} → {r['primary_cuisine']}")
            
            if dry_run:
                print(f"\n⚠️  DRY RUN: Would update {len(restaurants)} restaurants")
                print("Run with dry_run=False to apply changes")
                return len(restaurants)
            
            # Update in batches
            updated = 0
            for i in range(0, len(restaurants), batch_size):
                batch = restaurants[i:i+batch_size]
                
                for restaurant in batch:
                    # Use primary cuisine (first one) for the property
                    # If multiple cuisines exist in relationship, join with semicolon (matching existing format)
                    cuisine_value = restaurant['primary_cuisine']
                    if len(restaurant['all_cuisines']) > 1:
                        # Multiple cuisines - join with semicolon like existing data
                        cuisine_value = ';'.join(sorted(restaurant['all_cuisines']))
                    
                    update_query = """
                        MATCH (r:Restaurant {id: $restaurant_id})
                        SET r.cuisine = $cuisine
                        RETURN r.name as name, r.cuisine as cuisine
                    """
                    
                    session.run(update_query, 
                              restaurant_id=restaurant['restaurant_id'],
                              cuisine=cuisine_value)
                    updated += 1
                
                if (i + batch_size) % (batch_size * 10) == 0:
                    print(f"  Updated {updated}/{len(restaurants)} restaurants...")
            
            print(f"\n✅ Successfully updated {updated} restaurants with cuisine property")
            return updated
    
    def verify_enrichment(self):
        """Verify the enrichment results"""
        with self.driver.session(database=NEO4J_DATABASE) as session:
            result = session.run("""
                MATCH (r:Restaurant)
                RETURN 
                    count(r) as total_restaurants,
                    sum(CASE WHEN r.cuisine IS NOT NULL THEN 1 ELSE 0 END) as with_cuisine_property
            """)
            stats = result.single()
            
            print("\n" + "="*80)
            print("VERIFICATION - After Enrichment")
            print("="*80)
            print(f"Total restaurants: {stats['total_restaurants']:,}")
            print(f"Restaurants with cuisine property: {stats['with_cuisine_property']:,}")
            print(f"Coverage: {(stats['with_cuisine_property'] / stats['total_restaurants'] * 100):.1f}%")
            
            # Show sample enriched restaurants
            result2 = session.run("""
                MATCH (r:Restaurant)
                WHERE r.cuisine IS NOT NULL
                RETURN r.name as name, r.cuisine as cuisine
                LIMIT 10
            """)
            
            print("\nSample enriched restaurants:")
            for record in result2:
                print(f"  - {record['name']}: {record['cuisine']}")
    
    def close(self):
        if self.driver:
            self.driver.close()


def main():
    enricher = CuisineEnricher()
    
    try:
        # Check current state
        stats = enricher.check_current_state()
        
        # Run dry run first
        print("\n" + "="*80)
        print("STEP 1: Dry Run")
        print("="*80)
        count = enricher.enrich_cuisine_property(dry_run=True, batch_size=100)
        
        if count > 0:
            # Ask for confirmation
            print("\n" + "="*80)
            print("STEP 2: Apply Changes")
            print("="*80)
            response = input(f"\nUpdate {count} restaurants? (yes/no): ").strip().lower()
            
            if response == 'yes':
                enricher.enrich_cuisine_property(dry_run=False, batch_size=100)
                enricher.verify_enrichment()
            else:
                print("Enrichment cancelled.")
        else:
            print("\nNo restaurants need enrichment.")
    
    finally:
        enricher.close()


if __name__ == "__main__":
    main()
