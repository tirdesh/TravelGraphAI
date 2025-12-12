#!/usr/bin/env python3
"""
Non-Interactive Large Knowledge Graph Generator
Generates a comprehensive knowledge graph for multiple US cities automatically

Usage:
    python generate_large_kg.py

This script will:
- Process multiple US cities automatically
- Use diverse interests for each city
- Build a large knowledge graph without user interaction
- Accumulate data across all cities in the same Neo4j database
- Focus on KG generation only - NO travel plan generation
- Minimize LLM calls by using cached data whenever possible

Configuration (LLM Call Minimization):
- Extraction is automatically cached - no LLM calls if Wikipedia/Google Places data hasn't changed
- Validation is automatically cached - no LLM calls if triple was validated before
- SKIP_ENRICHMENT = True (default) - skips enrichment iterations that use LLM
- USE_CACHED_ONLY = True - skips new Google Maps API calls if cache doesn't exist

Note: The system already minimizes LLM calls through intelligent caching. LLM calls only occur for:
  1. New places not in cache
  2. New triples not in validation cache
  3. Enrichment iterations (disabled by default)

Ollama Timeout Prevention:
- Automatically truncates long Wikipedia/Google Places text (>6000 chars) before sending to LLM
- Uses smart truncation (keeps beginning + end) to preserve key information
- Prevents "Ollama request timed out" errors when processing large articles

LLM Call Limitation:
- Only ONE LLM call per place/source combination (no retries)
- Prevents retry logic from making multiple expensive LLM calls
- On failure, returns empty DataFrame and continues to next place
- No changes to main.py - uses monkey-patching for generate_large_kg.py only

Checkpoint/Resume System:
- Automatically saves progress after each city is processed
- Saves progress after EACH successful LLM call (incremental checkpointing)
- Saves extracted data locally to .checkpoints/extraction_data/
- On restart, automatically resumes from last completed city
- Handles DNS/connection errors gracefully - saves progress before crashing
- Skips already-completed cities on resume
- Can resume mid-city if crash occurs during place extraction
"""

import os
import sys
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
from dotenv import load_dotenv

# Configuration flags to minimize LLM calls
# Note: Validation and extraction are already cached - LLM calls only happen for new/cached data
SKIP_VALIDATION = False  # Note: Validation is already cached - this flag is informational only
USE_CACHED_ONLY = False  # Set to True to skip new Google Maps API calls if cache doesn't exist (most conservative)
SKIP_ENRICHMENT = True   # Skip enrichment iterations to reduce LLM calls (recommended: True)

# Configuration for Ollama timeout prevention (automatically truncates long text)
# MAX_SOURCE_TEXT_LENGTH: Maximum characters before truncation (default: 6000)
# TRUNCATION_METHOD: "smart" (keeps beginning + end) or "simple" (keeps only beginning)

# Add parent directory and src directory to path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
src_dir = os.path.join(parent_dir, 'src')
sys.path.insert(0, src_dir)
sys.path.insert(0, parent_dir)

# Import from main module
from neo4j_utils import Neo4jGraph
from main import (
    generate_knowledge_graph_with_validation_cached,
    get_or_fetch_places,
    get_graph_statistics,
    find_isolated_nodes,
    find_text_type_nodes,
    extract_from_single_source as original_extract_from_single_source
)
from travel import get_maps_places, sanitize_key, call_gemini_api as original_call_gemini_api
import main
import travel

# Track LLM calls to prevent retries (only one call allowed)
_llm_call_tracker = {}  # prompt_hash -> called

load_dotenv()

# Configuration for text truncation to prevent Ollama timeouts
MAX_SOURCE_TEXT_LENGTH = 6000  # Maximum characters for Wikipedia/Google text (prevents timeouts)
TRUNCATION_METHOD = "smart"  # "smart" keeps beginning + end, "simple" keeps only beginning

# Configuration for local checkpoint/resume system
CHECKPOINT_DIR = Path(".checkpoints")
CHECKPOINT_DIR.mkdir(exist_ok=True)
PROGRESS_FILE = CHECKPOINT_DIR / "progress.json"
EXTRACTION_DATA_DIR = CHECKPOINT_DIR / "extraction_data"
EXTRACTION_DATA_DIR.mkdir(exist_ok=True)

