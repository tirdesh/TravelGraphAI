import streamlit as st
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from utils.auth_utils import require_authentication, get_current_user, logout
from utils.settings_manager import apply_settings

# Require authentication
require_authentication()

# Apply global settings
apply_settings()

# Page config
st.set_page_config(
    page_title="Dashboard - Travel Recommender",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Get current user
user = get_current_user()
user_name = user.get('full_name', 'User') if user else 'User'
user_id = user.get('user_id') if user else None
user_interests = user.get('preferences', {}).get('interests', '').split(',') if user else []

# Function to get user statistics from Snowflake
@st.cache_data(ttl=60)
def get_user_stats(user_id):
    """
    Fetch user statistics from Snowflake.
    
    Args:
        user_id: Unique identifier for the user
        
    Returns:
        Dictionary containing trip and city statistics
    """
    if not user_id:
        return {'trips': 0, 'cities': 0}
    
    try:
        from src.connections import ConnectionManager
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            return {'trips': 0, 'cities': 0}
        
        cursor = conn.cursor()
        
        # Get trips count
        cursor.execute("""
            SELECT COUNT(*) as trip_count
            FROM USER_TRIPS
            WHERE user_id = %s
        """, (user_id,))
        trips_result = cursor.fetchone()
        trips_count = trips_result[0] if trips_result else 0
        
        # Get unique cities visited count
        cursor.execute("""
            SELECT COUNT(DISTINCT city) as city_count
            FROM USER_TRIPS
            WHERE user_id = %s AND city IS NOT NULL
        """, (user_id,))
        cities_result = cursor.fetchone()
        cities_count = cities_result[0] if cities_result else 0
        
        cursor.close()
        
        return {
            'trips': trips_count,
            'cities': cities_count
        }
    except Exception as e:
        st.error(f"Error fetching stats: {str(e)}")
        return {'trips': 0, 'cities': 0}

# Get user stats
user_stats = get_user_stats(user_id)

# Custom CSS
st.markdown("""
<style>
    /* Hide default elements */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    
    /* Main container */
    .main .block-container {
        padding-top: 2rem;
        max-width: 1200px;
    }
    
    /* Header */
    .dashboard-header {
        margin-bottom: 2rem;
    }
    
    .welcome-title {
        font-size: 36px;
        font-weight: 700;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }
    
    .welcome-subtitle {
        font-size: 16px;
        color: #6b7280;
    }
    
    /* Stats cards */
    .stats-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
        gap: 20px;
        margin-bottom: 2rem;
    }
    
    .stat-card {
        background: white;
        border: 1px solid #e5e7eb;
        border-radius: 16px;
        padding: 24px;
        transition: all 0.3s;
    }
    
    .stat-card:hover {
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
        transform: translateY(-4px);
    }
    
    .stat-icon {
        font-size: 32px;
        margin-bottom: 12px;
    }
    
    .stat-number {
        font-size: 32px;
        font-weight: 700;
        color: #1f2937;
        margin-bottom: 4px;
    }
    
    .stat-label {
        font-size: 14px;
        color: #6b7280;
        font-weight: 500;
    }
    
    /* Quick actions */
    .action-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 16px;
        padding: 32px;
        color: white;
        margin-bottom: 2rem;
    }
    
    .action-title {
        font-size: 24px;
        font-weight: 700;
        margin-bottom: 12px;
    }
    
    .action-subtitle {
        font-size: 14px;
        opacity: 0.9;
        margin-bottom: 20px;
    }
    
    /* Buttons */
    .stButton > button {
        border-radius: 8px;
        font-weight: 500;
        transition: all 0.2s;
    }
    
    /* Section headers */
    .section-header {
        font-size: 20px;
        font-weight: 600;
        color: #1f2937;
        margin-bottom: 16px;
        margin-top: 32px;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.markdown(f"""
<div class="dashboard-header">
    <div class="welcome-title">Welcome back, {user_name}! 👋</div>
    <div class="welcome-subtitle">Ready to plan your next adventure?</div>
</div>
""", unsafe_allow_html=True)

# Stats Cards
col1, col2 = st.columns(2)

with col1:
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-icon">🗺️</div>
        <div class="stat-number">{user_stats['trips']}</div>
        <div class="stat-label">Trips Planned</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-icon">🏙️</div>
        <div class="stat-number">{user_stats['cities']}</div>
        <div class="stat-label">Cities Explored</div>
    </div>
    """, unsafe_allow_html=True)

# Quick Actions
st.markdown("""
<div class="action-card">
    <div class="action-title">Start Planning Your Next Trip</div>
    <div class="action-subtitle">Use our AI-powered tools to discover and plan amazing destinations</div>
</div>
""", unsafe_allow_html=True)

# Quick action buttons
col1, col2, col3, col4 = st.columns(4)

with col1:
    if st.button("📅 Plan Trip", use_container_width=True, type="primary"):
        st.switch_page("pages/6_📅_Day_Trip_Planner.py")

with col2:
    if st.button("💬 AI Chat", use_container_width=True):
        st.switch_page("pages/2_💬_Travel_Assistant.py")

with col3:
    if st.button("🗺️ Explore Graph", use_container_width=True):
        st.switch_page("pages/3_💡_KG_Assistant.py")

with col4:
    if st.button("💬 Cypher chat", use_container_width=True):
        st.switch_page("pages/4_🤖_AI_Cypher_Chat.py")

# Recent Activity
with st.expander("📋 Recent Activity", expanded=False):
    # Fetch recent trips
    try:
        from src.connections import ConnectionManager
        conn = ConnectionManager.get_snowflake_connection()
        
        if conn and user_id:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT trip_id, city, trip_date, itinerary, created_at
                FROM USER_TRIPS
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT 5
            """, (user_id,))
            
            recent_trips = cursor.fetchall()
            cursor.close()
            
            if recent_trips:
                for trip in recent_trips:
                    trip_id, city, trip_date, itinerary_json, created_at = trip
                    
                    # Parse itinerary
                    import json
                    itinerary = json.loads(itinerary_json) if isinstance(itinerary_json, str) else itinerary_json
                    num_attractions = len(itinerary) if itinerary else 0
                    
                    # Format date
                    date_str = trip_date.strftime('%b %d, %Y') if hasattr(trip_date, 'strftime') else str(trip_date)
                    created_str = created_at.strftime('%b %d, %Y') if hasattr(created_at, 'strftime') else str(created_at)
                    
                    # Display trip card
                    col1, col2 = st.columns([4, 1])
                    
                    with col1:
                        st.markdown(f"""
                        <div style="background: #f9fafb; border-left: 4px solid #667eea; border-radius: 8px; padding: 16px; margin-bottom: 12px;">
                            <div style="font-size: 18px; font-weight: 600; color: #1f2937; margin-bottom: 4px;">
                                🗺️ {city}
                            </div>
                            <div style="font-size: 14px; color: #6b7280; margin-bottom: 8px;">
                                📅 {date_str} • {num_attractions} attractions • Saved on {created_str}
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                    
                    with col2:
                        if st.button("🗑️", key=f"delete_{trip_id}", help="Delete trip"):
                            # Delete trip
                            try:
                                delete_cursor = conn.cursor()
                                delete_cursor.execute("DELETE FROM USER_TRIPS WHERE trip_id = %s", (trip_id,))
                                conn.commit()
                                delete_cursor.close()
                                st.success("Trip deleted!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error deleting trip: {e}")
            else:
                st.info("📝 No recent activity yet. Start planning your first trip!")
        else:
            st.info("📝 No recent activity yet. Start planning your first trip!")
            
    except Exception as e:
        st.error(f"Error loading recent activity: {str(e)}")
        st.info("📝 No recent activity yet. Start planning your first trip!")


# Recommendations
st.markdown('<div class="section-header">Recommended for You</div>', unsafe_allow_html=True)

rec_col1, rec_col2, rec_col3 = st.columns(3)

with rec_col1:
    st.markdown("""
    <div class="stat-card">
        <div style="font-size: 48px; margin-bottom: 12px;">🏛️</div>
        <div style="font-size: 18px; font-weight: 600; color: #1f2937; margin-bottom: 8px;">Museums</div>
        <div style="font-size: 14px; color: #6b7280;">Explore cultural attractions</div>
    </div>
    """, unsafe_allow_html=True)

with rec_col2:
    st.markdown("""
    <div class="stat-card">
        <div style="font-size: 48px; margin-bottom: 12px;">🍽️</div>
        <div style="font-size: 18px; font-weight: 600; color: #1f2937; margin-bottom: 8px;">Restaurants</div>
        <div style="font-size: 14px; color: #6b7280;">Discover local cuisine</div>
    </div>
    """, unsafe_allow_html=True)

with rec_col3:
    st.markdown("""
    <div class="stat-card">
        <div style="font-size: 48px; margin-bottom: 12px;">🌳</div>
        <div style="font-size: 18px; font-weight: 600; color: #1f2937; margin-bottom: 8px;">Parks</div>
        <div style="font-size: 14px; color: #6b7280;">Enjoy outdoor spaces</div>
    </div>
    """, unsafe_allow_html=True)

# Sidebar - User Profile
with st.sidebar:
    st.markdown("### 👤 Profile")
    st.markdown(f"**{user_name}**")
    st.markdown(f"📧 {user.get('email', 'N/A')}")
    if user.get('country'):
        st.markdown(f"🌍 {user.get('country')}")
    
    st.markdown("---")
    
    st.markdown("### ⚙️ Quick Settings")
    if st.button("🔧 Global Settings", use_container_width=True):
        st.switch_page("pages/7_⚙️_Settings.py")
    
    st.markdown("---")
    
    if st.button("🚪 Logout", use_container_width=True, type="secondary"):
        logout()
