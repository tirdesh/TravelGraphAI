# Travel Planner with Neo4j Aura Knowledge Graph

This project is a travel planning system that uses Neo4j Aura (cloud-hosted Neo4j database) to store and query a knowledge graph of travel destinations, attractions, and their relationships.

## Features

- **Knowledge Graph Creation**: Automatically builds knowledge graphs from travel destination data
- **Place Recommendations**: Uses graph relationships to recommend places based on user preferences
- **Event Planning**: Creates detailed travel itineraries
- **Graph Validation**: Validates knowledge graph triples using LLM
- **Triple Classification**: Classifies and validates relationships in the knowledge graph
- **Relation & Entity Prediction**: Predicts missing relationships and entities

## Prerequisites

- Python 3.8+
- Neo4j Aura account (free tier available)
- Google Maps API key
- Gemini API key

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Set Up Neo4j Aura

1. Create a free account at [Neo4j Aura](https://neo4j.com/cloud/aura/)
2. Create a new database instance
3. Copy your connection URI, username, and password

### 3. Configure Environment Variables

Create a `.env` file in the project root:

```env
# Neo4j Aura Configuration
NEO4J_URI=neo4j+s://xxxxx.databases.neo4j.io
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password_here

# Google Maps API
GMAPS_API_KEY=your_google_maps_api_key

# Gemini API
GEMINI_API_KEY=your_gemini_api_key
```

**Important**: The Neo4j URI format for Aura is:
- `neo4j+s://xxxxx.databases.neo4j.io` (secure connection)

## Project Structure

```
TravelPlanner/
├── main.py                      # 🚀 Main entry point - Run this file!
├── travel.py                    # Core travel knowledge graph functions
├── travel_triples.py            # Triple classification, prediction, and pre-validation
├── neo4j_utils.py               # Neo4j connection and utilities
├── requirements.txt             # Python dependencies
└── README.md                    # This file
```

## Quick Start

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up environment variables** in `.env`:
   ```env
   NEO4J_URI=neo4j+s://xxxxx.databases.neo4j.io
   NEO4J_USER=neo4j
   NEO4J_PASSWORD=your_password
   GMAPS_API_KEY=your_google_maps_key
   GEMINI_API_KEY=your_gemini_key
   ```

3. **Run the main file:**
   ```bash
   python main.py
   ```

4. **Enter your destination** when prompted!

### Running the Web Application (Streamlit)

1. **Install dependencies** (if not already done):
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up environment variables** in `.env` (same as above)

3. **Run the Streamlit app:**
   ```bash
   streamlit run app.py
   ```

4. **Open your browser** - Streamlit will automatically open the app at `http://localhost:8501`

The web app provides an interactive interface with:
- Sidebar for entering travel preferences
- Real-time progress indicators
- Interactive place recommendations with expandable details
- Map visualization of recommended places (if coordinates available)
- Export functionality for places and itineraries
- Better error handling and user-friendly messages

## Features

- ✅ **Smart Caching**: Places data cached for 7 days, Wikipedia for 30 days
- ✅ **Pre-Validation**: All triples validated before saving to Neo4j
- ✅ **Simple Input**: Just enter a location - no complex forms
- ✅ **Automatic Updates**: Data refreshes automatically when stale

## Usage

### Quick Start - Single Command

Simply run the main file:

```bash
python main.py
```

The system will:
1. Ask you for a travel destination
2. Check for cached data in Neo4j (places < 7 days, Wikipedia < 30 days)
3. Fetch new data only when needed
4. Build knowledge graph with pre-validation
5. Recommend places and create an event plan

**Example Session:**
```
📍 Enter your travel destination: Boston

🌍 Planning travel for: Boston
✅ Connected to Neo4j Aura

📊 Step 1: Building Knowledge Graph with Pre-Validation
✅ Using cached places data for Boston (age: 2 days)
✅ Using cached Wikipedia data for Faneuil Hall (age: 5 days)
...
```

### Advanced Usage

For programmatic access, import functions from the modules:

```python
from travel import initialize_graph, get_top_k_places, event_planner
from main import get_or_fetch_places, get_or_fetch_wikipedia

G = initialize_graph()

# Use cached data functions
places = get_or_fetch_places(G, "Boston")
wiki = get_or_fetch_wikipedia(G, "Faneuil Hall")

G.close()
```

## Understanding the Travel Files

### `travel.py` - Core Module
**Purpose**: Main module containing all core functionality for building and querying the knowledge graph.

**Key Functions**:
- `initialize_graph()`: Creates Neo4j connection
- `get_maps_places()`: Fetches places from Google Maps API
- `get_wikipedia_info()`: Retrieves Wikipedia descriptions
- `extract_knowledge_from_gemini()`: Uses Gemini LLM to extract knowledge graph triples
- `generate_knowledge_graph()`: Builds knowledge graph from destination data
- `get_top_k_places()`: Recommends places based on user preferences
- `event_planner()`: Creates detailed travel itineraries
- `plot_knowledge_graph()`: Visualizes the graph

**When to use**: 
- Import as a module in other scripts
- Run directly for basic travel planning demo
- Use individual functions in custom scripts

**Example Usage**:
```python
from travel import initialize_graph, get_top_k_places, event_planner

G = initialize_graph()
user_data = {
    "destination": "Boston",
    "budget": "$2000",
    "description": "Historical sites"
}
places, G = get_top_k_places(user_data, [], G)
G.close()
```

---

### `travel_triples.py` - Knowledge Graph Completion with Pre-Validation
**Purpose**: Advanced knowledge graph operations with **pre-validation** before saving to Neo4j, plus triple classification, relation prediction, and entity prediction.

**Key Functions**:
- `validate_triple()`: Validates a triple using LLM before adding to graph
- `validate_relation_type()`: Checks if relation type is valid
- `generate_knowledge_graph_with_validation()`: Builds graph with pre-validation (only valid triples are saved)
- `classify_triple()`: Validates if a triple (node1, relation, node2) is correct
- `batch_classify_triples()`: Classifies multiple triples at once
- `predict_relation()`: Predicts the relationship between two entities
- `predict_entity()`: Predicts missing entities in triples
- `evaluate_kg_completion()`: Evaluates knowledge graph completion performance
- `demo_kg_completion()`: Complete demo with pre-validation and all validation features

**When to use**:
- **Primary use**: Building knowledge graphs with quality control (pre-validation)
- Validate knowledge graph quality
- Predict missing relationships
- Evaluate graph completeness
- Research and analysis of graph structure

**Key Feature**: All triples are validated **before** being saved to Neo4j, ensuring only high-quality data enters the knowledge graph.

**Example Usage**:
```python
from travel_triples import classify_triple, predict_relation
from travel import initialize_graph

G = initialize_graph()

# Classify a triple
result = classify_triple(G, "Boston Common", "LOCATED_IN", "Boston", use_llm=True)
print(f"Classification: {result['classification']}, Confidence: {result['confidence']}")

# Predict relation between two entities
prediction = predict_relation(G, "Faneuil Hall", "Boston", use_llm=True, top_k=3)
print(f"Predicted relations: {prediction['predictions']}")

G.close()
```

**Run the demo**:
```bash
python travel_triples.py
```
This will:
1. **Build a knowledge graph for Boston WITH pre-validation** (only valid triples saved to Neo4j)
2. Show pre-validation statistics (accepted/rejected triples)
3. Extract real triples from the validated graph
4. Classify triples (CORRECT/INCORRECT)
5. Predict relations between entities
6. Predict missing entities
7. Calculate evaluation metrics

**Pre-Validation Process**:
- Each triple is validated using LLM before being added to Neo4j
- Relation types are checked against a valid list
- Only triples that pass validation are saved to the knowledge graph
- Validation statistics are displayed showing acceptance/rejection rates

---

## Quick Start Guide

### Scenario 1: Basic Travel Planning
**Use**: `travel.py`
```bash
python travel.py
```
This creates a knowledge graph and recommends places for Boston.

### Scenario 2: Build Graph with Pre-Validation
**Use**: `travel_triples.py`
```bash
python travel_triples.py
```
This builds a graph with pre-validation (only valid triples are saved to Neo4j) and then validates existing triples using classification and prediction.

## Workflow Comparison

| Feature | `travel.py` | `travel_triples.py` |
|---------|-------------|---------------------|
| Graph Creation | ✅ Yes | ✅ Yes (with pre-validation) |
| Place Recommendations | ✅ Yes | ✅ Yes |
| Event Planning | ✅ Yes | ✅ Yes |
| Triple Classification | ❌ No | ✅ Yes |
| Relation Prediction | ❌ No | ✅ Yes |
| Entity Prediction | ❌ No | ✅ Yes |
| **Pre-validation** | ❌ No | ✅ **Yes (before saving to Neo4j)** |
| Evaluation Metrics | ❌ No | ✅ Yes |

## Best Practices

1. **Start with `travel.py`**: Use this for basic travel planning and graph creation
2. **Use `travel_triples.py`** for: Quality-controlled graph construction with pre-validation, research, validation, and graph analysis
3. **Always close connections**: Call `G.close()` when done
4. **Handle errors**: Wrap Neo4j operations in try-except blocks
5. **Pre-validation**: Use `travel_triples.py` when you want to ensure only valid triples are saved to Neo4j

## Neo4j Graph Schema

### Nodes
- **Properties**:
  - `key`: Unique identifier (sanitized name)
  - `name`: Display name
  - `type`: Node type (e.g., "Attraction", "Landmark", "Event")

### Relationships
- **Properties**:
  - `relation`: Relationship type (e.g., "LOCATED_IN", "KNOWN_FOR", "NEARBY_ATTRACTION")
  - `attributes`: JSON string with additional metadata

### Example Cypher Queries

**Get all attractions in a destination:**
```cypher
MATCH (n {type: "Attraction"})
RETURN n.name, n.type
LIMIT 10
```

**Find relationships between places:**
```cypher
MATCH (n1)-[r]->(n2)
WHERE n1.name CONTAINS "Museum"
RETURN n1.name, r.relation, n2.name
```

**Get shortest path between two places:**
```cypher
MATCH path = shortestPath((n1 {key: "boston_common"})-[*..10]-(n2 {key: "faneuil_hall"}))
RETURN path
```

## Key Differences from NetworkX Version

1. **Persistent Storage**: Data is stored in Neo4j Aura cloud database, not in-memory
2. **Scalability**: Can handle much larger graphs
3. **Query Language**: Uses Cypher instead of Python graph operations
4. **Connection Management**: Requires explicit connection setup and cleanup
5. **Visualization**: Converts Neo4j data to NetworkX for matplotlib visualization

## Troubleshooting

### Connection Issues

If you encounter connection errors:
1. Verify your Neo4j Aura credentials in `.env`
2. Check that your database is running in Neo4j Aura console
3. Ensure your IP is whitelisted (if required by your Aura instance)
4. Verify the URI format: should start with `neo4j+s://`

### Performance

- For large graphs, consider using indexes:
  ```cypher
  CREATE INDEX node_key_index FOR (n) ON (n.key)
  ```
- Use `LIMIT` clauses in queries to avoid loading too much data
- Close connections properly with `G.close()`

## License

This project is for educational purposes.

## Notes

- The code maintains backward compatibility with NetworkX for visualization purposes
- All graph operations are now performed using Cypher queries
- The `Neo4jGraph` class provides a NetworkX-like interface for easier migration

