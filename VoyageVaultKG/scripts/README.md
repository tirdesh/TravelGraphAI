# Scripts Directory

This directory contains all scripts organized by category.

## 📁 Directory Structure

```
scripts/
├── core/                          # Core import scripts (REQUIRED)
│   └── osm_to_neo4j_travel_hierarchical.py
├── enrichment/                    # Data enrichment scripts (OPTIONAL)
│   ├── enrich_from_data_gen.py
│   ├── enrich_restaurants_from_data_gen.py
│   ├── enrich_cuisine_from_relationship.py
│   ├── enrich_specific_nodes.py
│   ├── populate_city_coordinates.py
│   ├── fix_city_names.py
│   ├── import_restaurants_from_data_gen.py
│   ├── enrich_city_data.py
│   └── add_spatial_relationships.py
├── diagnostic/                   # Diagnostic and verification scripts (OPTIONAL)
│   ├── test_neo4j_connection.py
│   ├── check_database_status.py
│   ├── check_database_comprehensive.py
│   ├── check_boston_attractions.py
│   ├── check_osm_pbf.py
│   ├── explore_database.py
│   └── check_city_organization.py
├── data_quality/                  # Data quality and fix scripts (OPTIONAL)
│   ├── fix_normalization_issues.py
│   ├── merge_duplicate_cities.py
│   ├── ensure_poi_city_relationships.py
│   ├── find_duplicate_cities.py
│   ├── check_city_state_normalization.py
│   ├── fix_incorrect_city_relationships.py
│   ├── link_missing_city_relationships.py
│   └── update_missing_city_data.py
├── queries/                       # Query execution scripts (OPTIONAL)
│   ├── run_common_queries.py
│   ├── run_natural_language_queries.py
│   └── fixed_queries.py
└── utilities/                     # Utility scripts (OPTIONAL)
    ├── find_restaurants_in_graph.py
    ├── find_unmatched_attractions.py
    ├── export_graph_to_json.py
    └── import_graph_from_json.py
```

## 🎯 Core Scripts (Required)

**Location:** `scripts/core/`

These are the essential scripts needed to build the knowledge graph:

- **`osm_to_neo4j_travel_hierarchical.py`** - Main OSM to Neo4j import script

See main `README.md` for usage instructions.

## 📦 Enrichment Scripts (Optional)

**Location:** `scripts/enrichment/`

Scripts that add additional data to the knowledge graph:

### Data Generation Enrichment
- `enrich_from_data_gen.py` - Enriches existing nodes from data_gen.txt
- `import_restaurants_from_data_gen.py` - Imports restaurants from data_gen.txt
- `enrich_restaurants_from_data_gen.py` - Enriches restaurant nodes
- `enrich_specific_nodes.py` - Enriches specific nodes by name/ID

### Relationship Enrichment
- `enrich_cuisine_from_relationship.py` - Adds cuisine relationships
- `add_spatial_relationships.py` - Creates spatial relationships (NEARBY, etc.)

### City/Geography Enrichment
- `populate_city_coordinates.py` - Adds coordinates to city nodes
- `fix_city_names.py` - Fixes city name inconsistencies
- `enrich_city_data.py` - Enriches city nodes with additional data

## 🔍 Diagnostic Scripts (Optional)

**Location:** `scripts/diagnostic/`

Scripts to verify, check, and explore the knowledge graph:

- `test_neo4j_connection.py` - Test Neo4j connection
- `check_database_status.py` - Check database status and counts
- `check_database_comprehensive.py` - Comprehensive database audit
- `check_boston_attractions.py` - Check if specific attractions exist
- `check_osm_pbf.py` - Check OSM PBF file contents
- `explore_database.py` - Interactive database exploration
- `check_city_organization.py` - Check city organization and relationships

## 🛠️ Data Quality Scripts (Optional)

**Location:** `scripts/data_quality/`

Scripts to fix data quality issues:

### Normalization
- `fix_normalization_issues.py` - Fix data normalization problems
- `check_city_state_normalization.py` - Check normalization status

### Duplicate Handling
- `find_duplicate_cities.py` - Find duplicate city nodes
- `merge_duplicate_cities.py` - Merge duplicate cities

### Relationship Fixes
- `ensure_poi_city_relationships.py` - Ensure POI-city relationships exist
- `fix_incorrect_city_relationships.py` - Fix incorrect relationships
- `link_missing_city_relationships.py` - Link missing relationships
- `update_missing_city_data.py` - Update missing city data

## 📊 Query Scripts (Optional)

**Location:** `scripts/queries/`

Scripts to run common queries:

- `run_common_queries.py` - Run common Cypher queries
- `run_natural_language_queries.py` - Run natural language queries
- `fixed_queries.py` - Fixed query examples

## 🔧 Utility Scripts (Optional)

**Location:** `scripts/utilities/`

General utility scripts:

- `find_restaurants_in_graph.py` - Find restaurants in the graph
- `find_unmatched_attractions.py` - Find unmatched attractions
- `export_graph_to_json.py` - Export graph to JSON format
- `import_graph_from_json.py` - Import graph from JSON format

## 📝 Usage

All scripts can be run from the `VoyageVaultKG` directory:

```bash
# Core import
python3 scripts/core/osm_to_neo4j_travel_hierarchical.py file.osm.pbf

# Diagnostic
python3 scripts/diagnostic/test_neo4j_connection.py

# Enrichment
python3 scripts/enrichment/enrich_from_data_gen.py

# Data quality
python3 scripts/data_quality/fix_normalization_issues.py

# Queries
python3 scripts/queries/run_common_queries.py

# Utilities
python3 scripts/utilities/export_graph_to_json.py
```

## ⚙️ Configuration

All scripts use the same configuration file:
- `config/neo4j_config.py` (create from `config/neo4j_config.py.template`)

Scripts automatically find the config file relative to their location.

## 📚 Documentation

For detailed information about each script category, see:
- Main `README.md` - Overview and quick start
- `SETUP.md` - Detailed setup instructions
- Individual script files contain docstrings with usage information
