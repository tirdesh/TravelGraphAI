# Tools Overview

Complete guide to all available tools in the Knowledge Graph Core package.

## 📊 Summary

- **Core Scripts:** 1 (Required)
- **Enrichment Scripts:** 9 (Optional)
- **Diagnostic Scripts:** 7 (Optional)
- **Data Quality Scripts:** 8 (Optional)
- **Query Scripts:** 3 (Optional)
- **Utility Scripts:** 4 (Optional)
- **Total:** 32 scripts

## 🎯 Core Scripts (Required)

### `scripts/core/osm_to_neo4j_travel_hierarchical.py`
**Purpose:** Main OSM to Neo4j import script

**What it does:**
- Imports OSM PBF data into Neo4j
- Creates geography hierarchy (Country → State → City)
- Processes nodes, ways, and relations
- Applies WorldKG ontology
- Creates LOCATED_IN relationships

**Usage:**
```bash
python3 scripts/core/osm_to_neo4j_travel_hierarchical.py file.osm.pbf [StateName]
```

**Required:** ✅ Yes - This is the only required script

---

## 📦 Enrichment Scripts (Optional)

Add additional data to your knowledge graph.

### Data Generation Enrichment
- **`enrich_from_data_gen.py`** - Enriches nodes from data_gen.txt
- **`import_restaurants_from_data_gen.py`** - Imports restaurants from data_gen.txt
- **`enrich_restaurants_from_data_gen.py`** - Enriches restaurant nodes
- **`enrich_specific_nodes.py`** - Enriches specific nodes by name/ID

### Relationship Enrichment
- **`enrich_cuisine_from_relationship.py`** - Adds cuisine relationships
- **`add_spatial_relationships.py`** - Creates spatial relationships (NEARBY)

### City/Geography Enrichment
- **`populate_city_coordinates.py`** - Adds coordinates to cities
- **`fix_city_names.py`** - Fixes city name inconsistencies
- **`enrich_city_data.py`** - Enriches city nodes

**Location:** `scripts/enrichment/`

**When to use:** After core import, to add external data

**See:** `scripts/enrichment/README.md` for details

---

## 🔍 Diagnostic Scripts (Optional)

Verify, check, and explore your knowledge graph.

### Connection & Status
- **`test_neo4j_connection.py`** - Test Neo4j connection
- **`check_database_status.py`** - Check database status
- **`check_database_comprehensive.py`** - Comprehensive audit

### Data Verification
- **`check_boston_attractions.py`** - Check specific attractions
- **`check_osm_pbf.py`** - Check OSM PBF file contents

### Exploration
- **`explore_database.py`** - Interactive exploration
- **`check_city_organization.py`** - Check city organization

**Location:** `scripts/diagnostic/`

**When to use:** Before/after import, troubleshooting

**See:** `scripts/diagnostic/README.md` for details

---

## 🛠️ Data Quality Scripts (Optional)

Fix data quality issues and maintain integrity.

### Normalization
- **`fix_normalization_issues.py`** - Fix normalization problems
- **`check_city_state_normalization.py`** - Check normalization

### Duplicate Handling
- **`find_duplicate_cities.py`** - Find duplicate cities
- **`merge_duplicate_cities.py`** - Merge duplicates

### Relationship Fixes
- **`ensure_poi_city_relationships.py`** - Ensure POI-city relationships
- **`fix_incorrect_city_relationships.py`** - Fix incorrect relationships
- **`link_missing_city_relationships.py`** - Link missing relationships
- **`update_missing_city_data.py`** - Update missing city data

**Location:** `scripts/data_quality/`

**When to use:** After import, maintenance, troubleshooting

**See:** `scripts/data_quality/README.md` for details

---

## 📊 Query Scripts (Optional)

Run common queries and examples.

- **`run_common_queries.py`** - Run common Cypher queries
- **`run_natural_language_queries.py`** - Run natural language queries
- **`fixed_queries.py`** - Fixed query examples

**Location:** `scripts/queries/`

**When to use:** After import, to explore data

---

## 🔧 Utility Scripts (Optional)

General utility functions.

- **`find_restaurants_in_graph.py`** - Find restaurants
- **`find_unmatched_attractions.py`** - Find unmatched attractions
- **`export_graph_to_json.py`** - Export graph to JSON
- **`import_graph_from_json.py`** - Import graph from JSON

**Location:** `scripts/utilities/`

**When to use:** As needed for specific tasks

---

## 🚀 Typical Workflow

### 1. Initial Setup
```bash
# Test connection
python3 scripts/diagnostic/test_neo4j_connection.py

# Check OSM file
python3 scripts/diagnostic/check_osm_pbf.py file.osm.pbf
```

### 2. Core Import
```bash
# Import OSM data
python3 scripts/core/osm_to_neo4j_travel_hierarchical.py file.osm.pbf
```

### 3. Verification
```bash
# Check status
python3 scripts/diagnostic/check_database_status.py

# Comprehensive audit
python3 scripts/diagnostic/check_database_comprehensive.py
```

### 4. Data Quality
```bash
# Fix normalization
python3 scripts/data_quality/fix_normalization_issues.py

# Ensure relationships
python3 scripts/data_quality/ensure_poi_city_relationships.py
```

### 5. Enrichment (Optional)
```bash
# Add spatial relationships
python3 scripts/enrichment/add_spatial_relationships.py

# Enrich from external data
python3 scripts/enrichment/enrich_from_data_gen.py
```

### 6. Exploration
```bash
# Run queries
python3 scripts/queries/run_common_queries.py

# Explore database
python3 scripts/diagnostic/explore_database.py
```

---

## 📋 Quick Reference

| Category | Count | Required? | Location |
|----------|-------|-----------|----------|
| Core | 1 | ✅ Yes | `scripts/core/` |
| Enrichment | 9 | ❌ No | `scripts/enrichment/` |
| Diagnostic | 7 | ❌ No | `scripts/diagnostic/` |
| Data Quality | 8 | ❌ No | `scripts/data_quality/` |
| Queries | 3 | ❌ No | `scripts/queries/` |
| Utilities | 4 | ❌ No | `scripts/utilities/` |

---

## 📚 Documentation

- **Main README:** `README.md` - Overview and quick start
- **Setup Guide:** `SETUP.md` - Detailed setup instructions
- **Scripts Overview:** `scripts/README.md` - All scripts organized
- **Category READMEs:** Each category has its own README
- **Required Scripts:** `REQUIRED_SCRIPTS_FOR_KG.md` - Detailed analysis

---

## ⚙️ Configuration

All scripts use the same configuration:
- **File:** `config/neo4j_config.py`
- **Template:** `config/neo4j_config.py.template`

Scripts automatically find the config file relative to their location.

---

## 💡 Tips

1. **Start simple:** Use only core script for initial import
2. **Verify first:** Run diagnostic scripts before enrichment
3. **Backup:** Always backup before running fix/enrichment scripts
4. **Test:** Test scripts on small datasets first
5. **Read docs:** Check individual script docstrings for details

---

**Ready to use?** Start with the core import, then explore optional tools as needed!
