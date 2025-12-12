import streamlit as st
import sys
import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from utils.auth_utils import require_authentication
from utils.settings_manager import apply_settings
from src.connections import ConnectionManager

# Require authentication
require_authentication()
apply_settings()

st.set_page_config(
    page_title="Travel Insights",
    page_icon="📊",
    layout="wide"
)

# Custom CSS for minimal modern UI styling
st.markdown("""
<style>
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 1400px;
    }
    
    [data-testid="stMetricValue"] {
        font-size: 2rem;
        font-weight: 700;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.title("📊 Travel Insights & Analytics")
st.markdown("Discover trends, popular destinations, and hidden gems")

# Get Neo4j driver for querying the knowledge graph
driver = ConnectionManager.get_neo4j_driver()

if not driver:
    st.error("❌ Could not connect to Neo4j database")
    st.stop()

# Helper function to execute Neo4j queries
def run_query(query):
    try:
        with driver.session() as session:
            result = session.run(query)
            return [dict(record) for record in result]
    except Exception as e:
        st.error(f"Query error: {str(e)}")
        return []

# --- CITY FILTER ---
col_filter1, col_filter2 = st.columns([1, 3])
with col_filter1:
    all_cities_query = "MATCH (c:City) RETURN DISTINCT c.name as city ORDER BY city"
    all_cities_data = run_query(all_cities_query)
    all_cities = ['All Cities'] + [c['city'] for c in all_cities_data if c['city']]
    
    selected_city = st.selectbox("� Filter by City", all_cities, key="city_filter")

st.markdown("---")

# --- OVERVIEW METRICS ---
col1, col2, col3, col4, col5 = st.columns(5)

# Queries based on filter
if selected_city == "All Cities":
    total_attractions = run_query("MATCH (a:Attraction) RETURN count(a) as count")
    total_restaurants = run_query("MATCH (r:Restaurant) RETURN count(r) as count")
    total_museums = run_query("MATCH (m:Museum) RETURN count(m) as count")
    
    # Simplified accessibility query
    accessible_data = run_query("""
        MATCH (a:Attraction)
        RETURN 
            sum(CASE WHEN a.wheelchair = 'yes' THEN 1 ELSE 0 END) * 100.0 / count(a) as percentage
    """)
else:
    total_attractions = run_query(f"MATCH (a:Attraction)-[:LOCATED_IN]->(c:City {{name: '{selected_city}'}}) RETURN count(a) as count")
    total_restaurants = run_query(f"MATCH (r:Restaurant)-[:LOCATED_IN]->(c:City {{name: '{selected_city}'}}) RETURN count(r) as count")
    total_museums = run_query(f"MATCH (m:Museum)-[:LOCATED_IN]->(c:City {{name: '{selected_city}'}}) RETURN count(m) as count")
    
    # Simplified accessibility query for specific city
    accessible_data = run_query(f"""
        MATCH (a:Attraction)-[:LOCATED_IN]->(c:City {{name: '{selected_city}'}})
        RETURN 
            sum(CASE WHEN a.wheelchair = 'yes' THEN 1 ELSE 0 END) * 100.0 / count(a) as percentage
    """)

total_count = total_attractions[0]['count'] if total_attractions else 0
restaurants_count = total_restaurants[0]['count'] if total_restaurants else 0
museums_count = total_museums[0]['count'] if total_museums else 0

total_cities = run_query("MATCH (c:City) RETURN count(c) as count")
cities_count = total_cities[0]['count'] if total_cities else 0

accessible_pct = accessible_data[0]['percentage'] if accessible_data and accessible_data[0]['percentage'] else 0

with col1:
    st.metric("Attractions", f"{total_count:,}")
with col2:
    st.metric("Cities", f"{cities_count:,}")
with col3:
    st.metric("Restaurants", f"{restaurants_count:,}")
with col4:
    st.metric("Museums", f"{museums_count:,}")
with col5:
    st.metric("♿ Accessible", f"{accessible_pct:.1f}%")

st.markdown("---")

# --- GEOGRAPHIC HEATMAP (Always show, but filter if city selected) ---
st.markdown("### 🗺️ Geographic Distribution")

if selected_city == "All Cities":
    map_query = """
    MATCH (c:City)<-[:LOCATED_IN]-(a:Attraction)
    WHERE c.latitude IS NOT NULL AND c.longitude IS NOT NULL
    RETURN c.name as city, c.latitude as lat, c.longitude as lon, count(a) as attractions
    ORDER BY attractions DESC
    """
else:
    # Show single city on map
    map_query = f"""
    MATCH (c:City {{name: '{selected_city}'}})<-[:LOCATED_IN]-(a:Attraction)
    WHERE c.latitude IS NOT NULL AND c.longitude IS NOT NULL
    RETURN c.name as city, c.latitude as lat, c.longitude as lon, count(a) as attractions
    """

map_data = run_query(map_query)

if map_data:
    df_map = pd.DataFrame(map_data)
    
    fig_map = px.scatter_map(
        df_map,
        lat='lat',
        lon='lon',
        size='attractions',
        color='attractions',
        hover_name='city',
        hover_data={'lat': False, 'lon': False, 'attractions': True},
        color_continuous_scale='Viridis',
        size_max=30,
        zoom=10 if selected_city != "All Cities" else 5,
        height=500
    )
    
    fig_map.update_layout(
        margin=dict(l=0, r=0, t=0, b=0),
        showlegend=False
    )
    
    st.plotly_chart(fig_map, width='stretch')
else:
    st.info("No geographic data available")

st.markdown("---")

# --- TWO COLUMN LAYOUT ---
col_left, col_right = st.columns([1, 1])

with col_left:
    st.markdown("### 🏙️ Top Destinations")
    
    if selected_city == "All Cities":
        popular_cities_query = """
        MATCH (a:Attraction)-[:LOCATED_IN]->(c:City)
        RETURN c.name as city, count(a) as attractions
        ORDER BY attractions DESC
        LIMIT 10
        """
    else:
        popular_cities_query = f"""
        MATCH (a:Attraction)-[:LOCATED_IN]->(c:City {{name: '{selected_city}'}})
        RETURN c.name as city, count(a) as attractions
        """
    
    popular_cities = run_query(popular_cities_query)
    
    if popular_cities:
        df_cities = pd.DataFrame(popular_cities)
        
        fig_cities = px.bar(
            df_cities,
            x='attractions',
            y='city',
            orientation='h',
            color='attractions',
            color_continuous_scale='Blues'
        )
        
        fig_cities.update_layout(
            showlegend=False,
            height=400,
            margin=dict(l=0, r=0, t=20, b=0),
            xaxis_title="Attractions",
            yaxis_title="",
            plot_bgcolor='rgba(0,0,0,0)'
        )
        
        st.plotly_chart(fig_cities, width='stretch')
    else:
        st.info("No data available")

with col_right:
    st.markdown("### 🎯 Categories")
    
    if selected_city == "All Cities":
        category_query = """
        MATCH (a:Attraction)
        WITH labels(a) as lbls
        UNWIND lbls as label
        WITH label WHERE label <> 'Attraction'
        RETURN label as category, count(*) as count
        ORDER BY count DESC
        LIMIT 10
        """
    else:
        category_query = f"""
        MATCH (a:Attraction)-[:LOCATED_IN]->(c:City {{name: '{selected_city}'}})
        WITH labels(a) as lbls
        UNWIND lbls as label
        WITH label WHERE label <> 'Attraction'
        RETURN label as category, count(*) as count
        ORDER BY count DESC
        LIMIT 10
        """
    
    categories = run_query(category_query)
    
    if categories:
        df_categories = pd.DataFrame(categories)
        
        fig_pie = px.pie(
            df_categories,
            values='count',
            names='category',
            hole=0.4,
            color_discrete_sequence=px.colors.qualitative.Set3
        )
        
        fig_pie.update_layout(
            height=400,
            margin=dict(l=0, r=0, t=20, b=0),
            showlegend=True
        )
        
        st.plotly_chart(fig_pie, width='stretch')
    else:
        st.info("No data available")

st.markdown("---")

# --- TOP ATTRACTIONS ---
st.markdown("### ⭐ Top Attractions")

tab1, tab2, tab3, tab4 = st.tabs(["🍽️ Restaurants", "🏛️ Museums", "🌳 Parks", "🏖️ Beaches"])

with tab1:
    query = f"""
    MATCH (r:Restaurant)-[:LOCATED_IN]->(c:City{'' if selected_city == 'All Cities' else f" {{name: '{selected_city}'}}"})
    WHERE r.name IS NOT NULL
    RETURN r.name as name, c.name as city, r.cuisine as cuisine, r.website as website
    ORDER BY r.name LIMIT 20
    """
    restaurants = run_query(query)
    if restaurants:
        st.dataframe(pd.DataFrame(restaurants), width='stretch', hide_index=True)
    else:
        st.info("No data")

with tab2:
    query = f"""
    MATCH (m:Museum)-[:LOCATED_IN]->(c:City{'' if selected_city == 'All Cities' else f" {{name: '{selected_city}'}}"})
    WHERE m.name IS NOT NULL
    RETURN m.name as name, c.name as city, m.openingHours as hours, m.website as website
    ORDER BY m.name LIMIT 20
    """
    museums = run_query(query)
    if museums:
        st.dataframe(pd.DataFrame(museums), width='stretch', hide_index=True)
    else:
        st.info("No data")

with tab3:
    query = f"""
    MATCH (p:Park)-[:LOCATED_IN]->(c:City{'' if selected_city == 'All Cities' else f" {{name: '{selected_city}'}}"})
    WHERE p.name IS NOT NULL
    RETURN p.name as name, c.name as city, p.wheelchair as accessible, p.openingHours as hours
    ORDER BY p.name LIMIT 20
    """
    parks = run_query(query)
    if parks:
        st.dataframe(pd.DataFrame(parks), width='stretch', hide_index=True)
    else:
        st.info("No data")

with tab4:
    query = f"""
    MATCH (b:Beach)-[:LOCATED_IN]->(c:City{'' if selected_city == 'All Cities' else f" {{name: '{selected_city}'}}"})
    WHERE b.name IS NOT NULL
    RETURN b.name as name, c.name as city, b.website as website
    ORDER BY b.name LIMIT 20
    """
    beaches = run_query(query)
    if beaches:
        st.dataframe(pd.DataFrame(beaches), width='stretch', hide_index=True)
    else:
        st.info("No data")

st.markdown("---")

# --- HIDDEN GEMS ---
st.markdown("### 💎 Hidden Gems")
st.caption("Well-documented attractions")

col_gems1, col_gems2 = st.columns(2)

with col_gems1:
    st.markdown("**🍽️ Restaurants**")
    query = f"""
    MATCH (r:Restaurant)-[:LOCATED_IN]->(c:City{'' if selected_city == 'All Cities' else f" {{name: '{selected_city}'}}"})
    WHERE r.website IS NOT NULL AND r.openingHours IS NOT NULL
    RETURN r.name as name, c.name as city, r.cuisine as cuisine
    ORDER BY rand() LIMIT 5
    """
    gems_r = run_query(query)
    if gems_r:
        for gem in gems_r:
            st.markdown(f"**{gem['name']}** - {gem['city']}")
            if gem.get('cuisine'):
                st.caption(f"Cuisine: {gem['cuisine']}")
    else:
        st.info("No data")

with col_gems2:
    st.markdown("**🏛️ Museums**")
    query = f"""
    MATCH (m:Museum)-[:LOCATED_IN]->(c:City{'' if selected_city == 'All Cities' else f" {{name: '{selected_city}'}}"})
    WHERE m.website IS NOT NULL AND m.openingHours IS NOT NULL
    RETURN m.name as name, c.name as city
    ORDER BY rand() LIMIT 5
    """
    gems_m = run_query(query)
    if gems_m:
        for gem in gems_m:
            st.markdown(f"**{gem['name']}** - {gem['city']}")
    else:
        st.info("No data")

st.markdown("---")

# --- SMART RECOMMENDATIONS ---
with st.expander("🎯 Smart Recommendations", expanded=False):
    st.caption("Personalized suggestions powered by AI and graph analytics")
    
    # Get current user
    current_user = None
    if 'user' in st.session_state and st.session_state.user:
        current_user = st.session_state.user.get('user_id', None)
    
    if current_user:
        # Distance calculation helper function
        def calculate_distance(lat1, lon1, lat2, lon2):
            """Calculate distance between two points using Haversine formula (in miles)"""
            from math import radians, sin, cos, sqrt, atan2
            
            if not all([lat1, lon1, lat2, lon2]):
                return None
            
            R = 3959  # Earth's radius in miles
            
            lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
            c = 2 * atan2(sqrt(a), sqrt(1-a))
            distance = R * c
            
            return round(distance, 1)
        
    
        
        # Time-based recommendation helper
        def get_time_badge(attraction_type):
            """Get time-of-day and seasonal badges for attraction type"""
            time_mapping = {
                'Restaurant': ('🌅 Morning/Evening', '🍂 Year-round'),
                'Museum': ('🌤️ Afternoon', '🍂 Year-round'),
                'Park': ('🌅 Morning', '🌸 Spring/Summer'),
                'Beach': ('☀️ Afternoon', '☀️ Summer'),
                'Historic': ('🌤️ Afternoon', '🍂 Year-round'),
                'Theatre': ('🌙 Evening', '🍂 Year-round'),
                'Shopping': ('🌤️ Afternoon', '🍂 Year-round')
            }
            return time_mapping.get(attraction_type, ('🌤️ Anytime', '🍂 Year-round'))
        
        # Filter by attraction type
        st.markdown("**Filter by Type:**")
        filter_col1, filter_col2 = st.columns([3, 1])
        with filter_col1:
            attraction_filter = st.selectbox(
                "Select attraction type",
                ["All Types", "Restaurant", "Museum", "Park", "Beach", "Historic", "Theatre", "Shopping"],
                label_visibility="collapsed"
            )
        
        # Create tabs for different recommendation types
        rec_tab1, rec_tab2, rec_tab3 = st.tabs([
            "📊 Based on Your Trips", 
            "🤖 AI-Powered", 
            "👥 Popular Among Similar Users"
        ])
        
        with rec_tab1:
            st.markdown("**Graph-Based Recommendations**")
            st.caption("Similar attractions based on your saved trips")
            
            # Get user's saved trips from Snowflake
            try:
                conn = ConnectionManager.get_snowflake_connection()
                if conn:
                    cursor = conn.cursor()
                    cursor.execute(f"""
                        SELECT DISTINCT city
                        FROM USER_TRIPS 
                        WHERE user_id = '{current_user}'
                        LIMIT 10
                    """)
                    user_trips = cursor.fetchall()
                    cursor.close()
                    
                    if user_trips:
                        # Extract cities user has visited
                        visited_cities = list(set([trip[0] for trip in user_trips if trip[0]]))
                    
                        # Find attractions in those cities using Neo4j
                        if visited_cities:
                            city_filter = ", ".join([f"'{c}'" for c in visited_cities[:3]])
                        
                            # Build type filter for Cypher query
                            type_filter_cypher = ""
                            if attraction_filter != "All Types":
                                type_filter_cypher = f"AND '{attraction_filter}' IN labels(a)"
                        
                            similar_query = f"""
                            MATCH (a:Attraction)-[:LOCATED_IN]->(c:City)
                            WHERE c.name IN [{city_filter}]
                            AND a.name IS NOT NULL
                            {type_filter_cypher}
                            RETURN DISTINCT a.name as name, c.name as city, 
                                   labels(a) as types, a.website as website,
                                   a.latitude as lat, a.longitude as lon,
                                   c.latitude as city_lat, c.longitude as city_lon
                            ORDER BY rand()
                            LIMIT 12
                            """
                        
                            recommendations = run_query(similar_query)
                        
                            if recommendations:
                                col_r1, col_r2 = st.columns(2)
                                for idx, rec in enumerate(recommendations):
                                    with col_r1 if idx % 2 == 0 else col_r2:
                                        # Get primary type (not 'Attraction')
                                        types = [t for t in rec['types'] if t != 'Attraction']
                                        type_emoji = {
                                            'Restaurant': '🍽️', 'Museum': '🏛️', 
                                            'Park': '🌳', 'Beach': '🏖️',
                                            'Historic': '🏰', 'Theatre': '🎭',
                                            'Shopping': '🛍️'
                                        }
                                        emoji = type_emoji.get(types[0] if types else 'Attraction', '📍')
                                        attraction_type = types[0] if types else 'Attraction'
                                    
                                        st.markdown(f"{emoji} **{rec['name']}**")
                                    
                                        # Build caption with type and distance
                                        caption_parts = [rec['city'], attraction_type]
                                    
                                        # Calculate distance if lat/long available
                                        if rec.get('lat') and rec.get('lon') and rec.get('city_lat') and rec.get('city_lon'):
                                            distance = calculate_distance(
                                                rec['city_lat'], rec['city_lon'],
                                                rec['lat'], rec['lon']
                                            )
                                            if distance is not None and distance > 0:
                                                caption_parts.append(f"{distance} mi from city center")
                                    
                                        st.caption(" • ".join(caption_parts))
                                    
                                        # Time-based badges
                                        time_badge, season_badge = get_time_badge(attraction_type)
                                        st.caption(f"{time_badge} • {season_badge}")
                                    
                                        # Create Google Maps link
                                        maps_query = f"{rec['name']}, {rec['city']}".replace(' ', '+')
                                        maps_link = f"https://www.google.com/maps/search/?api=1&query={maps_query}"
                                    
                                        link_parts = []
                                        if rec.get('website'):
                                            link_parts.append(f"[Website]({rec['website']})")
                                        link_parts.append(f"[View on Map]({maps_link})")
                                        st.caption(" • ".join(link_parts))
                            else:
                                if attraction_filter != "All Types":
                                    st.info(f"No {attraction_filter.lower()}s found. Try a different filter or save more trips!")
                                else:
                                    st.info("No similar attractions found. Save more trips to get recommendations!")
                        else:
                            st.info("Save some trips to get personalized recommendations!")
                    else:
                        st.info("💡 Save trips in the Day Trip Planner to get personalized recommendations!")
                else:
                    st.warning("Could not connect to database for recommendations")
            except Exception as e:
                st.error(f"Error loading recommendations: {str(e)}")
        
        with rec_tab2:
            st.markdown("**AI-Powered Semantic Recommendations**")
            st.caption("Attractions in cities you've visited")
            
            try:
                conn = ConnectionManager.get_snowflake_connection()
                if conn:
                    # Get user's most recent trip city
                    cursor = conn.cursor()
                    cursor.execute(f"""
                        SELECT city
                        FROM USER_TRIPS 
                        WHERE user_id = '{current_user}'
                        ORDER BY created_at DESC
                        LIMIT 1
                    """)
                    latest_trip = cursor.fetchone()
                
                    if latest_trip:
                        favorite_city = latest_trip[0]
                    
                        filter_msg = f" ({attraction_filter.lower()}s)" if attraction_filter != "All Types" else ""
                        st.info(f"🎯 Finding attractions{filter_msg} in: **{favorite_city}**")
                    
                        # Build type filter
                        type_filter_cypher = ""
                        if attraction_filter != "All Types":
                            type_filter_cypher = f"AND '{attraction_filter}' IN labels(a)"
                    
                        # Get attractions in that city from Neo4j
                        similar_query = f"""
                        MATCH (a:Attraction)-[:LOCATED_IN]->(c:City)
                        WHERE c.name = '{favorite_city}'
                        AND a.name IS NOT NULL
                        {type_filter_cypher}
                        RETURN a.name as name, c.name as city, 
                               labels(a) as types, a.website as website,
                               a.latitude as lat, a.longitude as lon,
                               c.latitude as city_lat, c.longitude as city_lon
                        ORDER BY rand()
                        LIMIT 8
                        """
                    
                        ai_recommendations = run_query(similar_query)
                    
                        if ai_recommendations:
                            for rec in ai_recommendations:
                                types = [t for t in rec['types'] if t != 'Attraction']
                                type_emoji = {
                                    'Restaurant': '🍽️', 'Museum': '🏛️', 
                                    'Park': '🌳', 'Beach': '🏖️',
                                    'Shopping': '🛍️', 'Historic': '🏰', 'Theatre': '🎭'
                                }
                                emoji = type_emoji.get(types[0] if types else 'Attraction', '📍')
                                attraction_type = types[0] if types else 'Attraction'
                            
                                st.markdown(f"{emoji} **{rec['name']}** - {rec['city']}")
                            
                                # Build caption with category and distance
                                caption_parts = []
                                if types:
                                    caption_parts.append(f"Category: {attraction_type}")
                            
                                # Calculate distance
                                if rec.get('lat') and rec.get('lon') and rec.get('city_lat') and rec.get('city_lon'):
                                    distance = calculate_distance(
                                        rec['city_lat'], rec['city_lon'],
                                        rec['lat'], rec['lon']
                                    )
                                    if distance is not None and distance > 0:
                                        caption_parts.append(f"{distance} mi from city center")
                            
                                if caption_parts:
                                    st.caption(" • ".join(caption_parts))
                            
                                # Time-based badges
                                time_badge, season_badge = get_time_badge(attraction_type)
                                st.caption(f"{time_badge} • {season_badge}")
                            
                                # Add Google Maps link
                                maps_query = f"{rec['name']}, {rec['city']}".replace(' ', '+')
                                maps_link = f"https://www.google.com/maps/search/?api=1&query={maps_query}"
                                st.caption(f"[View on Map]({maps_link})")
                        else:
                            if attraction_filter != "All Types":
                                st.info(f"No {attraction_filter.lower()}s found in {favorite_city}. Try a different filter!")
                            else:
                                st.info("No attractions found in this city")
                    else:
                        st.info("💡 Save a trip first to get AI-powered recommendations!")
                
                    cursor.close()
                else:
                    st.warning("AI recommendations require Snowflake connection")
            except Exception as e:
                st.error(f"Error loading AI recommendations: {str(e)}")
        
        with rec_tab3:
            st.markdown("**Collaborative Filtering**")
            st.caption("Popular among users with similar preferences")
            
            try:
                conn = ConnectionManager.get_snowflake_connection()
                if conn:
                    cursor = conn.cursor()
                
                    # Get user's visited cities
                    cursor.execute(f"""
                        SELECT DISTINCT city 
                        FROM USER_TRIPS 
                        WHERE user_id = '{current_user}'
                    """)
                    user_cities = [row[0] for row in cursor.fetchall()]
                
                    if user_cities:
                        # Find what attractions other users visited in same cities
                        # Parse the itinerary JSON to extract attraction names
                        city_list = ", ".join([f"'{c}'" for c in user_cities[:3]])
                    
                        # Build type filter for SQL
                        type_filter_sql = ""
                        if attraction_filter != "All Types":
                            type_filter_sql = f"AND attraction_type = '{attraction_filter}'"
                    
                        cursor.execute(f"""
                            WITH attractions_flattened AS (
                                SELECT 
                                    user_id,
                                    city,
                                    f.value:name::STRING as attraction_name,
                                    f.value:type::STRING as attraction_type
                                FROM USER_TRIPS,
                                LATERAL FLATTEN(input => itinerary) f
                                WHERE city IN ({city_list})
                                AND user_id != '{current_user}'
                            )
                            SELECT 
                                attraction_name,
                                attraction_type,
                                city,
                                COUNT(DISTINCT user_id) as user_count
                            FROM attractions_flattened
                            WHERE attraction_name IS NOT NULL
                            {type_filter_sql}
                            GROUP BY attraction_name, attraction_type, city
                            ORDER BY user_count DESC
                            LIMIT 10
                        """)
                    
                        popular_attractions = cursor.fetchall()
                    
                        if popular_attractions:
                            filter_msg = f" ({attraction_filter.lower()}s)" if attraction_filter != "All Types" else ""
                            st.markdown(f"**🔥 Popular attractions{filter_msg} among other travelers:**")
                        
                            col_p1, col_p2 = st.columns(2)
                            for idx, (name, attr_type, city, count) in enumerate(popular_attractions):
                                with col_p1 if idx % 2 == 0 else col_p2:
                                    # Get emoji based on type
                                    type_emoji = {
                                        'Restaurant': '🍽️', 
                                        'Museum': '🏛️', 
                                        'Park': '🌳', 
                                        'Beach': '🏖️',
                                        'Attraction': '📍',
                                        'Shopping': '🛍️',
                                        'Historic': '🏰',
                                        'Theatre': '🎭'
                                    }
                                    emoji = type_emoji.get(attr_type, '📍')
                                
                                    st.markdown(f"{emoji} **{name}**")
                                    st.caption(f"{city} • {attr_type} • {count} users visited")
                                
                                    # Time-based badges
                                    time_badge, season_badge = get_time_badge(attr_type)
                                    st.caption(f"{time_badge} • {season_badge}")
                                
                                    # Add Google Maps link
                                    maps_query = f"{name}, {city}".replace(' ', '+')
                                    maps_link = f"https://www.google.com/maps/search/?api=1&query={maps_query}"
                                    st.caption(f"[View on Map]({maps_link})")
                        else:
                            if attraction_filter != "All Types":
                                st.info(f"No {attraction_filter.lower()}s found. Try a different filter or check back as more users save trips!")
                            else:
                                st.info("Not enough data yet. Check back as more users save trips!")
                    else:
                        st.info("💡 Save trips to see what similar users recommend!")
                
                    cursor.close()
                else:
                    st.warning("Collaborative filtering requires Snowflake connection")
            except Exception as e:
                st.error(f"Error loading collaborative recommendations: {str(e)}")

    else:
        st.info("🔐 Log in to get personalized recommendations based on your trips!")

st.markdown("---")
st.caption("💡 Data refreshes on page reload • Powered by Neo4j")