# Global context for tracking current city and progress (used for checkpoint saving after each LLM call)
_current_city_context = {
    "city": None, 
    "completed_places": [],
    "completed_cities": [],
    "save_progress_callback": None
}


def truncate_source_text(text: str, max_length: int = MAX_SOURCE_TEXT_LENGTH, method: str = TRUNCATION_METHOD) -> str:
    """
    Truncate source text intelligently to prevent Ollama timeouts
    
    Args:
        text: Source text to truncate
        max_length: Maximum length in characters
        method: "smart" (keep beginning + end) or "simple" (keep only beginning)
    
    Returns:
        Truncated text with indicator if truncation occurred
    """
    if not text or len(text) <= max_length:
        return text
    
    if method == "smart":
        # Keep first 60% and last 25% (preserves key info from both ends)
        first_part = max_length * 6 // 10  # First 60% of max_length
        last_part = max_length * 25 // 100  # Last 25% of max_length
        
        # Calculate how much from the end we should keep
        remaining = max_length - first_part - len("\n\n[... text truncated for performance ...]\n\n")
        last_chars = min(last_part, remaining)
        
        truncated = (
            text[:first_part] + 
            "\n\n[... text truncated for performance ...]\n\n" +
            text[-last_chars:]
        )
    else:  # simple
        truncated = text[:max_length] + "\n[... text truncated for performance ...]"
    
    return truncated


def call_gemini_api_no_retry(prompt: str, model: str = "qwen2.5:3b", temperature: float = 0.2):
    """
    Wrapper around call_gemini_api that allows only ONE LLM call (no retries)
    This prevents the retry logic in extract_from_single_source from making multiple calls
    
    Extracts a stable identifier from the prompt (ignoring retry instructions) to track calls
    """
    import hashlib
    import re
    
    # Extract stable identifier from prompt (place name and source type)
    # This ignores retry instruction text that gets added
    place_match = re.search(r'about "([^"]+)"', prompt)
    source_match = re.search(r'from (Wikipedia|Google)', prompt)
    
    if place_match and source_match:
        place_name = place_match.group(1)
        source_type = source_match.group(1)
        # Create stable key that ignores retry instructions
        stable_key = f"{place_name}_{source_type}"
        call_id = hashlib.md5(stable_key.encode()).hexdigest()
    else:
        # Fallback: use first 200 chars of prompt (before retry instructions)
        prompt_key = prompt.split("RETRY INSTRUCTION")[0][:200] if "RETRY INSTRUCTION" in prompt else prompt[:200]
        call_id = hashlib.md5(prompt_key.encode()).hexdigest()
    
    # Check if we've already called for this place/source
    if call_id in _llm_call_tracker:
        # Already called - return error immediately to prevent retry
        raise Exception("LLM call already attempted for this place/source (no retries allowed)")
    
    # Mark as called BEFORE making the call (prevents retry even if call is in progress)
    _llm_call_tracker[call_id] = True
    
    # Make the actual LLM call (only once)
    try:
        result = original_call_gemini_api(prompt, model=model, temperature=temperature)
        return result
    except Exception as e:
        # On any error, raise immediately (no retry)
        # Keep in tracker so retry logic sees it as already called
        raise Exception(f"LLM call failed (no retry): {str(e)}")


