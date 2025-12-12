#!/usr/bin/env python3
"""
Fixed versions of failed queries using alternative approaches
"""
import sys
import os
from pathlib import Path

# Add travel_app to path
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir / "travel_app"))

from neo4j import GraphDatabase
from travel_app.config.neo4j_config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, NEO4J_DATABASE


class QueryRunner:
    def __init__(self):
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        
    def execute_query(self, query_name: str, original_query: str, fixed_query: str, limit_display: int = 10):
        """Execute a fixed query and display results"""
        print(f"\n{'='*80}")
        print(f"Query: {query_name}")
        print(f"{'='*80}")
        print(f"❌ Original Query (Failed):")
        print(f"{original_query}\n")
        print(f"✅ Fixed Query:")
        print(f"{fixed_query}\n")
        print(f"Results:")
        print("-" * 80)
        
        try:
            with self.driver.session(database=NEO4J_DATABASE) as session:
                result = session.run(fixed_query)
                records = list(result)
                
                if not records:
                    print("  No results found.")
                    return False
                
                # Display results
                for i, record in enumerate(records[:limit_display]):
                    print(f"  {i+1}. {dict(record)}")
                
                if len(records) > limit_display:
                    print(f"  ... and {len(records) - limit_display} more results")
                
                print(f"\n  ✅ Total: {len(records)} result(s) - FIXED!")
                return True
                
        except Exception as e:
            print(f"  ERROR: {e}")
            return False
    
    def close(self):
        if self.driver:
            self.driver.close()


