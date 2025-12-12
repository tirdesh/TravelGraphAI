import streamlit as st
import sys
import os
from src.connections import ConnectionManager
from utils.neo4j_utils import get_schema_info

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from utils.auth_utils import require_authentication
from utils.settings_manager import apply_settings

# Require authentication to access this page
require_authentication()

# Apply global settings
apply_settings()

# Try to import neo4j-viz for visualization
NEO4J_VIZ_AVAILABLE = False
try:
    from neo4j_viz import VisualizationGraph, Layout, Node, Relationship
    from neo4j import Result
    NEO4J_VIZ_AVAILABLE = True
except ImportError:
    # neo4j-viz library not installed, visualization will be disabled
    pass

st.set_page_config(page_title="Cypher Query Builder", layout="wide", initial_sidebar_state="collapsed")

# -----------------------------------------------------------
#  NEO4J DRIVER INITIALIZATION
# -----------------------------------------------------------
driver = None
error_msg = None
try:
    driver = ConnectionManager.get_neo4j_driver()
    if not driver:
        error_msg = "Failed to connect to Neo4j"
except Exception as e:
    error_msg = str(e)

# Initialize session state for Cypher builder
if 'cypher_builder_query' not in st.session_state:
    st.session_state.cypher_builder_query = """// Find attractions in Bedford
MATCH (a:Attraction)-[:LOCATED_IN]->(c:City {name: 'Bedford'})
RETURN a, c LIMIT 20"""

if 'cypher_builder_query_widget' not in st.session_state:
    st.session_state.cypher_builder_query_widget = st.session_state.cypher_builder_query

if 'query_history' not in st.session_state:
    st.session_state.query_history = []

if 'active_tab' not in st.session_state:
    st.session_state.active_tab = "Nodes"  # Default tab for graph visualization

def append_to_query(text):
    current = st.session_state.cypher_builder_query
    if current and not current.endswith('\n'):
        current += '\n'
    st.session_state.cypher_builder_query = current + text
    st.session_state.cypher_builder_query_widget = st.session_state.cypher_builder_query

def load_template_callback(query, name=None):
    st.session_state.cypher_builder_query = query
    st.session_state.cypher_builder_query_widget = query
    if name:
        st.toast(f"✅ Loaded template: {name}")

def clear_query_callback():
    st.session_state.cypher_builder_query = ""
    st.session_state.cypher_builder_query_widget = ""

def insert_at_cursor(text):
    """Insert text at the end of current query"""
    current = st.session_state.cypher_builder_query
    # Ensure current is a string, handle None case
    if current is None:
        current = ""
    st.session_state.cypher_builder_query = current + text
    st.session_state.cypher_builder_query_widget = st.session_state.cypher_builder_query
    # No toast here to avoid spamming, or maybe a small one?
    # Toast is handled in the caller often, but let's leave it out of the helper for flexibility

def insert_filter_callback(code, desc):
    """Smart insertion for filters"""
    current_query = st.session_state.cypher_builder_query.strip() if st.session_state.cypher_builder_query else ""
    upper_query = current_query.upper()
    
    to_insert = f"\n{code}"
    
    # Logic to switch WHERE to AND if WHERE exists
    if code.strip().upper().startswith("WHERE") and "WHERE" in upper_query:
        # Avoid double WHERE, change to AND
        to_insert = "\n" + code.strip().replace("WHERE", "AND", 1)
        st.toast(f"✅ Inserted: {to_insert.strip()} (changed to AND)")
    elif code.strip().upper().startswith("AND") and "WHERE" not in upper_query:
        st.warning("⚠️ Add WHERE clause first before using AND")
        return # Do not insert
    else:
        st.toast(f"✅ Inserted: {code.strip()}")
    
    # Smart insertion position: Try to insert BEFORE 'RETURN' or 'WITH'
    # This prevents syntax errors when query has LIMIT or ORDER BY at the end
    insertion_idx = -1
    
    # Only do this for WHERE/AND/OR clauses, let LIMIT/ORDER BY append to end
    is_filter_clause = code.strip().upper().startswith(("WHERE", "AND", "OR"))
    
    if is_filter_clause:
        # Find last occurrence of RETURN
        ret_idx = upper_query.rfind("RETURN")
        if ret_idx != -1:
            insertion_idx = ret_idx
        else:
            # Fallback to WITH
            with_idx = upper_query.rfind("WITH")
            if with_idx != -1:
                insertion_idx = with_idx
    
    if insertion_idx != -1:
        # Insert before the found clause
        new_query = current_query[:insertion_idx].rstrip() + to_insert + "\n" + current_query[insertion_idx:]
        st.session_state.cypher_builder_query = new_query
    else:
        # Default append
        st.session_state.cypher_builder_query = (current_query + to_insert).strip()
        
    st.session_state.cypher_builder_query_widget = st.session_state.cypher_builder_query