def extract_from_single_source_with_truncation(place_name: str, destination_location: str, source_text: str, source_type: str):
    """
    Wrapper around extract_from_single_source that:
    1. Truncates long text to prevent Ollama timeouts
    2. Saves progress after each successful LLM extraction
    3. Limits to only ONE LLM call (no retries)
    This is used only in generate_large_kg.py to handle timeout issues and enable resume
    """
    # Truncate if text is too long
    if source_text and len(source_text) > MAX_SOURCE_TEXT_LENGTH:
        original_length = len(source_text)
        source_text = truncate_source_text(source_text, MAX_SOURCE_TEXT_LENGTH, TRUNCATION_METHOD)
        print(f"      ⚠️  Truncated {source_type} text from {original_length:,} to {len(source_text):,} chars to prevent timeout")
    
    # Monkey-patch call_gemini_api to prevent retries (only one call allowed)
    original_call_travel = travel.call_gemini_api
    original_call_main = getattr(main, 'call_gemini_api', None)
    
    travel.call_gemini_api = call_gemini_api_no_retry
    if hasattr(main, 'call_gemini_api'):
        main.call_gemini_api = call_gemini_api_no_retry
    
    try:
        # Call the original function from main.py (which will now use our no-retry wrapper)
        result = original_extract_from_single_source(place_name, destination_location, source_text, source_type)
        
        # Save progress after successful LLM extraction
        if result is not None and _current_city_context["city"]:
            city = _current_city_context["city"]
            import pandas as pd
            
            # Only save if we got a valid DataFrame with data
            if isinstance(result, pd.DataFrame) and len(result) > 0:
                # Save extracted data for this place
                save_place_extraction_data(city, place_name, result, source_type)
                
                # Update completed places list
                if place_name not in _current_city_context["completed_places"]:
                    _current_city_context["completed_places"].append(place_name)
                
                # Save place progress incrementally (for resume mid-city)
                save_place_progress(city, place_name, _current_city_context["completed_places"])
                
                # Save main progress after each successful LLM call
                if _current_city_context.get("save_progress_callback"):
                    try:
                        _current_city_context["save_progress_callback"]()
                        # Silent save - don't spam console, but progress is saved
                    except Exception:
                        pass  # Fail silently if callback fails
        
        return result
    
    except Exception as e:
        # Log error but don't save progress for failed extractions
        print(f"      ❌ LLM extraction failed (no retry): {e}")
        # Return None instead of raising to allow processing to continue
        import pandas as pd
        return pd.DataFrame(columns=['Node_1', 'Relation', 'Node_2', 'Node_1_Type', 'Node_2_Type', 'Attributes'])
    
    finally:
        # Restore original call_gemini_api
        travel.call_gemini_api = original_call_travel
        if original_call_main is not None:
            main.call_gemini_api = original_call_main


# List of US cities with diverse interests for each
CITIES_CONFIG = [
    {
        "city": "New York",
        "interests": ["museums", "historical sites", "parks", "landmarks", "food", "theaters", "art galleries"],
        "must_visit": ["Statue of Liberty", "Central Park", "Times Square", "Empire State Building"]
    },
    {
        "city": "Los Angeles",
        "interests": ["beaches", "museums", "entertainment", "food", "parks", "landmarks", "art"],
        "must_visit": ["Hollywood Sign", "Santa Monica Pier", "Griffith Observatory", "Venice Beach"]
    },
    {
        "city": "Chicago",
        "interests": ["museums", "architecture", "food", "parks", "landmarks", "art", "music"],
        "must_visit": ["Millennium Park", "Willis Tower", "Navy Pier", "Art Institute of Chicago"]
    },
    {
        "city": "San Francisco",
        "interests": ["landmarks", "museums", "parks", "food", "technology", "art", "historical sites"],
        "must_visit": ["Golden Gate Bridge", "Alcatraz Island", "Fisherman's Wharf", "Golden Gate Park"]
    },
    {
        "city": "Boston",
        "interests": ["historical sites", "museums", "universities", "food", "parks", "landmarks"],
        "must_visit": ["Freedom Trail", "Fenway Park", "Harvard University", "Boston Common"]
    },
    {
        "city": "Seattle",
        "interests": ["technology", "museums", "parks", "food", "coffee", "landmarks", "music"],
        "must_visit": ["Space Needle", "Pike Place Market", "Chihuly Garden and Glass", "Museum of Pop Culture"]
    },
    {
        "city": "Miami",
        "interests": ["beaches", "art", "food", "nightlife", "parks", "museums", "entertainment"],
        "must_visit": ["South Beach", "Art Deco Historic District", "Vizcaya Museum", "Wynwood Walls"]
    },
    {
        "city": "Washington DC",
        "interests": ["museums", "monuments", "historical sites", "government", "parks", "landmarks"],
        "must_visit": ["White House", "Lincoln Memorial", "Smithsonian Museums", "National Mall"]
    },
    {
        "city": "Las Vegas",
        "interests": ["entertainment", "casinos", "shows", "food", "landmarks", "museums"],
        "must_visit": ["Las Vegas Strip", "Bellagio Fountains", "Fremont Street", "Red Rock Canyon"]
    },
    {
        "city": "Philadelphia",
        "interests": ["historical sites", "museums", "food", "parks", "landmarks", "art"],
        "must_visit": ["Liberty Bell", "Independence Hall", "Philadelphia Museum of Art", "Reading Terminal Market"]
    },
    {
        "city": "Atlanta",
        "interests": ["museums", "parks", "food", "historical sites", "entertainment", "landmarks"],
        "must_visit": ["Centennial Olympic Park", "Georgia Aquarium", "World of Coca-Cola", "Martin Luther King Jr. National Historic Site"]
    },
    {
        "city": "Denver",
        "interests": ["outdoor activities", "museums", "parks", "food", "breweries", "landmarks"],
        "must_visit": ["Red Rocks Amphitheatre", "Denver Art Museum", "Rocky Mountain National Park", "16th Street Mall"]
    },
    {
        "city": "Portland",
        "interests": ["food", "parks", "breweries", "art", "museums", "outdoor activities"],
        "must_visit": ["Powell's City of Books", "International Rose Test Garden", "Portland Japanese Garden", "Pittock Mansion"]
    },
    {
        "city": "Austin",
        "interests": ["music", "food", "parks", "museums", "entertainment", "technology"],
        "must_visit": ["State Capitol", "Barton Springs Pool", "South by Southwest", "Lady Bird Lake"]
    },
    {
        "city": "Nashville",
        "interests": ["music", "food", "museums", "entertainment", "historical sites", "landmarks"],
        "must_visit": ["Grand Ole Opry", "Country Music Hall of Fame", "Ryman Auditorium", "Centennial Park"]
    }
]


