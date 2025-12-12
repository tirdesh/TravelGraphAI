import streamlit as st
import sys
import os
import warnings
warnings.filterwarnings('ignore', message='Ran out of colors')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from utils.auth_utils import require_authentication
from utils.neo4j_utils import get_total_stats
from utils.llm_utils import generate_cypher_query
from src.connections import ConnectionManager
from utils.settings_manager import apply_settings

# Require authentication to access this page
require_authentication()

# Apply global settings
apply_settings()

# Try to import neo4j-viz for graph visualization
NEO4J_VIZ_AVAILABLE = False
try:
    from neo4j_viz import VisualizationGraph, Layout, Node, Relationship
    from neo4j_viz.neo4j import from_neo4j
    from neo4j import Result
    NEO4J_VIZ_AVAILABLE = True
except ImportError as e:
    # Visualization library not available, will show error message later
    pass

# Page config
st.set_page_config(
    page_title="Knowledge Graph",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS matching wireframe
st.markdown("""
<style>
    /* Hide default Streamlit elements */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    
    /* Main container */
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        padding-left: 3rem;
        padding-right: 3rem;
        max-width: 1400px;
        margin: 0 auto;
    }
    
    /* Header section */
    .kg-header {
        margin-bottom: 2rem;
    }
    
    .kg-title {
        font-size: 32px;
        font-weight: 700;  /* Bold title for knowledge graph page */
        color: #1F2937;
        margin-bottom: 8px;
    }
    
    .kg-subtitle {
        font-size: 16px;
        color: #6B7280;
        margin-bottom: 24px;
    }
    
    /* Search bar */
    .stTextInput > div > div > input {
        border-radius: 12px !important;
        border: 2px solid #E5E7EB !important;
        padding: 12px 16px 12px 40px !important;
        font-size: 15px !important;
    }
    
    .stTextInput > div > div > input:focus {
        border-color: #667eea !important;
        box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1) !important;
    }
    
    /* Statistics cards */
    .stat-card {
        background: white;
        border: 1px solid #E5E7EB;
        border-radius: 16px;
        padding: 24px;
        text-align: center;
        transition: all 0.2s;
    }
    
    .stat-card:hover {
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
        transform: translateY(-2px);
    }
    
    .stat-icon {
        font-size: 32px;
        margin-bottom: 12px;
    }
    
    .stat-number {
        font-size: 36px;
        font-weight: 700;
        color: #1F2937;
        margin-bottom: 8px;
    }
    
    .stat-label {
        font-size: 14px;
        color: #6B7280;
        font-weight: 500;
    }
    
    /* Button styling */
    .stButton > button {
        border-radius: 8px;
        padding: 8px 16px;
        font-weight: 500;
        border: 1px solid #E5E7EB;
        background: white;
        color: #374151;
        transition: all 0.2s;
    }
    
    .stButton > button:hover {
        background: #F9FAFB;
        border-color: #667eea;
        color: #667eea;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'graph_query' not in st.session_state:
    st.session_state.graph_query = "MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 250"
if 'graph_limit' not in st.session_state:
    st.session_state.graph_limit = 250
if 'node_type_filter' not in st.session_state:
    st.session_state.node_type_filter = []
if 'rel_type_filter' not in st.session_state:
    st.session_state.rel_type_filter = []

# Load statistics
@st.cache_data(ttl=300)
def load_kg_stats():
    """Load knowledge graph statistics"""
    try:
        stats = get_total_stats()
        return stats
    except:
        return {
            'total_nodes': 0,
            'total_attractions': 0,
            'total_cities': 0,
            'total_relationships': 0
        }

@st.cache_data(ttl=300)
def get_node_types():
    """Get all node types/labels in the graph"""
    try:
        from utils.neo4j_utils import execute_cypher
        query = """
        CALL db.labels() YIELD label
        RETURN label
        ORDER BY label
        """
        results = execute_cypher(query)
        return [r['label'] for r in results]
    except:
        return ['Attraction', 'City', 'Restaurant', 'Museum', 'Park']

stats = load_kg_stats()
node_types = get_node_types()
node_types_count = len(node_types)

# Header
st.markdown('<div class="kg-header">', unsafe_allow_html=True)
st.markdown('<div class="kg-title">🗺️ Knowledge Graph</div>', unsafe_allow_html=True)
st.markdown('<div class="kg-subtitle">Explore and visualize your travel knowledge graph with nodes, relationships, and connections</div>', unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)

# Process Natural Language Queries BEFORE widgets are rendered to avoid state conflicts
if 'graph_query' in st.session_state:
    query = st.session_state.graph_query.strip()
    # Check if it's a non-empty query and clearly NOT Cypher
    is_cypher = query.upper().startswith(("MATCH", "CREATE", "MERGE", "CALL", "RETURN", "WITH", "UNWIND"))
    # Also ignore if it matches previous query to avoid loop (if we had history, but current simple state is fine)
    
    if query and not is_cypher and len(query) > 3:
        with st.spinner("🤖 Converting natural language to Cypher..."):
            result = generate_cypher_query(query)
            if result['success']:
                st.session_state.graph_query = result['cypher']
                st.toast(f"✅ Converted to Cypher: {result['cypher']}")
                st.rerun()
            else:
                st.error(f"❌ Could not convert query: {result.get('error', 'Unknown error')}")

# Search bar with filter button
col_search, col_filter = st.columns([6, 1])

with col_search:
    search_query = st.text_input(
        "Search",
        placeholder="🔍 Enter Cypher query or search...",
        label_visibility="collapsed",
        key="graph_query"
    )

with col_filter:
    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
    show_filters = st.button("⚙️ Options", use_container_width=True)

# Default values
layout_option = "Force Directed"
show_tooltips = True
node_size_by = "Default"
color_scheme = "By Label"
selected_node_types = []
selected_rel_types = []

# Options panel
if show_filters or 'show_filter_panel' in st.session_state:
    st.session_state.show_filter_panel = show_filters
    
    with st.expander("🔧 Visualization Options", expanded=True):
        # Layout and Display Options
        st.markdown("**Layout & Display**")
        opt_col1, opt_col2, opt_col3 = st.columns(3)
        
        with opt_col1:
            layout_option = st.selectbox(
                "Layout Algorithm",
                ["Force Directed", "Hierarchical"],
                help="Choose graph layout algorithm"
            )
        
        with opt_col2:
            st.session_state.graph_limit = st.slider(
                "Max Results",
                min_value=50,
                max_value=500,
                value=st.session_state.graph_limit,
                step=25,
                help="Maximum number of nodes to display (default: 250)"
            )
        
        with opt_col3:
            show_tooltips = st.checkbox("Show Tooltips", value=True, help="Show node/relationship details on hover")
        
        st.markdown("---")
        
        # Visual Customization
        st.markdown("**Visual Customization**")
        visual_col1, visual_col2 = st.columns(2)
        
        with visual_col1:
            color_scheme = st.selectbox(
                "Color Nodes By",
                ["By Label", "By Property", "Single Color"],
                help="How to color the nodes"
            )
        
        with visual_col2:
            node_size_by = st.selectbox(
                "Node Size",
                ["Default", "By Degree", "By Property"],
                help="How to size the nodes"
            )
        
        st.markdown("---")
        
        # Action buttons
        btn_col1, btn_col2, btn_col3 = st.columns([1, 1, 2])
        with btn_col1:
            if st.button("🔄 Apply Filters", use_container_width=True):
                st.rerun()
        with btn_col2:
            def reset_filters():
                st.session_state.node_type_filter = []
                st.session_state.rel_type_filter = []
                st.session_state.graph_limit = 250
                
            st.button("🗑️ Reset", use_container_width=True, on_click=reset_filters)

# Statistics Cards
st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-icon">🔵</div>
        <div class="stat-number">{stats['total_nodes']:,}</div>
        <div class="stat-label">Total Nodes</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-icon">🔗</div>
        <div class="stat-number">{stats['total_relationships']:,}</div>
        <div class="stat-label">Total Relationships</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-icon">📊</div>
        <div class="stat-number">{node_types_count}</div>
        <div class="stat-label">Node Types</div>
    </div>
    """, unsafe_allow_html=True)

# Graph Visualization Area
st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
st.markdown("### 🌐 Graph Visualization")

# Quick query buttons
st.markdown("**Quick Queries:**")
query_col1, query_col2, query_col3, query_col4 = st.columns(4)

def set_query(query):
    st.session_state.graph_query = query

with query_col1:
    st.button(
        "🏙️ Cities & Attractions", 
        use_container_width=True,
        on_click=set_query,
        args=(f"MATCH (c:City)<-[r:LOCATED_IN]-(a:Attraction) WHERE NOT a:Restaurant AND NOT a:FastFood RETURN c, r, a LIMIT {st.session_state.graph_limit}",)
    )

with query_col2:
    st.button(
        "🍽️ Restaurants", 
        use_container_width=True,
        on_click=set_query,
        args=(f"MATCH (c:City)<-[r:LOCATED_IN]-(rest) WHERE rest:Restaurant OR rest:FastFood RETURN c, r, rest LIMIT {st.session_state.graph_limit}",)
    )

with query_col3:
    st.button(
        "🏛️ Museums", 
        use_container_width=True,
        on_click=set_query,
        args=(f"MATCH (c:City)<-[r:LOCATED_IN]-(m:Museum) RETURN c, r, m LIMIT {st.session_state.graph_limit}",)
    )

with query_col4:
    st.button(
        "🌳 Parks", 
        use_container_width=True,
        on_click=set_query,
        args=(f"MATCH (c:City)<-[r:LOCATED_IN]-(p:Park) RETURN c, r, p LIMIT {st.session_state.graph_limit}",)
    )


st.markdown("<div style='margin-top: 16px;'></div>", unsafe_allow_html=True)

# Display current query
with st.expander("📝 Current Cypher Query", expanded=False):
    st.code(st.session_state.graph_query, language="cypher")

# Check if neo4j-viz is available
if not NEO4J_VIZ_AVAILABLE:
    st.error("📦 **neo4j-viz package not found**")
    st.markdown("""
    The Knowledge Graph visualization requires the `neo4j-viz` package.
    
    **To install, run this command in your terminal:**
    ```bash
    pip install neo4j-viz[neo4j]
    ```
    
    **Then restart your Streamlit app** (Ctrl+C and run `streamlit run app.py` again)
    
    **Alternative:** You can also view your graph by opening Neo4j Browser: [http://localhost:7474](http://localhost:7474)
    """)
    st.stop()

# Render graph using neo4j-viz
try:
    driver = ConnectionManager.get_neo4j_driver()
    
    if driver:
        with st.spinner("Loading graph visualization..."):
            # Ensure query has correct LIMIT from slider
            import re
            query = st.session_state.graph_query
            limit = st.session_state.graph_limit
            
            if "LIMIT" in query.upper():
                # Replace existing LIMIT with current slider value
                query = re.sub(r'(?i)LIMIT\s+\d+', f'LIMIT {limit}', query)
            else:
                # Append LIMIT if missing
                query += f" LIMIT {limit}"
            
            # Validate query before execution
            if not query.upper().strip().startswith(("MATCH", "CREATE", "MERGE", "CALL", "RETURN", "WITH", "UNWIND")):
                st.warning("⚠️ Please enter a valid Cypher query or a clearer natural language question.")
                st.stop()

            # Use Result.graph to get graph object (execute_query is on driver, not session)
            from neo4j import RoutingControl
            result = driver.execute_query(
                query,
                result_transformer_=Result.graph
            )
            
            # Create visualization - manually build to control captions
            from neo4j_viz import VisualizationGraph, Node, Relationship
            
            # Build nodes with proper captions
            viz_nodes = []
            for n in result.nodes:
                node_id = n.element_id if hasattr(n, 'element_id') else n.id
                props = dict(n.items())
                
                # Extract meaningful caption - prioritize travel-relevant properties
                caption = None
                for prop_key in ['name', 'brand', 'city', 'amenity', 'tourism', 'cuisine', 'craft']:
                    if prop_key in props and props[prop_key]:
                        caption = str(props[prop_key])
                        break
                
                # Fallback to node labels if no property found
                if not caption:
                    labels = list(n.labels) if hasattr(n, 'labels') else []
                    caption = labels[0] if labels else 'Node'
                
                # Truncate long captions
                caption = caption[:30]
                
                viz_nodes.append(Node(id=str(node_id), caption=caption, properties=props))
            
            # Build relationships
            viz_rels = []
            for r in result.relationships:
                start_id = r.start_node.element_id if hasattr(r.start_node, 'element_id') else r.start_node.id
                end_id = r.end_node.element_id if hasattr(r.end_node, 'element_id') else r.end_node.id
                viz_rels.append(Relationship(
                    source=str(start_id), 
                    target=str(end_id)
                ))
            
            # Create visualization
            viz = VisualizationGraph(nodes=viz_nodes, relationships=viz_rels)
            
            # Apply filters if selected
            if selected_node_types:
                # 1. Start with nodes that match the selected types
                matching_nodes = [n for n in result.nodes if any(label in selected_node_types for label in n.labels)]
                matching_node_ids = {n.element_id if hasattr(n, 'element_id') else n.id for n in matching_nodes}
                
                # 2. Find relationships connected to these nodes
                # We want to see relationships if at least one end is in our selected types
                filtered_rels = []
                related_node_ids = set()
                
                for r in result.relationships:
                    start_id = r.start_node.element_id if hasattr(r.start_node, 'element_id') else r.start_node.id
                    end_id = r.end_node.element_id if hasattr(r.end_node, 'element_id') else r.end_node.id
                    
                    # If BOTH ends are in matching_nodes, definitely keep
                    if start_id in matching_node_ids and end_id in matching_node_ids:
                        filtered_rels.append(r)
                    
                    # If we only filtered by specific types (e.g. just Cities), users usually want to see what's connected to them
                    # So if one end matches, we key the relationship AND the other node
                    elif start_id in matching_node_ids or end_id in matching_node_ids:
                        filtered_rels.append(r)
                        related_node_ids.add(start_id)
                        related_node_ids.add(end_id)

                # 3. Final set of nodes to display: matching nodes + any nodes connected to them via relationships
                final_node_ids_to_show = matching_node_ids.union(related_node_ids)
                
                # Rebuild visual nodes list based on final selection
                viz_nodes_filtered = []
                
                # Re-process all nodes to capture captions correctly for the filtered set
                for n in result.nodes:
                    node_id = n.element_id if hasattr(n, 'element_id') else n.id
                    if node_id in final_node_ids_to_show:
                        props = dict(n.items())
                        caption = None
                        for prop_key in ['name', 'brand', 'city', 'amenity', 'tourism', 'cuisine', 'craft']:
                            if prop_key in props and props[prop_key]:
                                caption = str(props[prop_key])
                                break
                        if not caption:
                            labels = list(n.labels) if hasattr(n, 'labels') else []
                            caption = labels[0] if labels else 'Node'
                        caption = caption[:30]
                        viz_nodes_filtered.append(Node(id=str(node_id), caption=caption, properties=props))

                viz_rels_filtered = []
                for r in filtered_rels:
                    start_id = r.start_node.element_id if hasattr(r.start_node, 'element_id') else r.start_node.id
                    end_id = r.end_node.element_id if hasattr(r.end_node, 'element_id') else r.end_node.id
                    viz_rels_filtered.append(Relationship(
                        source=str(start_id), 
                        target=str(end_id)
                    ))
                
                viz = VisualizationGraph(nodes=viz_nodes_filtered, relationships=viz_rels_filtered)
                st.info(f"📊 Filtered: Showing {len(viz_nodes_filtered)} matching & connected nodes")


                

            else:
                st.info(f"📊 Loaded {len(viz_nodes)} nodes and {len(viz_rels)} relationships")
            
            # Apply visual customizations
            if color_scheme == "By Label":
                viz.color_nodes(field="caption")
            elif color_scheme == "Single Color":
                # All nodes same color
                pass
            
            # Apply node sizing
            if node_size_by == "By Degree":
                # Size by number of connections (would need to calculate)
                pass
            
            
            # Choose layout
            layout_type = Layout.FORCE_DIRECTED if layout_option == "Force Directed" else Layout.HIERARCHICAL
            
            # Render
            html = viz.render(
                width="100%",
                height="650px",
                layout=layout_type,
                show_hover_tooltip=show_tooltips,
                max_allowed_nodes=1000
            )
            
            # Display in Streamlit
            st.components.v1.html(html.data, height=670, scrolling=False)
                
    else:
        st.error("❌ Could not connect to Neo4j. Please check your connection settings.")
        
except Exception as e:
    st.error(f"❌ Error rendering graph: {str(e)}")
    st.info("""
    **Troubleshooting:**
    - Check your Cypher query syntax
    - Ensure Neo4j is running
    - Verify connection credentials in `.streamlit/secrets.toml`
    - **Important**: Include relationships in your RETURN statement for connected graphs
    
    **Example queries:**
    ```cypher
    MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 50
    MATCH (c:City)<-[r:LOCATED_IN]-(a) RETURN c, r, a LIMIT 100
    MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 100
    ```
    """)

# Legend
st.markdown("<div style='margin-top: 24px;'></div>", unsafe_allow_html=True)

with st.expander("ℹ️ About the Knowledge Graph"):
    st.markdown(f"""
    **Database Overview:**
    - **{stats['total_nodes']:,}** total nodes across multiple types
    - **{stats['total_relationships']:,}** relationships connecting entities
    - **{stats['total_cities']:,}** cities in the database
    - **{stats['total_attractions']:,}** attractions and points of interest
    
    **Node Types:**
    {', '.join(node_types)}
    
    **Relationship Types:**
    LOCATED_IN, OPERATED_BY, BRANDED_AS, IN_STATE, IN_COUNTRY, MEMBER_OF
    
    **Visualization Features:**
    - Interactive graph with drag, zoom, and pan
    - Hover over nodes to see properties
    - Color-coded by node type
    - Multiple layout algorithms
    - Export capability
    """)

with st.expander("🎯 How to Use"):
    st.markdown("""
    **Explore the graph:**
    - 🔍 **Custom Query**: Enter any Cypher query in the search bar
    - 🎯 **Quick Queries**: Use preset buttons for common queries
    - ⚙️ **Options**: Adjust layout, limits, and tooltips
    - 🖱️ **Interact**: Click and drag nodes, zoom with scroll
    
    **Cypher Query Examples:**
    ```cypher
    // All nodes
    MATCH (n) RETURN n LIMIT 50
    
    // Cities and attractions
    MATCH (c:City)<-[:LOCATED_IN]-(a:Attraction)
    RETURN c, a LIMIT 100
    
    // Specific city
    MATCH (c:City {name: "Boston"})<-[:LOCATED_IN]-(a)
    RETURN c, a
    
    // All relationships
    MATCH (n)-[r]->(m)
    RETURN n, r, m LIMIT 100
    ```
    """)
