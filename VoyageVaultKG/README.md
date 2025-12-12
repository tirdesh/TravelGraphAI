# VoyageVaultKG - OSM to Neo4j Knowledge Graph Importer

A streamlined, production-ready package for importing OpenStreetMap (OSM) data into Neo4j to build a travel-focused knowledge graph. This is the **essential core** extracted from the full WorldKG project.

## 🎯 What This Package Contains

This package includes **all essential files** plus **optional enrichment, diagnostic, and utility tools**:

### Core (Required)
- ✅ Main import script (`scripts/core/osm_to_neo4j_travel_hierarchical.py`)
- ✅ Configuration template (`config/neo4j_config.py.template`)
- ✅ Required data files (ontology mappings, key lists)
- ✅ Dependencies (`requirements.txt`)

### Optional Tools
- 📦 **9 Enrichment Scripts** - Add external data and relationships
- 🔍 **7 Diagnostic Scripts** - Verify and explore the knowledge graph
- 🛠️ **8 Data Quality Scripts** - Fix and maintain data integrity
- 📊 **3 Query Scripts** - Run common queries
- 🔧 **4 Utility Scripts** - Export/import and utilities

### Documentation
- ✅ Complete documentation (7 guides)
- ✅ Category-specific READMEs
- ✅ Setup and quick start guides

**Total: 32 scripts + complete documentation**

## 📋 Prerequisites

