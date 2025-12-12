#!/usr/bin/env python3
"""
Day Trip Planner - Interactive Map-Based Itinerary Builder

This module provides an interactive interface for planning day trips
using the Knowledge Graph for intelligent attraction recommendations.
"""
import streamlit as st
import sys
import os
import plotly.graph_objects as go
from datetime import datetime, timedelta
import json
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from utils.auth_utils import require_authentication, get_current_user
from utils.settings_manager import apply_settings
from src.connections import ConnectionManager

# Require authentication
require_authentication()

# Apply global settings
apply_settings()

st.set_page_config(
    page_title="Day Trip Planner",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Get current user
user = get_current_user()
user_id = user.get('user_id') if user else None

# Initialize session state for itinerary management
if 'itinerary' not in st.session_state:
    st.session_state.itinerary = []
if 'selected_city' not in st.session_state:
    st.session_state.selected_city = None
if 'attraction_filters' not in st.session_state:
    st.session_state.attraction_filters = {
        'types': [],
        'wheelchair': False,
        'has_hours': False
    }

# Helper functions for data retrieval
@st.cache_data(ttl=300)
def get_cities():
    """Get all cities from knowledge graph with POI counts"""
    try:
        driver = ConnectionManager.get_neo4j_driver()
        if not driver:
            return []
        
        query = """
        MATCH (c:City)
        OPTIONAL MATCH (poi:Entity)-[:LOCATED_IN]->(c)
        WITH c, count(poi) as poi_count
        WHERE c.latitude IS NOT NULL AND c.longitude IS NOT NULL  /* Only cities with coordinates */
        RETURN c.name as name, 
               c.state as state,
               c.latitude as lat,
               c.longitude as lon,
               poi_count
        ORDER BY poi_count DESC
        LIMIT 100
        """
        
        with driver.session() as session:
            result = session.run(query)
            cities = []
            for record in result:
                cities.append({
                    'name': record['name'],
                    'state': record['state'],
                    'lat': record['lat'],
                    'lon': record['lon'],
                    'poi_count': record['poi_count']
                })
        
        driver.close()
        return cities
    except Exception as e:
        st.error(f"Error loading cities: {e}")
        return []


@st.cache_data(ttl=300)
def get_attractions_for_city(city_name, attraction_types=None, wheelchair=False, has_hours=False):
    """Get attractions for a specific city with filters"""
    try:
        driver = ConnectionManager.get_neo4j_driver()
        if not driver:
            return []
        
        # Build query with filters
        where_clauses = []
        if attraction_types and len(attraction_types) > 0:
            labels_condition = " OR ".join([f"'{t}' IN labels(poi)" for t in attraction_types])
            where_clauses.append(f"({labels_condition})")
        if wheelchair:
            where_clauses.append("poi.wheelchair = 'yes'")
        if has_hours:
            where_clauses.append("poi.openingHours IS NOT NULL")
        
        where_clause = " AND " + " AND ".join(where_clauses) if where_clauses else ""
        
        query = f"""
        MATCH (poi:Entity:Attraction)-[:LOCATED_IN]->(c:City {{name: $city_name}})
        WHERE poi.latitude IS NOT NULL 
          AND poi.longitude IS NOT NULL
          {where_clause}
        RETURN poi.name as name,
               labels(poi) as types,
               poi.latitude as lat,
               poi.longitude as lon,
               poi.openingHours as opening_hours,
               poi.addrStreet as address_street,
               poi.addrHousenumber as address_number,
               poi.website as website,
               poi.phone as phone,
               poi.wheelchair as wheelchair,
               poi.fee as fee
        LIMIT 100
        """
        
        with driver.session() as session:
            result = session.run(query, city_name=city_name)
            attractions = []
            for record in result:
                # Get primary type (skip Entity and Attraction)
                types = [t for t in record['types'] if t not in ['Entity', 'Attraction']]
                primary_type = types[0] if types else 'Attraction'
                
                attractions.append({
                    'name': record['name'],
                    'type': primary_type,
                    'lat': record['lat'],
                    'lon': record['lon'],
                    'opening_hours': record['opening_hours'],
                    'address': f"{record['address_number'] or ''} {record['address_street'] or ''}".strip(),
                    'website': record['website'],
                    'phone': record['phone'],
                    'wheelchair': record['wheelchair'] == 'yes',
                    'fee': record['fee']
                })
        
        driver.close()
        return attractions
    except Exception as e:
        st.error(f"Error loading attractions: {e}")
        return []


def save_trip_to_snowflake(user_id, city_name, itinerary):
    """Save trip to Snowflake USER_TRIPS table"""
    try:
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        
        # Create table if it doesn't exist
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS USER_TRIPS (
                trip_id VARCHAR(50) PRIMARY KEY,
                user_id VARCHAR(100) NOT NULL,
                city VARCHAR(100),
                trip_date DATE,
                itinerary VARIANT,
                created_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
            )
        """)
        
        # Generate trip ID
        trip_id = f"trip_{uuid.uuid4().hex[:12]}"
        
        # Convert itinerary to JSON string
        itinerary_json = json.dumps(itinerary)
        
        # Insert trip using PARSE_JSON for VARIANT column
        cursor.execute("""
            INSERT INTO USER_TRIPS (trip_id, user_id, city, trip_date, itinerary, created_at)
            SELECT %s, %s, %s, %s, PARSE_JSON(%s), CURRENT_TIMESTAMP()
        """, (trip_id, user_id, city_name, datetime.now().strftime('%Y-%m-%d'), itinerary_json))
        
        conn.commit()
        cursor.close()
        return True
    except Exception as e:
        st.error(f"Error saving trip: {e}")
        return False
        return False


def get_ai_trip_suggestions(city_name, user_interests, attractions):
    """Get AI-powered trip suggestions using Snowflake Cortex"""
    try:
        st.write(f"🔍 Debug: Starting AI suggestions for {city_name}")
        st.write(f"🔍 Debug: User interests: {user_interests}")
        st.write(f"🔍 Debug: Available attractions: {len(attractions)}")
        
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            st.error("Could not connect to Snowflake")
            return []
        
        st.write("✅ Debug: Connected to Snowflake")
        cursor = conn.cursor()
        
        # Build simpler attraction list (top 30)
        attraction_names = [a['name'] for a in attractions[:30]]
        attraction_list = "\\n".join([f"{i+1}. {name}" for i, name in enumerate(attraction_names)])
        
        # Simpler, more direct prompt
        interests_str = ', '.join([i.strip() for i in user_interests if i.strip()]) if user_interests else 'sightseeing'
        
        prompt = f"""Plan a day trip to {city_name} for someone interested in {interests_str}.

Available attractions:
{attraction_list}

Select 5-6 attractions from the list above for a perfect day trip.
List only the attraction names, one per line, no numbers or explanations.

Example:
Museum of Fine Arts
Boston Common
Legal Sea Foods"""

        st.write("🔍 Debug: Calling Cortex COMPLETE...")
        
        # Try mixtral-8x7b first (more widely available)
        try:
            cursor.execute("""
                SELECT SNOWFLAKE.CORTEX.COMPLETE(
                    'mixtral-8x7b',
                    %s
                ) as response
            """, (prompt,))
            
            st.write("✅ Debug: Cortex call successful")
            result = cursor.fetchone()
            
            if result and result[0]:
                ai_response = result[0]
                st.write(f"🔍 Debug: AI Response:\n{ai_response[:300]}...")
                
                # Parse response - extract attraction names with improved matching
                lines = ai_response.split('\n')
                matched = []
                
                st.write(f"🔍 Debug: Parsing {len(lines)} lines from AI response")
                
                for line in lines:
                    # Clean line - remove common prefixes and numbering
                    clean_line = line.strip()
                    # Remove numbering patterns: "1.", "1)", "- ", "* ", etc.
                    clean_line = clean_line.lstrip('-*•0123456789.)').strip()
                    
                    # Skip very short lines or common non-attraction text
                    if len(clean_line) < 3:
                        continue
                    if clean_line.lower() in ['example:', 'attractions:', 'itinerary:', 'day trip:']:
                        continue
                    
                    st.write(f"🔍 Checking line: '{clean_line}'")
                    
                    # Try to match to actual attractions with flexible matching
                    for attr in attractions:
                        attr_name = attr['name'].lower()
                        clean_lower = clean_line.lower()
                        
                        # Match if:
                        # 1. Exact match
                        # 2. AI response contains attraction name
                        # 3. Attraction name contains AI response (for partial names)
                        # 4. Significant word overlap
                        if (attr_name == clean_lower or 
                            attr_name in clean_lower or 
                            clean_lower in attr_name or
                            (len(clean_lower) > 5 and any(word in attr_name for word in clean_lower.split() if len(word) > 3))):
                            
                            if attr not in matched:
                                matched.append(attr)
                                st.write(f"✅ Matched: {attr['name']}")
                                break
                
                st.write(f"✅ Debug: Matched {len(matched)} attractions total")
                cursor.close()
                
                # Return at least 3 attractions, up to 6
                if len(matched) < 3:
                    st.warning(f"Only matched {len(matched)} attractions. Adding random suggestions...")
                    # Add random attractions to reach at least 3
                    for attr in attractions:
                        if attr not in matched:
                            matched.append(attr)
                            if len(matched) >= 6:
                                break
                
                return matched[:6]  # Max 6
                
        except Exception as model_error:
            st.error(f"❌ Model error: {str(model_error)}")
            import traceback
            st.code(traceback.format_exc())
            cursor.close()
            return []
            
    except Exception as e:
        st.error(f"❌ AI suggestion error: {str(e)}")
        import traceback
        st.code(traceback.format_exc())
        return []


def get_saved_trips(user_id):
    """Get all saved trips for a user from Snowflake"""
    try:
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            return []
        
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT trip_id, city, trip_date, itinerary, created_at
            FROM USER_TRIPS
            WHERE user_id = %s
            ORDER BY created_at DESC
        """, (user_id,))
        
        trips = []
        for row in cursor.fetchall():
            # Parse JSON itinerary
            itinerary_data = json.loads(row[3]) if isinstance(row[3], str) else row[3]
            
            trips.append({
                'trip_id': row[0],
                'city': row[1],
                'trip_date': row[2],
                'itinerary': itinerary_data,
                'created_at': row[4],
                'num_attractions': len(itinerary_data) if itinerary_data else 0
            })
        
        cursor.close()
        return trips
    except Exception as e:
        st.error(f"Error loading trips: {e}")
        return []


