#!/usr/bin/env python3
"""
Natural Language Queries - Common questions people actually ask
These represent real-world queries users might type in a search box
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
        
    def execute_query(self, natural_language_query: str, query: str, limit_display: int = 10):
        """Execute a query and display results"""
        print(f"\n{'='*80}")
        print(f"User asks: \"{natural_language_query}\"")
        print(f"{'='*80}")
        print(f"Cypher Query:\n{query}\n")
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
    
    # Natural language queries that people actually ask
    queries = [
        # Restaurant queries
        ("Find Italian restaurants in Boston", """
            MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
            WHERE r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'italian'
            RETURN r.name as name, r.cuisine as cuisine, r.website as website
            ORDER BY r.name
            LIMIT 20
        """),
        
        ("Show me cheap restaurants in Cambridge", """
            MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Cambridge"})
            OPTIONAL MATCH (r)-[:PRICE_LEVEL]->(price)
            WHERE price.name IS NOT NULL AND (price.name = '$' OR toLower(price.name) CONTAINS 'cheap')
            RETURN r.name as name, price.name as price_level, r.cuisine as cuisine
            ORDER BY r.name
            LIMIT 15
        """),
        
        ("Find restaurants with outdoor seating in Somerville", """
            MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Somerville"})
            WHERE r.outdoorSeating = true OR r.outdoor_seating = 'yes'
            RETURN r.name as name, r.website as website
            LIMIT 15
        """),
        
        ("Where can I get pizza in Worcester?", """
            MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Worcester"})
            WHERE r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'pizza'
            RETURN r.name as name, r.address as address, r.phone as phone
            ORDER BY r.name
            LIMIT 20
        """),
        
        ("Find restaurants open late in Boston", """
            MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
            MATCH (r)-[:OPENING_HOURS]->(hours)
            WHERE hours.name IS NOT NULL 
              AND (hours.name CONTAINS '22:00' OR hours.name CONTAINS '23:00' 
                   OR hours.name CONTAINS '24 hours' OR hours.name CONTAINS 'midnight')
            RETURN r.name as name, hours.name as hours
            LIMIT 15
        """),
        
        # Family-friendly queries
        ("Find family-friendly places in Plymouth", """
            MATCH (poi:Entity)-[:LOCATED_IN]->(city:City {name: "Plymouth"})
            MATCH (poi)-[:FAMILY_FRIENDLY]->()
            RETURN poi.name as name, labels(poi) as types
            LIMIT 20
        """),
        
        ("Show me parks suitable for kids in Quincy", """
            MATCH (p:Park)-[:LOCATED_IN]->(city:City {name: "Quincy"})
            OPTIONAL MATCH (p)-[:FAMILY_FRIENDLY|SUITABLE_FOR]->(activity)
            WHERE activity.name IS NOT NULL AND toLower(activity.name) CONTAINS 'children'
            RETURN p.name as park_name, activity.name as suitable_for
            LIMIT 15
        """),
        
        # Accessibility queries
        ("Find wheelchair accessible museums in Boston", """
            MATCH (m:Museum)-[:LOCATED_IN]->(city:City {name: "Boston"})
            WHERE m.wheelchair = 'yes' OR m.wheelchair_accessible = true
            RETURN m.name as museum, m.website as website
            ORDER BY m.name
            LIMIT 20
        """),
        
        ("Show me accessible attractions in Cambridge", """
            MATCH (poi:Entity:Attraction)-[:LOCATED_IN]->(city:City {name: "Cambridge"})
            WHERE poi.wheelchair = 'yes'
            RETURN poi.name as attraction, labels(poi) as types
            LIMIT 20
        """),
        
        # Free/cheap attractions
        ("What free museums are in Massachusetts?", """
            MATCH (m:Museum)-[:LOCATED_IN]->(city:City)-[:IN_STATE]->(state:State)
            WHERE state.name = 'Massachusetts' OR state.name = 'MA' OR state.name = 'Ma'
              AND (m.fee = 'no' OR m.fee IS NULL)
            RETURN m.name as museum, city.name as city
            ORDER BY city.name, m.name
            LIMIT 25
        """),
        
        ("Find free parks near me in Boston", """
            MATCH (p:Park)-[:LOCATED_IN]->(city:City {name: "Boston"})
            WHERE p.fee = 'no' OR p.fee IS NULL
            RETURN p.name as park_name, p.wheelchair as wheelchair_access
            LIMIT 20
        """),
        
        # Historic sites
        ("Show me historic sites built before 1800", """
            MATCH (h:Historic)-[r:BUILT_IN|ESTABLISHED_IN]->(year)
            WHERE year.name IS NOT NULL AND year.name < '1800'
            OPTIONAL MATCH (h)-[:LOCATED_IN]->(city:City)
            RETURN h.name as historic_site, city.name as city, year.name as year, type(r) as type
            ORDER BY year.name
            LIMIT 20
        """),
        
        ("What are the oldest buildings in Massachusetts?", """
            MATCH (h:Historic)-[r:BUILT_IN]->(year)
            OPTIONAL MATCH (h)-[:LOCATED_IN]->(city:City)-[:IN_STATE]->(state:State)
            WHERE (state.name = 'Massachusetts' OR state.name = 'MA' OR state.name = 'Ma')
              AND year.name IS NOT NULL
            RETURN h.name as building, city.name as city, year.name as year_built
            ORDER BY year.name ASC
            LIMIT 20
        """),
        
        # Beaches and outdoor
        ("Find beaches near Boston", """
            MATCH (b:Beach)-[:LOCATED_IN]->(city:City)
            WHERE city.name = "Boston" 
               OR (city.latitude IS NOT NULL AND city.longitude IS NOT NULL
                   AND city.name IN ['Cambridge', 'Quincy', 'Revere', 'Somerville'])
            RETURN b.name as beach, city.name as city, b.wheelchair as wheelchair_access
            LIMIT 20
        """),
        
        ("Show me lakes for swimming", """
            MATCH (l:Lake)
            OPTIONAL MATCH (l)-[:SUITABLE_FOR|OFFERS_ACTIVITY]->(activity)
            WHERE activity.name IS NOT NULL 
              AND (toLower(activity.name) CONTAINS 'swimming' 
                   OR toLower(activity.name) CONTAINS 'swim')
            OPTIONAL MATCH (l)-[:LOCATED_IN]->(city:City)
            RETURN l.name as lake, city.name as city, activity.name as activity
            LIMIT 15
        """),
        
        # Coffee shops and cafes
        ("Find coffee shops open early in Cambridge", """
            MATCH (c:Cafe)-[:LOCATED_IN]->(city:City {name: "Cambridge"})
            MATCH (c)-[:OPENING_HOURS]->(hours)
            WHERE hours.name IS NOT NULL 
              AND (hours.name CONTAINS '06:00' OR hours.name CONTAINS '7:00' 
                   OR hours.name CONTAINS '6:00 AM')
            RETURN c.name as cafe, hours.name as opening_hours
            LIMIT 15
        """),
        
        # Hotels and accommodations
        ("Find hotels with good ratings in Boston", """
            MATCH (h:TourismHotel)-[:LOCATED_IN]->(city:City {name: "Boston"})
            OPTIONAL MATCH (h)-[:RATED_AS]->(rating)
            WHERE rating.name IS NOT NULL 
              AND (rating.name CONTAINS '4' OR rating.name CONTAINS '5'
                   OR toLower(rating.name) CONTAINS 'excellent')
            RETURN h.name as hotel, rating.name as rating, h.website as website
            ORDER BY h.name
            LIMIT 15
        """),
        
        # Activities and things to do
        ("What can I do for outdoor recreation in Worcester?", """
            MATCH (poi:Entity)-[:LOCATED_IN]->(city:City {name: "Worcester"})
            MATCH (poi)-[:OFFERS_ACTIVITY|SUITABLE_FOR]->(activity)
            WHERE activity.name IS NOT NULL 
              AND (toLower(activity.name) CONTAINS 'outdoor' 
                   OR toLower(activity.name) CONTAINS 'recreation'
                   OR toLower(activity.name) CONTAINS 'hiking'
                   OR toLower(activity.name) CONTAINS 'park')
            RETURN poi.name as place, activity.name as activity, labels(poi) as types
            LIMIT 20
        """),
        
        ("Find places to view art in Boston", """
            MATCH (poi:Entity)-[:LOCATED_IN]->(city:City {name: "Boston"})
            MATCH (poi)-[:OFFERS_ACTIVITY|KNOWN_FOR]->(feature)
            WHERE feature.name IS NOT NULL 
              AND (toLower(feature.name) CONTAINS 'art' 
                   OR toLower(feature.name) CONTAINS 'gallery'
                   OR toLower(feature.name) CONTAINS 'museum')
            RETURN poi.name as place, feature.name as feature, labels(poi) as types
            LIMIT 20
        """),
        
        # Specific cuisine types
        ("Where can I get seafood in Salem?", """
            MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Salem"})
            WHERE r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'seafood'
            RETURN r.name as restaurant, r.website as website, r.phone as phone
            ORDER BY r.name
            LIMIT 15
        """),
        
        ("Find vegetarian-friendly restaurants", """
            MATCH (r:Restaurant)
            WHERE r.vegetarianFriendly = true 
               OR r.servesVegetarianFood = true
               OR r.cuisine IS NOT NULL AND toLower(r.cuisine) IN ['vegetarian', 'vegan']
            OPTIONAL MATCH (r)-[:LOCATED_IN]->(city:City)
            RETURN r.name as restaurant, city.name as city, r.cuisine as cuisine
            LIMIT 20
        """),
        
        # Time-specific queries
        ("What's open on Sunday in Cambridge?", """
            MATCH (poi:Entity)-[:LOCATED_IN]->(city:City {name: "Cambridge"})
            MATCH (poi)-[:OPENING_HOURS]->(hours)
            WHERE hours.name IS NOT NULL 
              AND (hours.name CONTAINS 'Sunday' OR hours.name CONTAINS 'Su'
                   OR hours.name CONTAINS '7' OR hours.name CONTAINS 'Sun')
            RETURN poi.name as place, hours.name as hours, labels(poi) as types
            LIMIT 20
        """),
        
        ("Find places open 24 hours in Boston", """
            MATCH (poi:Entity)-[:LOCATED_IN]->(city:City {name: "Boston"})
            MATCH (poi)-[:OPENING_HOURS]->(hours)
            WHERE hours.name IS NOT NULL 
              AND (hours.name CONTAINS '24 hours' OR hours.name CONTAINS '24:00'
                   OR hours.name CONTAINS 'Open 24')
            RETURN poi.name as place, hours.name as hours, labels(poi) as types
            LIMIT 15
        """),
        
        # Nearby and location-based
        ("What attractions are near Faneuil Hall?", """
            MATCH (poi1:Entity {name: "Faneuil Hall"})-[:LOCATED_IN]->(city:City)
            MATCH (poi2:Entity:Attraction)-[:LOCATED_IN]->(city)
            WHERE poi1 <> poi2
              AND poi1.latitude IS NOT NULL AND poi1.longitude IS NOT NULL
              AND poi2.latitude IS NOT NULL AND poi2.longitude IS NOT NULL
            WITH poi1, poi2, 
                 6371 * 2 * asin(sqrt(
                    sin(radians(poi1.latitude - poi2.latitude) / 2) ^ 2 +
                    cos(radians(poi2.latitude)) *
                    cos(radians(poi1.latitude)) *
                    sin(radians(poi1.longitude - poi2.longitude) / 2) ^ 2
                 )) AS distance_km
            WHERE distance_km <= 2
            RETURN poi2.name as attraction, distance_km, labels(poi2) as types
            ORDER BY distance_km
            LIMIT 15
        """),
        
        # Specific features
        ("Show me places with parking", """
            MATCH (poi:Entity)
            WHERE poi.parking = 'yes' OR poi.parkingOptions IS NOT NULL
            OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)
            RETURN poi.name as place, city.name as city, labels(poi) as types
            LIMIT 20
        """),
        
        # Events and seasonal
        ("What annual events happen in Massachusetts?", """
            MATCH (poi:Entity)-[:HOSTS_ANNUAL_EVENT]->(event)
            OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)-[:IN_STATE]->(state:State)
            WHERE state.name = 'Massachusetts' OR state.name = 'MA' OR state.name = 'Ma'
            RETURN poi.name as venue, event.name as annual_event, city.name as city
            LIMIT 15
        """),
        
        # Rating-based queries
        ("Find highly rated restaurants in Somerville", """
            MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Somerville"})
            OPTIONAL MATCH (r)-[:RATED_AS]->(rating)
            WHERE rating.name IS NOT NULL 
              AND (rating.name CONTAINS '4' OR rating.name CONTAINS '5'
                   OR toLower(rating.name) CONTAINS 'excellent'
                   OR toLower(rating.name) CONTAINS 'high')
            RETURN r.name as restaurant, rating.name as rating
            ORDER BY r.name
            LIMIT 15
        """),
        
        # Combined criteria
        ("Find Italian restaurants with outdoor seating in Boston", """
            MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
            WHERE (r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'italian')
              AND (r.outdoorSeating = true OR r.outdoor_seating = 'yes')
            RETURN r.name as restaurant, r.website as website
            ORDER BY r.name
            LIMIT 15
        """),
        
        ("Show me free, wheelchair accessible parks in Cambridge", """
            MATCH (p:Park)-[:LOCATED_IN]->(city:City {name: "Cambridge"})
            WHERE (p.fee = 'no' OR p.fee IS NULL)
              AND (p.wheelchair = 'yes' OR p.wheelchair_accessible = true)
            RETURN p.name as park, p.wheelchair as wheelchair_access
            LIMIT 15
        """),
    ]
    
    print("\n" + "="*80)
    print("NATURAL LANGUAGE QUERIES - Real questions people ask")
    print("="*80)
    print(f"Database: {NEO4J_DATABASE}")
    print(f"URI: {NEO4J_URI}")
    print("="*80)
    
    # Run all queries
    for natural_query, cypher_query in queries:
        runner.execute_query(natural_query, cypher_query, limit_display=10)
    
    # Summary
    print(f"\n{'='*80}")
    print(f"SUMMARY: Completed running {len(queries)} natural language queries")
    print(f"{'='*80}\n")
    
    runner.close()


if __name__ == "__main__":
    main()