1. **Python 3.8+** with virtual environment support
2. **Neo4j** (local or remote instance) - Version 4.x or 5.x
3. **OSM PBF file** for your region (download from [Geofabrik](https://download.geofabrik.de/))

## 🚀 Quick Start

### 1. Installation

```bash
# Clone or download this package
cd VoyageVaultKG

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Neo4j

```bash
# Copy the template and edit with your credentials
cp config/neo4j_config.py.template config/neo4j_config.py
# Edit config/neo4j_config.py with your Neo4j password and settings
```

Or set environment variables:
```bash
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="your_password"
export NEO4J_DATABASE="neo4j"
```

### 3. Download OSM Data

Download a PBF file for your region from [Geofabrik](https://download.geofabrik.de/):
- Example: `massachusetts-latest.osm.pbf`
- Place it in the project root or provide full path

### 4. Run Import

```bash
# Basic import (all cities in the PBF file)
python3 scripts/osm_to_neo4j_travel_hierarchical.py /path/to/your-region.osm.pbf

# Import for specific state (optional filter)
python3 scripts/osm_to_neo4j_travel_hierarchical.py /path/to/your-region.osm.pbf Massachusetts
```

## 📁 Project Structure

```
VoyageVaultKG/
├── scripts/
│   ├── core/                                # Core import scripts (REQUIRED)
│   │   └── osm_to_neo4j_travel_hierarchical.py
│   ├── enrichment/                          # Data enrichment scripts (OPTIONAL)
│   │   ├── enrich_from_data_gen.py
│   │   ├── enrich_restaurants_from_data_gen.py
│   │   ├── enrich_cuisine_from_relationship.py
│   │   ├── enrich_specific_nodes.py
│   │   ├── populate_city_coordinates.py
│   │   ├── fix_city_names.py
│   │   ├── import_restaurants_from_data_gen.py
│   │   ├── enrich_city_data.py
│   │   └── add_spatial_relationships.py
│   ├── diagnostic/                          # Diagnostic scripts (OPTIONAL)
│   │   ├── test_neo4j_connection.py
│   │   ├── check_database_status.py
│   │   ├── check_database_comprehensive.py
│   │   ├── check_boston_attractions.py
│   │   ├── check_osm_pbf.py
│   │   ├── explore_database.py
│   │   └── check_city_organization.py
│   ├── data_quality/                        # Data quality scripts (OPTIONAL)
│   │   ├── fix_normalization_issues.py
│   │   ├── merge_duplicate_cities.py
│   │   ├── ensure_poi_city_relationships.py
│   │   ├── find_duplicate_cities.py
│   │   ├── check_city_state_normalization.py
│   │   ├── fix_incorrect_city_relationships.py
│   │   ├── link_missing_city_relationships.py
│   │   └── update_missing_city_data.py
│   ├── queries/                             # Query scripts (OPTIONAL)
│   │   ├── run_common_queries.py
│   │   ├── run_natural_language_queries.py
│   │   └── fixed_queries.py
│   ├── utilities/                           # Utility scripts (OPTIONAL)
│   │   ├── find_restaurants_in_graph.py
│   │   ├── find_unmatched_attractions.py
│   │   ├── export_graph_to_json.py
│   │   └── import_graph_from_json.py
│   └── README.md                            # Scripts documentation
├── config/
│   ├── neo4j_config.py.template             # Configuration template
│   └── neo4j_config.py                       # Your config (create from template)
├── data/
│   ├── OSM_Ontology_map_features.csv        # OSM to WorldKG ontology mapping
│   ├── Key_List.csv                         # OSM property keys to extract
│   └── WorldKG_Ontolgy.ttl                  # WorldKG ontology definition
├── requirements.txt                         # Python dependencies
├── README.md                                # This file
├── SETUP.md                                 # Detailed setup guide
├── QUICK_START.md                           # Quick start guide
├── REQUIRED_SCRIPTS_FOR_KG.md              # Detailed documentation
└── .gitignore                               # Git ignore rules
```

## 🎨 What Gets Imported

### Entity Types
- **Parks & Gardens**: Parks, gardens, recreational areas
- **Museums**: Museums, galleries, cultural centers
- **Historical Sites**: Monuments, memorials, historic buildings
- **Restaurants & Cafes**: All dining establishments
- **Hotels & Accommodations**: Hotels, hostels, B&Bs
- **Scenic Locations**: Viewpoints, beaches, natural features
- **Entertainment**: Theatres, cinemas, nightclubs
- **Educational**: Universities, libraries
- **Transport**: Public transport stations

### Geography Hierarchy
The script creates a hierarchical structure:
```
Country → State → City → Attractions
```

### Properties Stored
- Name, city, state, country
- Coordinates (latitude, longitude)
- Opening hours, phone, website, email
- Address (street, postal code)
- Accessibility information
- Wikipedia/Wikidata links
- OSM links

## 🔧 Configuration Options

Edit `config/neo4j_config.py` to customize:

```python
NEO4J_URI = "bolt://127.0.0.1:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "your_password"
NEO4J_DATABASE = "neo4j"

BATCH_SIZE = 5000  # Adjust for performance
CLEAR_DATABASE_FIRST = False  # Set to True to clear before import
```

## 📊 Example Queries

After import, query your knowledge graph:

### Find All Parks in a City
```cypher
MATCH (n:Park)
WHERE n.city = 'Boston' AND n.name IS NOT NULL
RETURN n.name, n.latitude, n.longitude
ORDER BY n.name
```

### Find Museums with Websites
```cypher
MATCH (n:Museum)
WHERE n.website IS NOT NULL
RETURN n.name, n.city, n.website
ORDER BY n.city, n.name
```

### Find All Attractions in a City
```cypher
MATCH (n:Attraction)
WHERE n.city = 'Boston'
RETURN labels(n) as types, n.name, n.latitude, n.longitude
ORDER BY n.name
LIMIT 50
```

### Explore Geography Hierarchy
```cypher
MATCH (country:Country)-[:IN_COUNTRY]-(state:State)-[:IN_STATE]-(city:City)
RETURN country.name, state.name, city.name, city.attractionCount
ORDER BY city.attractionCount DESC
LIMIT 20
```

## ⚙️ Advanced Usage

### State Filtering
Filter imports by state name:
```bash
python3 scripts/osm_to_neo4j_travel_hierarchical.py region.osm.pbf Massachusetts
```

### Batch Size Tuning
For large files, adjust batch size in the script or config:
- Smaller batches (1000): Lower memory, slower
- Larger batches (10000): Higher memory, faster

### Processing Large Files
For very large OSM files:
1. Use state filtering to process one state at a time
2. Increase batch size if you have sufficient RAM
3. Monitor memory usage during import

## 🐛 Troubleshooting

### "PBF file not found"
- Provide full absolute path to your OSM PBF file
- Ensure file has `.osm.pbf` extension

### "Neo4j password not set"
- Set `NEO4J_PASSWORD` in `config/neo4j_config.py`
- Or set `NEO4J_PASSWORD` environment variable
- Or enter password when prompted

### "Missing CSV files"
- Ensure `data/OSM_Ontology_map_features.csv` and `data/Key_List.csv` exist
- These files are required for ontology mapping

### Connection Errors
- Verify Neo4j is running: `neo4j status`
- Check URI format: `bolt://localhost:7687` (not `http://`)
- Verify database name matches your Neo4j setup

### Memory Issues
- Reduce `BATCH_SIZE` in config
- Process smaller regions or use state filtering
- Close other applications to free memory

## 📚 Documentation

- **`README.md`** (this file) - Main overview and quick start
- **`SETUP.md`** - Detailed step-by-step setup guide
- **`QUICK_START.md`** - 5-minute quick start guide
- **`TOOLS_OVERVIEW.md`** - Complete guide to all 32 tools
- **`REQUIRED_SCRIPTS_FOR_KG.md`** - Detailed script analysis
- **`scripts/README.md`** - Scripts directory overview
- **Category READMEs** - Each script category has its own README
- **Neo4j Documentation**: [neo4j.com/docs](https://neo4j.com/docs/)
- **OSM Data**: [wiki.openstreetmap.org](https://wiki.openstreetmap.org/)

## 🛠️ Available Tools

See **`TOOLS_OVERVIEW.md`** for complete guide to all 32 tools:

- **Core:** 1 script (required)
- **Enrichment:** 9 scripts (optional)
- **Diagnostic:** 7 scripts (optional)
- **Data Quality:** 8 scripts (optional)
- **Queries:** 3 scripts (optional)
- **Utilities:** 4 scripts (optional)

## 🔒 Security Notes

- **Never commit `config/neo4j_config.py`** with real passwords
- Use `.gitignore` to exclude sensitive files
- Use environment variables for production deployments
- The template file (`neo4j_config.py.template`) is safe to commit

## 📝 License

See parent project license.

## 🤝 Contributing

This is a core extraction from the WorldKG project. For enhancements:
1. Test changes with sample OSM data
2. Update documentation
3. Ensure backward compatibility

## 📧 Support

For issues or questions:
1. Check `REQUIRED_SCRIPTS_FOR_KG.md` for detailed information
2. Review Neo4j and OSM documentation
3. Check existing issues in the parent project

---

**Ready to build your knowledge graph?** Start with step 1 above! 🚀
