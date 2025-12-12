import streamlit as st
import sys
import os
import re

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from utils.auth_utils import register_user

# Page configuration
st.set_page_config(page_title="Create Account", layout="wide", initial_sidebar_state="collapsed")

# ---------- PAGE STYLE ----------
st.markdown("""
<style>
    /* Hide default elements */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    
    .main {
        background-color: #F5F6FA;
        font-family: system-ui, -apple-system, BlinkMacSystemFont, "SF Pro Text", Segoe UI, sans-serif;
    }

    .reg-root {
        max-width: 1150px;
        margin: 40px auto;
        padding: 0 20px;
        color: #111827;
    }

    .reg-title {
        font-size: 26px;
        font-weight: 700;
        margin-bottom: 4px;
    }

    .reg-subtitle {
        font-size: 14px;
        color: #6B7280;
        margin-bottom: 28px;
    }

    .reg-grid {
        display: grid;
        grid-template-columns: 1.8fr 1fr;
        column-gap: 60px;
        margin-top: 20px;
    }

    label {
        font-size: 14px !important;
        color: #374151 !important;
        font-weight: 500 !important;
        margin-bottom: 6px;
    }

    .block-container {
        padding-top: 20px;
    }

    .reg-section {
        margin-bottom: 24px;  /* Spacing between form sections */
    }

    .reg-hint {
        font-size: 12px;
        color: #9CA3AF;  /* Muted gray for hint text */
        margin-top: 4px;
    }

    .reg-button {
        display: inline-block;
        padding: 10px 22px;
        background: #2563EB;  /* Primary blue color */
        color: white;
        border-radius: 10px;
        font-size: 15px;
        font-weight: 500;
        border: none;
        cursor: pointer;
        margin-top: 10px;
    }

    .reg-login {
        margin-top: 25px;
        font-size: 13px;
        color: #6B7280;
    }

    .reg-login a {
        color: #2563EB;
        text-decoration: none;
        font-weight: 500;
    }

    /* Right column */
    .reg-right-title {
        font-size: 16px;
        font-weight: 600;
        margin-bottom: 12px;
        color: #111827;
    }

    .reg-right-list {
        font-size: 14px;
        color: #4B5563;
        line-height: 1.6;
        margin-left: 16px;
    }
</style>
""", unsafe_allow_html=True)

# ---------- TITLE ----------
st.markdown("""
<div class="reg-root">
    <div class="reg-title">Create your travel account</div>
    <div class="reg-subtitle">
        Tell us a bit about you and we'll personalize your recommendations from the first trip.
    </div>
""", unsafe_allow_html=True)

# ---------- GRID LAYOUT ----------
left, right = st.columns([1.5, 1])

with left:
    st.markdown("<div class='reg-section'></div>", unsafe_allow_html=True)

    with st.form("registration_form"):
        name = st.text_input("Name", placeholder="Alex Traveler")
        email = st.text_input("Email", placeholder="you@example.com")
        password = st.text_input("Password", type="password")
        confirm_password = st.text_input("Confirm password", type="password")

        country = st.selectbox("Country", ["Select your country", "United States", "India", "UK", "Canada", "Germany", "Australia"])

        interests = st.multiselect(
            "Interests",
            ["Museums", "Restaurants", "Parks", "History", "Art", "Food", "Nature", "Entertainment"]
        )

        st.markdown("<div class='reg-hint'>Pick a few interests so we can tailor your destination suggestions.</div>", unsafe_allow_html=True)

        # Submit button
        submitted = st.form_submit_button("Create account", type="primary", use_container_width=True)

        if submitted:
            # Validation
            if not name or not email or not password or not confirm_password:
                st.error("❌ Please fill in all required fields.")
            elif password != confirm_password:
                st.error("❌ Passwords do not match.")
            elif len(password) < 4:
                st.error("❌ Password must be at least 4 characters long.")
            elif not re.match(r"[^@]+@[^@]+\.[^@]+", email):
                st.error("❌ Please enter a valid email address.")
            elif country == "Select your country":
                st.error("❌ Please select your country.")
            else:
                # Register user in Snowflake
                with st.spinner("Creating your account..."):
                    result = register_user(
                        email=email,
                        password=password,
                        full_name=name,
                        country=country if country != "Select your country" else None,
                        interests=interests if interests else None
                    )
                
                if result['success']:
                    st.success(f"🎉 Account created successfully!")
                    st.info(f"Welcome aboard, **{name}**! Your travel profile is ready.")
                    st.balloons()
                    
                    # Redirect to login after 2 seconds
                    import time
                    time.sleep(1)
                    st.info("Redirecting to login page...")
                    time.sleep(1)
                    st.switch_page("pages/8_🔐_Login.py")
                else:
                    st.error(f"❌ {result['error']}")
    
    # Login link
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        if st.button("Already have an account? Login", use_container_width=True):
            st.switch_page("pages/8_🔐_Login.py")

with right:
    st.markdown("""
    <div class="reg-right-title">Why create an account?</div>
    <ul class="reg-right-list">
        <li>Save your preferences and recent chats across devices.</li>
        <li>Get smarter trip recommendations over time.</li>
        <li>Explore the knowledge graph behind your trips.</li>
    </ul>
    """, unsafe_allow_html=True)

st.markdown("</div>", unsafe_allow_html=True)
