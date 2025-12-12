
import os
import streamlit as st
import requests
import json
from src.connections import ConnectionManager
from typing import Any, List, Optional
from langchain_core.language_models.llms import LLM
from langchain_core.callbacks.manager import CallbackManagerForLLMRun

class SnowflakeCortexLLM(LLM):
    """
    Custom LangChain LLM wrapper for Snowflake Cortex.
    Provides integration with Snowflake's LLM capabilities.
    """
    model: str = "llama3-70b"  # Default model for Snowflake Cortex

    @property
    def _llm_type(self) -> str:
        return "snowflake_cortex"

    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> str:
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            raise ValueError("Snowflake connection not available.")
        
        # Escape single quotes in prompt
        clean_prompt = prompt.replace("'", "''")
        
        query = f"SELECT SNOWFLAKE.CORTEX.COMPLETE('{self.model}', '{clean_prompt}')"
        
        cur = conn.cursor()
        try:
            cur.execute(query)
            result = cur.fetchone()[0]
            return result
        except Exception as e:
            raise ValueError(f"Error calling Snowflake Cortex: {e}")
        finally:
            cur.close()

def get_llm():
    """
    Get the configured LLM client.
    Prioritizes OpenAI, then Snowflake Cortex, then Ollama.
    """
    # 1. Try OpenAI
    if "openai" in st.secrets and "api_key" in st.secrets["openai"]:
        try:
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                api_key=st.secrets["openai"]["api_key"],
                model="gpt-4o",
                temperature=0
            )
        except ImportError:
            pass
            
    # 2. Try Snowflake Cortex
    if "snowflake" in st.secrets:
        try:
            return SnowflakeCortexLLM()
        except Exception:
            pass
        
    return None

def generate_response(prompt, context="", model="gemma2:9b"):
    """
    Generate a response using the available LLM.
    """
    full_prompt = f"{context}\n\n{prompt}" if context else prompt
    
    # 1. Try High-end LLM (OpenAI)
    llm = get_llm()
    if llm:
        try:
            response = llm.invoke(full_prompt)
            return response.content if hasattr(response, 'content') else str(response)
        except Exception:
            # Fallback to Ollama if OpenAI fails
            pass

    # 2. Fallback to Ollama
    try:
        url = "http://localhost:11434/api/generate"
        payload = {
            "model": model,
            "prompt": full_prompt,
            "stream": False
        }
        response = requests.post(url, json=payload)
        if response.status_code == 200:
            return response.json().get('response', '')
    except Exception as e:
        return f"Error using Ollama: {str(e)}"
    
    return "Could not generate response from any LLM."

# Query cache for instant repeated queries (in-memory cache)
_query_cache = {}

