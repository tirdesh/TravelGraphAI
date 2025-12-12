import streamlit as st
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from utils.auth_utils import require_authentication, get_current_user, logout
from utils.settings_manager import init_settings, save_user_setting, apply_settings

# Require authentication
require_authentication()

# Initialize and apply user settings
apply_settings()

# Page config
st.set_page_config(
    page_title="Settings - Travel Recommender",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Get current authenticated user information
user = get_current_user()
user_id = user.get('user_id') if user else None
user_name = user.get('full_name', 'User') if user else 'User'
user_email = user.get('email', 'N/A') if user else 'N/A'

# Custom CSS for Settings page
st.markdown("""
<style>
    /* Hide Streamlit default elements */
    [data-testid="stDecoration"] {
        display: none;
    }
    
    .settings-header {
        margin-bottom: 2rem;
    }
    
    .settings-title {
        font-size: 2rem;
        font-weight: 700;
        margin-bottom: 0.5rem;
        color: var(--text-primary);
    }
    
    .settings-subtitle {
        font-size: 1rem;
        color: var(--text-secondary);
        opacity: 0.8;  /* Slightly transparent for visual hierarchy */
    }
    
    .setting-section {
        background: transparent;
        padding: 1.5rem 0;
        margin-bottom: 1.5rem;
        border-bottom: 1px solid var(--border);  /* Visual separator between sections */
    }
    
    .setting-section:last-child {
        border-bottom: none;
    }
    
    .section-title {
        font-size: 1.25rem;
        font-weight: 600;
        margin-bottom: 0.5rem;
        color: var(--text-primary);
    }
    
    .section-description {
        font-size: 0.9rem;
        color: var(--text-secondary);
        margin-bottom: 1rem;
    }
    
    .profile-card {
        display: flex;
        align-items: center;
        gap: 1rem;
        padding: 1.25rem;
        background: var(--bg-secondary);
        border-radius: 12px;
        margin-bottom: 1rem;
        border: 1px solid var(--border);
    }
    
    .profile-avatar {
        width: 60px;
        height: 60px;
        border-radius: 50%;
        background: linear-gradient(135deg, #5b8fd9, #4a7bc4);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.5rem;
        color: white;
        font-weight: 600;
    }
    
    .profile-info {
        flex: 1;
    }
    
    .profile-name {
        font-size: 1.1rem;
        font-weight: 600;
        margin-bottom: 0.25rem;
        color: var(--text-primary);
    }
    
    .profile-email {
        font-size: 0.9rem;
        opacity: 0.7;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.markdown('<div class="settings-header">', unsafe_allow_html=True)
st.markdown('<div class="settings-title">⚙️ Global Settings</div>', unsafe_allow_html=True)
st.markdown('<div class="settings-subtitle">Customize your experience across all pages</div>', unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)

# Layout: Two columns
col_left, col_right = st.columns([2, 1])

with col_left:
    # Appearance Section
    st.markdown('<div class="setting-section">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Appearance</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-description">Customize how the interface looks</div>', unsafe_allow_html=True)
    
    # Theme Mode
    st.markdown("**Theme Mode**")
    theme = st.radio(
        "Choose your theme",
        options=['light', 'dark'],
        format_func=lambda x: '☀️ Light' if x == 'light' else '🌙 Dark',
        horizontal=True,
        key='theme_radio',
        label_visibility="collapsed"
    )
    
    if theme != st.session_state.settings.get('theme'):
        st.session_state.settings['theme'] = theme
        if user_id:
            save_user_setting(user_id, 'theme', theme)
        st.rerun()
    
    st.markdown("---")
    
    # Font Size
    st.markdown("**Font Size**")
    font_size = st.radio(
        "Adjust text size",
        options=['small', 'default', 'large'],
        format_func=lambda x: {'small': 'Small', 'default': 'Default', 'large': 'Large'}[x],
        horizontal=True,
        key='font_radio',
        label_visibility="collapsed"
    )
    
    if font_size != st.session_state.settings.get('font_size'):
        st.session_state.settings['font_size'] = font_size
        if user_id:
            save_user_setting(user_id, 'font_size', font_size)
        st.rerun()
    
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Accessibility Section
    st.markdown('<div class="setting-section">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Accessibility</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-description">Make the interface more comfortable</div>', unsafe_allow_html=True)
    
    # High Contrast
    high_contrast = st.toggle(
        "🔆 High Contrast",
        value=st.session_state.settings.get('high_contrast', False),
        help="Increase contrast for better visibility",
        key='high_contrast_toggle'
    )
    
    if high_contrast != st.session_state.settings.get('high_contrast'):
        st.session_state.settings['high_contrast'] = high_contrast
        if user_id:
            save_user_setting(user_id, 'high_contrast', high_contrast)
        st.rerun()
    
    # Reduce Motion
    reduce_motion = st.toggle(
        "🎬 Reduce Motion",
        value=st.session_state.settings.get('reduce_motion', False),
        help="Minimize animations and transitions",
        key='reduce_motion_toggle'
    )
    
    if reduce_motion != st.session_state.settings.get('reduce_motion'):
        st.session_state.settings['reduce_motion'] = reduce_motion
        if user_id:
            save_user_setting(user_id, 'reduce_motion', reduce_motion)
        st.rerun()
    
    st.markdown('</div>', unsafe_allow_html=True)

with col_right:
    # Profile Preview
    st.markdown('<div class="setting-section">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Profile</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-description">Your account information</div>', unsafe_allow_html=True)
    
    # Profile card
    initials = ''.join([word[0].upper() for word in user_name.split()[:2]])
    st.markdown(f"""
    <div class="profile-card">
        <div class="profile-avatar">{initials}</div>
        <div class="profile-info">
            <div class="profile-name">{user_name}</div>
            <div class="profile-email">{user_email}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Session Section
    st.markdown('<div class="setting-section">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Session</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-description">Manage your login</div>', unsafe_allow_html=True)
    
    if st.button("🚪 Logout", type="primary", use_container_width=True):
        logout()
    
    st.markdown('</div>', unsafe_allow_html=True)

# Footer
st.markdown("---")
st.caption("💡 Settings are automatically saved and applied across all pages")
