# Required Scripts for Knowledge Graph Setup

This document identifies the **essential scripts** required to build and populate the Knowledge Graph from scratch, versus optional utility/enrichment scripts.

## 🎯 Core Required Scripts (Minimum Setup)

These are the **absolutely essential** scripts needed to build a functional knowledge graph:

### 1. **Main Import Script** ⭐ CRITICAL
**File:** `travel_app/scripts/osm_to_neo4j_travel_hierarchical.py`

**Purpose:** 
- Imports OSM (OpenStreetMap) PBF data into Neo4j
- Creates geography hierarchy: Country → State → City → Attractions
- Processes nodes, ways, and relations from OSM data
- Applies WorldKG ontology mapping for semantic classification
- Creates LOCATED_IN relationships between entities and cities

**Usage:**
```bash
cd travel_app
python3 scripts/osm_to_neo4j_travel_hierarchical.py ../massachusetts-251201.osm.pbf [StateName]
```

**Dependencies:**
- OSM PBF file (e.g., `massachusetts-251201.osm.pbf`)
- Neo4j database running
- Configuration: `travel_app/config/neo4j_config.py`
- Data files: `travel_app/data/OSM_Ontology_map_features.csv`, `travel_app/data/Key_List.csv`

**Note:** The README mentions `osm_to_neo4j_complete.py` but this file doesn't exist. The actual script is `osm_to_neo4j_travel_hierarchical.py`.

---

### 2. **Configuration File** ⭐ CRITICAL
**File:** `travel_app/config/neo4j_config.py`

**Purpose:**
- Defines Neo4j connection parameters (URI, user, password, database)
- Sets batch size and import settings

**Required Settings:**
```python
NEO4J_URI = "bolt://127.0.0.1:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "your_password"
NEO4J_DATABASE = "myworld"
```

---

### 3. **Required Data Files** ⭐ CRITICAL
**Location:** `travel_app/data/`

**Files:**
- `OSM_Ontology_map_features.csv` - Maps OSM tags to WorldKG ontology classes
- `Key_List.csv` - List of OSM property keys to extract
- `WorldKG_Ontolgy.ttl` - WorldKG ontology definition (TTL format)

These are loaded by the main import script to classify entities semantically.

---

## 🔧 Optional but Recommended Scripts

### 4. **Connection Test Script**
**File:** `travel_app/scripts/test_neo4j_connection.py`

**Purpose:** Verify Neo4j connection before running imports

**Usage:**
```bash
python3 scripts/test_neo4j_connection.py
```

---

### 5. **Database Status Check**
**File:** `travel_app/scripts/check_database_status.py`

**Purpose:** Check what data exists in the database after import

---

## 📦 Data Enrichment Scripts (Optional)

These scripts enrich the KG with additional data but are **NOT required** for basic setup:

### Root Level Enrichment Scripts:
- `enrich_from_data_gen.py` - Enriches existing nodes from `data_gen.txt`
- `import_restaurants_from_data_gen.py` - Imports restaurants from `data_gen.txt`
- `enrich_restaurants_from_data_gen.py` - Enriches restaurant nodes
- `enrich_cuisine_from_relationship.py` - Adds cuisine relationships
- `enrich_specific_nodes.py` - Enriches specific nodes
- `populate_city_coordinates.py` - Adds coordinates to city nodes
- `fix_city_names.py` - Fixes city name inconsistencies

### Relationship Extraction:
- `travel_app/scripts/poi_relationship_extractor/main.py` - Extracts POI relationships using LLM/APIs
  - Requires: Ollama, Google Places API key
  - Creates semantic relationships between POIs

---

## 🛠️ Utility/Diagnostic Scripts (Optional)

These are for maintenance, debugging, and data quality:

### Verification Scripts:
- `travel_app/scripts/check_boston_attractions.py` - Check if attractions exist
- `travel_app/scripts/check_osm_pbf.py` - Check OSM PBF file contents
- `travel_app/scripts/check_database_comprehensive.py` - Comprehensive database audit
- `travel_app/scripts/explore_database.py` - Explore database contents

### Data Quality Scripts:
- `travel_app/scripts/fix_normalization_issues.py` - Fix data normalization
- `travel_app/scripts/merge_duplicate_cities.py` - Merge duplicate city nodes
- `travel_app/scripts/ensure_poi_city_relationships.py` - Ensure POI-city relationships
- `travel_app/scripts/standardize_label_hierarchy.py` - Standardize node labels