def generate_cypher_query(natural_language_query):
    """
    Convert natural language to Cypher query.
    Features: Dynamic city fetching, schema-aware prompts, caching, optimized AI prompts.
    """
    query_lower = natural_language_query.lower().strip()
    
    # CACHE: Check if we've seen this query before (instant)
    if query_lower in _query_cache:
        return {'success': True, 'cypher': _query_cache[query_lower], 'source': 'cache'}
    
    # DYNAMIC CITY FETCHING: Get all cities from Neo4j 
    import re
    from src.connections import ConnectionManager
    
    # Fetch available cities from Neo4j
    available_cities = []
    try:
        driver = ConnectionManager.get_neo4j_driver()
        if driver:
            with driver.session() as session:
                result = session.run("MATCH (c:City) RETURN c.name as name ORDER BY c.name")
                available_cities = [record['name'].lower() for record in result if record['name']]
    except Exception:
        # Fallback to common Massachusetts cities if Neo4j query fails
        available_cities = ['boston', 'cambridge', 'worcester', 'plymouth', 'salem']
    
    # POI types from schema
    poi_types = {
        'restaurant': 'Restaurant', 'museum': 'Museum', 'park': 'Park',
        'beach': 'Beach', 'cafe': 'Cafe', 'bar': 'Bar', 'historic': 'Historic',
        'theatre': 'Theatre', 'hotel': 'TourismHotel', 'fastfood': 'FastFood',
        'pub': 'Pub', 'gallery': 'Gallery', 'cinema': 'Cinema'
    }
    
    # Extract city (check against actual database cities)
    found_city = None
    for city in available_cities:
        if city in query_lower:
            found_city = city.capitalize()
            break
    
    # Extract POI type
    found_poi = None
    for keyword, label in poi_types.items():
        if keyword in query_lower:
            found_poi = label
            break
    
    # Check if this is a proximity query (contains "near" or "nearby")
    # Proximity queries require spatial calculations in Cypher
    is_proximity_query = 'near' in query_lower or 'nearby' in query_lower
    
    # Generate template query if we have POI type AND it's NOT a proximity query
    if found_poi and not is_proximity_query:
        if found_city:
            # Specific city query
            cypher = f'MATCH (p:{found_poi})-[rel:LOCATED_IN]->(c:City {{name: "{found_city}"}}) RETURN p, rel, c LIMIT 20'
        else:
            # All cities
            cypher = f'MATCH (p:{found_poi})-[rel:LOCATED_IN]->(c:City) RETURN p, rel, c LIMIT 20'
        
        # Check for additional filters
        filters = []
        
        # Cuisine filters (for restaurants)
        cuisines = ['italian', 'mexican', 'chinese', 'japanese', 'thai', 'indian', 
                   'french', 'american', 'seafood', 'pizza', 'sushi']
        for cuisine in cuisines:
            if cuisine in query_lower:
                filters.append(f'toLower(p.cuisine) CONTAINS "{cuisine}"')
                break
        
        # Accessibility
        if 'wheelchair' in query_lower or 'accessible' in query_lower:
            filters.append('p.wheelchair = "yes"')
        
        # Website
        if 'website' in query_lower:
            filters.append('p.website IS NOT NULL')
        
        # Opening hours
        if 'opening hours' in query_lower or 'hours' in query_lower:
            filters.append('p.openingHours IS NOT NULL')
        
        # Outdoor seating
        if 'outdoor' in query_lower:
            filters.append('p.outdoorSeating = "yes"')
        
        # Price range (for restaurants)
        price_match = re.search(r'(\d+)\s*-\s*(\d+)', query_lower)
        if price_match:
            min_price = price_match.group(1)
            max_price = price_match.group(2)
            filters.append(f'p.price_range_usd CONTAINS "{min_price}-{max_price}"')
        
        # Add WHERE clause if filters exist
        if filters:
            where_clause = ' WHERE ' + ' AND '.join(filters)
            cypher = cypher.replace(' RETURN', where_clause + ' RETURN')
        
        # Cache and return
        _query_cache[query_lower] = cypher
        return {'success': True, 'cypher': cypher, 'source': 'template'}
    
    # AI FALLBACK: For complex queries with schema-aware prompt
    try:
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            return {'success': False, 'error': 'Could not connect to Snowflake'}
        
        cursor = conn.cursor()
        
        # Get top 20 cities for prompt
        top_cities = ', '.join([c.capitalize() for c in available_cities[:20]])
        
        # SCHEMA-AWARE PROMPT: Based on NEO4J_SCHEMA_REFERENCE.md
        prompt = f"""You are a Neo4j Cypher expert. Generate a query for this question.

DATABASE SCHEMA (from NEO4J_SCHEMA_REFERENCE.md):

**Node Labels** (352 cities, 19,883 attractions):
- Geographic: City (352), State (5), Country (1)
- Tourism: Park (3,802), Beach (2,053), Museum (444), Theatre (220), Historic (136)
- Business: Restaurant (4,813), FastFood (2,395), Cafe (1,202), Bar (415), Pub (71)
- Other: TourismHotel (644), Gallery (127), Cinema (103), ArtsCentre (103)

**Relationships**:
- LOCATED_IN (13,519): POI → City
- IN_STATE (348): City → State
- IN_COUNTRY (4): State → Country

**Available Cities** (sample of {len(available_cities)} total):
{top_cities}

**Common Properties**:
- All nodes: id, name, latitude, longitude
- POIs: city, state, country, website, phone, openingHours
- Restaurants: cuisine, price_range_usd, wheelchair, outdoorSeating
- Museums: fee, wikidataLink, wheelchair

CYPHER RULES (CRITICAL - FOLLOW EXACTLY):
1. **ALWAYS use relationship variable**: -[rel:LOCATED_IN]->
2. **ALWAYS RETURN nodes AND relationship**: RETURN p, rel, c
3. **City names are case-sensitive**: Use exact capitalization
4. **ALWAYS use WHERE clause for city filters**: WHERE c.name = "CityName"
5. **NEVER put city in MATCH pattern**: Use MATCH (p:Type)-[rel:LOCATED_IN]->(c:City) WHERE c.name = "City"
6. **For proximity queries ("X near Y")**: 
   - MUST match Y (anchor) FIRST
   - MUST match X (target) SECOND
   - Example: "cafes near parks" → Match parks first, then cafes
7. **Always LIMIT 20**

CORRECT EXAMPLES (FOLLOW THESE PATTERNS):

Q: "restaurants in Boston"
A: MATCH (r:Restaurant)-[rel:LOCATED_IN]->(c:City) WHERE c.name = "Boston" RETURN r, rel, c LIMIT 20

Q: "list arlington restaurants"
A: MATCH (r:Restaurant)-[rel:LOCATED_IN]->(c:City) WHERE c.name = "Arlington" RETURN r, rel, c LIMIT 20

Q: "museums in Worcester"
A: MATCH (m:Museum)-[rel:LOCATED_IN]->(c:City) WHERE c.name = "Worcester" RETURN m, rel, c LIMIT 20

Q: "parks in any city"
A: MATCH (p:Park)-[rel:LOCATED_IN]->(c:City) RETURN p, rel, c LIMIT 20

Q: "wheelchair accessible museums in Cambridge"
A: MATCH (m:Museum)-[rel:LOCATED_IN]->(c:City) WHERE c.name = "Cambridge" AND m.wheelchair = "yes" RETURN m, rel, c LIMIT 20

Q: "italian restaurants in Boston"
A: MATCH (r:Restaurant)-[rel:LOCATED_IN]->(c:City) WHERE c.name = "Boston" AND toLower(r.cuisine) CONTAINS "italian" RETURN r, rel, c LIMIT 20

**SPATIAL PROXIMITY QUERIES** (for "near" queries):

IMPORTANT: For "X near Y" queries:
1. Match Y (anchor POI) first
2. Use WITH to pass anchor forward
3. Match X (target POI) second
4. Calculate distance between them
5. Return X (the thing you're looking for)

Q: "parks near bedford museums"
A: MATCH (m:Museum)-[:LOCATED_IN]->(c:City) WHERE c.name = "Bedford"
WITH m
MATCH (p:Park)-[rel:LOCATED_IN]->(pc:City)
WHERE point.distance(
  point({{latitude: m.latitude, longitude: m.longitude}}),
  point({{latitude: p.latitude, longitude: p.longitude}})
) < 5000
RETURN p, rel, pc LIMIT 20

Q: "restaurants near boston museums"
A: MATCH (m:Museum)-[:LOCATED_IN]->(c:City) WHERE c.name = "Boston"
WITH m
MATCH (r:Restaurant)-[rel:LOCATED_IN]->(rc:City)
WHERE point.distance(
  point({{latitude: m.latitude, longitude: m.longitude}}),
  point({{latitude: r.latitude, longitude: r.longitude}})
) < 1000
RETURN r, rel, rc LIMIT 20

Q: "cafes near parks in cambridge"
A: MATCH (p:Park)-[:LOCATED_IN]->(c:City) WHERE c.name = "Cambridge"
WITH p
MATCH (cf:Cafe)-[rel:LOCATED_IN]->(cc:City)
WHERE point.distance(
  point({{latitude: p.latitude, longitude: p.longitude}}),
  point({{latitude: cf.latitude, longitude: cf.longitude}})
) < 500
RETURN cf, rel, cc LIMIT 20

**Distance Guidelines**:
- Within walking distance: < 500 meters
- Nearby in city: < 1000 meters  
- Same area: < 5000 meters

USER QUESTION: {natural_language_query}

IMPORTANT REMINDERS:
- If question mentions a city name, MUST use: WHERE c.name = "CityName"
- If question has "near" or "nearby", use point.distance() with lat/lon
- For "X near Y" queries: Match Y FIRST (anchor), then X SECOND (target)
- NEVER use {{name: "City"}} in MATCH pattern
- ALWAYS return: p, rel, c (node, relationship, city)
- City names are case-sensitive (capitalize first letter)

Return ONLY the Cypher query, nothing else.
CYPHER:"""

        # Use llama3.1-8b (faster than mixtral for simple queries)
        cursor.execute("""
            SELECT SNOWFLAKE.CORTEX.COMPLETE('llama3.1-8b', %s)
        """, (prompt,))
        
        result = cursor.fetchone()
        cursor.close()
        
        if result and result[0]:
            cypher = result[0].strip()
            
            # Clean response
            if '```' in cypher:
                parts = cypher.split('```')
                for part in parts:
                    if 'MATCH' in part.upper():
                        cypher = part.replace('cypher', '').replace('Cypher', '').strip()
                        break
            
            # Remove any explanatory text before MATCH
            if 'MATCH' in cypher.upper():
                match_idx = cypher.upper().find('MATCH')
                cypher = cypher[match_idx:].strip()
            
            # Validate
            if cypher.upper().startswith('MATCH'):
                # Cache successful query
                _query_cache[query_lower] = cypher
                return {'success': True, 'cypher': cypher, 'source': 'ai'}
        
        return {'success': False, 'error': 'AI could not generate valid query'}
        
    except Exception as e:
        return {'success': False, 'error': f'Error: {str(e)}'}
