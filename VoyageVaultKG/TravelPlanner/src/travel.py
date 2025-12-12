# Core Travel Knowledge Graph Functions
# This module handles fetching places, building Neo4j graphs, and LLM interactions

import networkx as nx  # Still used for visualization
import pandas as pd
import requests
import urllib.parse
import matplotlib.pyplot as plt
import re
import os
import sys
import io
from dotenv import load_dotenv
import json
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from neo4j_utils import Neo4jGraph

# Load environment variables
load_dotenv()

# ----------------------------------------------------------------WIKIPEDIA API----------------------------------------------------------------------

def get_wikipedia_info(search_query, original_name=None):
    """Fetch Wikipedia information for a given name
    
    Args:
        search_query: Search query (can include location context, e.g., "Fan Pier Park Boston")
        original_name: Original place name (for display purposes)
    """
    if original_name is None:
        original_name = search_query
    print(f"🔍 Fetching Wikipedia info for: {original_name} (search: {search_query})")
    
    # Step 1: Search for the article title
    search_title = "https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=" + \
        urllib.parse.quote(search_query) + \
        "&format=json&origin=*"
    
    try:
        headers = {
            'User-Agent': 'Travel Knowledge Graph Bot 1.0 (https://example.com/contact)'
        }
        search_title_response = requests.get(search_title, headers=headers, timeout=10)
        
        if search_title_response.status_code != 200:
            raise Exception(f"Wikipedia search failed. Status: {search_title_response.status_code}")
        
        search_title_data = search_title_response.json()
        
        if len(search_title_data["query"]["search"]) == 0:
            print(f"⚠️  No Wikipedia article found for: {original_name}")
            return f"No Wikipedia information found for {original_name}"
        
        title = search_title_data["query"]["search"][0]["title"]
        print(f"📄 Found Wikipedia article: {title}")
        
        # Verify the article matches the place name and location context
        original_name_lower = original_name.lower()
        title_lower = title.lower()
        
        # Check if article title contains the place name (fuzzy match)
        place_words = set(original_name_lower.split())
        title_words = set(title_lower.split())
        # Remove common words
        common_words = {'the', 'a', 'an', 'and', 'or', 'of', 'in', 'on', 'at', 'to', 'for', 'with', 'from', 'boston', 'massachusetts'}
        place_words = place_words - common_words
        title_words = title_words - common_words
        
        # Check if significant words from place name appear in title
        matching_words = place_words & title_words
        
        # Stricter matching: require at least 2 matching words if place has 2+ words
        # This prevents "Fan Pier Park" from matching "Raymond L. Flynn Marine Park" (only "Park" matches)
        if len(place_words) >= 2:
            # For multi-word places, require at least 2 words to match
            place_name_match = len(matching_words) >= 2
        elif len(place_words) == 1:
            # For single-word places, require that word to match
            place_name_match = len(matching_words) >= 1
        else:
            # No significant words (shouldn't happen, but handle it)
            place_name_match = False
        
        # Verify location context if provided
        location_mismatch = False
        if "Boston" in search_query or "Massachusetts" in search_query:
            if "Florida" in title or "Tampa" in title:
                location_mismatch = True
        
        # If article doesn't match place name or has location mismatch, try to find better match
        if not place_name_match or location_mismatch:
            print(f"⚠️  Warning: Found article '{title}' which may not match '{original_name}'. Trying to find better match...")
            # Try to find a better match
            best_match = None
            best_score = 0
            
            for result in search_title_data["query"]["search"][:10]:  # Check more results
                result_title = result.get("title", "")
                result_title_lower = result_title.lower()
                result_snippet = result.get("snippet", "").lower()
                
                # Calculate match score
                score = 0
                result_title_words = set(result_title_lower.split()) - common_words
                matching = place_words & result_title_words
                if matching:
                    score += len(matching) * 3  # Title match is very important
                    # Bonus if all significant words match
                    if matching == place_words and len(place_words) > 0:
                        score += 10
                
                # Check snippet for place name (all words)
                snippet_mentions = sum(1 for word in place_words if len(word) > 3 and word in result_snippet)
                if snippet_mentions > 0:
                    score += snippet_mentions
                
                # Check location context
                if "Boston" in search_query or "Massachusetts" in search_query:
                    if "boston" in result_snippet or "massachusetts" in result_snippet:
                        score += 1
                    if "florida" in result_title_lower or "tampa" in result_title_lower:
                        score -= 10  # Heavy penalty for wrong location
                
                # Penalize generic city names (e.g., "Boston" for "View Boston")
                if result_title_lower == "boston" and original_name_lower != "boston":
                    score -= 5
                
                if score > best_score:
                    best_score = score
                    best_match = result_title
            
            # Only use better match if it has at least 2 matching words AND score >= 6
            # Check if best_match has sufficient word overlap
            best_match_words = set(best_match.lower().split()) - common_words
            best_match_overlap = place_words & best_match_words
            best_match_has_enough_words = len(best_match_overlap) >= min(2, len(place_words) // 2) if place_words else False
            
            if best_match and best_match_has_enough_words and best_score >= 6:
                title = best_match
                print(f"📄 Using better match: {title} (score: {best_score})")
            else:
                # If no good match found, reject and return error message
                if not place_name_match:
                    print(f"❌ No suitable Wikipedia article found for '{original_name}'. Best match '{best_match or title}' doesn't match well enough (score: {best_score}, words matched: {len(best_match_overlap) if best_match else 0}).")
                    return f"No suitable Wikipedia article found for {original_name}. The search returned articles that don't match the place name."
                else:
                    print(f"⚠️  No better match found, using: {title}")

        # Step 2: Fetch the article extract
        search_url = "https://en.wikipedia.org/w/api.php?action=query&format=json&prop=extracts&titles=" + \
            urllib.parse.quote(title) + \
            "&explaintext=1&origin=*"
        
        search_response = requests.get(search_url, headers=headers, timeout=10)
        
        if search_response.status_code != 200:
            raise Exception(f"Wikipedia extract failed. Status: {search_response.status_code}")

        search_data = search_response.json()
        data = search_data['query']['pages']
        page_number = list(data.keys())[0]
        
        if page_number == "-1":
            print(f"⚠️  Wikipedia page not found for: {original_name}")
            return f"No Wikipedia page found for {original_name}"
        
        extracted_text = data[page_number]['extract']
        
        if not extracted_text or len(extracted_text.strip()) < 50:
            print(f"⚠️  Wikipedia article too short for: {original_name}")
            return f"Wikipedia article for {original_name} is too short or empty"
        
        print(f"✅ Retrieved {len(extracted_text)} characters from Wikipedia")
        return extracted_text
        
    except requests.exceptions.Timeout:
        print(f"⚠️  Wikipedia request timed out for: {original_name}")
        return f"Wikipedia request timed out for {original_name}"
    except Exception as e:
        print(f"⚠️  Wikipedia error for {original_name}: {str(e)}")
        return f"Error fetching Wikipedia info for {original_name}: {str(e)}"


# ----------------------------------------------------------------MAPS API----------------------------------------------------------------------

def get_maps_places(location, search_text="Most Popular places in ", interests=None):
    """Fetch popular places using Google Maps Places API (New)
    
    The new Places API supports interest-based searching through:
    1. Natural language textQuery (what we use) - works great for interests
    2. The API intelligently interprets interests like "museums", "historical sites", etc.
    
    Args:
        location: Location name
        search_text: Base search text (default: "Most Popular places in ")
        interests: Optional interests to include in search (e.g., "museums, historical sites, food")
    """
    api_key = os.getenv("GMAPS_API_KEY")
    if not api_key:
        raise ValueError("No Google Maps API key provided. Set the GMAPS_API_KEY environment variable")
    
    # Build search query based on interests
    # The new Places API's textQuery supports natural language queries with interests
    # It intelligently maps terms like "museums", "historical sites", "food", etc. to relevant places
    if interests and interests.strip():
        # If interests are provided, search for places matching those interests
        interests_clean = interests.strip()
        # The API handles natural language well, so we can use interests directly
        # Examples that work well:
        # - "museums in Boston"
        # - "historical sites, parks in Boston"
        # - "food, restaurants in Boston"
        search_query = f"{interests_clean} in {location}"
    else:
        # Default: search for popular places
        search_query = search_text + location
    
    search_url = "https://places.googleapis.com/v1/places:searchText"
    
    # Enhanced field mask with additional useful fields from Places API (New)
    # Includes: displayName, rating, formattedAddress, location, types, priceLevel,
    # userRatingCount, currentOpeningHours, regularOpeningHours, editorialSummary, websiteUri
    field_mask = (
        'places.displayName,'
        'places.rating,'
        'places.formattedAddress,'
        'places.location,'
        'places.types,'
        'places.priceLevel,'
        'places.userRatingCount,'
        'places.currentOpeningHours,'
        'places.regularOpeningHours,'
        'places.editorialSummary,'
        'places.websiteUri,'
        'places.id'
    )
    
    headers = {
        'Content-Type': 'application/json',
        'X-Goog-Api-Key': api_key,
        'X-Goog-FieldMask': field_mask
    }
    
    # Build request data
    # The new Places API searchText endpoint supports:
    # - textQuery: Natural language search (supports interests like "museums", "historical sites")
    # - maxResultCount: Number of results to return
    # - locationBias: Optional geographic bias (we omit it and let textQuery handle location)
    # - includedTypes: Optional array of place types (not used here, textQuery is more flexible)
    #
    # Note: The textQuery parameter is very powerful and handles interests well:
    # - "museums in Boston" → finds museums
    # - "historical sites, parks in Boston" → finds historical sites and parks
    # - "food, restaurants in Boston" → finds restaurants and food places
    data = {
        "textQuery": search_query,
        "maxResultCount": 3,  # Fetch 20 places per search (increased for larger KG)
        # The API automatically extracts location from textQuery, so no need for locationBias
        # If you want more control, you could add:
        # "includedTypes": ["museum", "park"]  # But textQuery is more flexible
    }
    
    print(f"🔍 Fetching places from Google Places API (New) for: {location}")
    print(f"📡 API Endpoint: {search_url}")
    print(f"🔑 Using API Key: {api_key[:10]}...")
    
    try:
        search_response = requests.post(search_url, headers=headers, json=data, timeout=30)
        
        print(f"📊 Response Status: {search_response.status_code}")
        
        if search_response.status_code == 200:
            search_data = search_response.json()
            print(f"📄 Raw API Response: {json.dumps(search_data, indent=2)[:500]}...")
            
            # Convert new API format to old format for compatibility
            results = []
            places = search_data.get("places", [])
            
            for place in places:
                result = {
                    "name": place.get("displayName", {}).get("text", "Unknown"),
                    "rating": place.get("rating", 0),
                    "formatted_address": place.get("formattedAddress", ""),
                    "place_id": place.get("id", ""),
                    "types": place.get("types", []),
                    "price_level": place.get("priceLevel", 0),
                    "user_ratings_total": place.get("userRatingCount", 0)
                }
                
                # Extract location coordinates
                if "location" in place:
                    result["geometry"] = {
                        "location": {
                            "lat": place["location"].get("latitude", 0),
                            "lng": place["location"].get("longitude", 0)
                        }
                    }
                
                # Extract opening hours
                current_hours = place.get("currentOpeningHours", {})
                regular_hours = place.get("regularOpeningHours", {})
                
                # Check if currently open
                result["open_now"] = current_hours.get("openNow", None)
                
                # Get weekday text (human-readable hours)
                if regular_hours.get("weekdayDescriptions"):
                    result["opening_hours"] = regular_hours.get("weekdayDescriptions", [])
                elif current_hours.get("weekdayDescriptions"):
                    result["opening_hours"] = current_hours.get("weekdayDescriptions", [])
                else:
                    result["opening_hours"] = []
                
                # Format opening hours as a single string for easier use
                if result["opening_hours"]:
                    result["opening_hours_text"] = "; ".join(result["opening_hours"][:3])  # Show first 3 days
                else:
                    result["opening_hours_text"] = "Hours not available"
                
                # Extract editorial summary (AI-powered summary from Places API New)
                editorial_summary = place.get("editorialSummary", {})
                if editorial_summary and isinstance(editorial_summary, dict):
                    result["summary"] = editorial_summary.get("text", "")
                elif isinstance(editorial_summary, str):
                    result["summary"] = editorial_summary
                else:
                    result["summary"] = ""
                
                # Extract website URI
                result["website"] = place.get("websiteUri", "")
                
                results.append(result)
            
            print(f"✅ Successfully found {len(results)} places from Google Places API (New)")
            
            # Print details of found places
            for i, result in enumerate(results[:5]):  # Show first 5 places
                print(f"  {i+1}. {result['name']} (Rating: {result['rating']}, Reviews: {result['user_ratings_total']})")
            
            return results
            
        elif search_response.status_code == 403:
            error_data = search_response.json() if search_response.headers.get('content-type', '').startswith('application/json') else {}
            error_message = error_data.get("error", {}).get("message", "Unknown error")
            print(f"❌ Google Places API (New) not enabled or API key invalid!")
            print(f"🔧 To enable it:")
            print(f"   1. Go to: https://console.cloud.google.com/apis/library/places-backend.googleapis.com")
            print(f"   2. Select your project")
            print(f"   3. Click 'Enable'")
            print(f"   4. Wait a few minutes for activation")
            print(f"   5. Make sure your API key has Places API (New) permissions")
            print(f"   6. Check API key restrictions in: https://console.cloud.google.com/apis/credentials")
            raise Exception(f"Places API (New) access denied: {error_message}")
        elif search_response.status_code == 400:
            error_data = search_response.json() if search_response.headers.get('content-type', '').startswith('application/json') else {}
            error_message = error_data.get("error", {}).get("message", "Bad request")
            print(f"❌ Invalid request to Google Places API (New)")
            print(f"   Error: {error_message}")
            raise Exception(f"Invalid Places API request: {error_message}")
        elif search_response.status_code == 429:
            error_data = search_response.json() if search_response.headers.get('content-type', '').startswith('application/json') else {}
            error_message = error_data.get("error", {}).get("message", "Rate limit exceeded")
            print(f"⚠️  Google Places API rate limit exceeded")
            print(f"   Please wait a moment and try again")
            raise Exception(f"Places API rate limit exceeded: {error_message}")
            
        else:
            error_data = search_response.json() if search_response.headers.get('content-type', '').startswith('application/json') else {}
            error_message = error_data.get("error", {}).get("message", search_response.text)
            raise Exception(f"Google Places API failed. Status: {search_response.status_code}, Error: {error_message}")
            
    except requests.exceptions.Timeout:
        raise Exception("Google Places API request timed out. Please try again.")
    except requests.exceptions.RequestException as e:
        raise Exception(f"Network error calling Google Places API: {str(e)}")
    except json.JSONDecodeError as e:
        raise Exception(f"Invalid JSON response from Google Places API: {str(e)}")
    except Exception as e:
        raise Exception(f"Unexpected error calling Google Places API: {str(e)}")




# -------------------------------------------------Wiki details of Maps recommended places-------------------------------------------------------

def get_wiki_desc_for_places(destination_location, sz=2):
    """Get Wikipedia descriptions for top places in a destination"""
    places = get_maps_places(destination_location, "Most Popular places in ")
    place_descriptors = []
    
    for i in range(min(sz, len(places))):
        description = get_wikipedia_info(places[i]["name"])

        place_descriptor = {
            "place": places[i]["name"],
            "description": description,
            "destination": destination_location
        }
        place_descriptors.append(place_descriptor)
    
    return place_descriptors


# ----------------------------------------------------------------LOCAL LLM (OLLAMA) API----------------------------------------------------------------------

def call_local_llm(prompt, model="qwen2.5:3b", temperature=0.2):
    """
    Call Ollama local LLM with the given prompt
    
    Args:
        prompt (str): The prompt to send to the model
        model (str): Model name (options: qwen2.5:3b, smollm2:1.7b, llama3.2:3b, gemma2:2b, mistral, etc.)
        temperature (float): Sampling temperature (0.0 to 1.0)
    
    Returns:
        str: Generated text response
    """
    url = "http://localhost:11434/api/generate"
    
    data = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": temperature,
            "top_p": 0.9,
            "top_k": 40,
            "num_predict": 4096,
            "num_ctx": 16384  # Increased context window to handle larger prompts
        }
    }
    
    print(f"🤖 Calling local LLM ({model})...")
    
    try:
        response = requests.post(url, json=data, timeout=180)
        
        if response.status_code != 200:
            raise Exception(f"Ollama API failed. Status: {response.status_code}, Response: {response.text}")
        
        response_json = response.json()
        
        if "response" in response_json:
            print(f"✅ Local LLM response received")
            return response_json["response"]
        
        raise Exception("No valid response generated from Ollama")
        
    except requests.exceptions.ConnectionError:
        raise Exception(
            "Cannot connect to Ollama. Please ensure:\n"
            "1. Ollama is installed: brew install ollama\n"
            "2. Ollama service is running: ollama serve\n"
            "3. Model is downloaded: ollama pull qwen2.5:3b"
        )
    except requests.exceptions.Timeout:
        raise Exception("Ollama request timed out. The model might be processing a complex prompt.")
    except Exception as e:
        raise Exception(f"Error calling Ollama: {str(e)}")


