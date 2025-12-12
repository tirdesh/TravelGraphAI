"""
Neo4j utility functions for the Travel Recommend application.
Wrapper around existing src.connections module.
"""
import streamlit as st
from src.connections import ConnectionManager


def execute_cypher(query, params=None):
    """
    Execute a Cypher query and return results as list of dicts.
    
    Args:
        query: Cypher query string
        params: Optional dictionary of query parameters
        
    Returns:
        List of dictionaries representing query results
    """
    driver = ConnectionManager.get_neo4j_driver()
    if not driver:
        raise Exception("Neo4j driver not available")
    
    try:
        with driver.session() as session:
            result = session.run(query, params or {})
            return [dict(record) for record in result]
    except Exception as e:
        raise Exception(f"Error executing Cypher query: {str(e)}")


def get_schema_info():
    """
    Get schema information from Neo4j database.
    Returns dict with 'labels' and 'relationships'.
    """
    driver = ConnectionManager.get_neo4j_driver()
    if not driver:
        return {
            'labels': [],
            'relationships': []
        }
    
    try:
        with driver.session() as session:
            # Get node labels with counts
            label_result = session.run("""
                MATCH (n)
                WITH labels(n) as nodeLabels, count(n) as count
                UNWIND nodeLabels as label
                RETURN label, sum(count) as count
                ORDER BY count DESC
            """)
            labels = [{'label': record['label'], 'count': record['count']} 
                     for record in label_result]
            
            # Get relationship types
            rel_result = session.run("""
                CALL db.relationshipTypes() YIELD relationshipType
                RETURN relationshipType as type
                ORDER BY type
            """)
            relationships = [{'type': record['type']} for record in rel_result]
            
            return {
                'labels': labels,
                'relationships': relationships
            }
    except Exception as e:
        st.error(f"Error getting schema info: {e}")
        return {
            'labels': [],
            'relationships': []
        }


def get_total_stats():
    """
    Get total statistics from the knowledge graph.
    
    Returns:
        dict: Statistics including total nodes, attractions, cities, and relationships
    """
    driver = ConnectionManager.get_neo4j_driver()
    if not driver:
        return {
            'total_nodes': 0,
            'total_attractions': 0,
            'total_cities': 0,
            'total_relationships': 0
        }
    
    try:
        with driver.session() as session:
            # Total nodes
            result = session.run("MATCH (n) RETURN count(n) as count")
            total_nodes = result.single()['count']
            
            # Total attractions
            result = session.run("MATCH (n:Attraction) RETURN count(n) as count")
            total_attractions = result.single()['count']
            
            # Total cities
            result = session.run("MATCH (n:City) RETURN count(n) as count")
            total_cities = result.single()['count']
            
            # Total relationships
            result = session.run("MATCH ()-[r]->() RETURN count(r) as count")
            total_relationships = result.single()['count']
            
            return {
                'total_nodes': total_nodes,
                'total_attractions': total_attractions,
                'total_cities': total_cities,
                'total_relationships': total_relationships
            }
    except Exception as e:
        st.error(f"Error getting stats: {e}")
        return {
            'total_nodes': 0,
            'total_attractions': 0,
            'total_cities': 0,
            'total_relationships': 0
        }


def get_cities(limit=100):
    """
    Get list of cities from the knowledge graph.
    
    Args:
        limit: Maximum number of cities to return (default: 100)
        
    Returns:
        List of dictionaries with city names
    """
    driver = ConnectionManager.get_neo4j_driver()
    if not driver:
        return []
    
    try:
        with driver.session() as session:
            result = session.run(f"""
                MATCH (c:City)
                RETURN c.name as name
                ORDER BY c.name
                LIMIT {limit}
            """)
            return [{'name': record['name']} for record in result]
    except Exception as e:
        st.error(f"Error getting cities: {e}")
        return []


def get_attraction_types(limit=50):
    """
    Get list of attraction types from the knowledge graph.
    
    Args:
        limit: Maximum number of types to return (default: 50)
        
    Returns:
        List of attraction type names
    """
    driver = ConnectionManager.get_neo4j_driver()
    if not driver:
        return []
    
    try:
        with driver.session() as session:
            result = session.run(f"""
                MATCH (a:Attraction)
                WITH labels(a) as types
                UNWIND types as type
                WHERE type <> 'Attraction'
                RETURN DISTINCT type
                ORDER BY type
                LIMIT {limit}
            """)
            return [record['type'] for record in result]
    except Exception as e:
        st.error(f"Error getting attraction types: {e}")
        return []


def search_attractions(city=None, attraction_type=None, wheelchair=None, limit=10):
    """Search for attractions with optional filters."""
    driver = ConnectionManager.get_neo4j_driver()
    if not driver:
        return []
    
    # Build query dynamically
    where_clauses = []
    params = {}
    
    if city:
        where_clauses.append("a.city = $city")
        params['city'] = city
    
    if attraction_type:
        where_clauses.append(f"'{attraction_type}' IN labels(a)")
    
    if wheelchair:
        where_clauses.append("a.wheelchair = $wheelchair")
        params['wheelchair'] = wheelchair
    
    where_clause = " AND ".join(where_clauses) if where_clauses else "true"
    
    query = f"""
        MATCH (a:Attraction)
        WHERE {where_clause}
        RETURN a.name as name, 
               a.city as city,
               labels(a) as types,
               a.openingHours as opening_hours,
               a.addrStreet as address_street,
               a.addrNumber as address_number,
               a.addrCity as address_city,
               a.addrState as address_state,
               a.addrPostcode as address_postcode,
               a.website as website,
               a.phone as phone,
               a.email as email,
               a.latitude as latitude,
               a.longitude as longitude,
               a.wikipediaLink as wikipedia_link
        LIMIT {limit}
    """
    
    try:
        with driver.session() as session:
            result = session.run(query, params)
            attractions = []
            for record in result:
                attraction = dict(record)
                # Extract primary type (not 'Attraction')
                types = attraction.get('types', [])
                primary_type = next((t for t in types if t != 'Attraction'), 'Attraction')
                attraction['type'] = primary_type
                attractions.append(attraction)
            return attractions
    except Exception as e:
        st.error(f"Error searching attractions: {e}")
        return []


def find_nearby_attractions(latitude, longitude, radius_km=10, limit=10):
    """Find attractions near a given location."""
    driver = ConnectionManager.get_neo4j_driver()
    if not driver:
        return []
    
    # Simple distance calculation (not perfect but works for small distances)
    query = """
        MATCH (a:Attraction)
        WHERE a.latitude IS NOT NULL AND a.longitude IS NOT NULL
        WITH a, 
             point({latitude: a.latitude, longitude: a.longitude}) as attractionPoint,
             point({latitude: $lat, longitude: $lon}) as centerPoint
        WITH a, distance(attractionPoint, centerPoint) as distance
        WHERE distance <= $radius
        RETURN a.name as name,
               a.city as city,
               labels(a) as types,
               a.latitude as latitude,
               a.longitude as longitude,
               distance
        ORDER BY distance
        LIMIT $limit
    """
    
    try:
        with driver.session() as session:
            result = session.run(query, {
                'lat': latitude,
                'lon': longitude,
                'radius': radius_km * 1000,  # Convert to meters
                'limit': limit
            })
            return [dict(record) for record in result]
    except Exception as e:
        st.error(f"Error finding nearby attractions: {e}")
        return []


class Neo4jConnection:
    """Wrapper class for Neo4j connection."""
    
    @staticmethod
    def get_driver():
        return ConnectionManager.get_neo4j_driver()