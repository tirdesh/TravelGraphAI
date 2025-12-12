import streamlit as st
from langchain_community.graphs import Neo4jGraph
from langchain_community.chains.graph_qa.cypher import GraphCypherQAChain
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_community.vectorstores import Neo4jVector
from typing import Any, List, Optional
from langchain_core.language_models.llms import LLM
from langchain_core.callbacks.manager import CallbackManagerForLLMRun
from src.connections import ConnectionManager

class SnowflakeCortexLLM(LLM):
    """
    Custom LangChain LLM wrapper for Snowflake Cortex.
    """
    model: str = "llama3-70b"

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

def get_neo4j_graph():
    """
    Get Neo4j graph connection using cached driver.
    
    Returns:
        Neo4jGraph instance for querying the knowledge graph
    """
    from src.connections import ConnectionManager
    
    try:
        # Use the cached driver from ConnectionManager
        driver = ConnectionManager.get_neo4j_driver()
        if not driver:
            raise ValueError("Neo4j driver not available from ConnectionManager")
        
        # Create Neo4jGraph using the existing driver
        neo4j_url = st.secrets["neo4j"]["uri"]
        neo4j_auth = (st.secrets["neo4j"]["username"], st.secrets["neo4j"]["password"])
        
        graph = Neo4jGraph(
            url=neo4j_url,
            username=neo4j_auth[0],
            password=neo4j_auth[1]
        )
        
        # Verify connection
        graph.refresh_schema()
        
        return graph
    except Exception as e:
        raise ValueError(f"Could not connect to Neo4j: {str(e)}")

