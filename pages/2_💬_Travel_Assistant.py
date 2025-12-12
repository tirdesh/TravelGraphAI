import streamlit as st
import sys
import os
from src.graph_rag import query_graph_rag
import warnings

# Suppress Pydantic V1 deprecation warnings
warnings.filterwarnings('ignore', message=".*Pydantic V1.*")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from utils.auth_utils import require_authentication
from utils.settings_manager import apply_settings

# Require authentication to access this page
require_authentication()

# Apply global user settings (theme, font size, etc.)
apply_settings()

# Page config
st.set_page_config(
    page_title="Travel Chatbot Assistant",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Custom CSS to match wireframe design
st.markdown("""
<style>
    /* Overall page styling */
    .stApp {
        background: linear-gradient(135deg, #D8D5DB 0%, #D8D5DB 100%);
    }
    
    /* Hide default Streamlit elements */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    
    /* Main container */
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 900px;
    }
    
    /* Chat container */
    .chat-container {
        background: white;
        border-radius: 24px;
        padding: 32px;
        box-shadow: 0 20px 60px rgba(0, 0, 0, 0.15);
        min-height: 600px;
        max-height: 700px;
        overflow-y: auto;
    }
    
    /* Header styling */
    .chat-header {
        text-align: center;
        margin-bottom: 32px;
    }
    
    .chat-title {
        font-size: 32px;
        font-weight: 700;
        color: #000000;
        margin-bottom: 8px;
    }
    
    .chat-subtitle {
        font-size: 16px;
        color: #6B7280;
    }
    
    /* Chat message bubble styling */
    .stChatMessage {
        background: transparent !important;
        padding: 12px 0 !important;
    }
    
    /* User message bubble styling */
    [data-testid="stChatMessageContent"] {
        background: #F3F4F6;
        border-radius: 18px;
        padding: 14px 18px;
        max-width: 70%;
    }
    
    /* Assistant message styling */
    .stChatMessage[data-testid="user-message"] [data-testid="stChatMessageContent"] {
        background: #D8D5DB;
        color: white;
        margin-left: auto;
    }
    
    /* Chat input styling */
    .stChatInputContainer {
        border-top: 1px solid #E5E7EB;
        padding-top: 20px;
        margin-top: 20px;
    }
    
    .stChatInput {
        border-radius: 24px !important;
        border: 2px solid #E5E7EB !important;
        padding: 12px 20px !important;
    }
    
    .stChatInput:focus {
        border-color: #D8D5DB !important;
        box-shadow: 0 0 0 3px rgba(216, 213, 219, 0.1) !important;
    }
    
    /* Scrollbar styling */
    .chat-container::-webkit-scrollbar {
        width: 6px;
    }
    
    .chat-container::-webkit-scrollbar-track {
        background: #F3F4F6;
        border-radius: 10px;
    }
    
    .chat-container::-webkit-scrollbar-thumb {
        background: #D8D5DB;
        border-radius: 10px;
    }
    
    /* Avatar styling */
    .stChatMessage img {
        border-radius: 50%;
        width: 36px;
        height: 36px;
    }
    
    /* Suggestion chips */
    .suggestion-chips {
        display: flex;
        gap: 10px;
        flex-wrap: wrap;
        margin-bottom: 20px;
        justify-content: center;
    }
    
    .suggestion-chip {
        background: #F3F4F6;
        border: 1px solid #E5E7EB;
        border-radius: 20px;
        padding: 8px 16px;
        font-size: 14px;
        color: #374151;
        cursor: pointer;
        transition: all 0.2s;
    }
    
    .suggestion-chip:hover {
        background: #D8D5DB;
        color: white;
        border-color: #D8D5DB;
    }
    
    /* Typing indicator */
    .typing-indicator {
        display: flex;
        gap: 4px;
        padding: 12px;
    }
    
    .typing-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #D8D5DB;
        animation: typing 1.4s infinite;
    }
    
    .typing-dot:nth-child(2) {
        animation-delay: 0.2s;
    }
    
    .typing-dot:nth-child(3) {
        animation-delay: 0.4s;
    }
    
    @keyframes typing {
        0%, 60%, 100% {
            transform: translateY(0);
            opacity: 0.7;
        }
        30% {
            transform: translateY(-10px);
            opacity: 1;
        }
    }
    
    /* Remove default button shadow */
    .stButton > button:focus {
        box-shadow: none !important;
        outline: none !important;
        border-color: #D8D5DB !important;
    }
    
    .stButton > button:active {
        box-shadow: none !important;
        outline: none !important;
        transform: scale(0.98);
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state for messages
if 'messages' not in st.session_state:
    st.session_state.messages = []

# Header
st.markdown("""
<div class="chat-header">
    <div class="chat-title">🗺️ Travel Assistant</div>
    <div class="chat-subtitle">Explore destinations and plan your perfect trip</div>
</div>
""", unsafe_allow_html=True)

# Chat container
chat_container = st.container()

with chat_container:
    # Show welcome message if no messages
    if len(st.session_state.messages) == 0:
        st.markdown("""
        <div style="text-align: center; padding: 40px 20px; color: #6B7280;">
            <h3 style="color: #374151; margin-bottom: 16px;">👋 Welcome!</h3>
            <p style="margin-bottom: 24px;">I'm your AI travel assistant. Ask me anything about destinations, attractions, or trip planning.</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Suggestion chips
        st.markdown('<div class="suggestion-chips">', unsafe_allow_html=True)
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("🏛️ Boston Attractions", key="sug1", use_container_width=True):
                st.session_state.messages.append({"role": "user", "content": "What attractions are in Boston?"})
                st.rerun()
        
        with col2:
            if st.button("🏙️ All Cities", key="sug2", use_container_width=True):
                st.session_state.messages.append({"role": "user", "content": "List all cities in the knowledge graph"})
                st.rerun()
        
        with col3:
            if st.button("🎨 Museums", key="sug3", use_container_width=True):
                st.session_state.messages.append({"role": "user", "content": "Find museums with opening hours"})
                st.rerun()
        
        st.markdown('</div>', unsafe_allow_html=True)
    
    # Display chat messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("Type your message here..."):
    # Display user message in chat message container
    st.chat_message("user").markdown(prompt)
    # Add user message to chat history
    st.session_state.messages.append({"role": "user", "content": prompt})

# Generate response if last message is from user
if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        full_response = ""
        
        with st.spinner("Thinking..."):
            try:
                # Call RAG Pipeline with conversation history for context
                # Use the content of the last message as the prompt
                user_prompt = st.session_state.messages[-1]["content"]
                response = query_graph_rag(user_prompt, conversation_history=st.session_state.messages[:-1])
                
                # Check if response is a dictionary (LangChain definition) or string
                if isinstance(response, dict) and "result" in response:
                    full_response = response["result"]
                else:
                    full_response = str(response)
                    
                message_placeholder.markdown(full_response)
            except Exception as e:
                full_response = f"I encountered an error: {e}"
                message_placeholder.error(full_response)
                
        st.session_state.messages.append({"role": "assistant", "content": full_response})
