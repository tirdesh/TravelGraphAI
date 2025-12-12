# Enrichment Scripts

Scripts to enrich the knowledge graph with additional data from external sources.

## Available Scripts

### Data Generation Enrichment

#### `enrich_from_data_gen.py`
Enriches existing nodes from `data_gen.txt` file.
- Matches nodes by name and coordinates
- Adds missing properties safely
- Creates relationships (IS_PART_OF, NEARBY, etc.)

**Usage:**
```bash
python3 scripts/enrichment/enrich_from_data_gen.py [data_gen.txt]
```

#### `import_restaurants_from_data_gen.py`
Imports restaurants from `data_gen.txt` as new Restaurant nodes.
- Creates nodes with properties
- Creates LOCATED_IN, SERVES_CUISINE, NEARBY relationships

**Usage:**
```bash
python3 scripts/enrichment/import_restaurants_from_data_gen.py [data_gen.txt]
```

#### `enrich_restaurants_from_data_gen.py`
Enriches existing restaurant nodes from `data_gen.txt`.
- Updates properties
- Adds missing relationships

**Usage:**
```bash
python3 scripts/enrichment/enrich_restaurants_from_data_gen.py [data_gen.txt]
```

#### `enrich_specific_nodes.py`
Enriches specific nodes by name or ID.
- Targeted enrichment
- Useful for fixing individual nodes

**Usage:**
```bash
python3 scripts/enrichment/enrich_specific_nodes.py
```

### Relationship Enrichment

#### `enrich_cuisine_from_relationship.py`
Adds cuisine relationships to restaurants.
- Creates SERVES_CUISINE relationships
- Links restaurants to cuisine types

**Usage:**
```bash
python3 scripts/enrichment/enrich_cuisine_from_relationship.py
```

#### `add_spatial_relationships.py`
Creates spatial relationships between entities.
- NEARBY relationships
- Distance-based connections

**Usage:**
```bash
python3 scripts/enrichment/add_spatial_relationships.py
```

### City/Geography Enrichment

#### `populate_city_coordinates.py`
Adds coordinates to city nodes that are missing them.
- Geocodes city names
- Updates latitude/longitude properties

**Usage:**
```bash
python3 scripts/enrichment/populate_city_coordinates.py
```

#### `fix_city_names.py`
Fixes city name inconsistencies.
- Normalizes city names
- Merges duplicates

**Usage:**
```bash
python3 scripts/enrichment/fix_city_names.py
```

#### `enrich_city_data.py`
Enriches city nodes with additional data.
- Adds missing properties
- Updates city information

**Usage:**
```bash
python3 scripts/enrichment/enrich_city_data.py
```

## Prerequisites

- Neo4j database with imported OSM data
- Configuration file: `config/neo4j_config.py`
- For data_gen scripts: `data_gen.txt` file (if applicable)

## Notes

- Enrichment scripts are **optional** - the core import works without them
- Run enrichment scripts **after** the main import
- Some scripts may require additional data files (e.g., `data_gen.txt`)
- Always backup your database before running enrichment scripts

## Order of Execution

Recommended order:
1. Core import (`scripts/core/osm_to_neo4j_travel_hierarchical.py`)
2. City enrichment (`populate_city_coordinates.py`, `enrich_city_data.py`)
3. Data generation enrichment (if you have `data_gen.txt`)
4. Relationship enrichment (`add_spatial_relationships.py`, `enrich_cuisine_from_relationship.py`)