# Alias for backward compatibility
def call_gemini_api(prompt, model="qwen2.5:3b", temperature=0.2):
    """Alias for call_local_llm for backward compatibility"""
    return call_local_llm(prompt, model=model, temperature=temperature)


# ----------------------------------------------------------------Knowledge Extraction with Local LLM----------------------------------------------------------------------

def extract_knowledge_from_gemini(destination):
    """Extract structured knowledge about a destination using local LLM (Ollama)"""
    # Get descriptive information about the places
    place_descriptors = get_wiki_desc_for_places(destination)
    
    # Ask local LLM to structure this into a TSV format
    extraction_prompt = f"""Based on the following information about tourist attractions in {destination}, extract a highly detailed knowledge graph in TSV format that captures diverse relationships between attractions, their history, significance, and travel-related insights.
    {place_descriptors}

    Format:
    Create a TSV with the following columns:

    Node_1: The name of the entity (e.g., attraction, person, event, historical figure, location, year).
    Relation: The relationship between Node_1 and Node_2 (e.g., LOCATED_IN, BUILT_IN, KNOWN_FOR, DESIGNED_BY, INFLUENCED_BY, HAS_EVENT, CULTURAL_IMPORTANCE, RECOMMENDED_ACTIVITY).
    Node_2: The entity that Node_1 is related to.
    Node_1_Type: The type of Node_1 (e.g., Attraction, Landmark, Event, Architect, Year, Culture, TravelTip).
    Node_2_Type: The type of Node_2 (e.g., Location, AttractionType, Architect, Year, CulturalAspect, RecommendedActivity).
    Attributes: A JSON string with additional information (e.g., opening hours, ticket price, notable facts, visiting tips).
    
    Guidelines:
    - Extract at least 8 relationships per attraction to create a dense knowledge graph.
    - Include core travel-related information such as:
      * Best time to visit (e.g., "Eiffel Tower" → BEST_VISITED_IN → "Evening")
      * Famous events held there (e.g., "Sydney Opera House" → HOSTS_EVENT → "Vivid Sydney Festival")
      * Recommended activities (e.g., "Grand Canyon" → RECOMMENDED_ACTIVITY → "Hiking")
      * Nearby attractions (e.g., "Louvre Museum" → NEARBY_ATTRACTION → "Seine River")
      * Historical significance (e.g., "Colosseum" → HISTORIC_IMPORTANCE → "Gladiator battles")
      * Influences (e.g., "Taj Mahal" → INFLUENCED_BY → "Mughal Architecture")
      * Travel insights (e.g., "Machu Picchu" → TRAVEL_TIP → "Get tickets in advance")
    - Ensure each attraction is connected to broader travel concepts
    
    Instructions for Output:
    Just return the TSV content without markdown formatting or extra text.
    The first line should be the header row."""

    tsv_content = call_gemini_api(extraction_prompt)
    
    # Clean up the response to ensure it's just TSV content
    if "```" in tsv_content:
        tsv_content = tsv_content.split("```")[1].strip()
        if tsv_content.startswith("tsv"):
            tsv_content = tsv_content[3:].strip()
    
    return tsv_content


