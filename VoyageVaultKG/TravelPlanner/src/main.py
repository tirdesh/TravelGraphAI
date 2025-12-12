#!/usr/bin/env python3
"""
Travel Planner - Main Entry Point
Single file to run the travel planning system with caching and pre-validation

Usage:
    python main.py

Features:
    - Caches places data (refreshes if > 7 days old)
    - Caches Wikipedia data (refreshes if > 30 days old)
    - Pre-validates all triples before saving to Neo4j
    - Simple location-based input
"""

import os
import sys
import re
import hashlib
import json
import io
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from dotenv import load_dotenv

# Import from other modules
from neo4j_utils import Neo4jGraph
from travel import (
    get_maps_places, get_wikipedia_info,
    sanitize_key, call_gemini_api, get_top_k_places, event_planner
)
from travel_triples import (
    validate_triple, validate_triples_batch, validate_relation_type, generate_knowledge_graph_with_validation
)

load_dotenv()

# Cache directory for validation cache (separate from Neo4j KG)
CACHE_DIR = Path(".cache")
CACHE_DIR.mkdir(exist_ok=True)
VALIDATION_CACHE_FILE = CACHE_DIR / "validation_cache.json"


def get_validation_cache_key(node1: str, relation: str, node2: str, node1_type: str, node2_type: str) -> str:
    """Generate a cache key for validation"""
    cache_string = f"{node1}|{relation}|{node2}|{node1_type}|{node2_type}"
    return hashlib.md5(cache_string.encode()).hexdigest()