def hybrid_search_rag(user_query: str, conversation_history: list = None) -> str:
    """
    Robust Hybrid RAG with fallback mechanisms for edge cases.
    Now supports conversation context for follow-up questions.
    
    Args:
        user_query: The current user question
        conversation_history: List of previous messages [{"role": "user/assistant", "content": "..."}]
    """
    from src.connections import ConnectionManager
    
    
    try:
        # Get driver
        try:
            driver = ConnectionManager.get_neo4j_driver()
            if not driver:
                return "Neo4j connection not available. Please check connections."
        except Exception as e:
            return f"Error getting Neo4j driver: {str(e)}"
        
        # SPECIAL CASE: Detect follow-up questions that reference previous context
        # These can be answered using conversation history without needing KG data
        # Improves response quality for contextual queries
        if conversation_history and len(conversation_history) > 0:
            query_lower = user_query.lower()
            follow_up_indicators = [
                'these', 'those', 'them', 'earlier', 'mentioned', 'above',
                'previous', 'that itinerary', 'that trip', 'how long', 'how far',
                'distance', 'travel time', 'journey time', 'driving time'
            ]
            
            # Check if this looks like a follow-up question using indicator keywords
            is_follow_up = any(indicator in query_lower for indicator in follow_up_indicators)
            
            if is_follow_up:
                # Try to answer using LLM with conversation context only
                try:
                    llm = None
                    if "openai" in st.secrets and "api_key" in st.secrets["openai"] and st.secrets["openai"]["api_key"]:
                        from langchain_openai import ChatOpenAI
                        llm = ChatOpenAI(temperature=0, openai_api_key=st.secrets["openai"]["api_key"], model="gpt-3.5-turbo")
                    elif "snowflake" in st.secrets:
                        llm = SnowflakeCortexLLM()
                    
                    if llm:
                        # Build context from recent conversation
                        context = "\n\n".join([
                            f"{msg['role']}: {msg['content'][:500]}"
                            for msg in conversation_history[-6:]  # Last 3 exchanges
                        ])
                        
                        follow_up_prompt = f"""Based on the previous conversation, answer the user's follow-up question.

Previous Conversation:
{context}

Current Question: {user_query}

Provide a helpful, specific answer based on the conversation context. If the question is about travel times, distances, or logistics between cities mentioned earlier, provide reasonable estimates based on typical Massachusetts geography and driving times.

Answer:"""
                        
                        response = llm.invoke(follow_up_prompt)
                        answer = response.content if hasattr(response, 'content') else str(response)
                        return answer
                except Exception as e:
                    # If follow-up handling fails, continue with normal RAG flow
                    pass
        
        # Step 1: Get schema context
        try:
            with driver.session() as session:
                result = session.run("""
                    MATCH (n)
                    WITH labels(n) as nodeLabels, count(n) as count
                    RETURN nodeLabels, count
                    ORDER BY count DESC
                """)
                schema_context = "\n".join([f"{record['nodeLabels']}: {record['count']} nodes" 
                                           for record in result])
        except Exception as e:
            return f"Error getting schema: {str(e)}"
        
        # Step 2: Get sample data
        try:
            with driver.session() as session:
                result = session.run("""
                    MATCH (poi:Entity)-[:LOCATED_IN]->(city:City)
                    OPTIONAL MATCH (poi)-[r]->(m)
                    RETURN poi.name as entity, city.name as city, 
                           type(r) as relationship, labels(m) as target_type
                    LIMIT 10
                """)
                examples = []
                for record in result:
                    if record["relationship"]:
                        examples.append(
                            f"{record['entity']} in {record['city']} "
                            f"-[{record['relationship']}]-> {record['target_type']}"
                        )
                sample_context = "\n".join(examples[:5]) if examples else "No sample data available"
        except Exception as e:
            return f"Error getting sample data: {str(e)}"
        
        # Step 3: Initialize LLM
        try:
            llm = None
            if "openai" in st.secrets and "api_key" in st.secrets["openai"] and st.secrets["openai"]["api_key"]:
                from langchain_openai import ChatOpenAI
                llm = ChatOpenAI(temperature=0, openai_api_key=st.secrets["openai"]["api_key"], model="gpt-3.5-turbo")
            elif "snowflake" in st.secrets:
                llm = SnowflakeCortexLLM()
            
            if not llm:
                return "No LLM configured. Please add OpenAI API key or configure Snowflake."
        except Exception as e:
            return f"Error initializing LLM: {str(e)}"
        
        # Step 4: Try Cypher-based approach first
        # Simplified prompt to avoid token limits with Snowflake Cortex
        
        # Build context from conversation history
        context_info = ""
        if conversation_history and len(conversation_history) > 0:
            # Get last 2-3 exchanges for context
            recent_history = conversation_history[-4:]  # Last 2 exchanges (user + assistant)
            context_info = "\n\nConversation Context:\n"
            for msg in recent_history:
                role = msg.get("role", "unknown")
                content = msg.get("content", "")[:200]  # Limit to 200 chars to save tokens
                context_info += f"{role}: {content}\n"
        
        cypher_prompt = f"""You are a Neo4j Cypher expert. Generate a valid Cypher query to answer the user's question.

Graph Schema:
- Node Labels: Entity, City, Attraction, Restaurant, Museum, Park
- Relationships: LOCATED_IN (Entity to City)
- Key Properties: name, city, latitude, longitude

Rules:
1. Use 'Entity' or 'Attraction' labels for POIs
2. Use [:LOCATED_IN] to connect to cities
3. Use CONTAINS for city name matching
3. Use CONTAINS for city name matching
4. Add LIMIT 50 to queries
5. Return simple properties only
5. Return simple properties only
{context_info}
User Question: {user_query}

Generate ONLY the Cypher query, no explanations:"""


        
        # Generate Cypher query
        try:
            cypher_response = llm.invoke(cypher_prompt)
            cypher_query = cypher_response.content if hasattr(cypher_response, 'content') else str(cypher_response)
            
            # Clean up the query
            cypher_query = cypher_query.strip()
            if cypher_query.startswith("```"):
                cypher_query = cypher_query.split("```")[1]
                if cypher_query.startswith("cypher"):
                    cypher_query = cypher_query[6:]
                cypher_query = cypher_query.strip()
        except Exception as e:
            return f"Error generating Cypher query: {str(e)}"
        
        # Execute the query with error handling
        records = []
        cypher_error = None
        try:
            with driver.session() as session:
                result = session.run(cypher_query)
                records = [dict(record) for record in result]
        except Exception as e:
            cypher_error = str(e)
        
        # Fallback 1: If Cypher failed or no results, try a simpler query
        if not records and cypher_error:
            try:
                # Extract city names from user query with variations
                city_patterns = {
                    "boston": ["Boston", "boston"],
                    "new york": ["New York", "NYC", "New York City", "Manhattan"],
                    "chicago": ["Chicago"],
                    "san francisco": ["San Francisco", "SF"],
                    "los angeles": ["Los Angeles", "LA"]
                }
                
                detected_cities = []
                query_lower = user_query.lower()
                
                for pattern, variations in city_patterns.items():
                    if pattern in query_lower:
                        detected_cities.extend(variations)
                
                if detected_cities:
                    # Use CONTAINS for fuzzy matching
                    city_conditions = " OR ".join([f"c.name CONTAINS '{city}'" for city in detected_cities])
                    fallback_query = f"""
                    MATCH (e:Entity)-[:LOCATED_IN]->(c:City)
                    WHERE {city_conditions}
                    RETURN e.name as entity, c.name as city
                    LIMIT 30
                    """
                    with driver.session() as session:
                        result = session.run(fallback_query)
                        records = [dict(record) for record in result]
            except Exception as fallback_error:
                # If fallback also fails, continue to next fallback
                pass
        
        # Fallback 2: If still no results, provide contextual help
        if not records:
            try:
                with driver.session() as session:
                    # Detect query type for better responses
                    query_lower = user_query.lower()
                    
                    # Case 1: Budget-related queries
                    if any(word in query_lower for word in ['budget', '$', 'dollar', 'cheap', 'affordable', 'cost']):
                        # Get total count
                        count_result = session.run("MATCH (c:City) RETURN count(c) as total")
                        total_cities = count_result.single()['total']
                        
                        # Get sample cities
                        result = session.run("""
                            MATCH (c:City)
                            RETURN c.name as city
                            ORDER BY c.name
                            LIMIT 50
                        """)
                        cities_list = [record["city"] for record in result]
                        
                        return f"""I understand you're looking for budget-friendly travel options! 

**Note:** Our knowledge graph currently focuses on **Massachusetts and Boston-area destinations**. We have **{total_cities} cities** available, but budget/pricing information is limited.

**Available cities include:** {', '.join(cities_list[:30])}... and {total_cities - 30} more!

**Try asking:**
- "What free attractions are in Boston?"
- "Show me parks in Cambridge" (parks are usually free!)
- "List museums in [city name]"
- "What can I do in [Massachusetts city]?"

For budget planning, I can help you find attractions and activities, but pricing details may need to be verified directly with venues.
"""
                    
                    # Case 2: Trip planning / itinerary queries
                    elif any(word in query_lower for word in ['trip', 'itinerary', 'plan', 'visit', 'day', 'weekend']):
                        # Get total count
                        count_result = session.run("MATCH (c:City) RETURN count(c) as total")
                        total_cities = count_result.single()['total']
                        
                        # Get sample cities
                        result = session.run("""
                            MATCH (c:City)
                            RETURN c.name as city
                            ORDER BY c.name
                            LIMIT 30
                        """)
                        cities_list = [record["city"] for record in result]
                        
                        return f"""I can help you plan a trip! 

**Our knowledge graph covers:** Massachusetts and Boston-area destinations with **{total_cities} cities** total.

**Popular destinations:** {', '.join(cities_list[:20])}

**Try asking:**
- "Create an itinerary for Boston for 3 days"
- "What attractions are in Cambridge?"
- "Show me museums in [city name]"
- "What can I do in [Massachusetts city]?"

I can provide information about attractions, museums, parks, and restaurants in these areas!
"""
                    
                    # Case 3: List all cities request
                    elif "list" in query_lower and "cit" in query_lower:
                        result = session.run("""
                            MATCH (c:City)
                            RETURN c.name as city
                            ORDER BY c.name
                            LIMIT 100
                        """)
                        cities_list = [record["city"] for record in result]
                        
                        return f"""Here are cities available in our knowledge graph (showing first 100):

{', '.join(cities_list)}

We have {len(cities_list)} cities shown here. Ask about any specific city to get detailed information!
"""
                    
                    # Case 4: General fallback
                    else:
                        # Get total count
                        count_result = session.run("MATCH (c:City) RETURN count(c) as total")
                        total_cities = count_result.single()['total']
                        
                        # Get sample cities
                        result = session.run("""
                            MATCH (c:City)
                            RETURN c.name as city
                            ORDER BY c.name
                            LIMIT 30
                        """)
                        cities_list = [record["city"] for record in result]
                        
                        return f"""I couldn't find specific results for your query, but I can help you with information about these cities in our database:

{', '.join(cities_list)}... and more!

**Note:** Our knowledge graph currently focuses on **Massachusetts and Boston-area destinations**. We have **{total_cities} total cities**, primarily in Massachusetts.

**Try asking:**
- "List all cities available in knowledge graph" (to see more cities)
- "Create an itinerary for Boston for 3 days"
- "What can I do in Cambridge?"
- "Show me attractions in [Massachusetts city name]"
"""
            except:
                return "I couldn't process your query. Please try rephrasing or ask about a specific city."

        
        # Format results with LLM (limit data to avoid token issues)
        try:
            # Limit records to prevent token overflow
            limited_records = records[:100]  # Send up to 100 records
            
            # Detect if this is an itinerary/multi-day trip request
            query_lower = user_query.lower()
            is_itinerary = any(word in query_lower for word in ['day', 'week', 'itinerary', 'trip', 'plan'])
            
            # Extract number of days if mentioned
            days_mentioned = None
            import re
            day_patterns = [
                r'(\d+)\s*day',
                r'(\d+)\s*week',
                r'one\s*week',
                r'two\s*week',
                r'three\s*day',
                r'four\s*day',
                r'five\s*day',
                r'six\s*day',
                r'seven\s*day'
            ]
            
            for pattern in day_patterns:
                match = re.search(pattern, query_lower)
                if match:
                    if 'week' in pattern:
                        if match.group(0).startswith('one'):
                            days_mentioned = 7
                        elif match.group(0).startswith('two'):
                            days_mentioned = 14
                        else:
                            days_mentioned = int(match.group(1)) * 7
                    elif match.group(0).startswith(('one', 'two', 'three', 'four', 'five', 'six', 'seven')):
                        word_to_num = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7}
                        for word, num in word_to_num.items():
                            if match.group(0).startswith(word):
                                days_mentioned = num
                                break
                    else:
                        days_mentioned = int(match.group(1))
                    break
            
            # Create appropriate prompt based on query type
            
            # Build conversation context
            context_summary = ""
            if conversation_history and len(conversation_history) > 0:
                recent_history = conversation_history[-4:]  # Last 2 exchanges
                context_summary = "\n\nPrevious Conversation:\n"
                for msg in recent_history:
                    role = msg.get("role", "unknown")
                    content = msg.get("content", "")[:300]  # Limit length
                    context_summary += f"{role}: {content}...\n"
            
            if is_itinerary and days_mentioned:
                answer_prompt = f"""Create a detailed {days_mentioned}-day itinerary for the user's trip based on the knowledge graph data.
{context_summary}
User Question: {user_query}

Available Attractions/Data: {limited_records}

IMPORTANT: Structure your response as a day-by-day itinerary:
- Day 1: [Activities and attractions]
- Day 2: [Activities and attractions]
- Day 3: [Activities and attractions]
... and so on for all {days_mentioned} days

For each day:
- Suggest 2-4 activities/attractions from the data
- Include a mix of different types (museums, parks, restaurants, etc.)
- Consider logical geographic grouping
- Mention if activities are free or budget-friendly when relevant

Provide a clear, organized day-by-day breakdown:"""
            else:
                answer_prompt = f"""Based on this data from the knowledge graph, provide a helpful answer to the user's question.
{context_summary}
User Question: {user_query}

Data: {limited_records}

If this is a follow-up question, use the conversation context to provide a relevant answer. For example, if asked about travel times or distances after an itinerary, provide specific information about those locations.

Provide a clear, well-organized answer. If this is a trip planning question, structure your response with clear sections and suggestions:"""

            
            answer_response = llm.invoke(answer_prompt)
            final_answer = answer_response.content if hasattr(answer_response, 'content') else str(answer_response)
            
            return final_answer
        except Exception as e:
            # Last resort: return raw data
            return f"Here's what I found:\n\n{records[:10]}"
        
    except Exception as e:
        return f"Error in hybrid search: {str(e)}"

def query_graph_rag(user_query: str, conversation_history: list = None):
    """
    Main entry point for RAG queries.
    Uses hybrid approach: vector search + graph traversal for optimal results.
    Supports conversation context for follow-up questions.
    
    Args:
        user_query: The current user question (required)
        conversation_history: Optional list of previous messages for context
        conversation_history: List of previous messages for context
    """
    return hybrid_search_rag(user_query, conversation_history)