# ----------------------------------------------------------------Knowledge Pandas Dataframe----------------------------------------------------------------------

def create_travel_knowledge_dataframe(destination_location: str) -> pd.DataFrame:
    """Create a DataFrame containing travel knowledge about places in the specified destination"""
    print(f"Creating travel knowledge graph for {destination_location}...")
    
    # Get TSV content from local LLM
    tsv_content = extract_knowledge_from_gemini(destination_location)
    
    # Convert TSV string to DataFrame
    df = pd.read_csv(io.StringIO(tsv_content), sep='\t')
    
    # Handle data cleaning
    if 'Attributes' in df.columns:
        df['Attributes'] = df['Attributes'].apply(lambda x: '{}' if pd.isna(x) or x == '' else x)
        
        def ensure_json(attr_str):
            try:
                if isinstance(attr_str, dict):
                    return json.dumps(attr_str)
                json.loads(attr_str)
                return attr_str
            except:
                return '{}'
        
        df['Attributes'] = df['Attributes'].apply(ensure_json)
    
    # Remove duplicates
    df = df.drop_duplicates(subset=['Node_1', 'Relation', 'Node_2'])
    
    return df


def sanitize_key(name):
    """Converts a name into a valid _key for Neo4j"""
    name = name.lower().strip()
    name = re.sub(r'[^a-z0-9_-]', '_', name)
    # Collapse multiple consecutive underscores to single underscore
    name = re.sub(r'_+', '_', name)
    # Remove leading/trailing underscores
    name = name.strip('_')
    return name