def delete_trip(trip_id):
    """Delete a saved trip from Snowflake"""
    try:
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        cursor.execute("DELETE FROM USER_TRIPS WHERE trip_id = %s", (trip_id,))
        conn.commit()
        cursor.close()
        return True
    except Exception as e:
        st.error(f"Error deleting trip: {e}")
        return False


def create_plotly_map(center_lat, center_lon, attractions, itinerary):
    """Create interactive Plotly map with attraction markers"""
    import plotly.graph_objects as go
    
    # Color mapping for attraction types
    type_colors = {
        'Museum': '#4285F4',  # Blue
        'Restaurant': '#EA4335',  # Red
        'Park': '#34A853',  # Green
        'Beach': '#87CEEB',  # Light Blue
        'Historic': '#9C27B0',  # Purple
        'Theatre': '#FF9800',  # Orange
        'Cafe': '#E91E63',  # Pink
        'FastFood': '#D32F2F',  # Dark Red
        'Bar': '#7B1FA2',  # Dark Purple
        'Hotel': '#757575',  # Gray
        'Shopping': '#FFC107'  # Amber
    }
    
    # Get itinerary names for highlighting
    itinerary_names = [item['name'] for item in itinerary]
    
    # Prepare data for plotting
    fig = go.Figure()
    
    # Group attractions by type for legend
    attraction_types = {}
    for attraction in attractions:
        attr_type = attraction['type']
        if attr_type not in attraction_types:
            attraction_types[attr_type] = []
        attraction_types[attr_type].append(attraction)
    
    # Add attraction markers grouped by type
    for attr_type, attrs in attraction_types.items():
        color = type_colors.get(attr_type, '#757575')
        
        for attraction in attrs:
            is_in_itinerary = attraction['name'] in itinerary_names
            
            # Create hover text
            hover_text = f"<b>{attraction['name']}</b><br>"
            hover_text += f"Type: {attraction['type']}<br>"
            if attraction.get('opening_hours'):
                hover_text += f"Hours: {attraction['opening_hours']}<br>"
            if attraction.get('address'):
                hover_text += f"Address: {attraction['address']}<br>"
            if attraction.get('wheelchair'):
                hover_text += "♿ Wheelchair Accessible<br>"
            
            fig.add_trace(go.Scattermap(
                lat=[attraction['lat']],
                lon=[attraction['lon']],
                mode='markers',
                marker=dict(
                    size=18 if is_in_itinerary else 12,
                    color=color,
                    opacity=1.0 if is_in_itinerary else 0.8,
                    symbol='star' if is_in_itinerary else 'circle'
                ),
                text=attraction['name'],
                hovertext=hover_text,
                hoverinfo='text',
                name=attr_type,
                legendgroup=attr_type,
                showlegend=(attraction == attrs[0])  # Show legend only for first of each type
            ))
    
    # Add route line if itinerary has multiple items
    if len(itinerary) > 1:
        route_lats = [item['lat'] for item in itinerary]
        route_lons = [item['lon'] for item in itinerary]
        
        fig.add_trace(go.Scattermap(
            lat=route_lats,
            lon=route_lons,
            mode='lines',
            line=dict(width=4, color='#34A853'),
            name='Your Route',
            showlegend=True,
            hoverinfo='skip'
        ))
    
    # Update layout with new map API
    fig.update_layout(
        map=dict(
            style='open-street-map',
            center=dict(lat=center_lat, lon=center_lon),
            zoom=13
        ),
        margin=dict(l=0, r=0, t=0, b=0),
        height=600,
        hovermode='closest',
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01,
            bgcolor="rgba(255, 255, 255, 0.9)",
            bordercolor="rgba(0, 0, 0, 0.2)",
            borderwidth=1
        )
    )
    
    return fig