def save_progress(completed_cities: List[str], current_city: Optional[str] = None, node_count: int = 0, edge_count: int = 0):
    """Save progress checkpoint to local file"""
    progress = {
        "completed_cities": completed_cities,
        "current_city": current_city,
        "node_count": node_count,
        "edge_count": edge_count,
        "last_updated": datetime.now().isoformat(),
        "timestamp": datetime.now().timestamp()
    }
    
    try:
        with open(PROGRESS_FILE, 'w') as f:
            json.dump(progress, f, indent=2)
    except Exception as e:
        print(f"⚠️  Error saving progress: {e}")


def load_progress() -> Dict:
    """Load progress checkpoint from local file"""
    if not PROGRESS_FILE.exists():
        return {
            "completed_cities": [],
            "current_city": None,
            "node_count": 0,
            "edge_count": 0
        }
    
    try:
        with open(PROGRESS_FILE, 'r') as f:
            progress = json.load(f)
            return progress
    except Exception as e:
        print(f"⚠️  Error loading progress: {e}")
        return {
            "completed_cities": [],
            "current_city": None,
            "node_count": 0,
            "edge_count": 0
        }


def save_place_extraction_data(city: str, place_name: str, extracted_df, source_type: str = "merged"):
    """Save extracted data for a single place after successful LLM call"""
    city_key = sanitize_key(city)
    place_key = sanitize_key(place_name)
    data_file = EXTRACTION_DATA_DIR / f"{city_key}" / f"{place_key}_{source_type}.json"
    
    # Create city directory if it doesn't exist
    data_file.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        import pandas as pd
        data = {
            "city": city,
            "place": place_name,
            "source_type": source_type,
            "extracted_at": datetime.now().isoformat(),
            "relationships": extracted_df.to_dict('records') if isinstance(extracted_df, pd.DataFrame) else extracted_df,
            "relationship_count": len(extracted_df) if hasattr(extracted_df, '__len__') else 0
        }
        
        with open(data_file, 'w') as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"      ⚠️  Error saving place extraction data: {e}")


def save_city_extraction_data(city: str, validation_results: List[Dict], stats: Dict):
    """Save extracted data for a city to local file (before committing to Neo4j)"""
    city_key = sanitize_key(city)
    data_file = EXTRACTION_DATA_DIR / f"{city_key}_data.json"
    
    data = {
        "city": city,
        "city_key": city_key,
        "validation_results": validation_results,
        "stats": stats,
        "saved_at": datetime.now().isoformat()
    }
    
    try:
        with open(data_file, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"   💾 Saved extraction data locally: {data_file.name}")
    except Exception as e:
        print(f"   ⚠️  Error saving extraction data: {e}")


