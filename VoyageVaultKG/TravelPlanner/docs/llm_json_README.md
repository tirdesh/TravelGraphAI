# Neo4j JSON Export/Import Tools

This directory contains exported Neo4j data and tools to export/import the complete knowledge graph.

## Files

- `neo4j_export_YYYYMMDD_HHMMSS_complete.json` - Complete export (all nodes + relationships + metadata)
- `neo4j_export_YYYYMMDD_HHMMSS_nodes.json` - All nodes only
- `neo4j_export_YYYYMMDD_HHMMSS_relationships.json` - All relationships only
- `neo4j_export_YYYYMMDD_HHMMSS_metadata.json` - Export metadata

## Usage

### Export Data from Neo4j

```bash
python export_neo4j_to_json.py
```

This will:
- Connect to Neo4j using credentials from `.env`
- Export ALL nodes and relationships
- Save to `llm_json/` directory with timestamp
- Verify no data is skipped

**Output:**
- Complete export JSON file
- Separate files for nodes and relationships
- Metadata file with export information

### Import Data to Neo4j

```bash
# Import latest export
python import_json_to_neo4j.py

# Import specific file
python import_json_to_neo4j.py --file neo4j_export_20250127_120000_complete.json

# Clear existing data before import
python import_json_to_neo4j.py --clear
```

**Options:**
- `--file PATH` - Specify export file to import (default: latest)
- `--clear` - Clear all existing Neo4j data before import

## Data Format

### Node Format
```json
{
  "internal_id": 123,
  "labels": ["Attraction"],
  "property_keys": ["key", "name", "type", "rating"],
  "key": "boston_common",
  "name": "Boston Common",
  "type": "Attraction",
  "rating": 4.5
}
```

### Relationship Format
```json
{
  "internal_id": 456,
  "node1_internal_id": 123,
  "node1_key": "boston_common",
  "node1_name": "Boston Common",
  "node2_internal_id": 124,
  "node2_key": "freedom_trail",
  "node2_name": "Freedom Trail",
  "relationship_type": "NEARBY_ATTRACTION",
  "property_keys": ["relation", "attributes"],
  "relation": "NEARBY_ATTRACTION",
  "attributes": "{}"
}
```

## Verification

The export script verifies that all data is captured:
- Compares node count: exported vs database
- Compares relationship count: exported vs database
- Reports any discrepancies

## Notes

- **Complete Export**: The export captures EVERY node and relationship, including all properties
- **No Data Loss**: The export/import process is designed to preserve all data
- **Batch Processing**: Import uses batch processing for better performance
- **Verification**: Import script verifies restoration and reports any missing data

## Troubleshooting

**Export fails:**
- Check Neo4j connection credentials in `.env`
- Verify Neo4j database is accessible
- Check disk space for export files

**Import fails:**
- Verify JSON file is valid and complete
- Check Neo4j connection credentials
- Ensure nodes are imported before relationships (automatic)
- Check for duplicate keys or conflicts

**Data mismatch:**
- Export verification will show discrepancies
- Check export log for warnings
- Verify database state before export