# Page Header
st.title("🗺️ Day Trip Planner")
st.markdown("Build your perfect day trip with interactive maps and smart recommendations")

# Sidebar - City Selection
with st.sidebar:
    st.header("📍 Select City")
    
    cities = get_cities()
    if cities:
        city_options = [f"{c['name']}, {c['state']} ({c['poi_count']} places)" for c in cities]
        selected_idx = st.selectbox(
            "Choose a city",
            range(len(city_options)),
            format_func=lambda x: city_options[x],
            key='city_selector'
        )
        
        selected_city_data = cities[selected_idx]
        st.session_state.selected_city = selected_city_data
        
        st.caption(f"📊 {selected_city_data['poi_count']} attractions available")
    
    st.markdown("---")
    
    # Filters
    st.header("🔍 Filters")
    
    attraction_types = st.multiselect(
        "Attraction Types",
        ['Museum', 'Restaurant', 'Park', 'Beach', 'Historic', 'Theatre', 'Cafe', 'Bar'],
        default=st.session_state.attraction_filters['types']
    )
    st.session_state.attraction_filters['types'] = attraction_types
    
    wheelchair = st.checkbox(
        "♿ Wheelchair Accessible Only",
        value=st.session_state.attraction_filters['wheelchair']
    )
    st.session_state.attraction_filters['wheelchair'] = wheelchair
    
    has_hours = st.checkbox(
        "🕐 Has Opening Hours",
        value=st.session_state.attraction_filters['has_hours']
    )
    st.session_state.attraction_filters['has_hours'] = has_hours
    
    # Reset button at the end to avoid accidental clicks
    if st.button("🔄 Reset Filters", width='stretch'):
        st.session_state.attraction_filters = {
            'types': [],
            'wheelchair': False,
            'has_hours': False
        }
        st.rerun()
    
    st.markdown("---")
    
    # AI Suggestions
    st.header("🤖 AI Trip Planner")
    st.caption("Powered by Snowflake Cortex")
    
    if st.button("✨ Get AI Suggestions", width='stretch', type="primary"):
        if st.session_state.selected_city:
            # Get attractions first
            temp_attractions = get_attractions_for_city(
                st.session_state.selected_city['name'],
                attraction_types=st.session_state.attraction_filters['types'],
                wheelchair=st.session_state.attraction_filters['wheelchair'],
                has_hours=st.session_state.attraction_filters['has_hours']
            )
            
            if temp_attractions:
                with st.spinner("🤖 AI is planning your perfect day trip..."):
                    user_interests = user.get('preferences', {}).get('interests', '').split(',') if user else []
                    ai_suggestions = get_ai_trip_suggestions(
                        st.session_state.selected_city['name'],
                        user_interests,
                        temp_attractions
                    )
                    
                    if ai_suggestions:
                        st.session_state.itinerary = ai_suggestions
                        st.success(f"✅ Added {len(ai_suggestions)} AI-suggested attractions!")
                        st.balloons()
                        st.rerun()
                    else:
                        st.warning("AI couldn't generate suggestions. Try manual selection below.")
            else:
                st.info("No attractions found. Adjust filters and try again.")
        else:
            st.info("👈 Select a city first!")