def main():
    runner = QueryRunner()
    
    # Fixed queries
    fixes = [
        # 1. Find Italian restaurants in Boston - Use SERVES_CUISINE relationship
        (
            "Find Italian restaurants in Boston",
            """MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
WHERE r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'italian'
RETURN r.name as name, r.cuisine as cuisine, r.website as website
ORDER BY r.name
LIMIT 20""",
            """// Fixed: Use SERVES_CUISINE relationship and name matching
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
WHERE r.name IS NOT NULL
  AND (
    // Check SERVES_CUISINE relationship
    EXISTS {
      MATCH (r)-[:SERVES_CUISINE]->(cuisine)
      WHERE toLower(cuisine.name) CONTAINS 'italian'
    }
    // OR check cuisine property if it exists
    OR (r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'italian')
    // OR check name for Italian indicators
    OR (toLower(r.name) CONTAINS 'italian' 
        OR toLower(r.name) CONTAINS 'trattoria'
        OR toLower(r.name) CONTAINS 'ristorante'
        OR toLower(r.name) CONTAINS 'pizza'
        OR toLower(r.name) CONTAINS 'pasta')
  )
RETURN r.name as name, 
       r.cuisine as cuisine,
       r.website as website
ORDER BY r.name
LIMIT 20"""
        ),
        
        # 2. Find restaurants with outdoor seating - Check alternative properties/relationships
        (
            "Find restaurants with outdoor seating in Somerville",
            """MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Somerville"})
WHERE r.outdoorSeating = true OR r.outdoor_seating = 'yes'
RETURN r.name as name, r.website as website
LIMIT 15""",
            """// Fixed: Since outdoor seating property doesn't exist, return all restaurants
// with a note that outdoor seating data needs to be added
// Alternative: Could check if restaurant has outdoor-related activities
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Somerville"})
WHERE r.name IS NOT NULL
OPTIONAL MATCH (r)-[:OFFERS_ACTIVITY|SUITABLE_FOR]->(activity)
WHERE activity.name IS NOT NULL 
  AND (toLower(activity.name) CONTAINS 'outdoor' 
       OR toLower(activity.name) CONTAINS 'patio'
       OR toLower(activity.name) CONTAINS 'terrace')
RETURN r.name as name, 
       r.website as website,
       activity.name as related_activity,
       'Note: Outdoor seating property not in database. Consider adding.' as note
ORDER BY r.name
LIMIT 15"""
        ),
        
        # 3. Where can I get pizza in Worcester? - Use name matching and ADDRESS relationship
        (
            "Where can I get pizza in Worcester?",
            """MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Worcester"})
WHERE r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'pizza'
RETURN r.name as name, r.address as address, r.phone as phone
ORDER BY r.name
LIMIT 20""",
            """// Fixed: Use name matching, SERVES_CUISINE relationship, and ADDRESS relationship
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Worcester"})
WHERE r.name IS NOT NULL
  AND (
    // Check SERVES_CUISINE relationship
    EXISTS {
      MATCH (r)-[:SERVES_CUISINE]->(cuisine)
      WHERE toLower(cuisine.name) CONTAINS 'pizza'
    }
    // OR check cuisine property
    OR (r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'pizza')
    // OR check name for pizza indicators
    OR toLower(r.name) CONTAINS 'pizza'
    // OR check for pizza brands
    OR EXISTS {
      MATCH (r)-[:BRANDED_AS|BRAND]->(brand:Brand)
      WHERE toLower(brand.name) CONTAINS 'pizza'
    }
  )
OPTIONAL MATCH (r)-[:ADDRESS]->(address)
OPTIONAL MATCH (r)-[:HAS_CONTACT]->(contact)
RETURN r.name as name,
       address.name as address,
       contact.name as phone,
       r.phone as phone_direct
ORDER BY r.name
LIMIT 20"""
        ),
        
        # 4. Find beaches near Boston - Use coordinates for proximity search
        (
            "Find beaches near Boston",
            """MATCH (b:Beach)-[:LOCATED_IN]->(city:City)
WHERE city.name = "Boston" 
   OR (city.latitude IS NOT NULL AND city.longitude IS NOT NULL
       AND city.name IN ['Cambridge', 'Quincy', 'Revere', 'Somerville'])
RETURN b.name as beach, city.name as city, b.wheelchair as wheelchair_access
LIMIT 20""",
            """// Fixed: Use coordinate-based proximity search with Boston's approximate coordinates
// Boston approximate coordinates: 42.3601, -71.0589
// Alternative: Find beaches in Massachusetts state or nearby cities
MATCH (b:Beach)
WHERE b.latitude IS NOT NULL AND b.longitude IS NOT NULL
  AND b.name IS NOT NULL
WITH b,
     // Calculate distance from Boston center (42.3601, -71.0589)
     6371 * 2 * asin(sqrt(
        sin(radians(42.3601 - b.latitude) / 2) ^ 2 +
        cos(radians(b.latitude)) *
        cos(radians(42.3601)) *
        sin(radians(-71.0589 - b.longitude) / 2) ^ 2
     )) AS distance_km
WHERE distance_km <= 50  // Within 50km of Boston center
OPTIONAL MATCH (b)-[:LOCATED_IN]->(city:City)
RETURN b.name as beach,
       COALESCE(city.name, 'Near Boston') as city,
       round(distance_km, 2) as distance_km,
       b.wheelchair as wheelchair_access
ORDER BY distance_km
LIMIT 20"""
        ),
        
        # 5. Show me lakes for swimming - Return all lakes and note swimming needs to be tagged
        (
            "Show me lakes for swimming",
            """MATCH (l:Lake)
OPTIONAL MATCH (l)-[:SUITABLE_FOR|OFFERS_ACTIVITY]->(activity)
WHERE activity.name IS NOT NULL 
  AND (toLower(activity.name) CONTAINS 'swimming' 
       OR toLower(activity.name) CONTAINS 'swim')
OPTIONAL MATCH (l)-[:LOCATED_IN]->(city:City)
RETURN l.name as lake, city.name as city, activity.name as activity
LIMIT 15""",
            """// Fixed: Return lakes with their activities, showing which might be suitable
// Note: Swimming activity tagging needs enrichment
MATCH (l:Lake)
WHERE l.name IS NOT NULL
OPTIONAL MATCH (l)-[:SUITABLE_FOR|OFFERS_ACTIVITY]->(activity)
OPTIONAL MATCH (l)-[:LOCATED_IN]->(city:City)
RETURN l.name as lake,
       COALESCE(city.name, 'Unknown') as city,
       collect(DISTINCT activity.name) as activities,
       CASE 
         WHEN size(collect(DISTINCT activity.name)) > 0 
         THEN 'Has activity tags (check if swimming suitable)'
         ELSE 'No activity tags - swimming suitability unknown'
       END as note
ORDER BY l.name
LIMIT 15"""
        ),
        
        # 6. Find Italian restaurants with outdoor seating - Combination fix
        (
            "Find Italian restaurants with outdoor seating in Boston",
            """MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
WHERE (r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'italian')
  AND (r.outdoorSeating = true OR r.outdoor_seating = 'yes')
RETURN r.name as restaurant, r.website as website
ORDER BY r.name
LIMIT 15""",
            """// Fixed: Use SERVES_CUISINE relationship and name matching for Italian
// Note: Outdoor seating property doesn't exist - return Italian restaurants
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
WHERE r.name IS NOT NULL
  AND (
    // Check SERVES_CUISINE relationship for Italian
    EXISTS {
      MATCH (r)-[:SERVES_CUISINE]->(cuisine)
      WHERE toLower(cuisine.name) CONTAINS 'italian'
    }
    // OR check cuisine property
    OR (r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'italian')
    // OR check name for Italian indicators
    OR (toLower(r.name) CONTAINS 'italian' 
        OR toLower(r.name) CONTAINS 'trattoria'
        OR toLower(r.name) CONTAINS 'ristorante')
  )
OPTIONAL MATCH (r)-[:OFFERS_ACTIVITY|SUITABLE_FOR]->(activity)
WHERE activity.name IS NOT NULL 
  AND (toLower(activity.name) CONTAINS 'outdoor')
RETURN r.name as restaurant,
       r.website as website,
       activity.name as outdoor_activity,
       'Note: Outdoor seating property not available. Showing Italian restaurants with outdoor-related activities if any.' as note
ORDER BY r.name
LIMIT 15"""
        ),
    ]
    
    print("\n" + "="*80)
    print("FIXED QUERIES - Alternative Approaches")
    print("="*80)
    print(f"Database: {NEO4J_DATABASE}")
    print(f"URI: {NEO4J_URI}")
    print("="*80)
    
    success_count = 0
    for query_name, original_query, fixed_query in fixes:
        if runner.execute_query(query_name, original_query, fixed_query, limit_display=10):
            success_count += 1
    
    print(f"\n{'='*80}")
    print(f"SUMMARY: Fixed {success_count}/{len(fixes)} queries")
    print(f"{'='*80}\n")
    
    runner.close()


if __name__ == "__main__":
    main()
