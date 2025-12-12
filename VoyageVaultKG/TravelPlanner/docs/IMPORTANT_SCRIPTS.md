# Important Scripts in Travel Planner Project

This document outlines the key scripts in the Travel Planner project and their purposes.

## 📁 Project Structure

The project is organized into two main directories:

- **`src/`** - Core application scripts (main functionality)
- **`tools/`** - Maintenance and utility scripts

## 🚀 Core Application Scripts (`src/`)

### 1. **`src/main.py`** - Main Entry Point
**Purpose**: Primary entry point for the travel planning system
- **Key Features**:
  - Caches places data (refreshes if > 7 days old)
  - Caches Wikipedia data (refreshes if > 30 days old)
  - Pre-validates all triples before saving to Neo4j
  - Simple location-based input
- **Usage**: `python src/main.py` or `cd src && python main.py`
- **Key Functions**:
  - `get_or_fetch_places()` - Fetches/caches Google Maps places
  - `get_or_fetch_wikipedia()` - Fetches/caches Wikipedia data
  - `generate_knowledge_graph_with_validation_cached()` - Builds KG with validation
  - `get_graph_statistics()` - Returns graph metrics
  - `find_isolated_nodes()` - Finds nodes with no connections
  - `find_text_type_nodes()` - Finds text/description nodes

### 2. **`src/app.py`** - Streamlit Web Application
**Purpose**: Interactive web interface for travel planning
- **Key Features**:
  - User-friendly web UI with sidebar for inputs
  - Real-time progress indicators
  - Interactive place recommendations
  - Map visualization
  - Export functionality (JSON/text)
  - Itinerary generation with duration options
- **Usage**: `streamlit run src/app.py` or `cd src && streamlit run app.py`
- **Main Components**:
  - Destination input
  - Interests and must-visit places
  - Budget and duration selection
  - Recommended places display
  - Itinerary generation and display

### 3. **`src/travel.py`** - Core Travel Functions
**Purpose**: Core module for building and querying knowledge graphs
- **Key Functions**:
  - `initialize_graph()` - Creates Neo4j connection
  - `get_maps_places()` - Fetches places from Google Maps API
  - `get_wikipedia_info()` - Retrieves Wikipedia descriptions
  - `extract_knowledge_from_gemini()` - Uses LLM to extract KG triples
  - `generate_knowledge_graph()` - Builds knowledge graph from destination data
  - `get_top_k_places()` - Recommends places based on user preferences
  - `event_planner()` - Creates detailed travel itineraries
  - `plot_knowledge_graph()` - Visualizes the graph
  - `call_local_llm()` - Calls Ollama local LLM

### 4. **`src/travel_triples.py`** - Knowledge Graph Validation & Completion
**Purpose**: Advanced KG operations with pre-validation and completion tasks
- **Key Features**:
  - **Pre-validation**: Validates triples BEFORE saving to Neo4j
  - Triple classification (CORRECT/INCORRECT)
  - Relation prediction
  - Entity prediction
  - Evaluation metrics
- **Key Functions**:
  - `validate_triple()` - Validates single triple using LLM
  - `validate_triples_batch()` - Batch validation for efficiency
  - `validate_relation_type()` - Checks if relation type is valid
  - `generate_knowledge_graph_with_validation()` - Builds graph with pre-validation
  - `classify_triple()` - Classifies if triple is correct
  - `predict_relation()` - Predicts relationship between entities
  - `predict_entity()` - Predicts missing entities
  - `evaluate_kg_completion()` - Calculates evaluation metrics

### 5. **`src/neo4j_utils.py`** - Neo4j Connection & Operations
**Purpose**: Neo4j Aura connection management and graph operations
- **Key Class**: `Neo4jGraph`
- **Key Methods**:
  - `execute_query()` - Execute Cypher queries
  - `add_node()` - Add/update nodes
  - `add_edge()` - Add/update relationships
  - `has_node()` / `has_edge()` - Check existence
  - `get_node()` / `get_edge_data()` - Retrieve data
  - `get_neighbors()` - Get connected nodes
  - `shortest_path()` - Find paths between nodes
  - `number_of_nodes()` / `number_of_edges()` - Graph statistics
  - `add_nodes_batch()` / `add_edges_batch()` - Batch operations

## 🧹 Maintenance & Utility Scripts (`tools/`)

### 6. **`tools/clean_kg.py`** - Knowledge Graph Cleaning
**Purpose**: Identifies and removes invalid nodes from the knowledge graph
- **Removes**:
  - Isolated nodes (no connections)
  - Text type nodes (descriptions should be in attributes)
  - Nodes with missing required properties
  - Generic/meaningless node names
  - Duplicate nodes