# ----------------------------------------------------------------Knowledge Graph from Dataframe----------------------------------------------------------------------

def generate_knowledge_graph(G, destination):
    """Generate a knowledge graph from destination data and add to existing graph"""
    print(f"\nInput graph before modification: {G.number_of_nodes()} nodes and {G.number_of_edges()} edges")
    
    df = create_travel_knowledge_dataframe(destination)
    
    print("\nSample of the knowledge graph data:")
    print(df.head(2).to_string())
    
    nodes_added = 0
    edges_added = 0
    
    for _, row in df.iterrows():
        node1_key = sanitize_key(row['Node_1'])
        node2_key = sanitize_key(row['Node_2'])

        if not G.has_node(node1_key):
            G.add_node(node1_key, name=row['Node_1'], node_type=row['Node_1_Type'])
            nodes_added += 1
        
        if not G.has_node(node2_key):
            G.add_node(node2_key, name=row['Node_2'], node_type=row['Node_2_Type'])
            nodes_added += 1

        if not G.has_edge(node1_key, node2_key, relation=row['Relation']):
            G.add_edge(node1_key, node2_key, relation=row['Relation'], attributes=row['Attributes'])
            edges_added += 1
    
    print(f"\nAdded {nodes_added} new nodes and {edges_added} new edges")
    print(f"Output graph after modification: {G.number_of_nodes()} nodes and {G.number_of_edges()} edges")
    
    return G


# ----------------------------------------------------------------Knowledge Graph Plot----------------------------------------------------------------------