def save_place_progress(city: str, place_name: str, completed_places: List[str]):
    """Save per-place progress for a city"""
    city_key = sanitize_key(city)
    progress_file = EXTRACTION_DATA_DIR / f"{city_key}_places_progress.json"
    
    try:
        data = {
            "city": city,
            "completed_places": completed_places,
            "last_updated": datetime.now().isoformat()
        }
        with open(progress_file, 'w') as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"      ⚠️  Error saving place progress: {e}")


def load_place_progress(city: str) -> List[str]:
    """Load per-place progress for a city"""
    city_key = sanitize_key(city)
    progress_file = EXTRACTION_DATA_DIR / f"{city_key}_places_progress.json"
    
    if not progress_file.exists():
        return []
    
    try:
        with open(progress_file, 'r') as f:
            data = json.load(f)
            return data.get("completed_places", [])
    except Exception as e:
        print(f"      ⚠️  Error loading place progress: {e}")
        return []


def is_city_completed(city: str, completed_cities: List[str]) -> bool:
    """Check if city is already completed"""
    return city in completed_cities


def should_resume() -> bool:
    """Check if we should resume from checkpoint"""
    if not PROGRESS_FILE.exists():
        return False
    
    progress = load_progress()
    completed = progress.get("completed_cities", [])
    
    # Resume if we have at least one completed city
    return len(completed) > 0


