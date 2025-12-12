# Diagnostic Scripts

Scripts to verify, check, and explore the knowledge graph.

## Available Scripts

### Connection Testing

#### `test_neo4j_connection.py`
Tests Neo4j connection and configuration.
- Verifies connection parameters
- Tests database access
- Shows connection status

**Usage:**
```bash
python3 scripts/diagnostic/test_neo4j_connection.py
```

### Database Status

#### `check_database_status.py`
Checks database status and basic statistics.
- Node counts by type
- Relationship counts
- Basic statistics

**Usage:**
```bash
python3 scripts/diagnostic/check_database_status.py
```

#### `check_database_comprehensive.py`
Comprehensive database audit.
- Detailed statistics
- Data quality checks
- Relationship analysis
- Missing data detection

**Usage:**
```bash
python3 scripts/diagnostic/check_database_comprehensive.py
```

### Data Verification

#### `check_boston_attractions.py`
Checks if specific Boston attractions exist in the database.
- Verifies famous attractions
- Reports missing entities

**Usage:**
```bash
python3 scripts/diagnostic/check_boston_attractions.py
```

#### `check_osm_pbf.py`
Checks OSM PBF file contents before import.
- Lists entities in file
- Shows statistics
- Useful for previewing data

**Usage:**
```bash
python3 scripts/diagnostic/check_osm_pbf.py [file.osm.pbf]
```

### Exploration

#### `explore_database.py`
Interactive database exploration tool.
- Browse nodes and relationships
- Search entities
- Query examples

**Usage:**
```bash
python3 scripts/diagnostic/explore_database.py
```

#### `check_city_organization.py`
Checks city organization and relationships.
- Verifies geography hierarchy
- Checks city-state relationships
- Reports issues

**Usage:**
```bash
python3 scripts/diagnostic/check_city_organization.py
```

## When to Use

- **Before import:** Use `test_neo4j_connection.py` and `check_osm_pbf.py`
- **After import:** Use `check_database_status.py` or `check_database_comprehensive.py`
- **Troubleshooting:** Use `explore_database.py` to investigate issues
- **Verification:** Use `check_boston_attractions.py` to verify specific data

## Prerequisites

- Neo4j database (for most scripts)
- Configuration file: `config/neo4j_config.py`
- OSM PBF file (for `check_osm_pbf.py`)

## Output

Diagnostic scripts typically output:
- Connection status
- Statistics and counts
- Warnings and errors
- Recommendations