def plot_knowledge_graph(G, destination=None):
    """Plot the knowledge graph (converts Neo4j graph to NetworkX for visualization)"""
    # Convert Neo4j graph to NetworkX for visualization
    G_nx = nx.Graph()
    
    # Get all nodes - filter out nodes without keys
    query = "MATCH (n) WHERE n.key IS NOT NULL RETURN n.key as key, n.name as name, n.type as type"
    nodes = G.execute_query(query)
    for node in nodes:
        node_key = node.get('key')
        if node_key is not None:  # Double check to be safe
            G_nx.add_node(node_key, name=node.get('name', node_key), type=node.get('type', 'Unknown'))
    
    # Get all edges - only between nodes with valid keys
    query = "MATCH (n1)-[r]->(n2) WHERE n1.key IS NOT NULL AND n2.key IS NOT NULL RETURN n1.key as key1, n2.key as key2, r.relation as relation"
    edges = G.execute_query(query)
    for edge in edges:
        key1 = edge.get('key1')
        key2 = edge.get('key2')
        if key1 is not None and key2 is not None:
            G_nx.add_edge(key1, key2, relation=edge.get('relation', 'RELATED_TO'))
    
    plt.figure(figsize=(20, 15))
    pos = nx.spring_layout(G_nx, seed=42)
    nx.draw(G_nx, pos, with_labels=True, node_size=1000, node_color="lightblue", edge_color="gray")
    
    edge_labels = {(u, v): d.get('relation', 'RELATED_TO') for u, v, d in G_nx.edges(data=True)}
    nx.draw_networkx_edge_labels(G_nx, pos, edge_labels=edge_labels, font_size=10)
    
    title = f"Knowledge Graph for {destination}" if destination else "Knowledge Graph"
    plt.title(title)
    plt.show()


# --------------------------------------------------------Gateway to Create KG if not Exists------------------------------------------------------

def fetch_or_create_city(city_name, existing_city_names, G):
    """Fetches or creates a city in the knowledge graph"""
    try:
        if city_name in existing_city_names:
            print("City already exists in the knowledge graph")
            return G
        else:
            G = generate_knowledge_graph(G, city_name)
            print("City created successfully")
            return G
    except Exception as e:
        raise Exception(f"Error executing graph operation: {str(e)}")


# ----------------------------------------------------------------Use User Input to filter places----------------------------------------------------------------------

def get_top_k_places(input_data, existing_city_names, G, places_data=None):
    """
    Retrieves the top K places based on the user's input data.
    
    Args:
        input_data (dict): User's input data containing destination, budget, interests, etc.
        existing_city_names (list): List of existing city names in the knowledge graph
        G (Neo4jGraph): Neo4j graph representing the knowledge graph
        places_data (list, optional): Pre-fetched places data to use instead of fetching
    
    Returns:
        tuple: (list of recommended places, updated graph)
    """
    # Check if the city exists in the knowledge graph
    G = fetch_or_create_city(input_data["destination"], existing_city_names, G)

    # Use provided places data or fetch new
    if places_data:
        places_google_maps = places_data
    else:
        places_google_maps = get_maps_places(input_data["destination"], "Most Popular places in ")
    
    # NOTE: We keep ALL places for KG creation (KG is like a database - stores all info)
    # Filtering closed places happens later during recommendations only
    
    sz = len(places_google_maps)
    places_ext = []
    results_retrieved = []

    for i in range(sz):
        place_name = places_google_maps[i]["name"].replace('"', '')
        place_key = sanitize_key(place_name)
        print(place_key)
        places_ext.append(place_name)

        try:
            node_data = G.get_node(place_key)
            if not node_data:
                print(f"Node {place_key} not found in graph")
                results_retrieved.append(f'Node "{place_name}" was not found in the knowledge graph.')
                continue
            print(f"Found node {place_key} in graph")
        except Exception as e:
            print(f"Node {place_key} not found in graph: {str(e)}")
            results_retrieved.append(f'Node "{place_name}" was not found in the knowledge graph.')
            continue
            
        # Query the graph for relationships using Neo4j
        try:
            # Get nodes within distance 1-3
            # Filter out system cache nodes to avoid noise in recommendations
            # Also prefer nodes in the same city to avoid cross-city confusion
            system_cache_types = ['ExtractionCache', 'WikipediaData', 'PlacesData', 'ValidationCache']
            destination_city = input_data.get("destination", "").lower()
            destination_key = sanitize_key(destination_city) if destination_city else None
            
            for path_length in range(1, 4):
                # Prefer direct connections and nodes in the same city
                # Limit paths to avoid going through other cities
                if destination_key:
                    # Prefer nodes in the same city to avoid cross-city confusion
                    query = f"""
                    MATCH path = (start {{key: $key}})-[*1..{path_length}]-(end)
                    WHERE end.key <> $key
                      AND end.type IS NOT NULL
                      AND NOT (end.type IN $system_types)
                      AND end.name IS NOT NULL
                    OPTIONAL MATCH (end)-[:LOCATED_IN]->(end_city)
                    WHERE end_city.type = "City"
                    WITH path, start, end, relationships(path) as rels, 
                         COALESCE(end_city.key, null) as end_city_key
                    WHERE end_city_key IS NULL OR end_city_key = $city_key
                    WITH DISTINCT end.key as end_key, 
                         end.name as end_name, 
                         end.type as end_type,
                         start.type as start_type,
                         [r in rels | r.relation] as relationships,
                         end_city_key
                    RETURN end_key, end_name, end_type, start_type, relationships
                    ORDER BY 
                      CASE WHEN end_city_key = $city_key THEN 0 ELSE 1 END,
                      size(relationships) ASC
                    LIMIT 10
                    """
                    result = G.execute_query(query, {"key": place_key, "system_types": system_cache_types, "city_key": destination_key})
                else:
                    # Fallback if no destination city available
                    query = f"""
                    MATCH path = (start {{key: $key}})-[*1..{path_length}]-(end)
                    WHERE end.key <> $key
                      AND end.type IS NOT NULL
                      AND NOT (end.type IN $system_types)
                      AND end.name IS NOT NULL
                    WITH path, start, end, relationships(path) as rels
                    RETURN DISTINCT end.key as end_key, 
                           end.name as end_name, 
                           end.type as end_type,
                           start.type as start_type,
                           [r in rels | r.relation] as relationships
                    ORDER BY size(rels) ASC
                    LIMIT 10
                    """
                    result = G.execute_query(query, {"key": place_key, "system_types": system_cache_types})
                
                for record in result:
                    relationships = [r for r in record.get('relationships', []) if r]
                    if relationships:
                        # Deduplicate relationships in path (remove consecutive duplicates)
                        deduplicated_rels = []
                        prev_rel = None
                        for rel in relationships:
                            if rel != prev_rel:
                                deduplicated_rels.append(rel)
                            prev_rel = rel
                        
                        # Only use unique relationships (avoid showing "ESTABLISHED_IN, ESTABLISHED_IN")
                        unique_rels = list(dict.fromkeys(deduplicated_rels))  # Preserves order
                        
                        if unique_rels:  # Only add if we have unique relationships
                            start_node_type = record.get('start_type', 'unknown type')
                            end_node_name = record.get('end_name', 'unknown')
                            end_node_type = record.get('end_type', 'unknown type')
                            
                            sentence = (f'Node "{place_name}, a {start_node_type}" is connected to '
                                        f'Node "{end_node_name}, a {end_node_type}" by the '
                                        f'relationships: "{", ".join(unique_rels)}".')
                            print(sentence)
                            results_retrieved.append(sentence)
        except Exception as e:
            print(f"Error processing place '{place_name}': {str(e)}")
            results_retrieved.append(f'Error processing relationships for "{place_name}": {str(e)}')

    if not results_retrieved:
        results_retrieved.append("No relationship data could be retrieved from the knowledge graph for the given places.")

    # Build user context - include all fields (they have defaults now)
    user_context_parts = [
        f"Destination: {input_data['destination']}",
        f"Interests: {input_data.get('description', 'general travel interests')}",
        f"Budget: {input_data.get('budget', 'moderate')}"
    ]
    
    user_context = "\n                    ".join(user_context_parts)
    
    # Build places info with opening hours
    places_with_hours = []
    for place in places_google_maps:
        place_name = place.get("name", "Unknown")
        hours_info = ""
        if place.get("opening_hours_text"):
            hours_info = f" (Hours: {place.get('opening_hours_text')})"
        elif place.get("open_now") is True:
            hours_info = " (Currently Open)"
        elif place.get("open_now") is False:
            hours_info = " (Currently Closed)"
        places_with_hours.append(f"{place_name}{hours_info}")
    
    retriever = f"""You are given a list of places and related details extracted from a Knowledge Graph. Your task is to recommend specific places based on the user's preferences. 
                    Filter the relevant places from the data and return a JSON list containing only the exact names of the places, ensuring that the recommendations align with the user's preferences.
                    IMPORTANT: Consider opening hours when making recommendations. Prefer places that are currently open or have favorable opening hours. 
                    Avoid recommending places that are currently closed unless they have exceptional value or the user specifically requests them.

                    USER Data:
                    Total list of places: {places_with_hours}
                    {user_context}

                    Knowledge Graph Data:
                    {results_retrieved}
                    """

    try:
        prompt_prefix = "You are a travel expert and your task is to recommend the best places to visit based on the user's preferences. "
        
        json_list_of_places = call_gemini_api(prompt_prefix + retriever)

        try:
            extracted_list_string = json_list_of_places.strip()
            
            if "```" in json_list_of_places:
                extracted_list_string = json_list_of_places.split("```")[1].strip()
                if extracted_list_string.startswith("json"):
                    extracted_list_string = extracted_list_string[4:].strip()
            else:
                json_pattern = r'\[\s*"[^"]*"(?:\s*,\s*"[^"]*")*\s*\]'
                match = re.search(json_pattern, json_list_of_places)
                if match:
                    extracted_list_string = match.group(0)
            
            extracted_list = json.loads(extracted_list_string)
        except (json.JSONDecodeError, IndexError) as e:
            print(f"Error parsing API response: {str(e)}")
            extracted_list = places_ext

        # Add selected flag to places
        modified_places = []
        for place in places_google_maps:
            if place["name"] in extracted_list:
                modified_place = place.copy()
                modified_place["selected"] = True
                modified_places.append(modified_place)
        
        return modified_places, G
    except Exception as e:
        print(f"Error calling local LLM: {str(e)}")
        return places_ext, G