# Sample query templates (ALL RETURN NODES FOR VISUALIZATION)
SAMPLE_TEMPLATES = {
    "All Museums in Boston": """// Find all museums in Boston
MATCH (m:Museum)-[rel:LOCATED_IN]->(c:City {name: 'Boston'})
RETURN m, rel, c
LIMIT 20""",

    "Restaurants by Cuisine": """// Find Italian restaurants
MATCH (r:Restaurant)-[rel:LOCATED_IN]->(c:City)
WHERE toLower(r.cuisine) CONTAINS 'italian'
RETURN r, rel, c
LIMIT 20""",
    
    "Top-Rated Attractions": """// Find attractions with opening hours
MATCH (a:Attraction)-[rel:LOCATED_IN]->(c:City)
WHERE a.openingHours IS NOT NULL
RETURN a, rel, c
LIMIT 20""",
    
    "Parks with Accessibility": """// Find wheelchair-accessible parks
MATCH (p:Park)-[rel:LOCATED_IN]->(c:City)
WHERE p.wheelchair = 'yes'
RETURN p, rel, c
LIMIT 20""",
    
    "Attractions with Wikipedia": """// Find attractions with Wikipedia links
MATCH (a:Attraction)-[rel:LOCATED_IN]->(c:City)
WHERE a.wikidataLink IS NOT NULL
RETURN a, rel, c
LIMIT 20"""
}