# Main Content
if st.session_state.selected_city:
    city = st.session_state.selected_city
    
    # Get attractions with filters
    attractions = get_attractions_for_city(
        city['name'],
        attraction_types=st.session_state.attraction_filters['types'],
        wheelchair=st.session_state.attraction_filters['wheelchair'],
        has_hours=st.session_state.attraction_filters['has_hours']
    )
    
    # Two columns: Map and Itinerary
    col_map, col_itinerary = st.columns([2, 1])
    
    with col_map:
        st.subheader(f"🗺️ {city['name']}, {city['state']}")
        
        if attractions:
            # Create and display Plotly map
            map_fig = create_plotly_map(
                city['lat'],
                city['lon'],
                attractions,
                st.session_state.itinerary
            )
            
            st.plotly_chart(map_fig, width='stretch')
            
            st.caption(f"📍 Showing {len(attractions)} attractions • ⭐ Stars = In your itinerary")
        else:
            st.info("No attractions found with current filters. Try adjusting your filters.")
    
    with col_itinerary:
        st.subheader("📋 Your Itinerary")
        
        if st.session_state.itinerary:
            # Display itinerary items
            for idx, item in enumerate(st.session_state.itinerary, 1):
                with st.container():
                    col1, col2 = st.columns([4, 1])
                    
                    with col1:
                        st.markdown(f"**{idx}. {item['name']}**")
                        st.caption(f"{item['type']}")
                        if item.get('opening_hours'):
                            st.caption(f"🕐 {item['opening_hours']}")
                    
                    with col2:
                        if st.button("❌", key=f"remove_{idx}"):
                            st.session_state.itinerary.pop(idx - 1)
                            st.rerun()
                    
                    st.markdown("---")
            
            # Actions
            col1, col2, col3 = st.columns(3)
            
            with col1:
                if st.button("🗑️ Clear", width='stretch'):
                    st.session_state.itinerary = []
                    st.rerun()
            
            with col2:
                # Save trip to Snowflake
                if user_id and st.button("💾 Save", width='stretch', type="primary"):
                    if save_trip_to_snowflake(user_id, city['name'], st.session_state.itinerary):
                        st.success("✅ Trip saved!")
                        st.balloons()
                    else:
                        st.error("Failed to save trip")
            
            with col3:
                # Export itinerary
                itinerary_json = json.dumps({
                    'city': city['name'],
                    'date': datetime.now().strftime('%Y-%m-%d'),
                    'attractions': st.session_state.itinerary
                }, indent=2)
                
                st.download_button(
                    label="📥 Export",
                    data=itinerary_json,
                    file_name=f"trip_{city['name']}_{datetime.now().strftime('%Y%m%d')}.json",
                    mime="application/json",
                    use_container_width=True
                )
            
            # Assuming 'itinerary_df' is defined elsewhere or should be created here
            # For the purpose of fixing the syntax, we'll assume it's a placeholder
            # and add a minimal DataFrame creation if not present.
            import pandas as pd
            if st.session_state.itinerary:
                itinerary_df = pd.DataFrame(st.session_state.itinerary)
                # Select relevant columns for display
                if not itinerary_df.empty:
                    itinerary_df = itinerary_df[['name', 'type', 'opening_hours', 'address', 'wheelchair']]
                    itinerary_df.columns = ['Name', 'Type', 'Hours', 'Address', 'Accessible']
                else:
                    itinerary_df = pd.DataFrame(columns=['Name', 'Type', 'Hours', 'Address', 'Accessible'])

                st.dataframe(
                    itinerary_df,
                    width='stretch'
                )
        else:
            st.info("👈 Click on attractions below to add them to your itinerary")
    
    # Attraction List - Collapsible
    st.markdown("---")
    
    with st.expander(f"🎯 Available Attractions ({len(attractions)} total)", expanded=False):
        if attractions:
            # Display as cards
            cols = st.columns(3)
            for idx, attraction in enumerate(attractions):
                with cols[idx % 3]:
                    with st.container():
                        st.markdown(f"**{attraction['name']}**")
                        st.caption(f"🏷️ {attraction['type']}")
                        
                        if attraction.get('opening_hours'):
                            st.caption(f"🕐 {attraction['opening_hours']}")
                        
                        if attraction.get('address'):
                            st.caption(f"📍 {attraction['address']}")
                        
                        if attraction.get('wheelchair'):
                            st.caption("♿ Accessible")
                        
                        # Add to itinerary button
                        if attraction not in st.session_state.itinerary:
                            if st.button("➕ Add", key=f"add_{idx}", width='stretch'):
                                st.session_state.itinerary.append(attraction)
                                st.rerun()
                        else:
                            st.success("✓ In itinerary")
                        
                        st.markdown("---")
        else:
            st.info("No attractions available. Try different filters.")