# ------------------------------------------------------ Event Planner ------------------------------------------------------

def parse_timing(timing_str: str) -> tuple:
    """
    Parse timing string like "9:00 AM to 10:30 AM" into (start_time, end_time) as minutes since midnight
    
    Returns:
        (start_minutes, end_minutes) or (None, None) if parsing fails
    """
    if not timing_str or not isinstance(timing_str, str):
        return (None, None)
    
    # Pattern to match "HH:MM AM/PM to HH:MM AM/PM" or "HH:MM AM/PM - HH:MM AM/PM"
    pattern = r'(\d{1,2}):(\d{2})\s*(AM|PM)\s*(?:to|-)\s*(\d{1,2}):(\d{2})\s*(AM|PM)'
    match = re.search(pattern, timing_str, re.IGNORECASE)
    
    if not match:
        return (None, None)
    
    try:
        start_hour = int(match.group(1))
        start_min = int(match.group(2))
        start_period = match.group(3).upper()
        end_hour = int(match.group(4))
        end_min = int(match.group(5))
        end_period = match.group(6).upper()
        
        # Convert to 24-hour format
        if start_period == "PM" and start_hour != 12:
            start_hour += 12
        elif start_period == "AM" and start_hour == 12:
            start_hour = 0
        
        if end_period == "PM" and end_hour != 12:
            end_hour += 12
        elif end_period == "AM" and end_hour == 12:
            end_hour = 0
        
        start_minutes = start_hour * 60 + start_min
        end_minutes = end_hour * 60 + end_min
        
        # Handle end time on next day (e.g., 11:00 PM to 1:00 AM)
        if end_minutes < start_minutes:
            end_minutes += 24 * 60
        
        return (start_minutes, end_minutes)
    except:
        return (None, None)


def format_timing(start_minutes: int, end_minutes: int) -> str:
    """Convert minutes since midnight to formatted time string"""
    start_hour = start_minutes // 60
    start_min = start_minutes % 60
    end_hour = end_minutes // 60
    end_min = end_minutes % 60
    
    # Convert to 12-hour format
    start_period = "AM" if start_hour < 12 else "PM"
    if start_hour == 0:
        start_hour = 12
    elif start_hour > 12:
        start_hour -= 12
    
    end_period = "AM" if end_hour < 12 else "PM"
    if end_hour == 0:
        end_hour = 12
    elif end_hour > 12:
        end_hour -= 12
    
    return f"{start_hour}:{start_min:02d} {start_period} to {end_hour}:{end_min:02d} {end_period}"