def load_validation_cache() -> Dict[str, Dict]:
    """Load validation cache from JSON file"""
    if VALIDATION_CACHE_FILE.exists():
        try:
            with open(VALIDATION_CACHE_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️  Error loading validation cache: {e}")
            return {}
    return {}


def save_validation_cache(cache: Dict[str, Dict]):
    """Save validation cache to JSON file"""
    try:
        with open(VALIDATION_CACHE_FILE, 'w') as f:
            json.dump(cache, f, indent=2)
    except Exception as e:
        print(f"⚠️  Error saving validation cache: {e}")


def get_cached_validation(cache_key: str, cache_dict: Optional[Dict] = None) -> Optional[Dict]:
    """
    Get cached validation result from JSON file or provided cache dict
    
    Args:
        cache_key: Cache key to look up
        cache_dict: Optional pre-loaded cache dictionary (for performance)
    
    Returns:
        Cached validation result or None
    """
    if cache_dict is not None:
        return cache_dict.get(cache_key)
    cache = load_validation_cache()
    return cache.get(cache_key)


def store_validation_cache(cache_key: str, validation_result: Dict):
    """Store validation result in JSON file (separate from Neo4j KG)"""
    cache = load_validation_cache()
    cache[cache_key] = {
        "valid": validation_result.get("valid", False),
        "confidence": validation_result.get("confidence", 0.5),
        "reasoning": validation_result.get("reasoning", ""),
        "suggested_fix": validation_result.get("suggested_fix"),
        "cached_at": datetime.now().isoformat()
    }
    save_validation_cache(cache)


def is_valid_node_name(name: str) -> bool:
    """
    Check if a node name is valid (not a coordinate, not too long, not a description)
    
    Args:
        name: Node name to validate
    
    Returns:
        True if valid, False otherwise
    """
    if not name or not isinstance(name, str):
        return False
    
    name = name.strip()
    # Explicit check for empty string after stripping
    if not name or len(name) == 0:
        return False
    
    # Reject coordinates (patterns like "42.3597° N, 71.0689° W" or "Coordinates: ...")
    if "Coordinates:" in name:
        return False
    # Check for coordinate patterns (degree symbol with numbers)
    if re.search(r'\d+\.\d+\s*°', name):  # Pattern like "42.3597°" or "42.3597 °"
        return False
    
    # Reject very long names (likely descriptions, not entity names)
    # Increased threshold to 150 to allow longer legitimate names
    if len(name) > 150:
        return False
    
    # Reject names that look like sentences (multiple periods, commas suggest descriptions)
    # But allow common abbreviations like "St.", "Jr.", "Sr.", "Dr.", "Mr.", "Mrs."
    # Count periods and commas, but be lenient for short names
    if len(name) > 50:  # Only apply strict check to longer names
        if name.count('.') > 3 or name.count(',') > 3:
            return False
    
    # Reject generic placeholder names
    generic_placeholders = [
        "famous architect", "nearby landmark", "special activity",
        "public transportation", "famous person", "local organization",
        "famous architect", "nearby landmark", "special activity",
        "actual architect name", "actual landmark name", "actual activity name",
        "local river name", "famous local person", "local monument name"
    ]
    name_lower = name.lower()
    if any(placeholder in name_lower for placeholder in generic_placeholders):
        return False
    
    # Reject placeholder patterns like [ACTUAL_NAME]
    if re.search(r'\[.*\]', name):  # Reject [ACTUAL_NAME] style placeholders
        return False
    if name.startswith("Actual ") or name.startswith("actual "):
        return False
    
    # Reject names that start with common description phrases (but allow "The " for place names)
    # "The " is common in place names (The Louvre, The White House), so we allow it
    description_starters = [
        "This ", "These ", "That ", "Those ",
        "It has ", "It is ", "It was ", "It can ", "It will ",
        "There is ", "There are ", "Located at ", "Situated at ",
        "Has ", "Have ", "Includes ", "Features ", "Contains ",
        "You can ", "You should ", "You will ", "You must ",
        "A ", "An "  # Reject sentences starting with "A symbol of...", "An example of..."
    ]
    if any(name.startswith(starter) for starter in description_starters):
        # Exception: Allow "A" or "An" if it's a short proper noun (e.g., "A Street", "An Island")
        if name.startswith("A ") or name.startswith("An "):
            # Check if it's a short name (likely a proper noun) vs a long description
            if len(name) > 30:  # Long names starting with "A"/"An" are likely descriptions
                return False
        else:
            return False
    
    # Reject names that are clearly sentences (contain verbs in present tense)
    # This is a heuristic - if it looks like a sentence, reject it
    # NOTE: We don't reject "and", "or", "but" as they're common in entity names
    # (e.g., "Smith and Sons", "Friends of the Park", "Soldiers and Sailors Monument")
    sentence_indicators = [
        " is ", " are ", " was ", " were ", " has ", " have ",
        " can ", " will ", " should ", " must ", " may ", " might ",
        " does ", " do ", " did ", " gets ", " got ",
        " of the ", " of a ", " of an "  # "A symbol of the state's..."
        # Removed " and ", " or ", " but " - too common in valid entity names
    ]
    # Check for sentence indicators (apply to names longer than 15 chars)
    # Only reject if it contains verb-like indicators, not just connectors
    if len(name) > 15:
        if any(indicator in name.lower() for indicator in sentence_indicators):
            return False
    
    # Reject names that end with a period (likely a sentence, not an entity name)
    if name.endswith('.'):
        # Exception: Allow abbreviations like "Dr.", "St.", "Jr.", "Sr.", "Inc.", "Ltd."
        abbreviations = ['dr.', 'st.', 'jr.', 'sr.', 'inc.', 'ltd.', 'mr.', 'mrs.', 'ms.']
        if name.lower().endswith(tuple(abbreviations)):
            return True  # Allow abbreviations
        return False  # Reject sentences ending with period
    
    return True


def get_or_fetch_places(G: Neo4jGraph, location: str, interests: str = None, force_refresh: bool = False) -> List[Dict]:
    """
    Get places from Neo4j if fresh (< 7 days), otherwise fetch from API
    
    Args:
        G: Neo4j graph connection
        location: Location name
        interests: Optional interests to search for (e.g., "museums, historical sites")
        force_refresh: Force refresh even if data is fresh
    
    Returns:
        List of place dictionaries
    """
    location_key = sanitize_key(location)
    
    # Check if location node exists with places data
    query = """
    MATCH (loc {key: $key})
    WHERE loc.type = "City" OR loc.type IS NULL
    OPTIONAL MATCH (loc)-[:HAS_PLACES_DATA]->(data {type: "PlacesData"})
    RETURN data, data.last_updated as last_updated, data.places_data as places_data
    LIMIT 1
    """
    result = G.execute_query(query, {"key": location_key})
    
    if result and len(result) > 0 and result[0].get("data") and not force_refresh:
        last_updated_str = result[0].get("last_updated")
        places_data_str = result[0].get("places_data")
        
        if last_updated_str and places_data_str:
            try:
                last_updated = datetime.fromisoformat(last_updated_str)
                days_old = (datetime.now() - last_updated).days
                
                if days_old < 7:
                    print(f"✅ Using cached places data for {location} (age: {days_old} days)")
                    # Retrieve places from stored data
                    import json
                    places = json.loads(places_data_str) if isinstance(places_data_str, str) else places_data_str
                    return places
                else:
                    print(f"🔄 Places data is {days_old} days old (threshold: 7 days), fetching fresh data...")
            except Exception as e:
                print(f"⚠️  Error parsing cached data: {e}, fetching new data")
    
    # Fetch new places data
    if interests:
        print(f"🔄 Fetching fresh places data for {location} based on interests: {interests}...")
    else:
        print(f"🔄 Fetching fresh places data for {location}...")
    places = get_maps_places(location, "Most Popular places in ", interests=interests)
    
    # Store in Neo4j
    query = """
    MERGE (loc {key: $key})
    SET loc.name = $name,
        loc.type = "City",
        loc.key = $key
    WITH loc
    MERGE (loc)-[:HAS_PLACES_DATA]->(data {type: "PlacesData", key: $data_key})
    SET data.places_data = $places_data,
        data.last_updated = $timestamp,
        data.key = $data_key
    """
    import json
    data_key = f"{location_key}_places_data"
    G.execute_query(query, {
        "key": location_key,
        "name": location,
        "data_key": data_key,
        "places_data": json.dumps(places),
        "timestamp": datetime.now().isoformat()
    })
    
    print(f"✅ Stored places data for {location}")
    return places


def get_or_fetch_wikipedia(G: Neo4jGraph, place_name: str, location_context: str = None, force_refresh: bool = False) -> str:
    """
    Get Wikipedia info from Neo4j if fresh (< 30 days), otherwise fetch from API
    
    Args:
        G: Neo4j graph connection
        place_name: Name of the place
        force_refresh: Force refresh even if data is fresh
    
    Returns:
        Wikipedia description text
    """
    place_key = sanitize_key(place_name)
    
    # Check if Wikipedia data exists
    query = """
    MATCH (place {key: $key})
    OPTIONAL MATCH (place)-[:HAS_WIKI_DATA]->(wiki {type: "WikipediaData"})
    RETURN wiki, wiki.last_updated as last_updated, wiki.description as description
    LIMIT 1
    """
    result = G.execute_query(query, {"key": place_key})
    
    if result and len(result) > 0 and result[0].get("wiki") and not force_refresh:
        last_updated_str = result[0].get("last_updated")
        description = result[0].get("description")
        
        if last_updated_str and description:
            try:
                last_updated = datetime.fromisoformat(last_updated_str)
                days_old = (datetime.now() - last_updated).days
                
                if days_old < 30:
                    print(f"✅ Using cached Wikipedia data for {place_name} (age: {days_old} days)")
                    return description
                else:
                    print(f"🔄 Wikipedia data is {days_old} days old (threshold: 30 days), fetching fresh data...")
            except Exception as e:
                print(f"⚠️  Error parsing cached data: {e}, fetching new data")
    
    # Fetch new Wikipedia data
    print(f"🔄 Fetching fresh Wikipedia data for {place_name}...")
    # Include location context in search to avoid disambiguation issues
    search_query = f"{place_name} {location_context}" if location_context else place_name
    description = get_wikipedia_info(search_query, place_name)
    
    # Store in Neo4j
    query = """
    MERGE (place {key: $key})
    SET place.name = $name,
        place.key = $key
    WITH place
    MERGE (place)-[:HAS_WIKI_DATA]->(wiki {type: "WikipediaData", key: $wiki_key})
    SET wiki.description = $description,
        wiki.last_updated = $timestamp,
        wiki.key = $wiki_key
    """
    wiki_key = f"{place_key}_wiki"
    G.execute_query(query, {
        "key": place_key,
        "name": place_name,
        "wiki_key": wiki_key,
        "description": description,
        "timestamp": datetime.now().isoformat()
    })
    
    print(f"✅ Stored Wikipedia data for {place_name}")
    return description


def seed_must_visit_places(G: Neo4jGraph, destination: str, must_visit_places: List[str], places_data: List[Dict] = None) -> List[Dict]:
    """
    Seed the KG with user-specified must-visit places and enrich them with Wikipedia and Google Places data
    
    Args:
        G: Neo4j graph connection
        destination: Location name
        must_visit_places: List of place names to seed
        places_data: Optional Google Places data to combine with Wikipedia
    
    Returns:
        List of place descriptors with combined Wikipedia and Google Places descriptions
    """
    if not must_visit_places:
        return []
    
    print(f"\n⭐ Seeding {len(must_visit_places)} must-visit places...")
    place_descriptors = []
    
    # Import get_maps_places for fetching Google Places data
    from travel import get_maps_places
    
    # Create a lookup map for Google Places data
    places_map = {}
    if places_data:
        for place in places_data:
            place_name = place.get('name', '')
            if place_name:
                places_map[place_name.lower()] = place
    
    for i, place_name in enumerate(must_visit_places, 1):
        place_name = place_name.strip()
        if not place_name:
            continue
            
        print(f"   [{i}/{len(must_visit_places)}] Processing must-visit: {place_name}")
        
        # Get Wikipedia data
        wiki_description = get_or_fetch_wikipedia(G, place_name, location_context=destination)
        has_wikipedia = not (wiki_description.startswith("No suitable Wikipedia article found") or 
                            wiki_description.startswith("No Wikipedia") or
                            wiki_description.startswith("Error fetching Wikipedia"))
        
        # Try to find matching Google Places data from existing places_data
        place_data = None
        if places_data:
            # Try exact match first
            if place_name.lower() in places_map:
                place_data = places_map[place_name.lower()]
                print(f"      ✅ Found in existing Google Places data")
            else:
                # Try partial match
                for p_name, p_data in places_map.items():
                    if place_name.lower() in p_name or p_name in place_name.lower():
                        place_data = p_data
                        print(f"      ✅ Found partial match in existing Google Places data: {p_name}")
                        break
        
        # If not found in existing places_data, fetch from Google Places API
        if not place_data:
            print(f"      🔍 Fetching from Google Places API for: {place_name}")
            try:
                # Search for the specific place in the destination
                # For natural features like rivers, parks, lakes, use more specific queries
                if any(keyword in place_name.lower() for keyword in ['river', 'park', 'lake', 'mountain', 'trail', 'beach', 'harbor', 'bay', 'canal']):
                    search_query = f"{place_name} near {destination}"
                else:
                    search_query = f"{place_name} {destination}"
                places_results = get_maps_places(destination, search_text=search_query)
                
                # Try to find the best match
                if places_results:
                    # Try exact match first
                    for result in places_results:
                        if result.get('name', '').lower() == place_name.lower():
                            place_data = result
                            print(f"      ✅ Found exact match in Google Places API")
                            break
                    
                    # If no exact match, use the first result (likely the most relevant)
                    if not place_data and len(places_results) > 0:
                        place_data = places_results[0]
                        print(f"      ✅ Using best match from Google Places API: {place_data.get('name', 'Unknown')}")
            except Exception as e:
                print(f"      ⚠️  Error fetching Google Places data for {place_name}: {e}")
                place_data = None
        
        # Get Google Places data (AI summary and other info)
        google_summary = ""
        google_info = []
        
        if place_data:
            # Priority 1: Use AI-generated editorial summary if available
            if place_data.get('summary') and place_data.get('summary').strip():
                google_summary = place_data.get('summary').strip()
                print(f"      ✅ Found Google Places AI-generated summary")
            
            # Collect additional Google Places information
            if place_data.get('formatted_address'):
                google_info.append(f"Located at {place_data.get('formatted_address')}")
            if place_data.get('rating'):
                rating_info = f"Rated {place_data.get('rating')}/5.0"
                if place_data.get('user_ratings_total'):
                    rating_info += f" with {place_data.get('user_ratings_total')} reviews"
                google_info.append(rating_info)
            if place_data.get('types'):
                types = [t for t in place_data.get('types', []) if t not in ['point_of_interest', 'establishment']]
                if types:
                    google_info.append(f"Type: {types[0].replace('_', ' ').title()}")
            if place_data.get('website'):
                google_info.append(f"Website: {place_data.get('website')}")
            if place_data.get('opening_hours_text'):
                google_info.append(f"Hours: {place_data.get('opening_hours_text')}")
        
        # Store sources separately for split extraction
        wiki_text = wiki_description if has_wikipedia else None
        
        # Prepare Google Places text
        google_text = None
        if google_summary:
            google_text = google_summary
            if google_info:
                google_text += f"\n\nAdditional Information: {'; '.join(google_info)}"
        elif google_info:
            google_text = f"{place_name} is an important landmark in {destination}.\n\nAdditional Information: {'; '.join(google_info)}"
        
        # Log what we have
        if has_wikipedia and google_text:
            print(f"      ✅ Found both Wikipedia and Google Places data (will extract separately)")
        elif has_wikipedia:
            print(f"      ✅ Found Wikipedia data only")
        elif google_text:
            print(f"      ✅ Found Google Places data only")
        else:
            print(f"      ⚠️  No detailed information available, using minimal description")
            wiki_text = f"{place_name} is an important landmark in {destination}."
        
        place_descriptor = {
            "place": place_name,
            "description": wiki_text,  # Keep for backward compatibility, but we'll use wiki_text and google_text separately
            "wiki_text": wiki_text,
            "google_text": google_text,
            "destination": destination,
            "must_visit": True  # Flag to indicate this is a must-visit place
        }
        place_descriptors.append(place_descriptor)
        print(f"      ✅ Added must-visit place: {place_name}")
    
    return place_descriptors


def get_node_color(node_type: str) -> str:
    """
    Get color code for a node type for Neo4j visualization
    Returns hex color codes that Neo4j Browser can use
    
    Args:
        node_type: Type of the node (e.g., "City", "Attraction", "Person")
    
    Returns:
        Hex color code string (e.g., "#FF6B6B")
    """
    color_map = {
        # Places and Locations
        "City": "#FF6B6B",           # Red
        "Attraction": "#4ECDC4",     # Teal
        "Landmark": "#45B7D1",       # Blue
        "Park": "#96CEB4",            # Green
        "Museum": "#FFEAA7",         # Yellow
        "Location": "#DDA15E",       # Orange
        "River": "#6C5CE7",          # Purple
        "Beach": "#00B894",          # Mint Green
        "Mountain": "#74B9FF",       # Light Blue
        
        # People and Organizations
        "Person": "#FD79A8",         # Pink
        "Organization": "#FDCB6E",   # Gold
        
        # Time and Events
        "Year": "#A29BFE",           # Lavender
        "Event": "#FF7675",          # Coral
        "Season": "#55EFC4",         # Turquoise
        
        # Concepts and Types
        "Activity": "#81ECEC",       # Cyan
        "Transportation": "#FAB1A0",  # Peach
        "Architecture": "#E17055",   # Terracotta
        "Cultural Significance": "#A8E6CF",  # Light Green
        "HistoricalSignificance": "#FFD93D", # Bright Yellow
        
        # Materials and Construction
        "Material": "#B2B2B2",        # Gray
        "Construction": "#95A5A6",   # Dark Gray
        
        # Default
        "Unknown": "#BDC3C7",        # Silver
        "Entity": "#DFE6E9"          # Light Gray
    }
    
    # Normalize node type (case-insensitive, handle variations)
    node_type_lower = str(node_type).lower().strip() if node_type else "unknown"
    
    # Try exact match first
    for key, color in color_map.items():
        if key.lower() == node_type_lower:
            return color
    
    # Try partial match for common variations
    if "park" in node_type_lower:
        return color_map["Park"]
    elif "museum" in node_type_lower:
        return color_map["Museum"]
    elif "river" in node_type_lower:
        return color_map["River"]
    elif "person" in node_type_lower or "architect" in node_type_lower:
        return color_map["Person"]
    elif "year" in node_type_lower or "date" in node_type_lower:
        return color_map["Year"]
    elif "activity" in node_type_lower:
        return color_map["Activity"]
    elif "transport" in node_type_lower:
        return color_map["Transportation"]
    elif "city" in node_type_lower:
        return color_map["City"]
    elif "attraction" in node_type_lower or "landmark" in node_type_lower:
        return color_map["Attraction"]
    
    # Default fallback
    return color_map.get("Entity", "#DFE6E9")


def extract_place_properties(place_name: str, place_properties_map: Dict[str, Dict]) -> Dict:
    """
    Extract properties for a place from the properties map (exact or partial match)
    
    Args:
        place_name: Name of the place to extract properties for
        place_properties_map: Dictionary mapping place names to their properties
    
    Returns:
        Dictionary of properties (latitude, longitude, rating, etc.)
    """
    props = {}
    
    # Try exact match first
    if place_name in place_properties_map:
        p = place_properties_map[place_name]
        if p.get("latitude") is not None:
            props["latitude"] = p["latitude"]
        if p.get("longitude") is not None:
            props["longitude"] = p["longitude"]
        if p.get("rating") is not None:
            props["rating"] = p["rating"]
        if p.get("review_count") is not None:
            props["review_count"] = p["review_count"]
        if p.get("price_level") is not None:
            props["price_level"] = p["price_level"]
        if p.get("address"):
            props["address"] = p["address"]
        if p.get("opening_hours_text"):
            props["opening_hours"] = p["opening_hours_text"]
    else:
        # Try partial match
        for p_name, p_data in place_properties_map.items():
            if place_name.lower() in p_name.lower() or p_name.lower() in place_name.lower():
                if p_data.get("latitude") is not None:
                    props["latitude"] = p_data["latitude"]
                if p_data.get("longitude") is not None:
                    props["longitude"] = p_data["longitude"]
                if p_data.get("rating") is not None:
                    props["rating"] = p_data["rating"]
                if p_data.get("review_count") is not None:
                    props["review_count"] = p_data["review_count"]
                if p_data.get("price_level") is not None:
                    props["price_level"] = p_data["price_level"]
                if p_data.get("address"):
                    props["address"] = p_data["address"]
                if p_data.get("opening_hours_text"):
                    props["opening_hours"] = p_data["opening_hours_text"]
                break
    
    return props


def enrich_must_visit_places_in_kg(G: Neo4jGraph, destination: str, must_visit_places: List[str], places_data: List[Dict]):
    """
    Ensure must-visit places are in the KG with full properties
    Fetches Google Places API data for must-visit places if not already in places_data
    """
    if not must_visit_places:
        return
    
    print(f"\n🔧 Enriching must-visit places in knowledge graph...")
    
    # Import get_maps_places for fetching Google Places data
    from travel import get_maps_places
    
    # Create place properties map from existing places_data
    place_properties_map = {}
    for place in places_data:
        place_name = place.get("name", "")
        if place_name:
            place_properties_map[place_name.lower()] = {
                "latitude": place.get("geometry", {}).get("location", {}).get("lat"),
                "longitude": place.get("geometry", {}).get("location", {}).get("lng"),
                "rating": place.get("rating"),
                "review_count": place.get("user_ratings_total"),
                "price_level": place.get("price_level"),
                "address": place.get("formatted_address", ""),
                "opening_hours_text": place.get("opening_hours_text", ""),
                "open_now": place.get("open_now")
            }
    
    # Fetch Google Places data for must-visit places not in places_data
    for place_name in must_visit_places:
        place_name = place_name.strip()
        if not place_name:
            continue
        
        place_name_lower = place_name.lower()
        
        # Check if we already have data for this place
        if place_name_lower not in place_properties_map:
            # Try partial match
            found = False
            for existing_name in place_properties_map.keys():
                if place_name_lower in existing_name or existing_name in place_name_lower:
                    found = True
                    break
            
            if not found:
                # Fetch from Google Places API
                print(f"   🔍 Fetching Google Places data for must-visit: {place_name}")
                try:
                    # For natural features like rivers, parks, lakes, use more specific queries
                    if any(keyword in place_name.lower() for keyword in ['river', 'park', 'lake', 'mountain', 'trail', 'beach', 'harbor', 'bay', 'canal']):
                        search_query = f"{place_name} near {destination}"
                    else:
                        search_query = f"{place_name} {destination}"
                    places_results = get_maps_places(destination, search_text=search_query)
                    
                    if places_results:
                        # Try exact match first
                        for result in places_results:
                            if result.get('name', '').lower() == place_name_lower:
                                place_properties_map[place_name_lower] = {
                                    "latitude": result.get("geometry", {}).get("location", {}).get("lat"),
                                    "longitude": result.get("geometry", {}).get("location", {}).get("lng"),
                                    "rating": result.get("rating"),
                                    "review_count": result.get("user_ratings_total"),
                                    "price_level": result.get("price_level"),
                                    "address": result.get("formatted_address", ""),
                                    "opening_hours_text": result.get("opening_hours_text", ""),
                                    "open_now": result.get("open_now")
                                }
                                print(f"      ✅ Fetched Google Places data for {place_name}")
                                break
                        
                        # If no exact match, use first result
                        if place_name_lower not in place_properties_map and len(places_results) > 0:
                            result = places_results[0]
                            place_properties_map[place_name_lower] = {
                                "latitude": result.get("geometry", {}).get("location", {}).get("lat"),
                                "longitude": result.get("geometry", {}).get("location", {}).get("lng"),
                                "rating": result.get("rating"),
                                "review_count": result.get("user_ratings_total"),
                                "price_level": result.get("price_level"),
                                "address": result.get("formatted_address", ""),
                                "opening_hours_text": result.get("opening_hours_text", ""),
                                "open_now": result.get("open_now")
                            }
                            print(f"      ✅ Fetched Google Places data (best match) for {place_name}")
                except Exception as e:
                    print(f"      ⚠️  Error fetching Google Places data for {place_name}: {e}")
    
    # Now enrich nodes with properties
    for place_name in must_visit_places:
        place_name = place_name.strip()
        if not place_name:
            continue
            
        place_key = sanitize_key(place_name)
        
        # Check if node exists
        existing_node = G.get_node(place_key)
        
        # Get properties if available (try exact match and partial match)
        props = extract_place_properties(place_name, place_properties_map)
        
        # NOTE: must_visit is NOT stored in KG - it's user-specific and may change
        # We still enrich the node with useful data (opening hours, coordinates, etc.) for everyone
        
        # Determine node type
        node_type = "Landmark"
        if existing_node:
            node_type = existing_node.get("type", "Landmark")
        
        # Create or update node with useful properties (but not must_visit flag)
        G.add_node(
            place_key,
            place_name,
            node_type=node_type,
            color=get_node_color(node_type),  # Add color for Neo4j visualization
            **props
        )
        print(f"   ✅ Enriched must-visit place in KG: {place_name} (data updated, but must_visit flag not stored)")


def connect_cities_through_shared_entities(G: Neo4jGraph, current_city: str) -> int:
    """
    Connect cities through shared entities (people, events, concepts) for scalability
    
    This function finds entities that are connected to multiple cities and creates
    connections between those cities through the shared entity.
    
    Args:
        G: Neo4j graph connection
        current_city: Name of the city just processed
    
    Returns:
        Number of city connections created
    """
    current_city_key = sanitize_key(current_city)
    
    # Find all city nodes
    query = """
    MATCH (city {type: "City"})
    WHERE city.key <> $current_city_key
    RETURN city.key as city_key, city.name as city_name
    """
    other_cities = G.execute_query(query, {"current_city_key": current_city_key})
    
    if not other_cities:
        return 0
    
    connections_added = 0
    
    # Define meaningful entity types for city connections
    # EXCLUDE generic types like Year, Material, Transportation, Activity, Season
    # Only connect through meaningful shared entities like People, Events, Organizations, Landmarks
    meaningful_types = [
        "Person", "Event", "Organization", "Landmark", "Attraction", 
        "HistoricalSignificance", "Museum", "Park", "River", "Location",
        "Architecture", "Cultural Significance"
    ]
    
    # Also exclude generic placeholder names
    generic_names = [
        "famous architect", "nearby landmark", "special activity", 
        "public transportation", "famous person", "local organization",
        "actual architect name", "actual landmark name", "actual activity name"
    ]
    
    # Find MEANINGFUL shared entities (people, events, organizations, landmarks) that connect cities
    # This creates a connected graph where cities are linked through shared knowledge
    query = """
    MATCH (current_city {key: $current_city_key, type: "City"})<-[:LOCATED_IN]-(place)
    MATCH (place)-[r]->(shared_entity)
    WHERE shared_entity.type IN $meaningful_types
      AND shared_entity.key IS NOT NULL
      AND shared_entity.name IS NOT NULL
      AND shared_entity.name <> ""
      AND NOT (toLower(shared_entity.name) IN $generic_names)
      AND size(shared_entity.name) > 3  // At least 4 characters (exclude very short generic names)
    WITH DISTINCT shared_entity.key as entity_key, shared_entity.name as entity_name, shared_entity.type as entity_type
    MATCH (other_place)-[:LOCATED_IN]->(other_city {type: "City"})
    WHERE other_city.key <> $current_city_key
    MATCH (other_place)-[]->(other_shared_entity {key: entity_key})
    WITH DISTINCT other_city.key as other_city_key, 
         other_city.name as other_city_name, 
         entity_name,
         entity_type,
         collect(DISTINCT entity_name)[0..3] as shared_entities
    WHERE size(shared_entities) > 0
    RETURN other_city_key, other_city_name, shared_entities, entity_type
    ORDER BY size(shared_entities) DESC
    LIMIT 10
    """
    
    try:
        results = G.execute_query(query, {
            "current_city_key": current_city_key,
            "meaningful_types": meaningful_types,
            "generic_names": [name.lower() for name in generic_names]
        })
        
        for record in results:
            other_city_key = record.get("other_city_key")
            other_city_name = record.get("other_city_name")
            shared_entities = record.get("shared_entities", [])
            entity_type = record.get("entity_type", "Unknown")
            
            if other_city_key and shared_entities:
                # Additional validation: filter out generic entities
                filtered_entities = []
                for entity in shared_entities:
                    entity_lower = entity.lower() if entity else ""
                    # Skip if contains generic words or is too short
                    if (not any(generic in entity_lower for generic in generic_names) and 
                        len(entity) > 3 and
                        not entity_lower.startswith("actual ") and
                        not "[" in entity and not "]" in entity):
                        filtered_entities.append(entity)
                
                if filtered_entities:
                    # Check if cities are already connected
                    if not G.has_edge(current_city_key, other_city_key, relation="SHARES_ENTITY"):
                        # Create bidirectional connection through shared entities
                        G.add_edge(current_city_key, other_city_key, relation="SHARES_ENTITY", 
                                  attributes=json.dumps({"shared_entities": filtered_entities[:3], "entity_type": entity_type}))
                        connections_added += 1
                        print(f"   🔗 Connected '{current_city}' ↔ '{other_city_name}' (shared: {', '.join(filtered_entities[:2])} ({entity_type}))")
    except Exception as e:
        print(f"   ⚠️  Error connecting cities: {e}")
    
    return connections_added


def find_important_entities_for_enrichment(G: Neo4jGraph, min_degree: int = 3, max_results: int = 20) -> List[Dict]:
    """
    Find entities that appear frequently as Node_2 but don't have full Wikipedia extraction
    These are candidates for enrichment
    
    Args:
        G: Neo4j graph connection
        min_degree: Minimum number of connections to consider entity important
        max_results: Maximum number of entities to return
    
    Returns:
        List of entity dictionaries with name, type, degree, and relation types
    """
    query = """
    MATCH (n)-[r]->(target)
    WHERE (target.opening_hours IS NULL OR target.latitude IS NULL)
      AND target.type IS NOT NULL
      AND target.type IN ['Landmark', 'Location', 'River', 'Park', 'Museum', 'Attraction', 'HistoricalSignificance', 'Event', 'Organization']
    WITH target, count(r) as degree, collect(DISTINCT type(r)) as relation_types
    WHERE degree >= $min_degree
    RETURN target.name as name, 
           target.type as type, 
           degree,
           relation_types
    ORDER BY degree DESC
    LIMIT $max_results
    """
    try:
        result = G.execute_query(query, {"min_degree": min_degree, "max_results": max_results})
        return [dict(record) for record in result]
    except Exception as e:
        print(f"⚠️  Error finding important entities: {e}")
        return []


def enrich_important_entities(G: Neo4jGraph, destination: str, important_entities: List[Dict], places_data: List[Dict]):
    """
    Enrich important entities found through graph traversal with Wikipedia data
    
    Args:
        G: Neo4j graph connection
        destination: Location name
        important_entities: List of entity dictionaries from find_important_entities_for_enrichment
        places_data: List of places data from Google Places API
    """
    if not important_entities:
        return []
    
    print(f"\n🔍 Enriching {len(important_entities)} important entities from graph traversal...")
    enriched_descriptors = []
    
    # Create place properties map for matching
    place_properties_map = {}
    for place in places_data:
        place_name = place.get("name", "")
        if place_name:
            place_properties_map[place_name] = {
                "latitude": place.get("geometry", {}).get("location", {}).get("lat"),
                "longitude": place.get("geometry", {}).get("location", {}).get("lng"),
                "rating": place.get("rating"),
                "review_count": place.get("user_ratings_total"),
                "price_level": place.get("price_level"),
                "address": place.get("formatted_address", ""),
                "opening_hours_text": place.get("opening_hours_text", ""),
                "open_now": place.get("open_now")
            }
    
    for i, entity in enumerate(important_entities, 1):
        entity_name = entity.get('name', '')
        entity_type = entity.get('type', 'Entity')
        degree = entity.get('degree', 0)
        
        if not entity_name:
            continue
        
        print(f"   [{i}/{len(important_entities)}] Enriching: {entity_name} ({entity_type}, {degree} connections)")
        
        # Get Wikipedia data
        description = get_or_fetch_wikipedia(G, entity_name, location_context=destination)
        
        # If Wikipedia returned an error, skip or use minimal description
        if description.startswith("No suitable Wikipedia article found") or description.startswith("No Wikipedia"):
            print(f"      ⚠️  No Wikipedia article found for {entity_name}, skipping enrichment")
            continue
        
        # Try to find properties in places_data
        props = extract_place_properties(entity_name, place_properties_map)
        
        # Update node in KG with properties
        entity_key = sanitize_key(entity_name)
        G.add_node(
            entity_key,
            entity_name,
            node_type=entity_type,
            color=get_node_color(entity_type),  # Add color for Neo4j visualization
            **props
        )
        
        place_descriptor = {
            "place": entity_name,
            "description": description,
            "destination": destination,
            "enriched": True  # Flag to indicate this was enriched
        }
        enriched_descriptors.append(place_descriptor)
        print(f"      ✅ Enriched: {entity_name}")
    
    return enriched_descriptors


def get_wiki_desc_for_places_cached(G: Neo4jGraph, destination_location: str, sz: int = 15) -> List[Dict]:
    """Get Wikipedia descriptions for places with caching
    
    Args:
        G: Neo4j graph connection
        destination_location: Location name
        sz: Number of places to process (default: 10 for richer knowledge graph)
    
    Returns:
        List of place descriptors with Wikipedia descriptions
    """
    places = get_or_fetch_places(G, destination_location)
    place_descriptors = []
    
    # Process up to sz places (or all available if fewer)
    num_places = min(sz, len(places))
    print(f"📚 Processing {num_places} places for knowledge graph generation...")
    
    for i in range(num_places):
        if i >= len(places):
            break
        place_name = places[i].get('name', f'Place {i+1}')
        place_data = places[i]
        
        print(f"   [{i+1}/{num_places}] Fetching data for: {place_name}")
        
        # Get Wikipedia data
        wiki_description = get_or_fetch_wikipedia(G, place_name, location_context=destination_location)
        has_wikipedia = not (wiki_description.startswith("No suitable Wikipedia article found") or 
                            wiki_description.startswith("No Wikipedia") or
                            wiki_description.startswith("Error fetching Wikipedia"))
        
        # Get Google Places data (AI summary and other info)
        google_summary = ""
        google_info = []
        
        # Priority 1: Use AI-generated editorial summary if available
        if place_data.get('summary') and place_data.get('summary').strip():
            google_summary = place_data.get('summary').strip()
            print(f"      ✅ Found Google Places AI-generated summary")
        
        # Collect additional Google Places information
        if place_data.get('formatted_address'):
            google_info.append(f"Located at {place_data.get('formatted_address')}")
        if place_data.get('rating'):
            rating_info = f"Rated {place_data.get('rating')}/5.0"
            if place_data.get('user_ratings_total'):
                rating_info += f" with {place_data.get('user_ratings_total')} reviews"
            google_info.append(rating_info)
        if place_data.get('types'):
            types = [t for t in place_data.get('types', []) if t not in ['point_of_interest', 'establishment']]
            if types:
                google_info.append(f"Type: {types[0].replace('_', ' ').title()}")
        if place_data.get('website'):
            google_info.append(f"Website: {place_data.get('website')}")
        if place_data.get('opening_hours_text'):
            google_info.append(f"Hours: {place_data.get('opening_hours_text')}")
        
        # Store sources separately for split extraction
        wiki_text = wiki_description if has_wikipedia else None
        
        # Prepare Google Places text
        google_text = None
        if google_summary:
            google_text = google_summary
            if google_info:
                google_text += f"\n\nAdditional Information: {'; '.join(google_info)}"
        elif google_info:
            google_text = f"{place_name} is a tourist attraction in {destination_location}.\n\nAdditional Information: {'; '.join(google_info)}"
        
        # Log what we have
        if has_wikipedia and google_text:
            print(f"      ✅ Found both Wikipedia and Google Places data (will extract separately)")
        elif has_wikipedia:
            print(f"      ✅ Found Wikipedia data only")
        elif google_text:
            print(f"      ✅ Found Google Places data only")
        else:
            print(f"      ⚠️  No detailed information available, using minimal description")
            wiki_text = f"{place_name} is a tourist attraction in {destination_location}."
        
        place_descriptor = {
            "place": place_name,
            "description": wiki_text,  # Keep for backward compatibility
            "wiki_text": wiki_text,
            "google_text": google_text,
            "destination": destination_location
        }
        place_descriptors.append(place_descriptor)
        print(f"      ✅ Completed")
    
    return place_descriptors


def check_place_has_relationships_in_kg(G: Neo4jGraph, place_name: str, min_relationships: int = 3) -> bool:
    """Check if a place already has relationships in the knowledge graph
    
    Args:
        G: Neo4j graph connection
        place_name: Name of the place
        min_relationships: Minimum number of relationships to consider the place as "enriched"
    
    Returns:
        True if place has at least min_relationships in the KG, False otherwise
    """
    place_key = sanitize_key(place_name)
    
    query = """
    MATCH (place {key: $place_key})
    OPTIONAL MATCH (place)-[r]->(other)
    OPTIONAL MATCH (other)-[r2]->(place)
    WITH place, count(DISTINCT r) + count(DISTINCT r2) as relationship_count
    RETURN relationship_count
    """
    
    result = G.execute_query(query, {"place_key": place_key})
    
    if result and len(result) > 0:
        relationship_count = result[0].get("relationship_count", 0) or 0
        return relationship_count >= min_relationships
    
    return False


def get_existing_relationships_from_kg(G: Neo4jGraph, place_name: str, destination_location: str) -> Optional[pd.DataFrame]:
    """Extract existing relationships from the KG for a place
    
    Args:
        G: Neo4j graph connection
        place_name: Name of the place
        destination_location: Destination location
    
    Returns:
        DataFrame with relationships if found, None otherwise
        Includes '_from_kg' flag set to True to indicate these are already validated
    """
    place_key = sanitize_key(place_name)
    
    # Get all outgoing relationships (place -> other)
    query_outgoing = """
    MATCH (place {key: $place_key})-[r]->(other)
    WHERE other.name IS NOT NULL AND r.relation IS NOT NULL
    RETURN place.name as Node_1, r.relation as Relation, other.name as Node_2,
           COALESCE(place.type, 'Unknown') as Node_1_Type,
           COALESCE(other.type, 'Unknown') as Node_2_Type,
           COALESCE(r.attributes, '{}') as Attributes
    """
    
    # Get all incoming relationships (other -> place)
    query_incoming = """
    MATCH (other)-[r]->(place {key: $place_key})
    WHERE other.name IS NOT NULL AND r.relation IS NOT NULL
    RETURN other.name as Node_1, r.relation as Relation, place.name as Node_2,
           COALESCE(other.type, 'Unknown') as Node_1_Type,
           COALESCE(place.type, 'Unknown') as Node_2_Type,
           COALESCE(r.attributes, '{}') as Attributes
    """
    
    result_outgoing = G.execute_query(query_outgoing, {"place_key": place_key})
    result_incoming = G.execute_query(query_incoming, {"place_key": place_key})
    
    # Combine results
    all_results = []
    if result_outgoing:
        all_results.extend(result_outgoing)
    if result_incoming:
        all_results.extend(result_incoming)
    
    if all_results:
        # Convert to DataFrame
        df = pd.DataFrame(all_results)
        # Remove duplicates based on (Node_1, Relation, Node_2)
        df = df.drop_duplicates(subset=['Node_1', 'Relation', 'Node_2'])
        # Ensure Attributes is a string
        if 'Attributes' in df.columns:
            df['Attributes'] = df['Attributes'].astype(str)
        else:
            df['Attributes'] = '{}'
        
        # Mark these as already validated (from existing KG)
        df['_from_kg'] = True
        
        return df
    
    return None


def get_or_fetch_extraction_cache(G: Neo4jGraph, place_name: str, destination_location: str, wiki_hash: str, force_refresh: bool = False) -> Optional[pd.DataFrame]:
    """Get cached extraction results if available and fresh
    
    Args:
        G: Neo4j graph connection
        place_name: Name of the place
        destination_location: Destination location
        wiki_hash: Hash of Wikipedia content to detect changes
        force_refresh: Force refresh even if cache is fresh
    
    Returns:
        DataFrame if cached and fresh, None otherwise
    """
    place_key = sanitize_key(place_name)
    cache_key = f"{place_key}_extraction_{hashlib.md5(f'{destination_location}_{wiki_hash}'.encode()).hexdigest()}"
    
    query = """
    MATCH (place {key: $key})
    OPTIONAL MATCH (place)-[:HAS_EXTRACTION_DATA]->(cache {type: "ExtractionCache", key: $cache_key})
    RETURN cache, 
           COALESCE(cache.last_updated, null) as last_updated, 
           COALESCE(cache.extraction_data, null) as extraction_data, 
           COALESCE(cache.wiki_hash, null) as wiki_hash
    LIMIT 1
    """
    result = G.execute_query(query, {"key": place_key, "cache_key": cache_key})
    
    if result and len(result) > 0 and result[0].get("cache") and not force_refresh:
        last_updated_str = result[0].get("last_updated")
        extraction_data_str = result[0].get("extraction_data")
        cached_wiki_hash = result[0].get("wiki_hash")
        
        # Check if Wikipedia content has changed
        if cached_wiki_hash != wiki_hash:
            print(f"      🔄 Wikipedia content changed for {place_name}, invalidating cache...")
            return None
        
        if last_updated_str and extraction_data_str:
            try:
                last_updated = datetime.fromisoformat(last_updated_str)
                days_old = (datetime.now() - last_updated).days
                
                if days_old < 30:  # Cache valid for 30 days
                    print(f"      ✅ Using cached extraction for {place_name} (age: {days_old} days)")
                    import json
                    extraction_data = json.loads(extraction_data_str) if isinstance(extraction_data_str, str) else extraction_data_str
                    return pd.DataFrame(extraction_data)
                else:
                    print(f"      🔄 Extraction cache is {days_old} days old (threshold: 30 days), will call LLM to refresh...")
                    return None  # Explicitly return None to trigger LLM call
            except Exception as e:
                print(f"      ⚠️  Error parsing cached extraction: {e}, regenerating...")
    
    return None


def store_extraction_cache(G: Neo4jGraph, place_name: str, destination_location: str, wiki_hash: str, df: pd.DataFrame):
    """Store extraction results in cache"""
    place_key = sanitize_key(place_name)
    cache_key = f"{place_key}_extraction_{hashlib.md5(f'{destination_location}_{wiki_hash}'.encode()).hexdigest()}"
    
    query = """
    MERGE (place {key: $key})
    SET place.name = $name,
        place.key = $key
    WITH place
    MERGE (place)-[:HAS_EXTRACTION_DATA]->(cache {type: "ExtractionCache", key: $cache_key})
    SET cache.extraction_data = $extraction_data,
        cache.last_updated = $timestamp,
        cache.wiki_hash = $wiki_hash,
        cache.key = $cache_key
    """
    import json
    extraction_data = df.to_dict('records')
    G.execute_query(query, {
        "key": place_key,
        "name": place_name,
        "cache_key": cache_key,
        "extraction_data": json.dumps(extraction_data),
        "wiki_hash": wiki_hash,
        "timestamp": datetime.now().isoformat()
    })


def extract_from_single_source(place_name: str, destination_location: str, source_text: str, source_type: str) -> Optional[pd.DataFrame]:
    """
    Extract knowledge graph from a single source (Wikipedia or Google Places)
    
    Args:
        place_name: Name of the place
        destination_location: Location name
        source_text: Text content from the source
        source_type: "Wikipedia" or "Google"
    
    Returns:
        DataFrame with extracted relationships, or None if extraction fails
    """
    if not source_text or not source_text.strip():
        return None
    
    # Ask local LLM to structure this source into TSV format
    # Optimized for Qwen2.5:3b - more concise while maintaining clarity
    extraction_prompt = f"""Extract a knowledge graph from {source_type} information about "{place_name}" in {destination_location}.

TASK: Convert the provided text into TSV format with relationships (triples) between entities.

LOCATION CONTEXT:
- All relationships must be specific to {destination_location} and this place
- Do not use entities from other cities unless genuinely related (e.g., a person who worked in {destination_location})
- Generic materials (Stone, Wood, Brick) and concepts (Year, Season, Activity, Transportation) are universal and valid
- If specific entities aren't mentioned in the text, skip that relationship entirely

EXTRACTION RULES:
1. Extract ONLY entities explicitly mentioned in the provided text
2. Use exact names from the text (e.g., if text says "designed by John Smith", extract "John Smith")
3. Use exact years from the text (e.g., if text says "built in 1893", extract "1893")
4. Node names must be short entity names (1-5 words), not descriptions or sentences
5. Put descriptive text in the Attributes JSON field, not as separate nodes
6. Do NOT create nodes with type "Text" - descriptions belong in Attributes
7. Do NOT use placeholder names, brackets [ ], or generic names like "Famous Architect"

SOURCE TEXT:
{source_text}

OUTPUT FORMAT - JSON:
CRITICAL: You MUST output ONLY valid JSON. No explanations, no markdown, no code blocks.

Required format: A JSON array of relationship objects. Each object represents one relationship (triple).

EXAMPLE JSON format (replace placeholders with actual entities from the text):
[
  {{
    "Node_1": "{place_name}",
    "Relation": "LOCATED_IN",
    "Node_2": "{destination_location}",
    "Node_1_Type": "Attraction",
    "Node_2_Type": "City",
    "Attributes": {{"latitude": 42.3467, "longitude": -71.0972}}
  }},
  {{
    "Node_1": "{place_name}",
    "Relation": "ESTABLISHED_IN",
    "Node_2": "1893",
    "Node_1_Type": "Attraction",
    "Node_2_Type": "Year",
    "Attributes": {{"historical_context": "from text"}}
  }},
  {{
    "Node_1": "Frank Lloyd Wright",
    "Relation": "DESIGNED_BY",
    "Node_2": "{place_name}",
    "Node_1_Type": "Person",
    "Node_2_Type": "Attraction",
    "Attributes": {{"role": "Architect"}}
  }},
  {{
    "Node_1": "{place_name}",
    "Relation": "NEARBY_ATTRACTION",
    "Node_2": "Nearby Landmark",
    "Node_1_Type": "Attraction",
    "Node_2_Type": "Landmark",
    "Attributes": {{"distance": "0.5 miles"}}
  }},
  {{
    "Node_1": "{place_name}",
    "Relation": "RECOMMENDED_ACTIVITY",
    "Node_2": "Boat Tours",
    "Node_1_Type": "Attraction",
    "Node_2_Type": "Activity",
    "Attributes": {{"season": "summer"}}
  }}
]

NODE NAMING EXAMPLES:
Valid: "Charles River", "Frank Lloyd Wright", "1893", "Georgian Architecture", "Swan Boats"
Invalid: "Famous Architect", "Nearby Landmark", "[ACTUAL_YEAR]", "PlaceNameHere", "A symbol of..."

RELATIONSHIP TYPES TO EXTRACT:
- LOCATED_IN (place → city)
- ESTABLISHED_IN, RENOVATED_IN, CLOSED_IN, REOPENED_IN (temporal)
- DESIGNED_BY, CONSTRUCTED_USING, ARCHITECTURAL_STYLE (construction)
- NEARBY_ATTRACTION, ADJACENT_TO (proximity)
- RECOMMENDED_ACTIVITY, OFFERS_ACTIVITY (experiences)
- ACCESSIBLE_BY, NEAREST_TRANSPORT (transportation)
- MANAGED_BY, ASSOCIATED_WITH (organizations)
- FAMOUS_FOR, CULTURAL_IMPORTANCE (significance)

OUTPUT REQUIREMENTS:
1. Output a valid JSON array starting with [ and ending with ]
2. Each relationship is a JSON object with exactly these keys: "Node_1", "Relation", "Node_2", "Node_1_Type", "Node_2_Type", "Attributes"
3. Attributes must be a valid JSON object (use {{}} for empty)
4. Include at least 15-20 relationships
5. Always include: {{"Node_1": "{place_name}", "Relation": "LOCATED_IN", "Node_2": "{destination_location}", "Node_1_Type": "Attraction", "Node_2_Type": "City", "Attributes": {{}}}}
6. NO markdown formatting (no ```json``` or code blocks)
7. NO explanatory text before or after the JSON
8. NO comments or additional lines

Now output the JSON array:"""

    # Try extraction with retry mechanism for malformed data
    max_retries = 2
    json_content = None
    
    for retry in range(max_retries):
        try:
            if retry > 0:
                retry_prompt = extraction_prompt + f"\n\nRETRY INSTRUCTION: The previous response had formatting errors. Please ensure:\n- Output a valid JSON array starting with [ and ending with ]\n- Each object must have exactly these keys: Node_1, Relation, Node_2, Node_1_Type, Node_2_Type, Attributes\n- Attributes must be a valid JSON object (use {{}} for empty)\n- No markdown formatting, no code blocks, no explanatory text\n\nTry again with proper JSON format:"
                json_content = call_gemini_api(retry_prompt)
            else:
                json_content = call_gemini_api(extraction_prompt)
        except Exception as e:
            print(f"      ⚠️  Error calling LLM for {place_name} ({source_type}, attempt {retry + 1}/{max_retries}): {e}")
            if retry == max_retries - 1:
                return None
            continue
        
        if not json_content or not isinstance(json_content, str):
            if retry < max_retries - 1:
                continue
            else:
                return None
        
        # Clean up the response - remove markdown code blocks if present
        if "```" in json_content:
            json_content = json_content.split("```")[1].strip()
            if json_content.startswith("json"):
                json_content = json_content[4:].strip()
        
        # Find JSON array - look for [ and ]
        json_start = json_content.find('[')
        json_end = json_content.rfind(']')
        
        if json_start != -1 and json_end != -1 and json_end > json_start:
            json_content = json_content[json_start:json_end + 1]
            break
        elif retry < max_retries - 1:
            print(f"      ⚠️  No JSON array found, response preview: {json_content[:200]}...")
            continue
        else:
            print(f"      ⚠️  No JSON array found after retries, response preview: {json_content[:500]}...")
            break
    
    if not json_content:
        return None
    
    # Parse JSON to DataFrame
    try:
        import json
        
        # Parse JSON
        try:
            relationships = json.loads(json_content)
        except json.JSONDecodeError as e:
            # Try to fix common JSON issues
            # Remove trailing commas
            json_content = re.sub(r',\s*\]', ']', json_content)
            json_content = re.sub(r',\s*}', '}', json_content)
            try:
                relationships = json.loads(json_content)
            except json.JSONDecodeError as e2:
                print(f"      ⚠️  JSON parsing error for {source_type}: {e2}")
                print(f"      📄 Response preview (first 500 chars): {json_content[:500]}")
                return None
        
        if not isinstance(relationships, list):
            print(f"      ⚠️  Expected JSON array, got {type(relationships)}")
            return None
        
        if len(relationships) == 0:
            print(f"      ⚠️  Empty relationships array from {source_type}")
            return None
        
        # Filter out placeholder relationships
        filtered_relationships = []
        placeholder_count = 0
        for rel in relationships:
            if not isinstance(rel, dict):
                continue
            
            # Check for placeholder patterns
            node1 = str(rel.get('Node_1', '')).strip()
            node2 = str(rel.get('Node_2', '')).strip()
            
            # Skip if contains brackets or placeholder text
            if re.search(r'\[.*?\]', node1) or re.search(r'\[.*?\]', node2):
                placeholder_count += 1
                continue
            
            if any(placeholder in node1 or placeholder in node2 for placeholder in 
                   ["PlaceNameHere", "CityNameHere", "YearHere", "ArchitectNameHere", 
                    "LandmarkNameHere", "ActivityNameHere", "TransportNameHere"]):
                placeholder_count += 1
                continue
            
            filtered_relationships.append(rel)
        
        if placeholder_count > 0:
            print(f"      ⚠️  Pre-filtered {placeholder_count} relationships with placeholder text from {source_type}")
        
        if len(filtered_relationships) == 0:
            print(f"      ⚠️  No valid relationships after filtering from {source_type}")
            return None
        
        # Convert to DataFrame
        df = pd.DataFrame(filtered_relationships)
        
        # Ensure Attributes is JSON string (convert dict to string if needed)
        if 'Attributes' in df.columns:
            def ensure_json_str(attr):
                if pd.isna(attr) or attr == '':
                    return '{}'
                if isinstance(attr, dict):
                    return json.dumps(attr)
                if isinstance(attr, str):
                    try:
                        # Validate it's valid JSON
                        json.loads(attr)
                        return attr
                    except:
                        return '{}'
                return '{}'
            
            df['Attributes'] = df['Attributes'].apply(ensure_json_str)
        else:
            df['Attributes'] = '{}'
        
        # Validate required columns
        required_cols = ['Node_1', 'Relation', 'Node_2', 'Node_1_Type', 'Node_2_Type']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            print(f"      ⚠️  Missing required columns from {source_type}: {missing_cols}")
            print(f"      📄 Found columns: {list(df.columns)}")
            print(f"      📄 Response preview (first 500 chars): {json_content[:500]}")
            return None
        
        return df
        
    except Exception as e:
        print(f"      ⚠️  Error parsing {source_type} extraction for {place_name}: {e}")
        print(f"      📄 Response preview (first 500 chars): {json_content[:500] if json_content else 'None'}")
        return None


def merge_and_deduplicate_dataframes(df1: Optional[pd.DataFrame], df2: Optional[pd.DataFrame]) -> pd.DataFrame:
    """
    Merge two DataFrames and deduplicate relationships based on (Node_1, Relation, Node_2)
    
    Args:
        df1: First DataFrame (e.g., from Wikipedia)
        df2: Second DataFrame (e.g., from Google Places)
    
    Returns:
        Merged and deduplicated DataFrame
    """
    dfs = [df for df in [df1, df2] if df is not None and len(df) > 0]
    
    if not dfs:
        return pd.DataFrame(columns=['Node_1', 'Relation', 'Node_2', 'Node_1_Type', 'Node_2_Type', 'Attributes'])
    
    if len(dfs) == 1:
        return dfs[0].copy()
    
    # Combine DataFrames
    combined = pd.concat(dfs, ignore_index=True)
    
    # Normalize node names for deduplication (case-insensitive, strip whitespace)
    combined['Node_1_normalized'] = combined['Node_1'].astype(str).str.strip().str.lower()
    combined['Node_2_normalized'] = combined['Node_2'].astype(str).str.strip().str.lower()
    combined['Relation_normalized'] = combined['Relation'].astype(str).str.strip().str.lower()
    
    # Create a unique key for each relationship: (Node_1, Relation, Node_2)
    combined['relationship_key'] = (
        combined['Node_1_normalized'] + '|' + 
        combined['Relation_normalized'] + '|' + 
        combined['Node_2_normalized']
    )
    
    # Deduplicate: keep first occurrence of each relationship
    # If both sources have the same relationship, prefer the one with more complete data
    def choose_best_row(group):
        # Prefer rows with non-empty Attributes, then prefer longer Attributes
        group_df = group.copy()
        # Drop the grouping column if it exists in the group
        if 'relationship_key' in group_df.columns:
            group_df = group_df.drop(columns=['relationship_key'], errors='ignore')
        group_df['has_attrs'] = group_df['Attributes'].astype(str).str.len() > 2  # More than just "{}"
        group_df['attr_length'] = group_df['Attributes'].astype(str).str.len()
        return group_df.nlargest(1, ['has_attrs', 'attr_length']).iloc[0]
    
    # Use groupby without include_groups (for pandas < 2.2 compatibility)
    deduplicated = combined.groupby('relationship_key', as_index=False).apply(choose_best_row).reset_index(drop=True)
    
    # Drop helper columns
    deduplicated = deduplicated.drop(columns=['Node_1_normalized', 'Node_2_normalized', 'Relation_normalized', 'relationship_key'], errors='ignore')
    
    return deduplicated


def create_travel_knowledge_dataframe_cached(G: Neo4jGraph, destination_location: str, must_visit_places: List[str] = None, places_data: List[Dict] = None):
    """Create knowledge graph dataframe with cached Wikipedia data and extraction results
    
    Args:
        G: Neo4j graph connection
        destination_location: Location name
        must_visit_places: Optional list of must-visit places
        places_data: Optional Google Places data to combine with Wikipedia
    """
    print(f"Creating travel knowledge graph for {destination_location}...")
    
    # Use cached Wikipedia data
    place_descriptors = get_wiki_desc_for_places_cached(G, destination_location)
    
    # Add must-visit places
    if must_visit_places:
        must_visit_descriptors = seed_must_visit_places(G, destination_location, must_visit_places, places_data=places_data)
        # Merge with existing descriptors, avoiding duplicates
        existing_place_names = {desc.get('place') for desc in place_descriptors}
        for desc in must_visit_descriptors:
            if desc.get('place') not in existing_place_names:
                place_descriptors.append(desc)
    
    # Process places one at a time, extracting from Wikipedia and Google separately
    all_dataframes = []
    
    print(f"📦 Processing {len(place_descriptors)} places individually with split source extraction...")
    
    for i, place_desc in enumerate(place_descriptors, 1):
        place_name = place_desc.get('place', f'Place {i}')
        print(f"   [{i}/{len(place_descriptors)}] Processing: {place_name}")
        
        # Get separate sources
        wiki_text = place_desc.get('wiki_text') or place_desc.get('description')  # Fallback to description for backward compatibility
        google_text = place_desc.get('google_text')
        
        # Step 1: Check if place already has relationships in the KG (skip LLM if yes)
        if check_place_has_relationships_in_kg(G, place_name, min_relationships=3):
            print(f"      ✅ Place already has relationships in KG, skipping LLM extraction...")
            existing_df = get_existing_relationships_from_kg(G, place_name, destination_location)
            if existing_df is not None and len(existing_df) > 0:
                all_dataframes.append(existing_df)
                print(f"      ✅ Using existing KG relationships ({len(existing_df)} relationships)")
                continue
            else:
                print(f"      ⚠️  Place marked as having relationships but none found, proceeding to cache/LLM...")
        
        # Step 2: Generate hash for caching (combine both sources)
        # Note: This hash includes Wikipedia content, so if Wikipedia cache was refreshed
        # (because it was >30 days old), this hash will be different and extraction cache
        # will be automatically invalidated, triggering LLM refresh
        combined_content = f"{wiki_text or ''}|{google_text or ''}"
        content_hash = hashlib.md5(combined_content.encode()).hexdigest()
        
        # Step 3: Check extraction cache (skip LLM if cache is fresh)
        # This cache is automatically invalidated if:
        # - Wikipedia cache was refreshed (content hash changes)
        # - Cache is >30 days old
        # - Content hash doesn't match (Wikipedia/Google content changed)
        cached_df = get_or_fetch_extraction_cache(G, place_name, destination_location, content_hash)
        if cached_df is not None:
            all_dataframes.append(cached_df)
            print(f"      ✅ Using cached extraction ({len(cached_df)} relationships)")
            continue
        
        # Step 4: Cache is old/missing or place has no relationships - call LLM
        print(f"      🔄 Calling LLM for extraction (place not in KG or cache expired/missing)...")
        
        # Extract from Wikipedia separately
        wiki_df = None
        if wiki_text and wiki_text.strip():
            print(f"      📖 Extracting from Wikipedia...")
            wiki_df = extract_from_single_source(place_name, destination_location, wiki_text, "Wikipedia")
            if wiki_df is not None and len(wiki_df) > 0:
                print(f"         ✅ Extracted {len(wiki_df)} relationships from Wikipedia")
            else:
                print(f"         ⚠️  No relationships extracted from Wikipedia")
        
        # Extract from Google Places separately
        google_df = None
        if google_text and google_text.strip():
            print(f"      🗺️  Extracting from Google Places...")
            google_df = extract_from_single_source(place_name, destination_location, google_text, "Google")
            if google_df is not None and len(google_df) > 0:
                print(f"         ✅ Extracted {len(google_df)} relationships from Google Places")
            else:
                print(f"         ⚠️  No relationships extracted from Google Places")
        
        # Merge and deduplicate results
        merged_df = merge_and_deduplicate_dataframes(wiki_df, google_df)
        
        if merged_df is not None and len(merged_df) > 0:
            print(f"      ✅ Merged extraction: {len(merged_df)} unique relationships (Wikipedia: {len(wiki_df) if wiki_df is not None else 0}, Google: {len(google_df) if google_df is not None else 0})")
            
            # Cache the merged result
            store_extraction_cache(G, place_name, destination_location, content_hash, merged_df)
            
            all_dataframes.append(merged_df)
        else:
            print(f"      ⚠️  No relationships extracted for {place_name}")
            continue
        
    
    # Combine all dataframes
    if not all_dataframes:
        print("⚠️  No data extracted from any places")
        return pd.DataFrame(columns=['Node_1', 'Relation', 'Node_2', 'Node_1_Type', 'Node_2_Type', 'Attributes'])
    
    combined_df = pd.concat(all_dataframes, ignore_index=True)
    
    # Remove duplicates across all places
    combined_df = combined_df.drop_duplicates(subset=['Node_1', 'Relation', 'Node_2'])
    
    print(f"✅ Combined {len(combined_df)} unique relationships from {len(place_descriptors)} places")
    return combined_df


def main():
    """Main entry point for travel planner"""
    print("=" * 80)
    print("TRAVEL PLANNER WITH NEO4J AURA")
    print("=" * 80)
    print()
    
    # Get location input (default: Boston)
    try:
        location_input = input("📍 Enter your travel destination [default: Boston]: ").strip()
        location = location_input if location_input else "Boston"
    except (EOFError, KeyboardInterrupt):
        print("\n⚠️  Input interrupted, using default: Boston")
        location = "Boston"
    
    print(f"\n🌍 Planning travel for: {location}")
    print("=" * 80)
    
    # Get interests input (before fetching places)
    print("\n💡 Your Interests (Optional)")
    print("-" * 80)
    try:
        interests_input = input("   Enter your interests (e.g., 'museums, historical sites, food, parks') [press Enter for general places]: ").strip()
        interests = interests_input if interests_input else None
    except (EOFError, KeyboardInterrupt):
        print("\n⚠️  Input interrupted, using default: no specific interests")
        interests = None
    if interests:
        print(f"   ✅ Will search for places matching: {interests}")
    else:
        print("   ℹ️  Will search for general popular places")
    
    # Get must-visit places input
    print("\n⭐ Must-Visit Places (Optional)")
    print("-" * 80)
    try:
        must_visit_input = input("   Enter must-visit places or important landmarks (comma-separated, e.g., 'Charles River, Freedom Trail') [press Enter to skip]: ").strip()
        
        must_visit_places = []
        if must_visit_input:
            must_visit_places = [place.strip() for place in must_visit_input.split(',') if place.strip()]
            print(f"   ✅ Added {len(must_visit_places)} must-visit places: {', '.join(must_visit_places)}")
        else:
            print("   ℹ️  No must-visit places specified")
    except (EOFError, KeyboardInterrupt):
        print("\n⚠️  Input interrupted, using default: no must-visit places")
        must_visit_places = []
    
    # Initialize Neo4j connection
    try:
        G = Neo4jGraph()
        print("✅ Connected to Neo4j Aura")
        
        # Check if this is first run (database has existing data)
        node_count = G.number_of_nodes()
        edge_count = G.number_of_edges()
        
        if node_count > 0 or edge_count > 0:
            print(f"\n📊 Existing database contains: {node_count} nodes, {edge_count} edges")
            try:
                clear_choice = input("🗑️  Clear existing database data? (y/n) [default: n]: ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\n⚠️  Input interrupted, keeping existing data")
                clear_choice = 'n'
            
            if clear_choice == 'y' or clear_choice == 'yes':
                print("\n🗑️  Clearing Neo4j database...")
                G.clear_graph()
                print("✅ Database cleared successfully\n")
            else:
                print("✅ Keeping existing data\n")
        else:
            print("✅ Database is empty (first run)\n")
        
    except Exception as e:
        print(f"❌ Error connecting to Neo4j: {e}")
        print("\nPlease check your .env file has:")
        print("  - NEO4J_URI")
        print("  - NEO4J_USER")
        print("  - NEO4J_PASSWORD")
        sys.exit(1)
    
    try:
        # Step 1: Build knowledge graph with pre-validation and enrichment
        print("📊 Step 1: Building Knowledge Graph with Pre-Validation & Enrichment")
        print("-" * 80)
        G, validation_results = generate_knowledge_graph_with_validation_cached(G, location, must_visit_places=must_visit_places, interests=interests)
        
        # Show validation stats
        if validation_results and len(validation_results) > 0:
            accepted = sum(1 for r in validation_results if r.get("valid", False))
            rejected = len(validation_results) - accepted
            print(f"\n✅ Pre-Validation Summary:")
            total = len(validation_results)
            if total > 0:
                accepted_pct = (accepted / total) * 100
                rejected_pct = (rejected / total) * 100
                print(f"   Accepted: {accepted}/{total} ({accepted_pct:.1f}%)")
                print(f"   Rejected: {rejected}/{total} ({rejected_pct:.1f}%)")
            else:
                print("   No validation results to display")
        
        # Display graph statistics
        print(f"\n📈 Graph Statistics:")
        print("-" * 80)
        stats = get_graph_statistics(G)
        print(f"Total Nodes: {stats['total_nodes']}")
        print(f"Total Edges: {stats['total_edges']}")
        
        # Find and display isolated nodes
        isolated_nodes = find_isolated_nodes(G)
        if isolated_nodes:
            print(f"\n🔍 Found {len(isolated_nodes)} isolated nodes (not in clusters):")
            print("-" * 80)
            for node in isolated_nodes[:20]:  # Show first 20
                print(f"   - {node.get('name', 'Unknown')} ({node.get('type', 'Unknown')})")
            if len(isolated_nodes) > 20:
                print(f"   ... and {len(isolated_nodes) - 20} more")
        
        # Find and display Text type nodes (invalid description nodes)
        text_nodes = find_text_type_nodes(G)
        if text_nodes:
            print(f"\n⚠️  Found {len(text_nodes)} nodes with type 'Text' (likely invalid descriptions):")
            print("-" * 80)
            for node in text_nodes[:20]:  # Show first 20
                degree = node.get('degree', 0)
                print(f"   - {node.get('name', 'Unknown')} ({degree} connections)")
            if len(text_nodes) > 20:
                print(f"   ... and {len(text_nodes) - 20} more")
            print(f"\n💡 These 'Text' nodes are likely descriptions that should be in Attributes, not as nodes.")
            print(f"   They will be automatically rejected in future runs with the enhanced validation.")
        if stats['nodes_by_type']:
            print(f"\nNodes by Type (top 10):")
            for node_type, count in list(stats['nodes_by_type'].items())[:10]:
                print(f"  {node_type}: {count}")
        if stats['edges_by_relation']:
            print(f"\nRelations by Type (top 10):")
            for rel_type, count in list(stats['edges_by_relation'].items())[:10]:
                print(f"  {rel_type}: {count}")
        if stats['most_connected_nodes']:
            print(f"\nMost Connected Nodes (top 5):")
            for node in stats['most_connected_nodes'][:5]:
                print(f"  {node['name']} ({node['type']}): {node['degree']} connections")
        
        # Get itinerary duration input EARLY (before recommendations) to optimize shortlisting
        print("\n📆 Itinerary Duration")
        print("-" * 80)
        print("   Options: 1 (default), 2, 3, etc. for days")
        print("           'half' or '0.5' for half day")
        print("           '3' or '3 hours' for 3 hours")
        itinerary_duration_days = 1  # Default to 1 day
        itinerary_time_of_day = None  # For half-day and 3-hour options
        
        try:
            duration_input = input("   Enter duration [default: 1 day]: ").strip().lower()
            if duration_input:
                # Check for half-day options
                if duration_input in ['half', 'half day', 'half-day', '0.5', '0.5 day']:
                    itinerary_duration_days = 0.5
                    print("   ✅ Planning for half day")
                    # Ask for time of day
                    try:
                        time_input = input("   What time of day? (morning/afternoon/evening) [default: morning]: ").strip().lower()
                        if time_input in ['morning', 'afternoon', 'evening', 'night']:
                            itinerary_time_of_day = time_input
                            print(f"   ✅ Time of day: {time_input}")
                        else:
                            itinerary_time_of_day = 'morning'
                            print("   ✅ Using default: morning")
                    except (EOFError, KeyboardInterrupt):
                        itinerary_time_of_day = 'morning'
                        print("   ✅ Using default: morning")
                # Check for 3-hour options
                elif duration_input in ['3', '3 hours', '3h', '3 hour']:
                    itinerary_duration_days = 0.125  # 3 hours = 0.125 days
                    print("   ✅ Planning for 3 hours")
                    # Ask for time of day
                    try:
                        time_input = input("   What time of day? (morning/afternoon/evening) [default: morning]: ").strip().lower()
                        if time_input in ['morning', 'afternoon', 'evening', 'night']:
                            itinerary_time_of_day = time_input
                            print(f"   ✅ Time of day: {time_input}")
                        else:
                            itinerary_time_of_day = 'morning'
                            print("   ✅ Using default: morning")
                    except (EOFError, KeyboardInterrupt):
                        itinerary_time_of_day = 'morning'
                        print("   ✅ Using default: morning")
                else:
                    try:
                        itinerary_duration_days = float(duration_input)
                        if itinerary_duration_days <= 0:
                            print("   ⚠️  Invalid duration, using default: 1 day")
                            itinerary_duration_days = 1
                        elif itinerary_duration_days < 1 and itinerary_duration_days not in [0.5, 0.125]:
                            print("   ⚠️  Invalid duration, using default: 1 day")
                            itinerary_duration_days = 1
                        else:
                            if itinerary_duration_days == int(itinerary_duration_days):
                                print(f"   ✅ Planning for {int(itinerary_duration_days)} day(s)")
                            else:
                                print(f"   ✅ Planning for {itinerary_duration_days} day(s)")
                    except ValueError:
                        print("   ⚠️  Invalid input, using default: 1 day")
                        itinerary_duration_days = 1
            else:
                print("   ✅ Using default: 1 day")
        except (EOFError, KeyboardInterrupt):
            print("\n⚠️  Input interrupted, using default: 1 day")
            itinerary_duration_days = 1
        
        # Step 2: Get recommended places (use cached places data)
        print(f"\n🎯 Step 2: Getting Recommended Places")
        print("-" * 80)
        places_data = get_or_fetch_places(G, location, interests=interests)
        
        # Optional: Ask for additional preferences (can skip with Enter for defaults)
        print("\n💡 Optional: Provide additional details for better recommendations (press Enter for defaults)")
        # Note: interests already collected earlier, just ask for budget now
        try:
            budget = input("   Budget range (e.g., '$1000', 'moderate', 'luxury') [default: moderate]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n⚠️  Input interrupted, using default: moderate")
            budget = "moderate"
        
        user_data = {
            "destination": location,
            "description": interests if interests else "general travel interests",
            "budget": budget if budget else "moderate"
        }
        
        try:
            recommended_places, G = get_top_k_places(user_data, [location], G, places_data=places_data)
            if not recommended_places:
                recommended_places = []
        except Exception as e:
            print(f"⚠️  Error getting recommended places: {e}")
            recommended_places = []
        
        # Ensure must-visit places are included in recommendations
        if must_visit_places:
            print(f"\n⭐ Ensuring must-visit places are included in recommendations...")
            for place_name in must_visit_places:
                # Check if already in recommended_places
                found = False
                for place in recommended_places:
                    if isinstance(place, dict):
                        if place.get('name', '').lower() == place_name.lower():
                            place['selected'] = True  # Mark as selected
                            place['must_visit'] = True  # Mark as must-visit
                            found = True
                            break
                    elif str(place).lower() == place_name.lower():
                        found = True
                        break
                
                if not found:
                    # Add must-visit place to recommendations
                    must_visit_place = {
                        'name': place_name,
                        'selected': True,
                        'must_visit': True
                    }
                    # Try to get properties from places_data
                    for p in places_data:
                        if place_name.lower() in p.get('name', '').lower() or p.get('name', '').lower() in place_name.lower():
                            must_visit_place.update({
                                'rating': p.get('rating'),
                                'opening_hours_text': p.get('opening_hours_text'),
                                'open_now': p.get('open_now'),
                                'formatted_address': p.get('formatted_address')
                            })
                            break
                    
                    # If opening hours not found in places_data, check KG
                    if not must_visit_place.get('opening_hours_text'):
                        try:
                            place_key = sanitize_key(place_name)
                            kg_node = G.get_node(place_key)
                            if kg_node:
                                if kg_node.get('opening_hours'):
                                    must_visit_place['opening_hours_text'] = kg_node.get('opening_hours')
                                if kg_node.get('rating') and not must_visit_place.get('rating'):
                                    must_visit_place['rating'] = kg_node.get('rating')
                                if kg_node.get('latitude') and not must_visit_place.get('latitude'):
                                    must_visit_place['latitude'] = kg_node.get('latitude')
                                if kg_node.get('longitude') and not must_visit_place.get('longitude'):
                                    must_visit_place['longitude'] = kg_node.get('longitude')
                                if kg_node.get('address') and not must_visit_place.get('formatted_address'):
                                    must_visit_place['formatted_address'] = kg_node.get('address')
                        except Exception as e:
                            # Silently continue if KG lookup fails
                            pass
                    
                    recommended_places.insert(0, must_visit_place)  # Add at beginning
                    print(f"   ✅ Added must-visit place to recommendations: {place_name}")
        
        print(f"\n✨ Recommended Places ({len(recommended_places) if recommended_places else 0}):")
        if recommended_places:
            for i, place in enumerate(recommended_places[:10], 1):
                place_name = place.get('name', 'Unknown') if isinstance(place, dict) else str(place)
                status = "✓ Selected" if isinstance(place, dict) and place.get('selected', False) else "ⓘ Available"
                
                # Add opening hours info and must-visit flag
                hours_info = ""
                must_visit_flag = ""
                if isinstance(place, dict):
                    if place.get('must_visit'):
                        must_visit_flag = " ⭐ Must-Visit"
                    if place.get('opening_hours_text'):
                        hours_info = f" | Hours: {place.get('opening_hours_text')}"
                    elif place.get('open_now') is True:
                        hours_info = " | Currently Open"
                    elif place.get('open_now') is False:
                        hours_info = " | Currently Closed"
                
                print(f"  {i}. {place_name} - {status}{must_visit_flag}{hours_info}")
        else:
            print("  No places recommended")
        
        # Step 3: Create event plan
        print(f"\n📅 Step 3: Creating Event Plan")
        print("-" * 80)
        print(f"   Using duration: {itinerary_duration_days} day(s)" + (f" ({itinerary_time_of_day})" if itinerary_time_of_day else ""))
        
        selected_places_str = []
        if recommended_places:
            for place in recommended_places:
                if isinstance(place, dict):
                    if place.get('selected', False):
                        place_name = place.get('name', '')
                        if place_name:
                            selected_places_str.append(place_name)
                else:
                    selected_places_str.append(str(place))
        
        if not selected_places_str and recommended_places:
            # Use all places if none selected
            selected_places_str = [
                p.get('name', str(p)) if isinstance(p, dict) else str(p)
                for p in recommended_places[:5]
                if (p.get('name') if isinstance(p, dict) else str(p))
            ]
        
        # Fallback: Use top places from places_data if no recommendations
        if not selected_places_str and places_data:
            print("⚠️  No places selected, using top places from Google Maps data...")
            selected_places_str = [
                place.get('name', '') 
                for place in places_data[:5] 
                if place.get('name')
            ]
        
        import json
        if not selected_places_str:
            print("⚠️  No places available for event planning")
            plan = []
        else:
            try:
                # Include opening hours in places data for event planning
                places_with_hours = []
                for place_name in selected_places_str:
                    # Find the place in places_data to get opening hours
                    place_data = None
                    for p in places_data:
                        if p.get('name') == place_name:
                            place_data = p
                            break
                    
                    # Get opening hours from places_data if available
                    opening_hours_text = None
                    if place_data and place_data.get('opening_hours_text'):
                        opening_hours_text = place_data.get('opening_hours_text')
                    elif place_data and place_data.get('open_now') is not None:
                        status = "Open" if place_data.get('open_now') else "Closed"
                        places_with_hours.append(f"{place_name} (Currently {status})")
                        continue
                    
                    # If not found in places_data, check KG for opening hours
                    if not opening_hours_text:
                        try:
                            place_key = sanitize_key(place_name)
                            kg_node = G.get_node(place_key)
                            if kg_node and kg_node.get('opening_hours'):
                                opening_hours_text = kg_node.get('opening_hours')
                                print(f"   ✅ Retrieved opening hours from KG for: {place_name}")
                        except Exception as e:
                            # Silently continue if KG lookup fails
                            pass
                    
                    # Add place with hours if available
                    if opening_hours_text:
                        places_with_hours.append(f"{place_name} (Hours: {opening_hours_text})")
                    else:
                        places_with_hours.append(place_name)
                
                places_json = json.dumps(places_with_hours)
                
                # Shortlist places based on duration and constraints if duration is specified
                if itinerary_duration_days and itinerary_duration_days > 0:
                    duration_desc = ""
                    if itinerary_duration_days == 0.125:
                        duration_desc = "3 hours"
                        if itinerary_time_of_day:
                            duration_desc += f" ({itinerary_time_of_day})"
                    elif itinerary_duration_days == 0.5:
                        duration_desc = "half day"
                        if itinerary_time_of_day:
                            duration_desc += f" ({itinerary_time_of_day})"
                    elif itinerary_duration_days == 1:
                        duration_desc = "1 day"
                    else:
                        duration_desc = f"{itinerary_duration_days} days"
                    
                    print(f"\n🎯 Shortlisting places for {duration_desc} itinerary...")
                    print(f"   📍 Total places available: {len(places_with_hours)}")
                    
                    # Prioritize must-visit places first
                    prioritized_places = []
                    regular_places = []
                    
                    for place_info in places_with_hours:
                        place_name = place_info.split(" (Hours:")[0].split(" (Currently")[0].strip()
                        is_must_visit = False
                        
                        if must_visit_places:
                            for mv_place in must_visit_places:
                                if mv_place.lower() in place_name.lower() or place_name.lower() in mv_place.lower():
                                    is_must_visit = True
                                    break
                        
                        if is_must_visit:
                            prioritized_places.append(place_info)
                        else:
                            regular_places.append(place_info)
                    
                    # Calculate max places based on duration
                    max_total_places = 0
                    if itinerary_duration_days == 0.125:  # 3 hours
                        max_total_places = 1  # Only 1-2 places for 3 hours
                    elif itinerary_duration_days == 0.5:  # Half day
                        max_total_places = 2  # 2-3 places for half day
                    elif itinerary_duration_days == 1:  # 1 day
                        max_total_places = 4  # 3-5 places for 1 day
                    else:  # Multiple days
                        max_places_per_day = 5
                        max_total_places = int(itinerary_duration_days) * max_places_per_day
                    
                    # Combine prioritized and regular places, limiting total
                    shortlisted_places = prioritized_places[:max_total_places]
                    remaining_slots = max_total_places - len(shortlisted_places)
                    
                    if remaining_slots > 0 and regular_places:
                        # Add regular places up to the limit
                        shortlisted_places.extend(regular_places[:remaining_slots])
                    
                    places_with_hours = shortlisted_places
                    places_json = json.dumps(places_with_hours)
                    
                    print(f"   ✅ Shortlisted to {len(shortlisted_places)} places:")
                    for i, place in enumerate(shortlisted_places[:10], 1):
                        place_name = place.split(" (Hours:")[0].split(" (Currently")[0].strip()
                        print(f"      {i}. {place_name}")
                    if len(shortlisted_places) > 10:
                        print(f"      ... and {len(shortlisted_places) - 10} more")
                
                plan = event_planner(places_json, f"I'm traveling to {location}. ", 
                                   itinerary_duration_days=itinerary_duration_days, 
                                   time_of_day=itinerary_time_of_day)
                if not plan:
                    plan = []
            except Exception as e:
                print(f"⚠️  Error creating event plan: {e}")
                plan = []
        
        # Display duration info
        duration_info = ""
        if itinerary_duration_days == 0.125:
            duration_info = " (3 hours"
            if itinerary_time_of_day:
                duration_info += f", {itinerary_time_of_day}"
            duration_info += ")"
        elif itinerary_duration_days == 0.5:
            duration_info = " (half day"
            if itinerary_time_of_day:
                duration_info += f", {itinerary_time_of_day}"
            duration_info += ")"
        elif itinerary_duration_days == 1:
            duration_info = " (1 day)"
        elif itinerary_duration_days and itinerary_duration_days > 1:
            duration_info = f" ({int(itinerary_duration_days)} days)"
        
        print(f"\n📋 Event Plan{duration_info} ({len(plan) if plan else 0} events):")
        if plan:
            current_day = 1
            events_per_day = {}
            
            # Group events by day if multi-day itinerary (skip for half-day and 3-hour)
            if itinerary_duration_days and itinerary_duration_days > 1 and itinerary_duration_days not in [0.5, 0.125]:
                # Try to infer day from timing (morning events = day 1, afternoon = day 2, etc.)
                for i, event in enumerate(plan):
                    if isinstance(event, dict):
                        timing = event.get('timing', '')
                        # Simple heuristic: if timing suggests it's later in the sequence, it might be next day
                        # For now, distribute evenly
                        day = min((i // max(1, len(plan) // itinerary_duration_days)) + 1, itinerary_duration_days)
                        if day not in events_per_day:
                            events_per_day[day] = []
                        events_per_day[day].append((i, event))
                    else:
                        if 1 not in events_per_day:
                            events_per_day[1] = []
                        events_per_day[1].append((i, event))
            else:
                # Single day or no duration specified - all events on day 1
                events_per_day[1] = [(i, event) for i, event in enumerate(plan)]
            
            # Display events grouped by day
            for day in sorted(events_per_day.keys()):
                if itinerary_duration_days and itinerary_duration_days > 1:
                    print(f"\n{'='*80}")
                    print(f"📅 Day {day} of {itinerary_duration_days}")
                    print(f"{'='*80}")
                
                for idx, event in events_per_day[day]:
                    if isinstance(event, dict):
                        event_name = event.get('name', 'Event')
                        event_num = idx + 1
                        print(f"\n  Event {event_num}: {event_name}")
                        print(f"    ⏰ Timing: {event.get('timing', 'N/A')}")
                        print(f"    ⏱️  Duration: {event.get('total_duration', 'N/A')}")
                        print(f"    🚗 Transport: {event.get('recommended_transport', 'N/A')}")
                    
                    # Check if this is a must-visit place
                    is_must_visit = False
                    matched_place_name = None
                    if must_visit_places:
                        for place_name in must_visit_places:
                            if place_name.lower() in event_name.lower():
                                is_must_visit = True
                                matched_place_name = place_name
                                break
                    
                    if is_must_visit:
                        print(f"    ⭐ Must-Visit Place")
                    
                    # Check opening hours and warn if closed
                    if matched_place_name and places_data:
                        # Find place data
                        place_data = None
                        for p in places_data:
                            if matched_place_name.lower() in p.get('name', '').lower() or p.get('name', '').lower() in matched_place_name.lower():
                                place_data = p
                                break
                        
                        if place_data:
                            if place_data.get('open_now') is False:
                                print(f"    ⚠️  WARNING: {matched_place_name} is currently CLOSED")
                                if place_data.get('opening_hours_text'):
                                    print(f"    💡 Suggestion: Check opening hours - {place_data.get('opening_hours_text')}")
                                print(f"    💡 Consider visiting at a different time or check for alternative nearby attractions")
                            elif place_data.get('opening_hours_text'):
                                print(f"    📅 Hours: {place_data.get('opening_hours_text')}")
                    
                    if event.get('details'):
                        details = str(event.get('details', ''))
                        print(f"    📝 Details: {details}")
                else:
                    print(f"\n  Event {i}: {str(event)}")
        else:
            print("  No events planned")
        
        # Final statistics
        print(f"\n📊 Final Statistics:")
        print("-" * 80)
        print(f"   Nodes: {G.number_of_nodes()}")
        print(f"   Edges: {G.number_of_edges()}")
        print(f"   Recommended Places: {len(recommended_places) if recommended_places else 0}")
        print(f"   Events Planned: {len(plan) if plan else 0}")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Close connection (check if G was initialized)
        try:
            if 'G' in locals() and G is not None:
                G.close()
                print("\n✅ Connection closed")
        except Exception as e:
            print(f"\n⚠️  Error closing connection: {e}")


def generate_knowledge_graph_with_validation_cached(G: Neo4jGraph, destination: str, must_visit_places: List[str] = None, interests: str = None, max_enrichment_iterations: int = 2):
    """Generate knowledge graph with pre-validation using cached data and iterative enrichment
    
    Args:
        G: Neo4j graph connection
        destination: Location name
        must_visit_places: List of must-visit places to seed
        interests: Optional interests to search for places (e.g., "museums, historical sites")
        max_enrichment_iterations: Maximum number of enrichment iterations (default: 2)
    """
    print(f"\n✅ Creating knowledge graph for {destination} - WITH PRE-VALIDATION & ENRICHMENT")
    print("=" * 60)
    
    if interests:
        print(f"🎯 Searching for places matching interests: {interests}")
    
    print(f"\nInput graph before modification: {G.number_of_nodes()} nodes and {G.number_of_edges()} edges")
    
    # Phase 1: Get places data to extract properties (coordinates, ratings, prices)
    places_data = get_or_fetch_places(G, destination, interests=interests)
    
    # Phase 2: Seed must-visit places first (before primary places)
    if must_visit_places:
        enrich_must_visit_places_in_kg(G, destination, must_visit_places, places_data)
    
    # Create mapping from place name to place properties
    place_properties_map = {}
    for place in places_data:
        place_name = place.get("name", "")
        if place_name:
            place_properties_map[place_name] = {
                "latitude": place.get("geometry", {}).get("location", {}).get("lat"),
                "longitude": place.get("geometry", {}).get("location", {}).get("lng"),
                "rating": place.get("rating"),
                "review_count": place.get("user_ratings_total"),
                "price_level": place.get("price_level"),
                "address": place.get("formatted_address", ""),
                "opening_hours_text": place.get("opening_hours_text", ""),
                "open_now": place.get("open_now")
            }
    
    # Phase 3: Get knowledge graph data (uses cached Wikipedia data, includes must-visit places)
    df = create_travel_knowledge_dataframe_cached(G, destination, must_visit_places=must_visit_places, places_data=places_data)
    
    # Check if dataframe is empty or missing required columns
    if df.empty:
        print("⚠️  No knowledge graph data extracted. Returning empty graph.")
        return G, []
    
    required_columns = ['Node_1', 'Relation', 'Node_2', 'Node_1_Type', 'Node_2_Type']
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        print(f"⚠️  Missing required columns in dataframe: {missing_columns}")
        print(f"Available columns: {list(df.columns)}")
        return G, []
    
    print("\nSample of the knowledge graph data (WITH PRE-VALIDATION):")
    if len(df) > 0:
        print(df.head(3).to_string())
    else:
        print("(No data to display)")
    
    nodes_added = 0
    edges_added = 0
    relations_validated = 0
    relations_rejected = 0
    relations_accepted = 0  # Track actually accepted relations
    
    validation_results = []
    
    # Collect nodes and edges for batch insertion
    nodes_to_add = {}  # key -> node_data
    edges_to_add = []  # list of edge_data
    places_in_city = set()  # Track place names in this city for explicit LOCATED_IN connections
    
    # Add must-visit places to places_in_city set to ensure they get connected
    if must_visit_places:
        for place_name in must_visit_places:
            place_name = place_name.strip()
            if place_name:
                place_key = sanitize_key(place_name)
                places_in_city.add(place_key)
    
    # Step 1: Filter by relation type first (no API cost)
    # Separate triples from existing KG (already validated) from new triples
    valid_triples = []
    valid_triples_from_kg = []  # Triples from existing KG - skip validation
    invalid_relation_triples = []
    
    for idx, row in df.iterrows():
        # Safely get values with defaults
        node1 = row.get('Node_1', '')
        relation = row.get('Relation', '')
        node2 = row.get('Node_2', '')
        node1_type = row.get('Node_1_Type', 'Entity')
        node2_type = row.get('Node_2_Type', 'Entity')
        from_kg = row.get('_from_kg', False)  # Check if this triple is from existing KG
        
        # Skip if essential fields are missing
        if not node1 or not relation or not node2:
            continue
        
        relation_valid, relation_reason = validate_relation_type(relation)
        if not relation_valid:
            relations_rejected += 1
            invalid_relation_triples.append({
                "triple": f"({node1}, {relation}, {node2})",
                "valid": False,
                "reason": f"Invalid relation type: {relation_reason}",
                "action": "REJECTED"
            })
            continue
        
        triple_data = {
            "idx": idx,
            "row": row,
            "node1": node1,
            "relation": relation,
            "node2": node2,
            "node1_type": node1_type,
            "node2_type": node2_type,
            "from_kg": from_kg
        }
        
        if from_kg:
            # Triples from existing KG - already validated, skip validation
            valid_triples_from_kg.append(triple_data)
        else:
            # New triples - need validation
            valid_triples.append(triple_data)
    
    # Add invalid relation type results
    validation_results.extend(invalid_relation_triples)
    
    # Handle triples from existing KG (already validated, skip validation)
    if valid_triples_from_kg:
        print(f"\n✅ Skipping validation for {len(valid_triples_from_kg)} triples from existing KG (already validated)...")
        # Mark all KG triples as valid (they're already in the KG)
        for triple_data in valid_triples_from_kg:
            validation_results.append({
                "triple": f"({triple_data['node1']}, {triple_data['relation']}, {triple_data['node2']})",
                "valid": True,
                "confidence": 1.0,
                "reasoning": "Already validated (from existing KG)",
                "action": "ACCEPTED (from KG)"
            })
    
    # Step 2: Batch validate only NEW triples (not from existing KG)
    batch_size = 8
    if valid_triples:
        print(f"\n📦 Batch validating {len(valid_triples)} NEW triples in batches of {batch_size}...")
    else:
        print(f"\n✅ No new triples to validate (all from existing KG)")
    
    # Process triples from existing KG first (skip validation and insertion - already in KG)
    # These triples are already in the KG, so we don't need to add them again
    # We just count them as accepted for statistics
    for triple_data in valid_triples_from_kg:
        relations_accepted += 1
    
    # Load validation cache once for all batches (performance optimization)
    validation_cache = load_validation_cache()
    
    for batch_start in range(0, len(valid_triples), batch_size):
        batch = valid_triples[batch_start:batch_start + batch_size]
        batch_num = (batch_start // batch_size) + 1
        total_batches = (len(valid_triples) + batch_size - 1) // batch_size
        print(f"\n🔍 Batch {batch_num}/{total_batches}: Validating {len(batch)} triples...")
        
        # Prepare batch for validation and check cache (using pre-loaded cache)
        batch_triples = []
        batch_indices = []
        cached_results = {}
        
        for i, t in enumerate(batch):
            cache_key = get_validation_cache_key(
                t["node1"], t["relation"], t["node2"], 
                t["node1_type"], t["node2_type"]
            )
            cached = get_cached_validation(cache_key, cache_dict=validation_cache)
            if cached:
                cached_results[i] = cached
            else:
                batch_triples.append({
                    "node1": t["node1"],
                    "relation": t["relation"],
                    "node2": t["node2"],
                    "node1_type": t["node1_type"],
                    "node2_type": t["node2_type"],
                    "cache_key": cache_key
                })
                batch_indices.append(i)
        
        # Batch validate only uncached triples
        batch_results = {}
        if batch_triples:
            validation_triples = [{k: v for k, v in t.items() if k != "cache_key"} for t in batch_triples]
            validation_results_list = validate_triples_batch(validation_triples, destination_location=destination)
            
            # Store results and cache them
            for idx, (triple_data, validation_result) in enumerate(zip(batch_triples, validation_results_list)):
                original_idx = batch_indices[idx]
                batch_results[original_idx] = validation_result
                # Cache the result
                store_validation_cache(triple_data["cache_key"], validation_result)
                # Update in-memory cache for subsequent lookups in same batch
                validation_cache[triple_data["cache_key"]] = {
                    "valid": validation_result.get("valid", False),
                    "confidence": validation_result.get("confidence", 0.5),
                    "reasoning": validation_result.get("reasoning", ""),
                    "suggested_fix": validation_result.get("suggested_fix"),
                    "cached_at": datetime.now().isoformat()
                }
        
        # Merge cached and new results
        all_results = {}
        for i in range(len(batch)):
            if i in cached_results:
                all_results[i] = cached_results[i]
            elif i in batch_results:
                all_results[i] = batch_results[i]
        
        relations_validated += len(batch)
        
        # Process each result in the batch (only new triples, not from KG)
        for i, triple_data in enumerate(batch):
            if i not in all_results:
                # Skip if validation result is missing
                continue
            validation_result = all_results[i]
            node1 = triple_data["node1"]
            relation = triple_data["relation"]
            node2 = triple_data["node2"]
            node1_type = triple_data["node1_type"]
            node2_type = triple_data["node2_type"]
            row = triple_data["row"]
            
            confidence = validation_result.get("confidence", 0.5)
            reasoning = validation_result.get("reasoning", "No reasoning provided")
            suggested_fix = validation_result.get("suggested_fix")
            
            # Ensure node types are not None or empty (handle NaN/float from pandas)
            node1_type_str = str(node1_type) if not pd.isna(node1_type) else ""
            node1_type_final = node1_type_str.strip() if node1_type_str and isinstance(node1_type_str, str) else "Entity"
            
            node2_type_str = str(node2_type) if not pd.isna(node2_type) else ""
            node2_type_final = node2_type_str.strip() if node2_type_str and isinstance(node2_type_str, str) else "Entity"
            
            # Confidence threshold: reject relationships with confidence < 0.70
            MIN_CONFIDENCE = 0.70
            
            if validation_result.get("valid", False):
                # Check confidence threshold
                if confidence < MIN_CONFIDENCE:
                    print(f"   ⚠️  Rejecting low confidence ({confidence:.2f} < {MIN_CONFIDENCE:.2f}): ({node1}, {relation}, {node2})")
                    relations_rejected += 1
                    validation_results.append({
                        "triple": f"({node1}, {relation}, {node2})",
                        "valid": False,
                        "confidence": confidence,
                        "reason": f"Confidence {confidence:.2f} below threshold {MIN_CONFIDENCE:.2f}",
                        "suggested_fix": "Relationship needs higher confidence to be added",
                        "action": "REJECTED_LOW_CONFIDENCE"
                    })
                    continue
                
                print(f"   ✅ ({node1}, {relation}, {node2}) - Valid (confidence: {confidence:.2f})")
                
                # Validate node names before adding
                # Also reject nodes with type "Text" as they're likely descriptions
                # Reject generic placeholder names and bracket placeholders
                node1_lower = node1.lower() if node1 else ""
                node2_lower = node2.lower() if node2 else ""
                
                # Check for bracket placeholders like [ACTUAL_YEAR]
                has_brackets_1 = bool(re.search(r'\[.*\]', node1)) if node1 else False
                has_brackets_2 = bool(re.search(r'\[.*\]', node2)) if node2 else False
                
                # Check for "ACTUAL" placeholder patterns
                has_actual_placeholder_1 = "actual" in node1_lower and any(word in node1_lower for word in ["name", "year", "activity", "transport", "architect", "landmark"])
                has_actual_placeholder_2 = "actual" in node2_lower and any(word in node2_lower for word in ["name", "year", "activity", "transport", "architect", "landmark"])
                
                node1_valid = (is_valid_node_name(node1) and 
                              node1_type_final.lower() != "text" and
                              not has_brackets_1 and
                              not has_actual_placeholder_1 and
                              not any(generic in node1_lower for generic in ["famous architect", "nearby landmark", "special activity", "public transportation"]))
                node2_valid = (is_valid_node_name(node2) and 
                              node2_type_final.lower() != "text" and
                              not has_brackets_2 and
                              not has_actual_placeholder_2 and
                              not any(generic in node2_lower for generic in ["famous architect", "nearby landmark", "special activity", "public transportation"]))
                
                if not node1_valid:
                    reason = "looks like coordinate/description"
                    if node1_type_final.lower() == "text":
                        reason = "has type 'Text' (likely a description, not an entity)"
                    print(f"   ⚠️  Skipping invalid Node_1: '{node1[:50]}{'...' if len(node1) > 50 else ''}' ({reason})")
                    relations_rejected += 1
                    validation_results.append({
                        "triple": f"({node1}, {relation}, {node2})",
                        "valid": False,
                        "confidence": confidence,
                        "reason": f"Node_1 '{node1}' is invalid ({reason})",
                        "suggested_fix": f"Extract a proper entity name instead of '{node1[:30]}...'",
                        "action": "REJECTED_INVALID_NODE"
                    })
                    continue
                
                if not node2_valid:
                    reason = "looks like coordinate/description"
                    if node2_type_final.lower() == "text":
                        reason = "has type 'Text' (likely a description, not an entity)"
                    elif re.search(r'\[.*\]', node2):
                        reason = "contains placeholder brackets (e.g., [ACTUAL_NAME])"
                    elif "actual" in node2_lower and any(word in node2_lower for word in ["name", "year", "activity", "transport", "architect", "landmark"]):
                        reason = "contains placeholder text (e.g., ACTUAL_YEAR)"
                    print(f"   ⚠️  Skipping invalid Node_2: '{node2[:50]}{'...' if len(node2) > 50 else ''}' ({reason})")
                    relations_rejected += 1
                    validation_results.append({
                        "triple": f"({node1}, {relation}, {node2})",
                        "valid": False,
                        "confidence": confidence,
                        "reason": f"Node_2 '{node2}' is invalid ({reason})",
                        "suggested_fix": f"Extract a proper entity name instead of '{node2[:30]}...'",
                        "action": "REJECTED_INVALID_NODE"
                    })
                    continue
                
                # Add to graph only if validated
                node1_key = sanitize_key(node1)
                node2_key = sanitize_key(node2)

                # Get additional properties from places data if available
                node1_props = {}
                node2_props = {}
                
                if node1 in place_properties_map:
                    props = place_properties_map[node1]
                    if props.get("latitude") is not None:
                        node1_props["latitude"] = props["latitude"]
                    if props.get("longitude") is not None:
                        node1_props["longitude"] = props["longitude"]
                    if props.get("rating") is not None:
                        node1_props["rating"] = props["rating"]
                    if props.get("review_count") is not None:
                        node1_props["review_count"] = props["review_count"]
                    if props.get("price_level") is not None:
                        node1_props["price_level"] = props["price_level"]
                    if props.get("address"):
                        node1_props["address"] = props["address"]
                    if props.get("opening_hours_text"):
                        node1_props["opening_hours"] = props["opening_hours_text"]
                    # NOTE: open_now is NOT stored in KG - it's transient/current status, not persistent data
                
                if node2 in place_properties_map:
                    props = place_properties_map[node2]
                    if props.get("latitude") is not None:
                        node2_props["latitude"] = props["latitude"]
                    if props.get("longitude") is not None:
                        node2_props["longitude"] = props["longitude"]
                    if props.get("rating") is not None:
                        node2_props["rating"] = props["rating"]
                    if props.get("review_count") is not None:
                        node2_props["review_count"] = props["review_count"]
                    if props.get("price_level") is not None:
                        node2_props["price_level"] = props["price_level"]
                    if props.get("address"):
                        node2_props["address"] = props["address"]
                    if props.get("opening_hours_text"):
                        node2_props["opening_hours"] = props["opening_hours_text"]
                    # NOTE: open_now is NOT stored in KG - it's transient/current status, not persistent data

                # Track if node1 is a place in this city (check if it's in place_properties_map)
                if node1 in place_properties_map:
                    places_in_city.add(node1_key)
                
                # Track if node2 is a place in this city
                if node2 in place_properties_map:
                    places_in_city.add(node2_key)
                
                # Collect nodes for batch insertion
                if node1_key not in nodes_to_add:
                    nodes_to_add[node1_key] = {
                        "node_key": node1_key,
                        "name": node1,
                        "node_type": node1_type_final,
                        "color": get_node_color(node1_type_final),  # Add color for Neo4j visualization
                        **node1_props
                    }
                    if not G.has_node(node1_key):
                        nodes_added += 1
                
                if node2_key not in nodes_to_add:
                    nodes_to_add[node2_key] = {
                        "node_key": node2_key,
                        "name": node2,
                        "node_type": node2_type_final,
                        "color": get_node_color(node2_type_final),  # Add color for Neo4j visualization
                        **node2_props
                    }
                    if not G.has_node(node2_key):
                        nodes_added += 1

                # Collect edge for batch insertion
                if not G.has_edge(node1_key, node2_key, relation=relation):
                    edges_to_add.append({
                        "node1_key": node1_key,
                        "node2_key": node2_key,
                        "relation": relation,
                        "attributes": row.get('Attributes', '{}')
                    })
                    # Increment accepted count when edge is successfully added
                    relations_accepted += 1
                    edges_added += 1
                
                validation_results.append({
                    "triple": f"({node1}, {relation}, {node2})",
                    "valid": True,
                    "confidence": confidence,
                    "reason": reasoning,
                    "action": "ACCEPTED"
                })
                
            else:
                print(f"   ❌ ({node1}, {relation}, {node2}) - Invalid (confidence: {confidence:.2f}): {reasoning}")
                
                if suggested_fix:
                    print(f"      💡 Suggested fix: {suggested_fix}")
                
                relations_rejected += 1
                validation_results.append({
                    "triple": f"({node1}, {relation}, {node2})",
                    "valid": False,
                    "confidence": confidence,
                    "reason": reasoning,
                    "suggested_fix": suggested_fix,
                    "action": "REJECTED"
                })
    
    # Batch insert all nodes and edges
    print(f"\n📦 Batch inserting {len(nodes_to_add)} nodes and {len(edges_to_add)} edges...")
    
    if nodes_to_add:
        nodes_list = list(nodes_to_add.values())
        G.add_nodes_batch(nodes_list)
        print(f"   ✅ Inserted {len(nodes_list)} nodes in batch")
    
    if edges_to_add:
        G.add_edges_batch(edges_to_add)
        print(f"   ✅ Inserted {len(edges_to_add)} edges in batch")
    
    # Phase 3.5: Explicitly connect places to city node for scalability
    print(f"\n🔗 Phase 3.5: Connecting Places to City Node")
    print("-" * 60)
    destination_key = sanitize_key(destination)
    city_edges_added = 0
    
    # Ensure city node exists
    if not G.has_node(destination_key):
        G.add_node(destination_key, destination, node_type="City", color=get_node_color("City"))
        print(f"   ✅ Created city node: {destination}")
    
    # Connect all places in this city to the city node
    # Direction: (Place) -[:LOCATED_IN]-> (City) means place is located in city
    for place_key in places_in_city:
        if not G.has_edge(place_key, destination_key, relation="LOCATED_IN"):
            G.add_edge(place_key, destination_key, relation="LOCATED_IN")
            city_edges_added += 1
    
    # Also connect places from place_properties_map that might not have been in triples
    for place_name in place_properties_map.keys():
        place_key = sanitize_key(place_name)
        if not G.has_edge(place_key, destination_key, relation="LOCATED_IN"):
            # Check if place node exists
            if G.has_node(place_key):
                G.add_edge(place_key, destination_key, relation="LOCATED_IN")
                city_edges_added += 1
    
    # Also connect must-visit places to city node (they might not be in place_properties_map or triples)
    if must_visit_places:
        for place_name in must_visit_places:
            place_name = place_name.strip()
            if not place_name:
                continue
            place_key = sanitize_key(place_name)
            if not G.has_edge(place_key, destination_key, relation="LOCATED_IN"):
                # Check if place node exists (it should, from enrich_must_visit_places_in_kg)
                if G.has_node(place_key):
                    G.add_edge(place_key, destination_key, relation="LOCATED_IN")
                    city_edges_added += 1
                    print(f"   ✅ Connected must-visit place to city: {place_name}")
    
    if city_edges_added > 0:
        print(f"   ✅ Connected {city_edges_added} places to city node '{destination}'")
    else:
        print(f"   ℹ️  All places already connected to city node")
    
    edges_added += city_edges_added
    
    # Phase 4: Iterative enrichment of important entities
    print(f"\n🔄 Phase 4: Iterative Enrichment of Important Entities")
    print("-" * 60)
    
    for iteration in range(max_enrichment_iterations):
        print(f"\n📊 Enrichment Iteration {iteration + 1}/{max_enrichment_iterations}")
        
        # Find important entities that need enrichment
        important_entities = find_important_entities_for_enrichment(G, min_degree=3, max_results=15)
        
        if not important_entities:
            print("   ✅ No more important entities to enrich. Enrichment complete!")
            break
        
        print(f"   Found {len(important_entities)} important entities to enrich:")
        for entity in important_entities[:5]:
            print(f"      - {entity['name']} ({entity['type']}) - {entity['degree']} connections")
        
        # Enrich these entities (adds Wikipedia data and properties to nodes)
        enriched_descriptors = enrich_important_entities(G, destination, important_entities, places_data)
        
        if not enriched_descriptors:
            print("   ✅ No entities could be enriched. Stopping enrichment.")
            break
        
        # Note: Enriched entities are now in the KG with properties
        # They will be picked up in the next iteration if they have more connections
        print(f"   ✅ Enriched {len(enriched_descriptors)} entities in this iteration")
    
    # Phase 5: Connect cities through shared entities (for scalability)
    print(f"\n🌐 Phase 5: Connecting Cities Through Shared Entities")
    print("-" * 60)
    city_connections_added = connect_cities_through_shared_entities(G, destination)
    if city_connections_added > 0:
        print(f"   ✅ Created {city_connections_added} connections between cities through shared entities")
    else:
        print(f"   ℹ️  No new city connections needed")
    
    # Phase 6: Cleanup - Remove isolated nodes and Text type nodes
    print(f"\n🧹 Phase 6: Cleaning Up Invalid Nodes")
    print("-" * 60)
    
    # Remove Text type nodes first (these are descriptions that should be in Attributes)
    text_nodes_removed = remove_text_type_nodes(G)
    
    # Remove isolated nodes (nodes with no connections)
    isolated_nodes_removed = remove_isolated_nodes(G)
    
    print(f"\n✅ PRE-VALIDATION & ENRICHMENT COMPLETE:")
    print(f"   Relations validated: {relations_validated}")
    print(f"   Relations accepted: {relations_accepted}")
    print(f"   Relations rejected: {relations_rejected}")
    print(f"   Nodes added: {nodes_added}")
    print(f"   Edges added: {edges_added}")
    if text_nodes_removed > 0:
        print(f"   Text nodes removed: {text_nodes_removed}")
    if isolated_nodes_removed > 0:
        print(f"   Isolated nodes removed: {isolated_nodes_removed}")
    print(f"Output graph after modification: {G.number_of_nodes()} nodes and {G.number_of_edges()} edges")
    
    return G, validation_results


def get_graph_statistics(G: Neo4jGraph) -> Dict:
    """Get comprehensive graph statistics (excludes system cache nodes)"""
    # System node types to exclude from statistics (cache/metadata nodes)
    SYSTEM_NODE_TYPES = {"ValidationCache", "PlacesData", "WikipediaData", "ExtractionCache"}
    
    stats = {
        "total_nodes": G.number_of_nodes(),
        "total_edges": G.number_of_edges(),
        "nodes_by_type": {},
        "edges_by_relation": {},
        "most_connected_nodes": []
    }
    
    # Get nodes by type (excluding system cache nodes)
    query = """
    MATCH (n)
    WHERE n.type IS NOT NULL
      AND NOT (n.type IN $system_types)
    RETURN n.type as type, count(*) as count
    ORDER BY count DESC
    """
    result = G.execute_query(query, {"system_types": list(SYSTEM_NODE_TYPES)})
    stats["nodes_by_type"] = {
        record.get("type", "Unknown"): record.get("count", 0)
        for record in result
        if record.get("type") is not None
    }
    
    # Get edges by relation type
    stats["edges_by_relation"] = G.get_relation_types()
    
    # Get most connected nodes (excluding system cache nodes)
    query = """
    MATCH (n)-[r]-()
    WHERE n.name IS NOT NULL
      AND n.type IS NOT NULL
      AND NOT (n.type IN $system_types)
    RETURN n.name as name, n.type as type, count(r) as degree
    ORDER BY degree DESC
    LIMIT 10
    """
    result = G.execute_query(query, {"system_types": list(SYSTEM_NODE_TYPES)})
    stats["most_connected_nodes"] = [
        {
            "name": record.get("name", "Unknown"),
            "type": record.get("type", "Unknown"),
            "degree": record.get("degree", 0)
        }
        for record in result
    ]
    
    return stats


def find_isolated_nodes(G: Neo4jGraph, exclude_system_types: bool = True) -> List[Dict]:
    """
    Find nodes that are not connected to any other nodes (isolated nodes)
    
    Args:
        G: Neo4j graph connection
        exclude_system_types: Whether to exclude system cache node types
    
    Returns:
        List of isolated node dictionaries with name, type, and key
    """
    # System node types to exclude
    SYSTEM_NODE_TYPES = {"ValidationCache", "PlacesData", "WikipediaData", "ExtractionCache"}
    
    if exclude_system_types:
        query = """
        MATCH (n)
        WHERE NOT (n)-[]-()
          AND n.type IS NOT NULL
          AND NOT (n.type IN $system_types)
        RETURN n.name as name, n.type as type, n.key as key
        ORDER BY n.type, n.name
        """
        result = G.execute_query(query, {"system_types": list(SYSTEM_NODE_TYPES)})
    else:
        query = """
        MATCH (n)
        WHERE NOT (n)-[]-()
          AND n.type IS NOT NULL
        RETURN n.name as name, n.type as type, n.key as key
        ORDER BY n.type, n.name
        """
        result = G.execute_query(query, {})
    
    return [dict(record) for record in result]


def find_text_type_nodes(G: Neo4jGraph) -> List[Dict]:
    """
    Find all nodes with type "Text" (likely invalid description nodes)
    
    Args:
        G: Neo4j graph connection
    
    Returns:
        List of Text type node dictionaries with name, type, key, and connection count
    """
    query = """
    MATCH (n {type: "Text"})
    OPTIONAL MATCH (n)-[r]-()
    WITH n, count(r) as degree
    RETURN n.name as name, n.type as type, n.key as key, degree
    ORDER BY degree DESC, n.name
    """
    result = G.execute_query(query, {})
    return [dict(record) for record in result]


def remove_isolated_nodes(G: Neo4jGraph, exclude_system_types: bool = True) -> int:
    """
    Remove nodes that are not connected to any other nodes (isolated nodes)
    
    Args:
        G: Neo4j graph connection
        exclude_system_types: Whether to exclude system cache node types from deletion
    
    Returns:
        Number of nodes removed
    """
    # System node types to exclude
    SYSTEM_NODE_TYPES = {"ValidationCache", "PlacesData", "WikipediaData", "ExtractionCache"}
    
    # First, find isolated nodes
    isolated_nodes = find_isolated_nodes(G, exclude_system_types=exclude_system_types)
    
    if not isolated_nodes:
        return 0
    
    print(f"\n🧹 Cleaning up {len(isolated_nodes)} isolated nodes...")
    
    # Delete isolated nodes
    if exclude_system_types:
        query = """
        MATCH (n)
        WHERE NOT (n)-[]-()
          AND n.type IS NOT NULL
          AND NOT (n.type IN $system_types)
        DETACH DELETE n
        RETURN count(n) as deleted_count
        """
        result = G.execute_query(query, {"system_types": list(SYSTEM_NODE_TYPES)})
    else:
        query = """
        MATCH (n)
        WHERE NOT (n)-[]-()
          AND n.type IS NOT NULL
        DETACH DELETE n
        RETURN count(n) as deleted_count
        """
        result = G.execute_query(query, {})
    
    deleted_count = 0
    if result and len(result) > 0:
        deleted_count = result[0].get("deleted_count", 0)
    
    if deleted_count > 0:
        print(f"   ✅ Removed {deleted_count} isolated nodes")
        # Show some examples of what was deleted
        print(f"   Examples of removed nodes:")
        for node in isolated_nodes[:5]:
            print(f"      - {node.get('name', 'Unknown')} ({node.get('type', 'Unknown')})")
        if len(isolated_nodes) > 5:
            print(f"      ... and {len(isolated_nodes) - 5} more")
    else:
        print(f"   ℹ️  No isolated nodes to remove")
    
    return deleted_count


def remove_text_type_nodes(G: Neo4jGraph) -> int:
    """
    Remove all nodes with type "Text" (invalid description nodes)
    
    Args:
        G: Neo4j graph connection
    
    Returns:
        Number of nodes removed
    """
    query = """
    MATCH (n {type: "Text"})
    DETACH DELETE n
    RETURN count(n) as deleted_count
    """
    result = G.execute_query(query, {})
    
    deleted_count = 0
    if result and len(result) > 0:
        deleted_count = result[0].get("deleted_count", 0)
    
    if deleted_count > 0:
        print(f"\n🧹 Removed {deleted_count} nodes with type 'Text' (descriptions should be in Attributes, not separate nodes)")
    
    return deleted_count


if __name__ == "__main__":
    main()