else:
    st.info("👈 Select a city from the sidebar to start planning your trip!")

# Saved Trips Section
st.markdown("---")
st.markdown("---")
st.header("💾 My Saved Trips")

if user_id:
    saved_trips = get_saved_trips(user_id)
    
    if saved_trips:
        st.caption(f"You have {len(saved_trips)} saved trip(s)")
        
        # Display trips in a grid
        cols = st.columns(3)
        for idx, trip in enumerate(saved_trips):
            with cols[idx % 3]:
                with st.container():
                    st.markdown(f"### 🗺️ {trip['city']}")
                    st.caption(f"📅 {trip['trip_date']}")
                    st.caption(f"🎯 {trip['num_attractions']} attractions")
                    st.caption(f"💾 Saved: {trip['created_at'].strftime('%b %d, %Y') if hasattr(trip['created_at'], 'strftime') else trip['created_at']}")
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        if st.button("📂 Load", key=f"load_{trip['trip_id']}", width='stretch'):
                            # Load trip into current itinerary
                            st.session_state.itinerary = trip['itinerary']
                            st.session_state.selected_city = {
                                'name': trip['city'],
                                'state': 'MA',  # Default, ideally store this
                                'lat': 42.3601,  # Default Boston coords
                                'lon': -71.0589
                            }
                            st.success(f"✅ Loaded trip to {trip['city']}!")
                            st.rerun()
                    
                    with col2:
                        if st.button("🗑️ Delete", key=f"delete_{trip['trip_id']}", width='stretch'):
                            if delete_trip(trip['trip_id']):
                                st.success("✅ Trip deleted!")
                                st.rerun()
                            else:
                                st.error("Failed to delete trip")
                    
                    st.markdown("---")
    else:
        st.info("No saved trips yet. Create a trip and click 💾 Save to save it!")
else:
    st.warning("Please log in to view saved trips")