def resolve_timing_overlaps(events: List[Dict]) -> List[Dict]:
    """
    Detect and resolve timing overlaps in event list
    
    Args:
        events: List of event dictionaries with 'timing' field
    
    Returns:
        List of events with adjusted timings to avoid overlaps
    """
    if not events or len(events) <= 1:
        return events
    
    # Parse all timings
    parsed_events = []
    for i, event in enumerate(events):
        timing_str = event.get("timing", "")
        start_min, end_min = parse_timing(timing_str)
        
        parsed_events.append({
            "index": i,
            "event": event,
            "start": start_min,
            "end": end_min,
            "original_timing": timing_str
        })
    
    # Filter out events with unparseable timings (keep them as-is)
    valid_events = [e for e in parsed_events if e["start"] is not None and e["end"] is not None]
    invalid_events = [e for e in parsed_events if e["start"] is None or e["end"] is None]
    
    if len(valid_events) <= 1:
        return events  # No overlaps possible
    
    # Sort by start time
    valid_events.sort(key=lambda x: x["start"])
    
    # Detect and resolve overlaps
    resolved_events = []
    buffer_minutes = 15  # 15-minute buffer between events
    
    for i, current in enumerate(valid_events):
        if i == 0:
            # First event - keep as-is
            resolved_events.append(current)
            continue
        
        prev = resolved_events[-1]
        
        # Check for overlap
        if current["start"] < prev["end"] + buffer_minutes:
            # Overlap detected - adjust current event start time
            new_start = prev["end"] + buffer_minutes
            
            # Calculate duration of current event
            duration = current["end"] - current["start"]
            
            # Set new end time
            new_end = new_start + duration
            
            # Update timing string
            current["start"] = new_start
            current["end"] = new_end
            current["event"]["timing"] = format_timing(new_start, new_end)
            
            # Add note about adjustment
            original_note = current["event"].get("additional_notes", "")
            adjustment_note = f"Timing adjusted to avoid overlap with previous event. "
            if original_note:
                current["event"]["additional_notes"] = adjustment_note + original_note
            else:
                current["event"]["additional_notes"] = adjustment_note
        
        resolved_events.append(current)
    
    # Reconstruct event list in original order
    result_events = []
    resolved_dict = {e["index"]: e["event"] for e in resolved_events}
    invalid_dict = {e["index"]: e["event"] for e in invalid_events}
    
    for i in range(len(events)):
        if i in resolved_dict:
            result_events.append(resolved_dict[i])
        elif i in invalid_dict:
            result_events.append(invalid_dict[i])
        else:
            result_events.append(events[i])
    
    return result_events


