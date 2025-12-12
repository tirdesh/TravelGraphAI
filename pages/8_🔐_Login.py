import streamlit as st

# MUST be first Streamlit command
st.set_page_config(
    page_title="Travel Graph - Welcome",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Initialize session state for authentication
if 'authenticated' not in st.session_state:
    st.session_state.authenticated = False

# Hide default Streamlit UI
hide_st_style = """
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {visibility: hidden;}
.stDeployButton {display: none;}

.main .block-container {
    padding: 0 !important;
    max-width: 100% !important;
}

/* Remove gaps between elements */
[data-testid="stVerticalBlock"] > [style*="flex-direction: column;"] > [data-testid="stVerticalBlock"] {
    gap: 0;
}

/* Style form inputs */
.stTextInput > div > div > input {
    border-radius: 8px;
    border: 1px solid #d1d5db;
    padding: 12px 16px;
}

.stTextInput > div > div > input:focus {
    border-color: #3b82f6;
    box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

/* Style buttons */
.stButton > button {
    border-radius: 8px;
    font-weight: 500;
}

.stButton > button[kind="primary"] {
    background: #3b82f6;
    color: white;
    border: none;
}

.stButton > button[kind="primary"]:hover {
    background: #2563eb;
}
</style>
"""
st.markdown(hide_st_style, unsafe_allow_html=True)

# Header
st.markdown("# Travel Graph")
st.markdown("---")

# Main content - two column layout (info and login form)
left_col, right_col = st.columns([1.3, 1], gap="large")

# LEFT COLUMN - Product information and features
with left_col:
    st.markdown("""
    <div style='background: #f3f4f6; padding: 60px 40px; border-radius: 12px; min-height: 700px;'>
        <span style='background: #dbeafe; color: #1e40af; padding: 6px 14px; border-radius: 6px; font-size: 13px; font-weight: 500;'>
            AI-powered trip planning  <!-- Feature badge -->
        </span>
        <h1 style='font-size: 42px; font-weight: 700; color: #111827; margin-top: 24px; margin-bottom: 24px; line-height: 1.2;'>
            Travel Recommendation Assistant
        </h1>
        <p style='font-size: 16px; color: #6b7280; line-height: 1.7; margin-bottom: 32px;'>
            Chat with an assistant that understands flights, hotels, attractions, and your preferences through a powerful knowledge graph.
        </p>
        <div style='margin-bottom: 32px;'>
            <p style='font-size: 15px; color: #374151; margin-bottom: 12px;'>
                <span style='color: #3b82f6; font-weight: bold; font-size: 18px; margin-right: 8px;'>•</span>
                Personalize itineraries around your budget and travel style.
            </p>
            <p style='font-size: 15px; color: #374151; margin-bottom: 12px;'>
                <span style='color: #3b82f6; font-weight: bold; font-size: 18px; margin-right: 8px;'>•</span>
                Explore destinations visually through a connected graph.
            </p>
            <p style='font-size: 15px; color: #374151; margin-bottom: 12px;'>
                <span style='color: #3b82f6; font-weight: bold; font-size: 18px; margin-right: 8px;'>•</span>
                Inspect and refine the underlying Cypher queries.
            </p>
        </div>
        <div style='display: flex; gap: 10px; flex-wrap: wrap;'>
            <span style='padding: 8px 16px; background: white; border: 1px solid #e5e7eb; border-radius: 20px; font-size: 13px; color: #374151; font-weight: 500;'>
                Smart itineraries
            </span>
            <span style='padding: 8px 16px; background: white; border: 1px solid #e5e7eb; border-radius: 20px; font-size: 13px; color: #374151; font-weight: 500;'>
                Graph-based reasoning
            </span>
            <span style='padding: 8px 16px; background: white; border: 1px solid #e5e7eb; border-radius: 20px; font-size: 13px; color: #374151; font-weight: 500;'>
                Transparent recommendations
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)

# RIGHT COLUMN - Login Form
with right_col:
    # Create a container for the form with proper styling
    st.markdown("""
    <div style='background: white; padding: 40px; border-radius: 12px; box-shadow: 0 4px 24px rgba(0, 0, 0, 0.08);'>
        <h2 style='font-size: 28px; font-weight: 700; color: #111827; margin-bottom: 8px; margin-top: 0;'>
            Welcome back
        </h2>
        <p style='font-size: 14px; color: #6b7280; margin-bottom: 24px;'>
            Login to plan your next trip.
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Add small spacer
    st.markdown("<div style='height: 24px;'></div>", unsafe_allow_html=True)
    
    # Login form with container
    with st.container():
        with st.form("login_form", clear_on_submit=False):
            email = st.text_input("Email", placeholder="you@example.com", key="email")
            password = st.text_input("Password", type="password", placeholder="••••••••", key="pwd")
            
            col1, col2 = st.columns([1, 1])
            with col1:
                remember = st.checkbox("Remember me")
            with col2:
                st.markdown('<div style="text-align: right; padding-top: 8px;"><a href="#" style="color: #3b82f6; text-decoration: none; font-size: 14px;">Forgot password?</a></div>', unsafe_allow_html=True)
            
            login_btn = st.form_submit_button("Login", use_container_width=True, type="primary")
            
            if login_btn:
                if email and password:
                    # Authenticate against Snowflake
                    import sys
                    import os
                    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
                    from utils.auth_utils import authenticate_user
                    
                    with st.spinner("🔐 Authenticating..."):
                        result = authenticate_user(email, password)
                    
                    if result['success']:
                        # Set session state
                        st.session_state.authenticated = True
                        st.session_state.user = result['user']
                        
                        st.success(f"✅ Welcome back, {result['user']['full_name']}!")
                        st.balloons()
                        
                        # Redirect to dashboard
                        import time
                        time.sleep(0.5)
                        st.switch_page("pages/1_🏠_Dashboard.py")
                    else:
                        st.error(f"❌ {result['error']}")
                else:
                    st.warning("⚠️ Please enter email and password")
        
        # Create account button
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            if st.button("New here? Create an account", use_container_width=True):
                st.switch_page("pages/9_📝_Register.py")
