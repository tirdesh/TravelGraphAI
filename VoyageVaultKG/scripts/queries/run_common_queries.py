#!/usr/bin/env python3
"""
Run common and frequent Cypher queries on the WorldKG Knowledge Graph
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
        
    def execute_query(self, query_name: str, query: str, limit_display: int = 10):
        """Execute a query and display results"""
        print(f"\n{'='*80}")
        print(f"Query: {query_name}")
        print(f"{'='*80}")
        print(f"Cypher:\n{query}\n")
        print(f"Results:")
        print("-" * 80)
        
        try:
            with self.driver.session(database=NEO4J_DATABASE) as session:
                result = session.run(query)
                records = list(result)
                
                if not records:
                    print("  No results found.")
                    return
                
                # Display results (limit to first few for readability)
                for i, record in enumerate(records[:limit_display]):
                    print(f"  {i+1}. {dict(record)}")
                
                if len(records) > limit_display:
                    print(f"  ... and {len(records) - limit_display} more results")
                
                print(f"\n  Total: {len(records)} result(s)")
                
        except Exception as e:
            print(f"  ERROR: {e}")
    
    def close(self):
        if self.driver:
            self.driver.close()


def main():
    runner = QueryRunner()
    
    # Define common/frequent queries
    queries = [
        # 1. Basic Stats
        ("Database Statistics", """
            MATCH (n)
            WITH labels(n) as node_labels, count(n) as count
            UNWIND node_labels as label
            WITH label, sum(count) as total
            RETURN label, total
            ORDER BY total DESC
            LIMIT 10
        """),
        
        # 2. Top Cities by POI Count
        ("Top 10 Cities by Number of Attractions", """
            MATCH (poi:Entity)-[:LOCATED_IN]->(city:City)
            WITH city, count(poi) as poi_count
            RETURN city.name as city_name, 
                   city.state as state, 
                   poi_count
            ORDER BY poi_count DESC
            LIMIT 10
        """),
        
        # 3. Restaurants in Boston
        ("Restaurants in Boston", """
            MATCH (restaurant:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
            RETURN restaurant.name as name,
                   restaurant.cuisine as cuisine,
                   restaurant.website as website
            ORDER BY restaurant.name
            LIMIT 20
        """),
        
        # 4. Museums with Websites
        ("Museums with Website Information", """
            MATCH (museum:Museum)
            WHERE museum.website IS NOT NULL
            OPTIONAL MATCH (museum)-[:LOCATED_IN]->(city:City)
            RETURN museum.name as name,
                   city.name as city,
                   museum.website as website
            ORDER BY museum.name
            LIMIT 20
        """),
        
        # 5. Restaurants by Cuisine Type
        ("Most Common Restaurant Cuisines", """
            MATCH (r:Restaurant)
            WHERE r.cuisine IS NOT NULL
            WITH r.cuisine as cuisine, count(r) as count
            RETURN cuisine, count
            ORDER BY count DESC
            LIMIT 15
        """),
        
        # 6. Geographic Hierarchy (City -> State -> Country)
        ("Geographic Hierarchy: Cities in States", """
            MATCH (city:City)-[:IN_STATE]->(state:State)
            OPTIONAL MATCH (state)-[:IN_COUNTRY]->(country:Country)
            RETURN city.name as city, 
                   state.name as state,
                   country.name as country
            ORDER BY state.name, city.name
            LIMIT 20
        """),
        
        # 7. POIs with Known Features
        ("Attractions Known For Specific Features", """
            MATCH (poi:Entity:Attraction)-[:KNOWN_FOR]->(feature)
            RETURN poi.name as attraction,
                   feature as known_for
            LIMIT 20
        """),
        
        # 8. Restaurants with Full Contact Info
        ("Restaurants with Website and Phone", """
            MATCH (r:Restaurant)
            WHERE r.website IS NOT NULL 
              AND r.phone IS NOT NULL
            OPTIONAL MATCH (r)-[:LOCATED_IN]->(city:City)
            RETURN r.name as name,
                   city.name as city,
                   r.phone as phone,
                   r.website as website
            LIMIT 20
        """),
        
        # 9. Historic Sites
        ("Historic Sites", """
            MATCH (h:Historic)
            OPTIONAL MATCH (h)-[:LOCATED_IN]->(city:City)
            RETURN h.name as name,
                   city.name as city,
                   h.historic as historic_type
            LIMIT 20
        """),
        
        # 10. Parks
        ("Parks and Recreation Areas", """
            MATCH (p:Park)
            OPTIONAL MATCH (p)-[:LOCATED_IN]->(city:City)
            RETURN p.name as name,
                   city.name as city,
                   p.wheelchair as wheelchair_accessible
            LIMIT 20
        """),
        
        # 11. POIs with Opening Hours
        ("POIs with Opening Hours Information", """
            MATCH (poi:Entity)-[:OPENING_HOURS]->(hours)
            OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)
            RETURN poi.name as name,
                   city.name as city,
                   labels(poi) as types,
                   hours as opening_hours
            LIMIT 20
        """),
        
        # 12. Brands and Chains
        ("Popular Brands/Chains", """
            MATCH (poi:Entity)-[:BRANDED_AS|BRAND]->(brand:Brand)
            WITH brand.name as brand_name, count(poi) as location_count
            RETURN brand_name, location_count
            ORDER BY location_count DESC
            LIMIT 20
        """),
        
        # 13. Activities Available
        ("Activities Offered by POIs", """
            MATCH (poi:Entity)-[:OFFERS_ACTIVITY|SUITABLE_FOR]->(activity)
            RETURN activity as activity_type, count(poi) as poi_count
            ORDER BY poi_count DESC
            LIMIT 20
        """),
        
        # 14. POIs Rated Highly
        ("Highly Rated Attractions", """
            MATCH (poi:Entity)-[:RATED_AS]->(rating)
            WHERE rating IS NOT NULL
            OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)
            RETURN poi.name as name,
                   city.name as city,
                   rating as rating,
                   labels(poi) as types
            ORDER BY rating DESC
            LIMIT 20
        """),
        
        # 15. Wheelchair Accessible Places
        ("Wheelchair Accessible POIs", """
            MATCH (poi:Entity)
            WHERE poi.wheelchair = "yes"
            OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)
            RETURN poi.name as name,
                   city.name as city,
                   labels(poi) as types
            LIMIT 20
        """),
        
        # 16. POIs Established/Built in Different Eras
        ("Historic POIs by Establishment Date", """
            MATCH (poi:Entity)-[r:ESTABLISHED_IN|BUILT_IN]->(year)
            WHERE year IS NOT NULL
            OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)
            RETURN poi.name as name,
                   city.name as city,
                   year as year,
                   type(r) as relation_type
            ORDER BY year DESC
            LIMIT 20
        """),
        
        # 17. POIs Near Popular Cities
        ("POIs in Major Massachusetts Cities", """
            MATCH (poi:Entity:Attraction)-[:LOCATED_IN]->(city:City)
            WHERE city.name IN ["Boston", "Cambridge", "Somerville", "Quincy", "Worcester"]
            RETURN city.name as city,
                   poi.name as attraction,
                   labels(poi) as types
            ORDER BY city.name, poi.name
            LIMIT 30
        """),
        
        # 18. Natural Features
        ("Natural Features (Lakes, Rivers, Parks)", """
            MATCH (n)
            WHERE 'Lake' IN labels(n) 
               OR 'WaterRiver' IN labels(n)
               OR 'WaterBasin' IN labels(n)
               OR 'NaturalBay' IN labels(n)
            OPTIONAL MATCH (n)-[:LOCATED_IN]->(city:City)
            RETURN labels(n) as types,
                   n.name as name,
                   city.name as city
            LIMIT 20
        """),
        
        # 19. Tourism Types
        ("Tourism Types Distribution", """
            MATCH (poi:Entity)-[:TOURISM_TYPE]->(tourism_type)
            RETURN tourism_type as type, count(poi) as count
            ORDER BY count DESC
            LIMIT 15
        """),
        
        # 20. Relationship Types Frequency
        ("Most Common Relationship Types", """
            MATCH ()-[r]->()
            RETURN type(r) as relationship_type, count(r) as count
            ORDER BY count DESC
            LIMIT 20
        """),
    ]
    
    print("\n" + "="*80)
    print("WORLDKG KNOWLEDGE GRAPH - COMMON QUERIES")
    print("="*80)
    print(f"Database: {NEO4J_DATABASE}")
    print(f"URI: {NEO4J_URI}")
    print("="*80)
    
    # Run all queries
    for query_name, query in queries:
        runner.execute_query(query_name, query, limit_display=10)
    
    # Summary
    print(f"\n{'='*80}")
    print("SUMMARY: Completed running all queries")
    print(f"{'='*80}\n")
    
    runner.close()


if __name__ == "__main__":
    main()
