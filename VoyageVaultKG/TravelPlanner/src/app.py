#!/usr/bin/env python3
"""
Travel Planner - Streamlit Web Application
Interactive web interface for the Travel Planner system
"""

import streamlit as st
import os
import sys
import json
import time
from datetime import datetime
from typing import List, Dict, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add parent directory and src directory to path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, current_dir)
sys.path.insert(0, parent_dir)

# Import from other modules
from neo4j_utils import Neo4jGraph
from travel import (
    sanitize_key, get_top_k_places, event_planner
)
from main import (
    get_or_fetch_places,
    generate_knowledge_graph_with_validation_cached,
    get_graph_statistics,
    find_isolated_nodes,
    find_text_type_nodes
)

# Page configuration
st.set_page_config(
    page_title="Travel Planner",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'graph' not in st.session_state:
    st.session_state.graph = None
if 'places_data' not in st.session_state:
    st.session_state.places_data = None
if 'recommended_places' not in st.session_state:
    st.session_state.recommended_places = []
if 'itinerary' not in st.session_state:
    st.session_state.itinerary = []
if 'graph_stats' not in st.session_state:
    st.session_state.graph_stats = None


def initialize_graph():
    """Initialize Neo4j graph connection"""
    if st.session_state.graph is None:
        try:
            st.session_state.graph = Neo4jGraph()
            return True
        except Exception as e:
            st.error(f"❌ Error connecting to Neo4j: {e}\n\nPlease check your .env file has:\n- NEO4J_URI\n- NEO4J_USER\n- NEO4J_PASSWORD")
            return False
    return True


def main():
    """Main Streamlit application"""
    
    # Header
    st.title("✈️ Travel Planner")
    st.markdown("### Plan your trip using Knowledge Graphs and AI")
    st.markdown("---")
    
    # Sidebar for inputs
    with st.sidebar:
        st.header("📍 Travel Preferences")
        
        # Destination input
        destination = st.text_input(
            "Destination",
            value="Boston",
            help="Enter the city or location you want to visit"
        )
        
        # Interests input
        interests = st.text_area(
            "Interests (Optional)",
            value="",
            help="Enter your interests (e.g., 'museums, historical sites, food, parks')",
            placeholder="museums, historical sites, food, parks"
        )
        
        # Must-visit places
        must_visit_input = st.text_area(
            "Must-Visit Places (Optional)",
            value="",
            help="Enter must-visit places or important landmarks (comma-separated)",
            placeholder="Charles River, Freedom Trail"
        )
        
        must_visit_places = []
        if must_visit_input:
            must_visit_places = [place.strip() for place in must_visit_input.split(',') if place.strip()]
        
        # Budget
        budget = st.text_input(
            "Budget (Optional)",
            value="moderate",
            help="Budget range (e.g., '$1000', 'moderate', 'luxury')",
            placeholder="moderate"
        )
        
        # Itinerary duration
        st.markdown("---")
        st.subheader("📆 Itinerary Duration")
        
        duration_type = st.radio(
            "Duration Type",
            ["Full Day(s)", "Half Day", "3 Hours"],
            help="Select the duration for your itinerary"
        )
        
        itinerary_duration_days = 1
        itinerary_time_of_day = None
        
        if duration_type == "Full Day(s)":
            num_days = st.number_input("Number of Days", min_value=1, max_value=10, value=1)
            itinerary_duration_days = float(num_days)
        elif duration_type == "Half Day":
            itinerary_duration_days = 0.5
            itinerary_time_of_day = st.selectbox(
                "Time of Day",
                ["morning", "afternoon", "evening", "night"],
                index=0
            )
        elif duration_type == "3 Hours":
            itinerary_duration_days = 0.125
            itinerary_time_of_day = st.selectbox(
                "Time of Day",
                ["morning", "afternoon", "evening", "night"],
                index=0
            )
        
        # Generate button
        st.markdown("---")
        generate_button = st.button("🚀 Generate Travel Plan", type="primary", use_container_width=True)
        
        # Clear button
        if st.button("🔄 Clear Results", use_container_width=True):
            st.session_state.recommended_places = []
            st.session_state.itinerary = []
            st.session_state.graph_stats = None
            st.rerun()
    
    # Main content area
    if not generate_button:
        # Show welcome message
        st.info("👈 **Get started by entering your travel preferences in the sidebar and clicking 'Generate Travel Plan'**")
        
        # Show connection status
        with st.expander("🔌 Connection Status", expanded=False):
            if initialize_graph():
                st.success("✅ Connected to Neo4j database")
                if st.session_state.graph:
                    try:
                        node_count = st.session_state.graph.number_of_nodes()
                        edge_count = st.session_state.graph.number_of_edges()
                        st.write(f"📊 Database contains: {node_count} nodes, {edge_count} edges")
                    except:
                        pass
            else:
                st.error("❌ Not connected to Neo4j")
    else:
        # Initialize graph if not already done
        if not initialize_graph():
            st.stop()
        
        G = st.session_state.graph
        
        # Progress tracking
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        try:
            # Step 1: Build knowledge graph
            status_text.info("📊 Step 1: Building Knowledge Graph...")
            progress_bar.progress(10)
            
            try:
                with st.spinner("Building knowledge graph with pre-validation..."):
                    G, validation_results = generate_knowledge_graph_with_validation_cached(
                        G, 
                        destination, 
                        must_visit_places=must_visit_places if must_visit_places else None,
                        interests=interests if interests else None
                    )
            except Exception as kg_error:
                progress_bar.empty()
                status_text.error(f"❌ Error building knowledge graph: {str(kg_error)}")
                st.error("This might be due to:\n- Neo4j connection issues\n- API key problems (Google Maps or Ollama)\n- Network connectivity issues")
                st.info("💡 **Tip:** Check that:\n1. Neo4j is running and credentials are correct\n2. Google Maps API key is set in .env\n3. Ollama is running locally (if using local LLM)")
                st.stop()
            
            progress_bar.progress(30)
            
            # Show validation stats
            if validation_results and len(validation_results) > 0:
                accepted = sum(1 for r in validation_results if r.get("valid", False))
                rejected = len(validation_results) - accepted
                total = len(validation_results)
                
                with st.expander(f"✅ Pre-Validation Summary ({total} triples)", expanded=False):
                    if total > 0:
                        accepted_pct = (accepted / total) * 100
                        rejected_pct = (rejected / total) * 100
                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric("Accepted", f"{accepted} ({accepted_pct:.1f}%)")
                        with col2:
                            st.metric("Rejected", f"{rejected} ({rejected_pct:.1f}%)")
            
            # Get graph statistics
            status_text.info("📈 Getting graph statistics...")
            progress_bar.progress(40)
            
            try:
                graph_stats = get_graph_statistics(G)
                st.session_state.graph_stats = graph_stats
            except Exception as stats_error:
                st.warning(f"⚠️ Could not retrieve graph statistics: {str(stats_error)}")
                graph_stats = {}
            
            # Display graph statistics
            if graph_stats:
                with st.expander("📊 Knowledge Graph Statistics", expanded=False):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.metric("Total Nodes", graph_stats.get('total_nodes', 0))
                        st.metric("Total Edges", graph_stats.get('total_edges', 0))
                    
                    with col2:
                        if graph_stats.get('nodes_by_type'):
                            st.write("**Nodes by Type (Top 5):**")
                            for node_type, count in list(graph_stats['nodes_by_type'].items())[:5]:
                                st.write(f"- {node_type}: {count}")
            
            # Step 2: Get places data
            status_text.info("🔍 Step 2: Fetching places...")
            progress_bar.progress(50)
            
            try:
                with st.spinner("Fetching places from Google Maps API..."):
                    places_data = get_or_fetch_places(G, destination, interests=interests if interests else None)
                    st.session_state.places_data = places_data
                    
                if not places_data or len(places_data) == 0:
                    st.warning("⚠️ No places found. This might be due to:\n- Invalid destination name\n- Google Maps API issues\n- Network connectivity")
                    places_data = []
            except Exception as places_error:
                progress_bar.empty()
                status_text.error(f"❌ Error fetching places: {str(places_error)}")
                st.error("This might be due to:\n- Invalid Google Maps API key\n- API quota exceeded\n- Network connectivity issues")
                st.info("💡 **Tip:** Check that your GMAPS_API_KEY is set correctly in .env file")
                st.stop()
            
            progress_bar.progress(60)
            
            if not places_data:
                st.warning("⚠️ No places data available. Cannot generate recommendations.")
                progress_bar.empty()
                status_text.empty()
                st.stop()
            
            # Step 3: Get recommendations
            status_text.info("🎯 Step 3: Getting recommended places...")
            progress_bar.progress(70)
            
            user_data = {
                "destination": destination,
                "description": interests if interests else "general travel interests",
                "budget": budget if budget else "moderate"
            }
            
            try:
                with st.spinner("Analyzing places using knowledge graph..."):
                    recommended_places, G = get_top_k_places(user_data, [destination], G, places_data=places_data)
            except Exception as rec_error:
                st.warning(f"⚠️ Error getting recommendations: {str(rec_error)}")
                st.info("💡 **Tip:** This might be due to LLM connection issues. Check that Ollama is running if using local LLM.")
                recommended_places = places_data[:5]  # Fallback to top places
            
            # Ensure must-visit places are included
            if must_visit_places:
                for place_name in must_visit_places:
                    found = False
                    for place in recommended_places:
                        if isinstance(place, dict):
                            if place.get('name', '').lower() == place_name.lower():
                                place['selected'] = True
                                place['must_visit'] = True
                                found = True
                                break
                    
                    if not found:
                        # Add must-visit place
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
                        
                        recommended_places.insert(0, must_visit_place)
            
            st.session_state.recommended_places = recommended_places if recommended_places else []
            progress_bar.progress(85)
            
            # Step 4: Create itinerary
            status_text.info("📅 Step 4: Creating itinerary...")
            progress_bar.progress(90)
            
            # Get selected places for itinerary
            selected_places_str = []
            for place in recommended_places:
                if isinstance(place, dict):
                    if place.get('selected', False):
                        place_name = place.get('name', '')
                        if place_name:
                            selected_places_str.append(place_name)
            
            if not selected_places_str and recommended_places:
                selected_places_str = [
                    p.get('name', str(p)) if isinstance(p, dict) else str(p)
                    for p in recommended_places[:5]
                    if (p.get('name') if isinstance(p, dict) else str(p))
                ]
            
            # Include opening hours in places data for event planning
            places_with_hours = []
            for place_name in selected_places_str:
                place_data = None
                for p in places_data:
                    if p.get('name') == place_name:
                        place_data = p
                        break
                
                opening_hours_text = None
                if place_data and place_data.get('opening_hours_text'):
                    opening_hours_text = place_data.get('opening_hours_text')
                    places_with_hours.append(f"{place_name} (Hours: {opening_hours_text})")
                elif place_data and place_data.get('open_now') is not None:
                    status = "Open" if place_data.get('open_now') else "Closed"
                    places_with_hours.append(f"{place_name} (Currently {status})")
                else:
                    places_with_hours.append(place_name)
            
            if selected_places_str:
                try:
                    with st.spinner("Creating event plan..."):
                        places_json = json.dumps(places_with_hours)
                        
                        additional_input = f"I'm traveling to {destination}. "
                        
                        itinerary = event_planner(
                            places_json,
                            additional_input,
                            itinerary_duration_days=itinerary_duration_days,
                            time_of_day=itinerary_time_of_day
                        )
                        
                        st.session_state.itinerary = itinerary if itinerary else []
                except Exception as itinerary_error:
                    st.warning(f"⚠️ Error creating itinerary: {str(itinerary_error)}")
                    st.info("💡 **Tip:** Check that Ollama is running if using local LLM.")
                    st.session_state.itinerary = []
            else:
                st.session_state.itinerary = []
            
            progress_bar.progress(100)
            status_text.success("✅ Travel plan generated successfully!")
            
            # Clear progress indicators after a brief delay
            time.sleep(1.5)
            progress_bar.empty()
            status_text.empty()
            
        except Exception as e:
            progress_bar.empty()
            status_text.error(f"❌ Unexpected error: {str(e)}")
            st.error("An unexpected error occurred. Please check the error details below and try again.")
            with st.expander("🔍 Error Details", expanded=False):
                st.exception(e)
            st.info("💡 **Tips:**\n1. Check that all services (Neo4j, Ollama) are running\n2. Verify API keys in .env file\n3. Check network connectivity")
            st.stop()
    
    # Display results
    display_results()


def display_results():
    """Display recommended places and itinerary"""
    
    # Recommended Places Section
    if st.session_state.recommended_places:
        st.header("✨ Recommended Places")
        
        # Export button
        col_export, col_map = st.columns([1, 1])
        with col_export:
            places_json = json.dumps(st.session_state.recommended_places, indent=2)
            st.download_button(
                label="📥 Export Places (JSON)",
                data=places_json,
                file_name=f"places_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json"
            )
        
        # Map visualization if coordinates available
        places_with_coords = []
        for place in st.session_state.recommended_places:
            if isinstance(place, dict):
                geometry = place.get('geometry', {})
                location = geometry.get('location', {}) if geometry else {}
                lat = location.get('lat')
                lng = location.get('lng')
                if lat and lng:
                    places_with_coords.append({
                        'name': place.get('name', 'Unknown'),
                        'lat': lat,
                        'lng': lng
                    })
        
        if places_with_coords:
            with col_map:
                if st.button("🗺️ Show Map"):
                    try:
                        import pandas as pd
                        df_map = pd.DataFrame(places_with_coords)
                        st.map(df_map)
                    except Exception as e:
                        st.warning(f"Could not display map: {str(e)}")
        
        st.markdown("---")
        
        places = st.session_state.recommended_places[:10]  # Show top 10
        
        for i, place in enumerate(places):
            place_name = place.get('name', 'Unknown') if isinstance(place, dict) else str(place)
            
            with st.expander(f"{i+1}. {place_name}" + (" ⭐ Must-Visit" if isinstance(place, dict) and place.get('must_visit') else ""), expanded=False):
                col1, col2 = st.columns([3, 1])
                
                with col1:
                    # Rating
                    if isinstance(place, dict) and place.get('rating'):
                        rating = place.get('rating', 0)
                        st.write(f"⭐ **Rating:** {rating}/5.0")
                    
                    # Address
                    if isinstance(place, dict) and place.get('formatted_address'):
                        st.write(f"📍 **Address:** {place.get('formatted_address')}")
                    
                    # Opening hours
                    if isinstance(place, dict):
                        hours_info = ""
                        if place.get('opening_hours_text'):
                            hours_info = f"🕐 **Hours:** {place.get('opening_hours_text')}"
                        elif place.get('open_now') is True:
                            hours_info = "🕐 **Status:** Currently Open"
                        elif place.get('open_now') is False:
                            hours_info = "🕐 **Status:** Currently Closed"
                        
                        if hours_info:
                            st.write(hours_info)
                        
                        # User ratings count
                        if place.get('user_ratings_total'):
                            st.write(f"👥 **Reviews:** {place.get('user_ratings_total')}")
                        
                        # Website
                        if place.get('website'):
                            st.write(f"🌐 **Website:** [{place.get('website')}]({place.get('website')})")
                    
                    # Summary
                    if isinstance(place, dict) and place.get('summary'):
                        st.write(f"📝 **Summary:** {place.get('summary')}")
                
                with col2:
                    # Status indicator
                    if isinstance(place, dict) and place.get('selected'):
                        st.success("✓ Selected")
                    else:
                        st.info("Available")
                    
                    if isinstance(place, dict) and place.get('must_visit'):
                        st.markdown("⭐ **Must-Visit**")
        
        if len(st.session_state.recommended_places) > 10:
            st.info(f"💡 Showing top 10 of {len(st.session_state.recommended_places)} recommended places")
    else:
        if st.session_state.get('graph'):
            st.info("💡 No places recommended yet. Click 'Generate Travel Plan' to get recommendations.")
    
    # Itinerary Section
    if st.session_state.itinerary:
        st.header("📅 Your Itinerary")
        
        # Export itinerary button
        itinerary_json = json.dumps(st.session_state.itinerary, indent=2)
        st.download_button(
            label="📥 Export Itinerary (JSON)",
            data=itinerary_json,
            file_name=f"itinerary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json"
        )
        
        # Text export
        itinerary_text = format_itinerary_text(st.session_state.itinerary)
        st.download_button(
            label="📄 Export Itinerary (Text)",
            data=itinerary_text,
            file_name=f"itinerary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain"
        )
        
        st.markdown("---")
        
        itinerary = st.session_state.itinerary
        
        for i, event in enumerate(itinerary):
            with st.container():
                event_name = event.get('name', f'Event {i+1}')
                timing = event.get('timing', 'Time TBD')
                details = event.get('details', '')
                famous_activity = event.get('Famous Activity', '')
                duration = event.get('total_duration', '')
                transport = event.get('recommended_transport', '')
                notes = event.get('additional_notes', '')
                
                with st.expander(f"{i+1}. {event_name} - {timing}", expanded=(i == 0)):
                    col1, col2 = st.columns([2, 1])
                    
                    with col1:
                        st.write(f"🕐 **Timing:** {timing}")
                        if details:
                            st.write(f"📝 **Details:** {details}")
                        if famous_activity:
                            st.write(f"⭐ **Famous Activity:** {famous_activity}")
                        if duration:
                            st.write(f"⏱️ **Duration:** {duration}")
                        if transport:
                            st.write(f"🚶 **Recommended Transport:** {transport}")
                    
                    with col2:
                        if duration:
                            st.metric("Visit Duration", duration)
                    
                    if notes:
                        st.info(f"💡 **Note:** {notes}")
                
                if i < len(itinerary) - 1:
                    st.markdown("↓")
    else:
        if st.session_state.get('graph'):
            st.info("💡 No itinerary generated yet. Generate recommendations first.")


def format_itinerary_text(itinerary: List[Dict]) -> str:
    """Format itinerary as plain text for export"""
    text = "=" * 80 + "\n"
    text += "TRAVEL ITINERARY\n"
    text += "=" * 80 + "\n\n"
    
    for i, event in enumerate(itinerary, 1):
        text += f"Event {i}: {event.get('name', 'Unknown')}\n"
        text += "-" * 80 + "\n"
        text += f"Timing: {event.get('timing', 'Time TBD')}\n"
        
        if event.get('details'):
            text += f"Details: {event.get('details')}\n"
        
        if event.get('Famous Activity'):
            text += f"Famous Activity: {event.get('Famous Activity')}\n"
        
        if event.get('total_duration'):
            text += f"Duration: {event.get('total_duration')}\n"
        
        if event.get('recommended_transport'):
            text += f"Transport: {event.get('recommended_transport')}\n"
        
        if event.get('additional_notes'):
            text += f"Notes: {event.get('additional_notes')}\n"
        
        text += "\n" + "=" * 80 + "\n\n"
    
    return text


if __name__ == "__main__":
    main()