def event_planner(selected_places, user_input, itinerary_duration_days=None, time_of_day=None):
    """
    Plans a series of events for tourists based on selected places and user input.
    
    Args:
        selected_places (str): String containing list of places selected by user
        user_input (str): Additional user input to customize the event plan
        itinerary_duration_days (float): Number of days for the itinerary (1.0 = 1 day, 0.5 = half day, 0.125 = 3 hours)
        time_of_day (str): Time of day for short durations ('morning', 'afternoon', 'evening', 'night')
    
    Returns:
        list: List of event plan dictionaries with details
    """
    # Format example (clearly marked as format only, not actual places to use)
    format_example = '''[
                {
                  "place_id": 0,
                  "name": "Example Place Name",
                  "details": "Description of the place and what to expect.",
                  "timing": "9:00 AM to 10:30 AM",
                  "Famous Activity": "Activity name",
                  "total_duration": "1-2 hours",
                  "recommended_transport": "Walking",
                  "additional_notes": "Additional tips and notes."
                }
              ]'''
    
    # Extract place names from selected_places for validation
    try:
        if isinstance(selected_places, str):
            places_list = json.loads(selected_places)
        else:
            places_list = selected_places
        
        # Extract place names (handle both string and dict formats)
        valid_place_names = []
        for place in places_list:
            if isinstance(place, dict):
                # Extract name from dict (could be "name" key or the place name itself)
                place_name = place.get("name", "") or str(place)
            else:
                # Extract name from string (remove hours info if present)
                place_name = str(place).split(" (Hours:")[0].split(" (Currently")[0].strip()
            if place_name:
                valid_place_names.append(place_name.lower())
    except:
        # Fallback: try to extract names from string
        valid_place_names = [p.strip().lower() for p in selected_places.replace('"', '').split(',') if p.strip()]
    
    # Build duration constraint message
    duration_constraint = ""
    if itinerary_duration_days and itinerary_duration_days > 0:
        if itinerary_duration_days == 0.125:  # 3 hours
            time_window = ""
            if time_of_day:
                if time_of_day == 'morning':
                    time_window = "9:00 AM to 12:00 PM (morning hours)"
                elif time_of_day == 'afternoon':
                    time_window = "12:00 PM to 3:00 PM (afternoon hours)"
                elif time_of_day == 'evening':
                    time_window = "3:00 PM to 6:00 PM (evening hours)"
                elif time_of_day == 'night':
                    time_window = "6:00 PM to 9:00 PM (night hours)"
                else:
                    time_window = f"during {time_of_day} hours"
            else:
                time_window = "9:00 AM to 12:00 PM (morning hours)"
            
            duration_constraint = f"\n\nCRITICAL DURATION CONSTRAINT: The itinerary must fit within 3 hours ({time_window}). "
            duration_constraint += "You MUST shortlist to only 1-2 most essential places that can be visited in 3 hours. "
            duration_constraint += f"All events MUST be scheduled {time_window}. "
            duration_constraint += "Consider travel time between places and typical visit durations (1-1.5 hours per place). "
            duration_constraint += "Prioritize must-visit places if available. "
        elif itinerary_duration_days == 0.5:  # Half day
            time_window = ""
            if time_of_day:
                if time_of_day == 'morning':
                    time_window = "9:00 AM to 1:00 PM (morning half-day)"
                elif time_of_day == 'afternoon':
                    time_window = "1:00 PM to 5:00 PM (afternoon half-day)"
                elif time_of_day == 'evening':
                    time_window = "2:00 PM to 6:00 PM (evening half-day)"
                else:
                    time_window = f"during {time_of_day} hours"
            else:
                time_window = "9:00 AM to 1:00 PM (morning half-day)"
            
            duration_constraint = f"\n\nCRITICAL DURATION CONSTRAINT: The itinerary must fit within half a day ({time_window}). "
            duration_constraint += "You MUST shortlist to only 2-3 most essential places that can be visited in half a day. "
            duration_constraint += f"All events MUST be scheduled {time_window}. "
            duration_constraint += "Consider travel time between places and typical visit durations (1-2 hours per place). "
            duration_constraint += "Prioritize must-visit places if available. "
        elif itinerary_duration_days == 1:
            duration_constraint = f"\n\nCRITICAL DURATION CONSTRAINT: The itinerary must fit within 1 day. "
            duration_constraint += "You MUST shortlist and prioritize the most important places that can realistically be visited in one day. "
            duration_constraint += "Consider travel time between places, opening hours, and typical visit durations. "
            duration_constraint += "Do NOT include all places - select only the top 3-5 most essential places that provide the best experience. "
        else:
            duration_constraint = f"\n\nCRITICAL DURATION CONSTRAINT: The itinerary must fit within {itinerary_duration_days} day(s). "
            duration_constraint += f"You should distribute the places across {int(itinerary_duration_days)} days, with 3-5 places per day maximum. "
            duration_constraint += "Group nearby places together on the same day to minimize travel time. "
            duration_constraint += "Prioritize must-visit places and ensure they are included. "
        
        duration_constraint += "If there are too many places to fit in the duration, prioritize based on: "
        duration_constraint += "1) Must-visit places (highest priority), 2) User interests, 3) Ratings/popularity, 4) Proximity to other selected places. "
    
    prompt = (user_input + "Plan a series of events that will provide a memorable experience for the group. "
             "\nCRITICAL: You MUST ONLY use the places listed in 'Selected Places' below. Do NOT include any example places, demo places, or places not in the list. "
             "The example format below is ONLY to show you the JSON structure - do NOT use the example place names.\n\n"
             "Selected Places:" + selected_places + 
             duration_constraint +
             "\n\nIMPORTANT: When planning timings for each place, you MUST consider the opening and closing hours of each place. "
             "Do not schedule visits when places are closed. Ensure that the timing for each event falls within the place's operating hours. "
             "If a place is currently closed or has no opening hours listed, suggest alternative timings or nearby alternatives in the 'additional_notes' field. "
             "For must-visit places that are closed, suggest the best alternative time to visit or similar nearby attractions. "
             "If opening hours are not provided, use reasonable assumptions based on the place type (e.g., museums typically 9am-5pm, parks may be 24/7). "
             "\nReturn a smart plan in the form of a JSON list with the same structure as the format example below. "
             "Ensure that the plan includes the locations (ONLY from Selected Places above), details, timings (that respect opening hours), "
             "famous activities, total duration, recommended transport, and additional notes (including suggestions for closed places). "
             "\nFormat example (structure only, do NOT use these example place names):" + format_example)
    
    response = call_gemini_api(prompt)
    
    # Handle different response formats
    if "```" in response:
        resp = response.split("```")[1].strip()
        if resp.startswith("json"):
            resp = resp[4:].strip()
    else:
        resp = response.strip()
    
    try:
        event_list = json.loads(resp)
        # Ensure it's a list
        if not isinstance(event_list, list):
            event_list = [event_list]
        
        # Filter out any events that don't match the selected places
        # This prevents the LLM from including example/demo places
        filtered_events = []
        for event in event_list:
            event_name = event.get("name", "").strip()
            if not event_name:
                continue
            
            # Check if event name matches any of the valid place names
            event_name_lower = event_name.lower()
            matches = False
            for valid_name in valid_place_names:
                # Check if event name contains valid place name or vice versa (fuzzy match)
                if valid_name in event_name_lower or event_name_lower in valid_name:
                    matches = True
                    break
                # Also check if they share significant words (for partial matches)
                valid_words = set(valid_name.split())
                event_words = set(event_name_lower.split())
                # Remove common words
                common_words = {'the', 'a', 'an', 'and', 'or', 'of', 'in', 'on', 'at', 'to', 'for', 'with', 'from'}
                valid_words = valid_words - common_words
                event_words = event_words - common_words
                if len(valid_words) > 0 and len(valid_words & event_words) >= min(2, len(valid_words)):
                    matches = True
                    break
            
            if matches:
                filtered_events.append(event)
            else:
                print(f"⚠️  Filtered out event '{event_name}' - not in selected places list")
        
        if not filtered_events:
            print("⚠️  Warning: No valid events after filtering. Returning all events as fallback.")
            return event_list
        
        # Resolve timing overlaps
        filtered_events = resolve_timing_overlaps(filtered_events)
        
        return filtered_events
    except json.JSONDecodeError as e:
        print(f"Error parsing JSON response: {e}")
        print(f"Raw response: {resp[:200]}...")
        # Return a default event list if parsing fails
        return [
            {
                "place_id": 0,
                "name": "Demo Event",
                "details": "This is a demo event due to API parsing error",
                "timing": "9:00 AM to 5:00 PM",
                "Famous Activity": "General sightseeing",
                "total_duration": "8 hours",
                "recommended_transport": "Walking",
                "additional_notes": "Please check API configuration for full functionality"
            }
        ]


# ----------------------------------------------------------------Initialize Graph----------------------------------------------------------------------

def initialize_graph():
    """Initialize and return a Neo4j graph connection"""
    G = Neo4jGraph()
    return G


# ----------------------------------------------------------------Example Usage----------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 80)
    print("⚠️  DIRECT EXECUTION NOT ALLOWED")
    print("=" * 80)
    print()
    print("This module (travel.py) is a library module and should not be run directly.")
    print()
    print("Please use the main entry point instead:")
    print("  python main.py")
    print()
    print("=" * 80)
    sys.exit(1)