def generate_large_kg():
    """Generate knowledge graph for multiple cities automatically"""
    print("=" * 80)
    print("LARGE KNOWLEDGE GRAPH GENERATOR - MULTI-CITY US DATASET")
    print("=" * 80)
    print(f"📅 Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"🌍 Processing {len(CITIES_CONFIG)} US cities")
    print()
    print("⚙️  Configuration:")
    print(f"   - Focus: Knowledge Graph Generation ONLY (no travel plan generation)")
    print(f"   - Skip Validation: {SKIP_VALIDATION} (uses cached validation if available)")
    print(f"   - Use Cached Only: {USE_CACHED_ONLY} (skips new API calls if no cache)")
    print(f"   - Skip Enrichment: {SKIP_ENRICHMENT} (reduces LLM calls)")
    print("=" * 80)
    print()
    
    # Check for existing progress and resume
    progress = load_progress()
    completed_cities = progress.get("completed_cities", [])
    resume_mode = len(completed_cities) > 0
    
    if resume_mode:
        print(f"🔄 Resume Mode: Found {len(completed_cities)} previously completed cities")
        print(f"   Completed: {', '.join(completed_cities[:5])}{'...' if len(completed_cities) > 5 else ''}")
        print(f"   Will skip completed cities and resume processing")
        print(f"   Checkpoint file: {PROGRESS_FILE}\n")
    else:
        print("🆕 Starting fresh run")
        print(f"   Progress will be saved to: {PROGRESS_FILE}")
        print(f"   Extraction data will be saved to: {EXTRACTION_DATA_DIR}\n")
    
    # Initialize Neo4j connection
    G = None
    connection_retries = 3
    for attempt in range(connection_retries):
        try:
            G = Neo4jGraph()
            print("✅ Connected to Neo4j Aura")
            break
        except Exception as e:
            if attempt < connection_retries - 1:
                print(f"⚠️  Connection attempt {attempt + 1} failed: {e}")
                print(f"   Retrying in 5 seconds... ({attempt + 1}/{connection_retries})")
                import time
                time.sleep(5)
            else:
                print(f"❌ Error connecting to Neo4j after {connection_retries} attempts: {e}")
                print("\nPlease check your .env file has:")
                print("  - NEO4J_URI")
                print("  - NEO4J_USER")
                print("  - NEO4J_PASSWORD")
                print("\n💾 Progress has been saved. You can resume when connection is restored.")
                sys.exit(1)
    
    # Check initial state
    try:
        initial_nodes = G.number_of_nodes()
        initial_edges = G.number_of_edges()
        print(f"📊 Initial database state: {initial_nodes} nodes, {initial_edges} edges")
        print()
    except Exception as e:
        print(f"⚠️  Error checking database state: {e}")
        initial_nodes = 0
        initial_edges = 0
    
    # Process each city
    total_cities_processed = len(completed_cities)  # Count previously completed
    total_validation_results = []
    
    try:
        for idx, city_config in enumerate(CITIES_CONFIG, 1):
            city = city_config["city"]
            interests_list = city_config.get("interests", [])
            must_visit = city_config.get("must_visit", [])
            
            # Skip if city is already completed
            if is_city_completed(city, completed_cities):
                print(f"\n⏭️  Skipping {city} (already completed in previous run)")
                continue
            
            # Combine interests into a single string
            interests_str = ", ".join(interests_list) if interests_list else None
            
            print("\n" + "=" * 80)
            print(f"🏙️  Processing City {idx}/{len(CITIES_CONFIG)}: {city}")
            print("=" * 80)
            print(f"   Interests: {interests_str}")
            print(f"   Must-visit places: {', '.join(must_visit) if must_visit else 'None'}")
            print()
            
            # Save current progress (in case of error)
            save_progress(completed_cities, city, 
                         G.number_of_nodes() if G else 0, 
                         G.number_of_edges() if G else 0)
            
            # Get places data first - make multiple API calls with different interest categories
            print(f"📍 Step 1: Fetching places for {city}...")
            
            # Strategy: Make multiple API calls with different interest combinations to get more places
            all_places = []
            seen_place_names = set()
            
            # First, try to get cached data (if available)
            try:
                cached_places = get_or_fetch_places(G, city, interests=interests_str, force_refresh=False)
                for place in cached_places:
                    place_name = place.get('name', '')
                    if place_name and place_name not in seen_place_names:
                        all_places.append(place)
                        seen_place_names.add(place_name)
                print(f"   📦 Found {len(cached_places)} places from cache")
                
                # If USE_CACHED_ONLY flag is set and we have cached data, skip additional API calls
                if USE_CACHED_ONLY and len(cached_places) > 0:
                    print(f"   ⚡ USE_CACHED_ONLY enabled - skipping additional API calls to minimize LLM/external API usage")
                elif not USE_CACHED_ONLY:
                    # Make additional API calls with individual interest categories to get more places
                    # Group interests into logical categories for better coverage
                    interest_categories = []
                    if interests_list:
                        # Create smaller groups of 2-3 interests each for more diverse results
                        for i in range(0, len(interests_list), 2):
                            category = interests_list[i:i+2]
                            if category:
                                interest_categories.append(", ".join(category))
                    
                    # Also do a general search without interests
                    interest_categories.append(None)
                    
                    # Make API calls for each interest category
                    print(f"   🔍 Making {len(interest_categories)} additional searches for more places...")
                    for category_interests in interest_categories:
                        try:
                            if category_interests:
                                print(f"      Searching: {category_interests}")
                            else:
                                print(f"      Searching: general popular places")
                            
                            # Direct API call to get more places
                            category_places = get_maps_places(city, interests=category_interests)
                            
                            # Add unique places
                            for place in category_places:
                                place_name = place.get('name', '')
                                if place_name and place_name not in seen_place_names:
                                    all_places.append(place)
                                    seen_place_names.add(place_name)
                            
                            # Small delay to avoid rate limiting
                            import time
                            time.sleep(0.5)
                        except Exception as e:
                            print(f"      ⚠️  Error fetching places for category '{category_interests}': {e}")
                            continue
            except Exception as e:
                print(f"   ⚠️  Could not get cached places: {e}")
                if USE_CACHED_ONLY:
                    print(f"   ⚠️  USE_CACHED_ONLY enabled but no cache found - skipping this city")
                    continue
            
            places_data = all_places
            print(f"   ✅ Total unique places found: {len(places_data)}")
            
            # Store the combined places data in Neo4j cache
            if places_data:
                try:
                    import json
                    location_key = sanitize_key(city)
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
                    data_key = f"{location_key}_places_data"
                    G.execute_query(query, {
                        "key": location_key,
                        "name": city,
                        "data_key": data_key,
                        "places_data": json.dumps(places_data),
                        "timestamp": datetime.now().isoformat()
                    })
                except Exception as e:
                    print(f"   ⚠️  Could not cache places data: {e}")
            
            # Generate knowledge graph with validation
            print(f"\n📊 Step 2: Building knowledge graph for {city}...")
            if SKIP_VALIDATION:
                print(f"   ⚡ Skipping LLM validation (using cached validation if available)")
            if SKIP_ENRICHMENT:
                print(f"   ⚡ Skipping enrichment iterations to minimize LLM calls")
            
            # Set current city context for checkpoint saving after each LLM call
            _current_city_context["city"] = city
            _current_city_context["completed_places"] = load_place_progress(city)
            _current_city_context["completed_cities"] = completed_cities.copy()  # Copy current state
            
            # Create callback to save main progress after each LLM call
            def save_main_progress_after_llm():
                try:
                    save_progress(completed_cities, city,
                                 G.number_of_nodes() if G else 0,
                                 G.number_of_edges() if G else 0)
                except Exception as e:
                    pass  # Fail silently
            
            _current_city_context["save_progress_callback"] = save_main_progress_after_llm
            
            # Load any previously completed places for this city
            if _current_city_context["completed_places"]:
                print(f"   💾 Found {len(_current_city_context['completed_places'])} previously extracted places for {city}")
            
            # Monkey-patch extract_from_single_source to use truncation (prevents Ollama timeouts)
            original_extract = main.extract_from_single_source
            main.extract_from_single_source = extract_from_single_source_with_truncation
            
            city_validation_results = []
            city_stats = {}
            
            try:
                # Generate KG - wrap in try/except to save progress on errors
                try:
                    G, validation_results = generate_knowledge_graph_with_validation_cached(
                        G, 
                        city, 
                        must_visit_places=must_visit,
                        interests=interests_str,
                        max_enrichment_iterations=0 if SKIP_ENRICHMENT else 2
                    )
                    city_validation_results = validation_results if validation_results else []
                    
                    # Get current stats
                    try:
                        current_nodes = G.number_of_nodes()
                        current_edges = G.number_of_edges()
                        city_stats = {
                            "nodes": current_nodes,
                            "edges": current_edges,
                            "nodes_added": current_nodes - initial_nodes,
                            "edges_added": current_edges - initial_edges
                        }
                    except Exception as e:
                        print(f"   ⚠️  Error getting stats: {e}")
                        city_stats = {"nodes": 0, "edges": 0, "nodes_added": 0, "edges_added": 0}
                    
                    # Save extraction data locally BEFORE marking as complete
                    save_city_extraction_data(city, city_validation_results, city_stats)
                    
                except Exception as e:
                    print(f"\n❌ Error generating knowledge graph for {city}: {e}")
                    print(f"   💾 Progress saved - will resume from next city on restart")
                    
                    # Save progress with error state
                    save_progress(completed_cities, city, 
                                 G.number_of_nodes() if G else 0,
                                 G.number_of_edges() if G else 0)
                    
                    # Save partial extraction data if available
                    if city_validation_results:
                        save_city_extraction_data(city, city_validation_results, city_stats)
                    
                    # Continue to next city instead of crashing
                    continue
            
            finally:
                # Restore original function and clear context
                main.extract_from_single_source = original_extract
                _current_city_context["city"] = None
                _current_city_context["completed_places"] = []
                _current_city_context["save_progress_callback"] = None
            
            # Show validation stats for this city (only if validation was performed)
            if city_validation_results and len(city_validation_results) > 0 and not SKIP_VALIDATION:
                accepted = sum(1 for r in city_validation_results if r.get("valid", False))
                rejected = len(city_validation_results) - accepted
                print(f"\n   ✅ Validation Summary for {city}:")
                print(f"      Accepted: {accepted}/{len(city_validation_results)} ({accepted/len(city_validation_results)*100:.1f}%)")
                print(f"      Rejected: {rejected}/{len(city_validation_results)} ({rejected/len(city_validation_results)*100:.1f}%)")
            elif SKIP_VALIDATION:
                print(f"\n   ⚡ Validation skipped - using cached validation results only")
            
            # Accumulate validation results
            if city_validation_results:
                total_validation_results.extend(city_validation_results)
            
            # Show current graph statistics
            if city_stats:
                current_nodes = city_stats.get("nodes", 0)
                current_edges = city_stats.get("edges", 0)
                nodes_added = city_stats.get("nodes_added", 0)
                edges_added = city_stats.get("edges_added", 0)
                
                print(f"\n   📈 Current Graph Statistics:")
                print(f"      Total Nodes: {current_nodes} (+{nodes_added} from start)")
                print(f"      Total Edges: {current_edges} (+{edges_added} from start)")
            
            # Mark city as completed and save progress
            if city not in completed_cities:
                completed_cities.append(city)
            total_cities_processed += 1
            
            # Save progress after successful completion
            try:
                save_progress(completed_cities, None, 
                             G.number_of_nodes() if G else 0,
                             G.number_of_edges() if G else 0)
            except Exception as e:
                print(f"   ⚠️  Error saving progress: {e}")
            
            # Show progress
            print(f"\n   ✅ Completed {city} ({total_cities_processed}/{len(CITIES_CONFIG)} cities processed)")
            
            # Small delay to avoid rate limiting (optional)
            import time
            time.sleep(1)
        
        # Final statistics
        print("\n" + "=" * 80)
        print("📊 FINAL KNOWLEDGE GRAPH STATISTICS")
        print("=" * 80)
        
        final_nodes = G.number_of_nodes()
        final_edges = G.number_of_edges()
        nodes_added_total = final_nodes - initial_nodes
        edges_added_total = final_edges - initial_edges
        
        print(f"   Cities Processed: {total_cities_processed}/{len(CITIES_CONFIG)}")
        print(f"   Total Nodes: {final_nodes} (+{nodes_added_total} from start)")
        print(f"   Total Edges: {final_edges} (+{edges_added_total} from start)")
        
        # Overall validation stats (only if validation was performed)
        if total_validation_results and not SKIP_VALIDATION:
            total_accepted = sum(1 for r in total_validation_results if r.get("valid", False))
            total_rejected = len(total_validation_results) - total_accepted
            print(f"\n   Overall Validation Summary:")
            print(f"      Total Triples Validated: {len(total_validation_results)}")
            print(f"      Accepted: {total_accepted} ({total_accepted/len(total_validation_results)*100:.1f}%)")
            print(f"      Rejected: {total_rejected} ({total_rejected/len(total_validation_results)*100:.1f}%)")
        elif SKIP_VALIDATION:
            print(f"\n   ⚡ Validation was skipped - no validation statistics available")
        
        # Detailed graph statistics
        stats = get_graph_statistics(G)
        print(f"\n   Nodes by Type (top 15):")
        for node_type, count in list(stats['nodes_by_type'].items())[:15]:
            print(f"      {node_type}: {count}")
        
        print(f"\n   Relations by Type (top 15):")
        for rel_type, count in list(stats['edges_by_relation'].items())[:15]:
            print(f"      {rel_type}: {count}")
        
        # Find isolated nodes
        isolated_nodes = find_isolated_nodes(G)
        if isolated_nodes:
            print(f"\n   ⚠️  Found {len(isolated_nodes)} isolated nodes (not in clusters)")
        
        # Find Text type nodes
        text_nodes = find_text_type_nodes(G)
        if text_nodes:
            print(f"   ⚠️  Found {len(text_nodes)} nodes with type 'Text' (likely invalid descriptions)")
        
        # Most connected nodes
        if stats['most_connected_nodes']:
            print(f"\n   Most Connected Nodes (top 10):")
            for node in stats['most_connected_nodes'][:10]:
                print(f"      {node['name']} ({node['type']}): {node['degree']} connections")
        
        # Clear progress file on successful completion
        try:
            if PROGRESS_FILE.exists():
                PROGRESS_FILE.unlink()
                print(f"\n💾 Cleared checkpoint file (all cities completed)")
        except Exception as e:
            print(f"\n⚠️  Error clearing checkpoint file: {e}")
        
        print("\n" + "=" * 80)
        print(f"✅ Knowledge Graph Generation Completed!")
        print(f"📊 Focus: KG generation only - NO travel plan generation")
        print(f"📅 Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n❌ Error during processing: {e}")
        import traceback
        traceback.print_exc()
        
        # Save progress before exiting on error
        try:
            if 'completed_cities' in locals() and G is not None:
                save_progress(completed_cities, None,
                             G.number_of_nodes(),
                             G.number_of_edges())
                print(f"\n💾 Progress saved - {len(completed_cities)} cities completed")
        except Exception as save_error:
            print(f"\n⚠️  Error saving final progress: {save_error}")
    finally:
        # Close connection
        try:
            if G is not None:
                G.close()
                print("\n✅ Connection closed")
        except Exception as e:
            print(f"\n⚠️  Error closing connection: {e}")


if __name__ == "__main__":
    generate_large_kg()

