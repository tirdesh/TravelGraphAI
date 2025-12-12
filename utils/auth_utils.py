"""
Authentication utilities for Travel Recommender application.
Provides functions to check authentication status, protect pages, and manage users in Snowflake.
"""
import streamlit as st
import bcrypt
import uuid
from datetime import datetime


def require_authentication():
    """
    Require authentication to access the current page.
    If user is not authenticated, redirect to landing page.
    
    Usage: Call this at the top of any protected page.
    """
    if not st.session_state.get('authenticated', False):
        st.error("🔒 Access Denied: Please login to access this page")
        st.info("Redirecting to login page...")
        
        # Show login button
        if st.button("Go to Login", type="primary"):
            st.switch_page("pages/8_🔐_Login.py")
        
        # Stop execution of the rest of the page
        st.stop()


def is_authenticated():
    """
    Check if user is currently authenticated.
    
    Returns:
        bool: True if authenticated, False otherwise
    """
    return st.session_state.get('authenticated', False)


def get_current_user():
    """
    Get current authenticated user information.
    
    Returns:
        dict or None: User information if authenticated, None otherwise
    """
    if is_authenticated():
        return st.session_state.get('user')
    return None


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt.
    
    Args:
        password: Plain text password
        
    Returns:
        str: Hashed password
    """
    # Use 12 rounds for bcrypt hashing (balance between security and performance)
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def verify_password(password: str, hashed: str) -> bool:
    """
    Verify a password against a hash.
    
    Args:
        password: Plain text password
        hashed: Hashed password from database
        
    Returns:
        bool: True if password matches, False otherwise
    """
    try:
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    except Exception:
        # Return False on any verification error
        return False


def authenticate_user(email: str, password: str) -> dict:
    """
    Authenticate a user against Snowflake database.
    
    Args:
        email: User email
        password: Plain text password
        
    Returns:
        dict: {'success': bool, 'user': dict or None, 'error': str or None}
    """
    try:
        from src.connections import ConnectionManager
        
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            return {'success': False, 'user': None, 'error': 'Database connection failed'}
        
        cursor = conn.cursor()
        
        # Query user by email
        query = """
        SELECT user_id, email, password_hash, full_name, country, is_active
        FROM USERS
        WHERE email = %s
        """
        cursor.execute(query, (email,))
        result = cursor.fetchone()
        
        if not result:
            cursor.close()
            return {'success': False, 'user': None, 'error': 'Invalid email or password'}
        
        user_id, db_email, password_hash, full_name, country, is_active = result
        
        # Check if account is active
        if not is_active:
            cursor.close()
            return {'success': False, 'user': None, 'error': 'Account is disabled'}
        
        # Verify password
        if not verify_password(password, password_hash):
            cursor.close()
            return {'success': False, 'user': None, 'error': 'Invalid email or password'}
        
        # Update last login
        update_query = """
        UPDATE USERS
        SET last_login = CURRENT_TIMESTAMP()
        WHERE user_id = %s
        """
        cursor.execute(update_query, (user_id,))
        conn.commit()
        
        # Get user preferences
        pref_query = """
        SELECT preference_key, preference_value
        FROM USER_PREFERENCES
        WHERE user_id = %s
        """
        cursor.execute(pref_query, (user_id,))
        preferences = {row[0]: row[1] for row in cursor.fetchall()}
        
        cursor.close()
        
        # Return user data
        user_data = {
            'user_id': user_id,
            'email': db_email,
            'full_name': full_name,
            'country': country,
            'preferences': preferences
        }
        
        return {'success': True, 'user': user_data, 'error': None}
        
    except Exception as e:
        return {'success': False, 'user': None, 'error': f'Authentication error: {str(e)}'}


def register_user(email: str, password: str, full_name: str, country: str = None, interests: list = None) -> dict:
    """
    Register a new user in Snowflake database.
    
    Args:
        email: User email
        password: Plain text password
        full_name: User's full name
        country: User's country (optional)
        interests: List of user interests (optional)
        
    Returns:
        dict: {'success': bool, 'user_id': str or None, 'error': str or None}
    """
    try:
        from src.connections import ConnectionManager
        
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            return {'success': False, 'user_id': None, 'error': 'Database connection failed'}
        
        cursor = conn.cursor()
        
        # Check if email already exists to prevent duplicates
        check_query = "SELECT email FROM USERS WHERE email = %s"
        cursor.execute(check_query, (email,))
        if cursor.fetchone():
            cursor.close()
            return {'success': False, 'user_id': None, 'error': 'Email already registered'}
        
        # Generate user ID
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        
        # Hash password
        password_hash = hash_password(password)
        
        # Insert new user into database
        insert_query = """
        INSERT INTO USERS (user_id, email, password_hash, full_name, country, is_active)
        VALUES (%s, %s, %s, %s, %s, TRUE)
        """
        cursor.execute(insert_query, (user_id, email, password_hash, full_name, country))
        
        # Insert interests as preferences
        if interests:
            interests_str = ','.join(interests)
            pref_id = f"pref_{uuid.uuid4().hex[:12]}"
            pref_query = """
            INSERT INTO USER_PREFERENCES (preference_id, user_id, preference_key, preference_value)
            VALUES (%s, %s, 'interests', %s)
            """
            cursor.execute(pref_query, (pref_id, user_id, interests_str))
        
        conn.commit()
        cursor.close()
        
        return {'success': True, 'user_id': user_id, 'error': None}
        
    except Exception as e:
        return {'success': False, 'user_id': None, 'error': f'Registration error: {str(e)}'}


def logout():
    """
    Logout the current user and clear session state.
    """
    # Clear authentication state
    st.session_state.authenticated = False
    st.session_state.user = None
    
    # Clear user-specific session data
    if 'messages' in st.session_state:
        st.session_state.messages = []
    if 'chat_history' in st.session_state:
        st.session_state.chat_history = []
    if 'trip_plan' in st.session_state:
        st.session_state.trip_plan = {}
    
    st.success("✅ Logged out successfully")
    st.info("Redirecting to login page...")
    st.switch_page("pages/8_🔐_Login.py")


def render_logout_sidebar():
    """
    Render a consistent logout button in the sidebar for all protected pages.
    Call this in the sidebar section of any protected page.
    """
    user = get_current_user()
    if user:
        with st.sidebar:
            st.markdown("---")
            st.markdown("### 👤 User")
            st.markdown(f"**{user.get('full_name', 'User')}**")
            st.markdown(f"📧 {user.get('email', 'N/A')}")
            st.markdown("---")
            if st.button("🚪 Logout", use_container_width=True, type="secondary", key="logout_btn"):
                logout()


def init_session_state():
    """
    Initialize authentication-related session state variables.
    Call this at the start of app.py or any entry point.
    """
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'user' not in st.session_state:
        st.session_state.user = None