### Export/Import Scripts:
- `travel_app/scripts/export_graph_to_json.py` - Export KG to JSON
- `travel_app/scripts/import_graph_from_json.py` - Import KG from JSON

### Query Scripts:
- `run_common_queries.py` - Run common Cypher queries
- `run_natural_language_queries.py` - Run natural language queries
- `fixed_queries.py` - Fixed query examples

---

## 📋 Setup Workflow (Minimum Required Steps)

### Step 1: Prerequisites
1. Install Python 3.8+ and create virtual environment
2. Install dependencies: `pip install -r requirements.txt`
3. Download OSM PBF file for your region (e.g., from Geofabrik)
4. Start Neo4j database

### Step 2: Configuration
1. Edit `travel_app/config/neo4j_config.py` with your Neo4j credentials
2. Verify data files exist in `travel_app/data/`

### Step 3: Import OSM Data
```bash
cd travel_app
python3 scripts/osm_to_neo4j_travel_hierarchical.py ../massachusetts-251201.osm.pbf
```

This single script will:
- Parse the OSM PBF file
- Extract travel-relevant entities (parks, museums, restaurants, hotels, etc.)
- Create geography hierarchy (Country → State → City)
- Create attraction nodes with properties
- Create LOCATED_IN relationships
- Apply WorldKG ontology labels

### Step 4: Verify Import (Optional)
```bash
python3 scripts/test_neo4j_connection.py
python3 scripts/check_database_status.py
```

---

## 🎯 Summary: What's Actually Required?

**For a basic working Knowledge Graph, you only need:**

1. ✅ **One main script:** `travel_app/scripts/osm_to_neo4j_travel_hierarchical.py`
2. ✅ **One config file:** `travel_app/config/neo4j_config.py`
3. ✅ **Three data files:** 
   - `travel_app/data/OSM_Ontology_map_features.csv`
   - `travel_app/data/Key_List.csv`
   - `travel_app/data/WorldKG_Ontolgy.ttl`
4. ✅ **Dependencies:** Installed via `requirements.txt`
5. ✅ **OSM PBF file:** Your region's OSM data file
6. ✅ **Neo4j database:** Running and accessible

**Everything else is optional enrichment, maintenance, or diagnostic tools.**

---

## 📊 Script Categories

| Category | Count | Required? | Purpose |
|----------|-------|-----------|---------|
| **Core Import** | 1 | ✅ YES | Main OSM → Neo4j import |
| **Configuration** | 1 | ✅ YES | Neo4j connection settings |
| **Data Files** | 3 | ✅ YES | Ontology mappings |
| **Enrichment** | ~10 | ❌ NO | Add external data |
| **Utilities** | ~50+ | ❌ NO | Maintenance, debugging |
| **Query Scripts** | ~5 | ❌ NO | Run queries |
| **POI Extractor** | ~15 | ❌ NO | Advanced relationship extraction |

---

## 🔍 Finding Scripts

- **Main scripts:** `travel_app/scripts/`
- **Root level scripts:** Project root (enrichment scripts)
- **Config:** `travel_app/config/`
- **Data:** `travel_app/data/`
- **Documentation:** Various `.md` files throughout project

---

## ⚠️ Important Notes

1. **`osm_to_neo4j_complete.py` doesn't exist** - The README references it, but the actual script is `osm_to_neo4j_travel_hierarchical.py`

2. **Legacy script:** `osm_to_neo4j_travel.py` exists but only processes nodes (not ways/relations), so it misses parks and areas

3. **State filtering:** The hierarchical script supports filtering by state name as an optional second argument

4. **Batch processing:** All scripts use batch processing for efficiency (configurable batch sizes)

5. **WorldKG ontology:** The system uses WorldKG ontology for semantic classification, which is why the CSV mapping files are required

---

## 🚀 Quick Start Command

```bash
# 1. Setup
cd travel_app
source ../venv/bin/activate  # or your venv
pip install -r ../requirements.txt

# 2. Configure
# Edit travel_app/config/neo4j_config.py with your Neo4j password

# 3. Import
python3 scripts/osm_to_neo4j_travel_hierarchical.py ../massachusetts-251201.osm.pbf

# 4. Done! Your KG is ready.
```

---

*Last Updated: Based on project structure analysis*