# -----------------------------------------------------------
#  ENHANCED CSS (Matching Reference Image)
# -----------------------------------------------------------
st.markdown("""
<style>
    /* Hide default Streamlit elements */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    
    /* App background */
    .stApp { 
        background: #f8f9fc;
    }
    
    /* Main container */
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 1400px;
    }
    
    /* Header Section */
    
    .qb-header {
        margin-bottom: 24px;
    }
    
    .qb-title {
        font-size: 28px;
        font-weight: 700;
        color: #1a202c;
        margin-bottom: 4px;
    }
    
    .qb-subtitle {
        font-size: 14px;
        color: #718096;
    }
    
    /* Top Navigation Pills */
    .qb-top-nav {
        display: flex;
        gap: 12px;
        margin-bottom: 20px;
        justify-content: flex-end;
    }
    
    .qb-nav-pill {
        padding: 6px 16px;
        background: white;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        font-size: 13px;
        color: #4a5568;
        cursor: pointer;
        transition: all 0.2s;
    }
    
    .qb-nav-pill:hover {
        background: #f7fafc;
        border-color: #3182ce;
        color: #3182ce;
    }
    
    /* Query Editor Card */
    .qb-editor-card {
        background: white;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 0;
        margin-bottom: 20px;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
    }
    
    /* Breadcrumb Bar */
    .qb-breadcrumb-bar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 12px 20px;
        border-bottom: 1px solid #e2e8f0;
        background: #f7fafc;
        border-radius: 12px 12px 0 0;
    }
    
    .qb-breadcrumb {
        font-size: 12px;
        color: #718096;
    }
    
    .qb-breadcrumb span {
        color: #3182ce;
    }
    
    .qb-status {
        display: flex;
        align-items: center;
        gap: 6px;
        font-size: 12px;
        font-weight: 500;
        color: #38a169;
    }
    
    .qb-status-dot {
        width: 8px;
        height: 8px;
        background: #38a169;
        border-radius: 50%;
        animation: pulse 2s infinite;
    }
    
    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.5; }
    }
    
    /* Code Editor Styling */
    .stTextArea textarea {
        font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace !important;
        font-size: 13px !important;
        line-height: 1.6 !important;
        border: none !important;
        padding: 20px !important;
        background: white !important;
        color: #2d3748 !important;
        transition: background 0.3s;
    }
    
    .stTextArea textarea:focus {
        outline: none !important;
        box-shadow: none !important;
        background: #fffef7 !important;
    }
    
    /* Highlight effect for newly generated queries */
    @keyframes highlight {
        0% { background: #fef3c7; }
        100% { background: white; }
    }
    
    .query-generated .stTextArea textarea {
        animation: highlight 2s ease-out;
    }
    
    /* Query Info Bar */
    .qb-info-bar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 8px 20px;
        background: #f7fafc;
        border-top: 1px solid #e2e8f0;
        border-radius: 0 0 12px 12px;
        font-size: 11px;
        color: #718096;
    }
    
    /* Action Buttons */
    .stButton > button {
        border-radius: 8px;
        font-weight: 500;
        font-size: 14px;
        padding: 8px 20px;
        border: 1px solid #e2e8f0;
        transition: all 0.2s;
        background: white;
    }
    
    .stButton > button[kind="primary"] {
        background: #3182ce;
        color: white;
        border: none;
    }
    
    .stButton > button[kind="primary"]:hover {
        background: #2c5aa0;
    }
    
    .stButton > button:hover {
        border-color: #cbd5e0;
        background: #f7fafc;
    }
    
    /* Disabled/Active tab buttons */
    .stButton > button:disabled {
        background: #3182ce !important;
        color: white !important;
        border: none !important;
        opacity: 1 !important;
        cursor: default !important;
    }
    
    /* Remove box shadow from buttons */
    .stButton > button {
        box-shadow: none !important;
    }
    
    .stButton > button:focus {
        box-shadow: none !important;
        outline: none !important;
    }
    
    /* Right Sidebar */
    .qb-sidebar {
        background: white;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 0;
        height: fit-content;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
    }
    
    .qb-sidebar-header {
        padding: 16px 20px;
        border-bottom: 1px solid #e2e8f0;
    }
    
    .qb-sidebar-title {
        font-size: 16px;
        font-weight: 600;
        color: #1a202c;
        margin-bottom: 4px;
    }
    
    .qb-sidebar-subtitle {
        font-size: 12px;
        color: #718096;
    }
    
    /* Tabs */
    .qb-tabs {
        display: flex;
        border-bottom: 1px solid #e2e8f0;
        padding: 0 20px;
    }
    
    .qb-tab {
        padding: 12px 20px;
        font-size: 13px;
        font-weight: 500;
        color: #718096;
        border-bottom: 2px solid transparent;
        cursor: pointer;
        transition: all 0.2s;
    }
    
    .qb-tab.active {
        color: #3182ce;
        border-bottom-color: #3182ce;
    }
    
    /* Search Box */
    .qb-search-box {
        padding: 16px 20px;
        border-bottom: 1px solid #e2e8f0;
    }
    
    .qb-search-box input {
        width: 100%;
        padding: 8px 12px;
        border: 1px solid #e2e8f0;
        border-radius: 6px;
        font-size: 13px;
    }
    
    /* Section Title */
    .qb-section-title {
        padding: 16px 20px 8px 20px;
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #a0aec0;
    }
    
    /* Node/Rel Items */
    .qb-item {
        padding: 10px 20px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        cursor: pointer;
        transition: background 0.2s;
        border-bottom: 1px solid #f7fafc;
    }
    
    .qb-item:hover {
        background: #f7fafc;
    }
    
    .qb-item-name {
        font-size: 13px;
        color: #2d3748;
        font-weight: 500;
    }
    
    .qb-item-badge {
        font-size: 11px;
        padding: 2px 8px;
        background: #edf2f7;
        border-radius: 4px;
        color: #4a5568;
    }
    
    /* Template Cards */
    .qb-template-card {
        padding: 12px 20px;
        margin: 0 20px 12px 20px;
        background: #f7fafc;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        cursor: pointer;
        transition: all 0.2s;
    }
    
    .qb-template-card:hover {
        background: #edf2f7;
        border-color: #cbd5e0;
    }
    
    .qb-template-title {
        font-size: 13px;
        color: #2d3748;
        font-weight: 500;
    }
    
    /* Results Area */
    .qb-results {
        background: white;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 20px;
        margin-top: 20px;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
    }
    
    /* Quick Filters */
    .qb-filter-chip {
        display: inline-block;
        padding: 6px 12px;
        margin: 4px;
        background: #edf2f7;
        border: 1px solid #e2e8f0;
        border-radius: 6px;
        font-size: 12px;
        color: #4a5568;
        cursor: pointer;
        transition: all 0.2s;
    }
    
    .qb-filter-chip:hover {
        background: #e2e8f0;
        border-color: #cbd5e0;
    }
    
    /* DataFrames */
    .stDataFrame {
        border: 1px solid #e2e8f0 !important;
        border-radius: 8px !important;
    }
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------
#  HEADER
# -----------------------------------------------------------
st.markdown('<div class="qb-header">', unsafe_allow_html=True)
st.markdown('<div class="qb-title">Cypher Query Builder</div>', unsafe_allow_html=True)
st.markdown('<div class="qb-subtitle">Write, refine, and run Cypher against your travel knowledge graph.</div>', unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)

# Top navigation buttons
nav_col1, nav_col2, nav_col3 = st.columns([5, 0.6, 0.8])
with nav_col2:
    if st.button("📚 Docs", use_container_width=True, key="docs_btn"):
        st.session_state.show_docs = not st.session_state.get('show_docs', False)
with nav_col3:
    if st.button("📜 Query history", use_container_width=True, key="history_btn"):
        st.session_state.show_history = not st.session_state.get('show_history', False)

# Show docs if toggled
if st.session_state.get('show_docs', False):
    with st.expander("📚 Neo4j Cypher Documentation", expanded=True):
        st.markdown("""
        **Quick Reference:**
        - **MATCH**: Find patterns in the graph
        - **WHERE**: Filter results
        - **RETURN**: Specify what to return
        - **CREATE**: Create new nodes/relationships
        - **MERGE**: Match or create if doesn't exist
        
        **Common Patterns:**
        ```cypher
        // Find all nodes of a type
        MATCH (n:NodeType) RETURN n
        
        // Find relationships
        MATCH (a)-[r:REL_TYPE]->(b) RETURN a, r, b
        
        // Filter with WHERE
        MATCH (n:City) WHERE n.population > 1000000 RETURN n
        ```
        
        **Full Documentation:** [https://neo4j.com/docs/cypher-manual/](https://neo4j.com/docs/cypher-manual/)
        """)
        if st.button("✖ Close", key="close_docs"):
            st.session_state.show_docs = False
            st.rerun()

# Natural Language to Cypher Generator
st.markdown("<div style='margin-top: 24px;'></div>", unsafe_allow_html=True)
with st.expander("✨ Generate Query from Natural Language", expanded=False):
    st.markdown("**Describe what you want to find, and we'll generate the Cypher query for you.**")
    
    nl_col1, nl_col2 = st.columns([4, 1])
    with nl_col1:
        nl_input = st.text_input(
            "Natural Language Query",
            placeholder="e.g., Find all museums in Boston with ratings above 4.5",
            label_visibility="collapsed",
            key="nl_query_input"
        )
    with nl_col2:
        generate_btn = st.button("🤖 Generate", use_container_width=True, type="primary", key="generate_cypher")
    
    if generate_btn and nl_input:
        with st.spinner("🤖 Generating Cypher query from natural language..."):
            try:
                from utils.llm_utils import generate_cypher_query
                
                result = generate_cypher_query(nl_input)
                
                if result['success']:
                    generated_query = result['cypher']
                    st.session_state.cypher_builder_query = generated_query
                    # Sync with widget key to ensure text area updates
                    st.session_state.cypher_builder_query_widget = generated_query
                    st.success(f"✅ Generated query successfully!")
                    
                    # Show preview of generated query
                    with st.container():
                        st.markdown("**Generated Cypher Query:**")
                        st.code(generated_query, language="cypher")
                        st.info("💡 Query has been loaded into the editor below. Click '▶ Run query' to execute it.")
                    
                    st.rerun()
                else:
                    error_msg = result.get('error', 'Unknown error')
                    if "Ollama" in error_msg or "⚠️" in error_msg:
                        st.warning(f"""
                        ⚠️ **LLM Service Not Available**
                        
                        {error_msg}
                        
                        **To enable query generation:**
                        1. Add OpenAI API key to `.streamlit/secrets.toml`:
                           ```toml
                           [openai]
                           api_key = "sk-..."
                           ```
                        2. Or start Ollama locally: `ollama serve`
                        3. Or configure Snowflake Cortex in secrets
                        """)
                    else:
                        st.error(f"❌ Could not generate query: {error_msg}")
                        
            except ImportError as e:
                st.error(f"""
                ❌ **Module Import Error**
                
                Could not import `generate_cypher_query` from `utils.llm_utils`.
                
                Error: {str(e)}
                
                Please ensure `utils/llm_utils.py` exists and is properly configured.
                """)
            except Exception as e:
                st.error(f"❌ Unexpected error: {str(e)}")
    
    # Show helpful examples (ONLY WORKING QUERIES)
    if not generate_btn:
        st.markdown("**Example queries you can try:**")
        examples_col1, examples_col2 = st.columns(2)
        with examples_col1:
            st.markdown("""
            **General:**
            - Find all museums in Boston
            - List restaurants serving Italian cuisine
            - Show parks in Cambridge
            """)
        with examples_col2:
            st.markdown("""
            **Conditional:**
            - Museums with websites
            - Restaurants in Boston with price range 10-20
            - Wheelchair accessible parks
            """)

# Show query history if toggled
if st.session_state.get('show_history', False):
    with st.expander("📜 Query History", expanded=True):
        if st.session_state.query_history:
            for i, hist_query in enumerate(reversed(st.session_state.query_history[-10:])):
                col1, col2 = st.columns([5, 1])
                with col1:
                    st.code(hist_query[:100] + "..." if len(hist_query) > 100 else hist_query, language="cypher")
                with col2:
                    if st.button("↩️ Load", key=f"hist_{i}"):
                        st.session_state.cypher_builder_query = hist_query
                        st.session_state.cypher_builder_query_widget = hist_query
                        st.rerun()
        else:
            st.info("No query history yet")

# -----------------------------------------------------------
#  MAIN LAYOUT
# -----------------------------------------------------------
col_left, col_right = st.columns([2, 1])

# --- LEFT COLUMN (Query Editor & Results) ---
with col_left:
    # Query Editor Card
    st.markdown('<div class="qb-editor-card">', unsafe_allow_html=True)
    
    # Breadcrumb bar
    status_text = "Connected" if not error_msg else "Disconnected"
    status_color = "#38a169" if not error_msg else "#e53e3e"
    st.markdown(f"""
    <div class="qb-breadcrumb-bar">
        <div class="qb-breadcrumb">
            <span>travel-graph</span> / read-write / <span>neo4j 5 · Cypher</span>
        </div>
        <div class="qb-status" style="color: {status_color};">
            <div class="qb-status-dot" style="background: {status_color};"></div>
            {status_text}
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Code editor
    query_input = st.text_area(
        "Cypher Query",
        # value argument removed to prevent warning; key handles usage
        height=280,
        key="cypher_builder_query_widget",
        on_change=lambda: st.session_state.update(cypher_builder_query=st.session_state.cypher_builder_query_widget),
        label_visibility="collapsed",
        placeholder="// Write your Cypher query here..."
    )
    
    # Info bar
    line_count = len(query_input.split('\n'))
    char_count = len(query_input)
    st.markdown(f"""
    <div class="qb-info-bar">
        <div>neo4j://travel-graph · Auto-parameterization enabled</div>
        <div>Ln {line_count}, Col 32 · Spaces: 2</div>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Action buttons
    st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)
    st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)
    bcol1, bcol2, bcol3 = st.columns([1.2, 1.8, 0.8])
    
    with bcol1:
        run_clicked = st.button("▶ Run query", use_container_width=True, type="primary")
    with bcol2:
        viz_clicked = st.button("🕸 Visualize in graph view", use_container_width=True)
    with bcol3:
        clear_clicked = st.button("🗑️", use_container_width=True, on_click=clear_query_callback)
    
    # Result mode info
    st.markdown("<div style='text-align: right; font-size: 11px; color: #718096; margin-top: 8px;'>Result mode: graph nodes & relationships</div>", unsafe_allow_html=True)
    
    # Sample Templates Section
    st.markdown("<div style='height: 24px;'></div>", unsafe_allow_html=True)
    st.markdown("**Sample query templates**")
    st.markdown("<div style='font-size: 12px; color: #718096; margin-bottom: 12px;'>Start from a template and tweak to your needs.</div>", unsafe_allow_html=True)
    
    # Template buttons in a responsive grid
    template_cols = st.columns(2)
    for idx, (template_name, template_query) in enumerate(SAMPLE_TEMPLATES.items()):
        with template_cols[idx % 2]:
            st.button(
                template_name, 
                key=f"template_{idx}", 
                use_container_width=True,
                on_click=load_template_callback,
                args=(template_query, template_name)
            )
    
    # Results Area
    if run_clicked:
        if not query_input.strip():
            st.warning("⚠️ Please enter a query first.")
        else:
            # Add to history
            if query_input not in st.session_state.query_history:
                st.session_state.query_history.append(query_input)
            
            st.markdown('<div class="qb-results">', unsafe_allow_html=True)
            with st.spinner("⏳ Running query..."):
                try:
                    with driver.session() as session:
                        result = session.run(query_input)
                        data = [dict(record) for record in result]
                        
                        if data:
                            st.success(f"✅ Query executed successfully. Returned {len(data)} rows.")
                            
                            # Smart formatting for better readability
                            formatted_data = []
                            has_graph_objects = False
                            
                            for row in data:
                                formatted_row = {}
                                for key, val in row.items():
                                    # Handle Neo4j Node objects
                                    if hasattr(val, 'labels'):
                                        has_graph_objects = True
                                        labels = list(val.labels)
                                        props = dict(val.items())
                                        # Format as "Label: name"
                                        label = labels[0] if labels else "Node"
                                        name = props.get('name') or props.get('city') or props.get('title') or str(val.id)
                                        formatted_row[key] = f"{label}: {name}"
                                    
                                    # Handle Neo4j Relationship objects
                                    elif hasattr(val, 'type'):
                                        has_graph_objects = True
                                        formatted_row[key] = f"→ {val.type} →"
                                    
                                    # Handle lists (like collected nodes)
                                    elif isinstance(val, list) and len(val) > 0:
                                        if hasattr(val[0], 'labels'):  # List of nodes
                                            formatted_row[key] = f"[{len(val)} items]"
                                        else:
                                            formatted_row[key] = str(val)[:100]
                                    
                                    # Handle regular values
                                    else:
                                        formatted_row[key] = val
                                
                                formatted_data.append(formatted_row)
                            
                            # Display with pagination
                            display_limit = 50
                            if len(formatted_data) > display_limit:
                                st.dataframe(formatted_data[:display_limit], use_container_width=True, height=400)
                                st.info(f"📊 Showing first {display_limit} of {len(formatted_data)} rows")
                            else:
                                st.dataframe(formatted_data, use_container_width=True, height=400)
                            
                            # Show tip for graph data
                            if has_graph_objects:
                                st.markdown("---")
                                st.info("💡 **Tip:** This query returns graph data. Use **'🕸 Visualize in graph view'** button above to see it as an interactive graph!")
                            
                            # Optional: Show raw data in expander
                            with st.expander("🔍 View Raw Data (First 5 Rows)", expanded=False):
                                for i, row in enumerate(data[:5], 1):
                                    st.markdown(f"**Row {i}:**")
                                    st.json(row)
                        else:
                            st.info("✓ Query successful, no results returned.")
                            
                except Exception as e:
                    st.error(f"❌ Query Error: {str(e)}")
                    
                    # Helpful error messages
                    error_str = str(e).lower()
                    if "syntax error" in error_str:
                        st.markdown("""
                        **Common Cypher Syntax Issues:**
                        - Check node labels are capitalized: `(c:City)` not `(c:city)`
                        - Verify relationship syntax: `-[:TYPE]->` not `-[TYPE]->`
                        """)
            st.markdown('</div>', unsafe_allow_html=True)
    

    
    if viz_clicked:
        if not NEO4J_VIZ_AVAILABLE:
            st.error("📦 neo4j-viz library is not installed. Run: `pip install neo4j-viz[neo4j]`")
        elif not query_input.strip():
            st.warning("⚠️ Please enter a query first.")
        else:
            st.markdown('<div class="qb-results">', unsafe_allow_html=True)
            with st.spinner("🕸 Generating visualization..."):
                try:
                    result = driver.execute_query(query_input, result_transformer_=Result.graph)
                    
                    # Build visualization
                    viz_nodes = []
                    for n in result.nodes:
                        node_id = n.element_id if hasattr(n, 'element_id') else n.id
                        props = dict(n.items())
                        
                        caption = None
                        for prop_key in ['name', 'title', 'city', 'brand']:
                            if prop_key in props and props[prop_key]:
                                caption = str(props[prop_key])[:30]
                                break
                        
                        if not caption:
                            labels = list(n.labels) if hasattr(n, 'labels') else []
                            caption = labels[0] if labels else 'Node'
                        
                        viz_nodes.append(Node(id=str(node_id), caption=caption, properties=props))
                    
                    viz_rels = []
                    for r in result.relationships:
                        start_id = r.start_node.element_id if hasattr(r.start_node, 'element_id') else r.start_node.id
                        end_id = r.end_node.element_id if hasattr(r.end_node, 'element_id') else r.end_node.id
                        viz_rels.append(Relationship(source=str(start_id), target=str(end_id)))
                    
                    if not viz_nodes:
                        st.warning("⚠️ No nodes found. Ensure query returns nodes with 'RETURN n'")
                    else:
                        viz = VisualizationGraph(nodes=viz_nodes, relationships=viz_rels)
                        html = viz.render(height="500px", width="100%", layout=Layout.FORCE_DIRECTED)
                        st.components.v1.html(html.data, height=520, scrolling=False)
                        st.caption(f"📊 Visualized {len(viz_nodes)} nodes and {len(viz_rels)} relationships")
                        
                except Exception as e:
                    st.error(f"❌ Visualization Error: {str(e)}")
            st.markdown('</div>', unsafe_allow_html=True)

# --- RIGHT COLUMN (Auto-suggest Sidebar) ---
with col_right:
    st.markdown('<div class="qb-sidebar">', unsafe_allow_html=True)
    
    # Sidebar header
    st.markdown("""
    <div class="qb-sidebar-header">
        <div class="qb-sidebar-title">Quick Start</div>
        <div class="qb-sidebar-subtitle">Click a node type to insert a complete query template.</div>
    </div>
    """, unsafe_allow_html=True)
    
    # No tabs needed - just show Nodes directly
    st.markdown('<div style="padding: 12px 20px; border-bottom: 1px solid #e2e8f0;">', unsafe_allow_html=True)
    st.markdown('<div style="font-weight: 500; color: #2d3748; margin-bottom: 8px;">📦 Query Templates</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Search box
    st.markdown('<div style="padding: 12px 20px; border-bottom: 1px solid #e2e8f0;">', unsafe_allow_html=True)
    search_term = st.text_input("Search", placeholder="🔍 Search labels, properties, or snippets...", label_visibility="collapsed", key="sidebar_search")
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Content area with scrolling
    st.markdown('<div style="max-height: 500px; overflow-y: auto;">', unsafe_allow_html=True)
    
    # Show Nodes (query templates)
    if driver:
        schema = get_schema_info()
        st.markdown('<div class="qb-section-title">Core travel nodes</div>', unsafe_allow_html=True)
        
        # Priority travel nodes (show these first)
        priority_nodes = ['Restaurant', 'Museum', 'Park', 'Beach', 'Cafe', 'Historic', 'Theatre', 'City']
        
        # Filter by search
        labels_to_show = schema['labels']
        if search_term:
            labels_to_show = [l for l in labels_to_show if search_term.lower() in l['label'].lower()]
        else:
            # Show priority nodes first, then others
            priority_items = [l for l in labels_to_show if l['label'] in priority_nodes]
            other_items = [l for l in labels_to_show if l['label'] not in priority_nodes]
            labels_to_show = priority_items + other_items
        
        for item in labels_to_show[:15]:  # Show top 15
            label = item['label']
            count = item['count']
            
            col1, col2 = st.columns([3, 1])
            with col1:
                # Smart variable naming - use 'p' for POI nodes to match filters
                if label in priority_nodes and label != 'City':
                    var_name = 'p'  # Use 'p' for all POI types (matches filters)
                    match_pattern = f"MATCH (p:{label})-[rel:LOCATED_IN]->(c:City)\nRETURN p, rel, c LIMIT 20"
                elif label == 'City':
                    var_name = 'c'
                    match_pattern = f"MATCH (c:City)\nRETURN c LIMIT 20"
                elif label == 'Entity':
                    # Entity is base label - use specific type instead
                    match_pattern = f"MATCH (p:Attraction)-[rel:LOCATED_IN]->(c:City)\nRETURN p, rel, c LIMIT 20"
                else:
                    var_name = label[0].lower()
                    match_pattern = f"MATCH ({var_name}:{label})-[rel:LOCATED_IN]->(c:City)\nRETURN {var_name}, rel, c LIMIT 20"
                
                st.button(
                    f"{label}", 
                    key=f"node_btn_{label}", 
                    use_container_width=True,
                    on_click=load_template_callback,
                    args=(match_pattern, f"{label} query")
                )
            with col2:
                st.markdown(f'<div style="text-align: right; font-size: 11px; color: #718096; padding-top: 8px;">{count}</div>', unsafe_allow_html=True)
    
    else:
        st.error("❌ Database disconnected")
    
    st.markdown('</div>', unsafe_allow_html=True)  # Close content area
    st.markdown('</div>', unsafe_allow_html=True)  # Close sidebar

st.markdown('</div>', unsafe_allow_html=True)