- **Usage**: `python tools/clean_kg.py [--dry-run] [--validate-relationships] [--remove-system-nodes]`
- **Key Functions**:
  - `find_isolated_nodes()` - Finds nodes with no connections
  - `find_text_type_nodes()` - Finds description nodes
  - `find_invalid_property_nodes()` - Finds nodes with missing properties
  - `find_generic_name_nodes()` - Finds generic/meaningless names
  - `find_duplicate_nodes()` - Finds duplicate nodes

### 7. **`tools/validate_kg_intelligent.py`** - Intelligent KG Validation
**Purpose**: LLM-based validation of knowledge graph relationships
- **Features**:
  - Validates relationships in batches using LLM (per city context)
  - Identifies and removes invalid relationships
  - Removes orphaned nodes
  - Provides detailed validation reports
  - Saves progress and can resume
- **Usage**: `python tools/validate_kg_intelligent.py [--dry-run] [--city CITY_NAME] [--batch-size N]`
- **Key Functions**:
  - `get_all_cities()` - Gets all cities in KG
  - `get_relationships_for_city()` - Gets relationships for a city
  - `validate_relationships_batch()` - Batch validation with LLM
  - `remove_invalid_relationships()` - Removes invalid relationships
  - `remove_orphaned_nodes()` - Removes nodes without connections

### 8. **`tools/export_neo4j_to_json.py`** - Data Export
**Purpose**: Exports all Neo4j data to JSON files
- **Exports**:
  - All nodes with all properties
  - All relationships with all properties
  - Metadata about the export
- **Usage**: `python tools/export_neo4j_to_json.py`
- **Output**: Creates files in `llm_json/` directory:
  - `neo4j_export_YYYYMMDD_HHMMSS_nodes.json`
  - `neo4j_export_YYYYMMDD_HHMMSS_relationships.json`
  - `neo4j_export_YYYYMMDD_HHMMSS_metadata.json`
  - `neo4j_export_YYYYMMDD_HHMMSS_complete.json`

### 9. **`tools/import_json_to_neo4j.py`** - Data Import
**Purpose**: Imports JSON data back into Neo4j
- **Usage**: `python tools/import_json_to_neo4j.py [json_file]`
- **Features**:
  - Imports nodes and relationships from JSON
  - Handles duplicate detection
  - Preserves all properties

## 🔍 Verification Scripts

### 10. **`tools/verify_export_data.py`** - Export Verification
**Purpose**: Verifies exported JSON data integrity
- Checks if all nodes/relationships are exported
- Validates JSON structure
- Compares counts

### 11. **`tools/verify_export_import.py`** - Import/Export Round-trip Verification
**Purpose**: Verifies that export → import cycle preserves all data
- Exports data
- Imports it back
- Compares before/after counts

## 🎨 Utility Scripts

### 12. **`tools/check_colors_sample.py`** - Color Sampling
**Purpose**: Utility for checking color samples (likely for visualization)

### 13. **`tools/generate_large_kg.py`** - Large KG Generation
**Purpose**: Generates large knowledge graphs (for testing/scaling)

## 📊 Data Flow

```
User Input (destination, interests)
    ↓
src/main.py / src/app.py
    ↓
src/travel.py (fetch places, Wikipedia)
    ↓
src/travel_triples.py (extract & validate triples)
    ↓
src/neo4j_utils.py (save to Neo4j)
    ↓
src/travel.py (recommend places, create itinerary)
    ↓
Output (recommendations, itinerary)
```

## 🔄 Typical Workflow

1. **Start Application**: `python src/main.py` or `streamlit run src/app.py`
2. **Build Knowledge Graph**: Automatically builds KG with pre-validation
3. **Get Recommendations**: Uses KG to recommend places
4. **Create Itinerary**: Generates detailed travel plan
5. **Maintain KG**: Use `tools/clean_kg.py` and `tools/validate_kg_intelligent.py` periodically
6. **Export/Import**: Use `tools/export_neo4j_to_json.py` for backups

## 📝 Key Configuration

All scripts use environment variables from `.env`:
- `NEO4J_URI` - Neo4j Aura connection URI
- `NEO4J_USER` - Neo4j username
- `NEO4J_PASSWORD` - Neo4j password
- `GMAPS_API_KEY` - Google Maps API key
- `GEMINI_API_KEY` - Gemini API key (if using cloud LLM)

## 🎯 Most Important Scripts for Users

1. **`src/app.py`** - For interactive web interface
2. **`src/main.py`** - For command-line usage
3. **`src/travel.py`** - Core functionality (imported by others)
4. **`src/neo4j_utils.py`** - Database operations (imported by others)

## 🛠️ Most Important Scripts for Maintenance

1. **`tools/clean_kg.py`** - Clean invalid nodes
2. **`tools/validate_kg_intelligent.py`** - Validate relationships
3. **`tools/export_neo4j_to_json.py`** - Backup data
4. **`tools/import_json_to_neo4j.py`** - Restore data

