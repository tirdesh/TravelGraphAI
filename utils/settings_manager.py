"""
Global Settings Manager
Handles theme, font size, and accessibility settings across all pages
"""
import streamlit as st
from src.connections import ConnectionManager
import uuid

# Default settings
DEFAULT_SETTINGS = {
    'theme': 'light',  # Options: 'light', 'dark'
    'font_size': 'default',  # Options: 'small', 'default', 'large'
    'high_contrast': False,  # Accessibility option
    'reduce_motion': False  # Accessibility option
}


def init_settings():
    """
    Initialize settings in session state with defaults.
    Loads user preferences from Snowflake if user is authenticated.
    """
    if 'settings' not in st.session_state:
        st.session_state.settings = DEFAULT_SETTINGS.copy()
        
        # Load user settings from Snowflake if logged in
        user = st.session_state.get('user')
        if user and user.get('user_id'):
            load_user_settings(user['user_id'])


def load_user_settings(user_id):
    """Load user settings from Snowflake USER_PREFERENCES table"""
    try:
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            return
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT preference_key, preference_value
            FROM USER_PREFERENCES
            WHERE user_id = %s AND preference_key IN ('theme', 'font_size', 'high_contrast', 'reduce_motion')
        """, (user_id,))
        
        results = cursor.fetchall()
        for key, value in results:
            # Convert string values to appropriate types
            if key in ['high_contrast', 'reduce_motion']:
                st.session_state.settings[key] = value.lower() == 'true'
            else:
                st.session_state.settings[key] = value
        
        cursor.close()
    except Exception as e:
        print(f"Error loading settings: {e}")


def save_user_setting(user_id, key, value):
    """
    Save a single user setting to Snowflake USER_PREFERENCES table.
    
    Args:
        user_id: Unique user identifier
        key: Setting key (e.g., 'theme', 'font_size')
        value: Setting value (will be converted to string if boolean)
        
    Returns:
        bool: True if saved successfully, False otherwise
    """
    try:
        conn = ConnectionManager.get_snowflake_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        
        # Convert boolean to string
        if isinstance(value, bool):
            value = 'true' if value else 'false'
        
        # Upsert the preference
        preference_id = f"pref_{key}_{user_id[:8]}"
        cursor.execute("""
            MERGE INTO USER_PREFERENCES AS target
            USING (SELECT %s AS preference_id, %s AS user_id, %s AS preference_key, %s AS preference_value) AS source
            ON target.user_id = source.user_id AND target.preference_key = source.preference_key
            WHEN MATCHED THEN
                UPDATE SET preference_value = source.preference_value, updated_at = CURRENT_TIMESTAMP()
            WHEN NOT MATCHED THEN
                INSERT (preference_id, user_id, preference_key, preference_value)
                VALUES (source.preference_id, source.user_id, source.preference_key, source.preference_value)
        """, (preference_id, user_id, key, value))
        
        conn.commit()
        cursor.close()
        return True
    except Exception as e:
        print(f"Error saving setting: {e}")
        return False


def get_theme_css(theme='light'):
    """
    Return CSS for light or dark theme with minimal, muted colors.
    
    Args:
        theme: 'light' or 'dark' theme option
        
    Returns:
        str: CSS string for the selected theme
    """
    
    if theme == 'dark':
        return """
        /* Dark Theme - Enhanced Visibility with proper contrast ratios */
        :root {
            --bg-primary: #1a1d23;
            --bg-secondary: #23262d;
            --bg-tertiary: #2c2f38;
            --bg-card: #2a2d35;
            --text-primary: #e8eaed;
            --text-secondary: #b8bcc4;
            --text-muted: #8a8f98;
            --accent: #5b8fd9;
            --accent-hover: #4a7bc4;
            --border: #3f4249;
            --border-light: #35383f;
            --success: #5a9f7a;
            --warning: #c9a05f;
            --error: #c96b6b;
        }
        
        /* Base elements */
        body, .stApp {
            background-color: var(--bg-primary) !important;
            color: var(--text-primary) !important;
        }
        
        /* All text elements */
        .stMarkdown, .stText, p, span, div, label {
            color: var(--text-primary) !important;
        }
        
        h1, h2, h3, h4, h5, h6 {
            color: var(--text-primary) !important;
        }
        
        /* Cards and containers */
        [data-testid="stVerticalBlock"] > div {
            background-color: transparent !important;
        }
        
        /* Stat cards and metric containers */
        [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {
            color: var(--text-primary) !important;
        }
        
        /* Custom cards (Dashboard stats, etc) */
        .stat-card {
            background-color: var(--bg-card) !important;
            border-color: var(--border) !important;
            color: var(--text-primary) !important;
        }
        
        .stat-number {
            color: var(--text-primary) !important;
        }
        
        .stat-label {
            color: var(--text-secondary) !important;
        }
        
        /* Buttons */
        .stButton > button {
            background-color: var(--bg-tertiary) !important;
            color: var(--text-primary) !important;
            border: 1px solid var(--border) !important;
        }
        
        .stButton > button:hover {
            background-color: var(--accent) !important;
            color: white !important;
            border-color: var(--accent) !important;
        }
        
        .stButton > button[kind="primary"] {
            background-color: var(--accent) !important;
            color: white !important;
            border: none !important;
        }
        
        .stButton > button[kind="primary"]:hover {
            background-color: var(--accent-hover) !important;
        }
        
        /* Form inputs */
        .stTextInput > div > div > input,
        .stTextArea > div > div > textarea,
        .stSelectbox > div > div > select,
        .stMultiSelect > div > div {
            background-color: var(--bg-tertiary) !important;
            color: var(--text-primary) !important;
            border-color: var(--border) !important;
        }
        
        .stTextInput label, .stTextArea label, .stSelectbox label {
            color: var(--text-primary) !important;
        }
        
        /* Radio and checkbox */
        .stRadio label, .stCheckbox label {
            color: var(--text-primary) !important;
        }
        
        /* Sidebar */
        .stSidebar {
            background-color: var(--bg-secondary) !important;
        }
        
        .stSidebar [data-testid="stMarkdownContainer"],
        .stSidebar p, .stSidebar span, .stSidebar div {
            color: var(--text-primary) !important;
        }
        
        /* Header */
        [data-testid="stHeader"] {
            background-color: var(--bg-primary) !important;
        }
        
        /* Expander */
        .streamlit-expanderHeader {
            background-color: var(--bg-tertiary) !important;
            color: var(--text-primary) !important;
        }
        
        /* Tables */
        .stDataFrame, table {
            background-color: var(--bg-tertiary) !important;
            color: var(--text-primary) !important;
        }
        
        th {
            background-color: var(--bg-secondary) !important;
            color: var(--text-primary) !important;
        }
        
        td {
            color: var(--text-primary) !important;
        }
        
        /* Code blocks */
        code {
            background-color: var(--bg-tertiary) !important;
            color: var(--text-primary) !important;
        }
        
        /* Info/Warning/Error boxes */
        .stAlert {
            background-color: var(--bg-tertiary) !important;
            color: var(--text-primary) !important;
        }
        
        /* Tabs */
        .stTabs [data-baseweb="tab"] {
            color: var(--text-secondary) !important;
        }
        
        .stTabs [aria-selected="true"] {
            color: var(--accent) !important;
        }
        """
    else:
        return """
        /* Light Theme - Minimal & Muted */
        :root {
            --bg-primary: #fafbfc;
            --bg-secondary: #f4f5f7;
            --bg-tertiary: #ffffff;
            --bg-card: #ffffff;
            --text-primary: #2d3748;
            --text-secondary: #4a5568;
            --text-muted: #718096;
            --accent: #4a7bc4;
            --accent-hover: #3b6ba8;
            --border: #e2e8f0;
            --border-light: #edf2f7;
            --success: #48a868;
            --warning: #d69e2e;
            --error: #c53030;
        }
        
        body, .stApp {
            background-color: var(--bg-primary) !important;
            color: var(--text-primary) !important;
        }
        
        .stMarkdown, .stText, p, span, div {
            color: var(--text-primary) !important;
        }
        
        h1, h2, h3, h4, h5, h6 {
            color: var(--text-primary) !important;
        }
        
        .stButton > button {
            background-color: var(--bg-tertiary) !important;
            color: var(--text-primary) !important;
            border: 1px solid var(--border) !important;
        }
        
        .stButton > button:hover {
            background-color: var(--accent) !important;
            color: white !important;
            border-color: var(--accent) !important;
        }
        
        .stButton > button[kind="primary"] {
            background-color: var(--accent) !important;
            color: white !important;
        }
        
        .stButton > button[kind="primary"]:hover {
            background-color: var(--accent-hover) !important;
        }
        
        .stTextInput > div > div > input,
        .stTextArea > div > div > textarea,
        .stSelectbox > div > div > select {
            background-color: var(--bg-tertiary) !important;
            color: var(--text-primary) !important;
            border-color: var(--border) !important;
        }
        
        .stSidebar {
            background-color: var(--bg-secondary) !important;
        }
        
        .stSidebar [data-testid="stMarkdownContainer"] {
            color: var(--text-primary) !important;
        }
        
        [data-testid="stHeader"] {
            background-color: var(--bg-primary) !important;
        }
        """


def get_font_css(size='default'):
    """Return CSS for font sizing"""
    
    sizes = {
        'small': {
            'base': '14px',
            'h1': '1.75rem',
            'h2': '1.5rem',
            'h3': '1.25rem',
        },
        'default': {
            'base': '16px',
            'h1': '2rem',
            'h2': '1.75rem',
            'h3': '1.5rem',
        },
        'large': {
            'base': '18px',
            'h1': '2.25rem',
            'h2': '2rem',
            'h3': '1.75rem',
        }
    }
    
    config = sizes.get(size, sizes['default'])
    
    return f"""
    /* Font Size: {size} */
    html, body, .stApp {{
        font-size: {config['base']} !important;
    }}
    
    h1 {{
        font-size: {config['h1']} !important;
    }}
    
    h2 {{
        font-size: {config['h2']} !important;
    }}
    
    h3 {{
        font-size: {config['h3']} !important;
    }}
    
    .stButton > button {{
        font-size: {config['base']} !important;
    }}
    """


def get_accessibility_css(high_contrast=False, reduce_motion=False):
    """Return CSS for accessibility features"""
    
    css = ""
    
    if high_contrast:
        css += """
        /* High Contrast Mode */
        * {
            border-width: 2px !important;
        }
        
        .stButton > button {
            font-weight: 600 !important;
            border-width: 2px !important;
        }
        
        a {
            text-decoration: underline !important;
            font-weight: 500 !important;
        }
        """
    
    if reduce_motion:
        css += """
        /* Reduce Motion */
        *, *::before, *::after {
            animation-duration: 0.01ms !important;
            animation-iteration-count: 1 !important;
            transition-duration: 0.01ms !important;
            scroll-behavior: auto !important;
        }
        """
    
    return css


def apply_settings():
    """Apply all settings as CSS - call this on each page"""
    init_settings()
    
    settings = st.session_state.settings
    
    theme_css = get_theme_css(settings.get('theme', 'light'))
    font_css = get_font_css(settings.get('font_size', 'default'))
    accessibility_css = get_accessibility_css(
        settings.get('high_contrast', False),
        settings.get('reduce_motion', False)
    )
    
    st.markdown(f"""
    <style>
    {theme_css}
    {font_css}
    {accessibility_css}
    </style>
    """, unsafe_allow_html=True)
