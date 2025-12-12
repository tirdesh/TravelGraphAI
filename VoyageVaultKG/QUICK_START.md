# Quick Start Guide

Get your knowledge graph running in 5 minutes!

## Prerequisites
- Python 3.8+
- Neo4j running
- OSM PBF file

## 3-Step Setup

### 1. Install
```bash
cd VoyageVaultKG
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure
```bash
cp config/neo4j_config.py.template config/neo4j_config.py
# Edit config/neo4j_config.py with your Neo4j password
```

### 3. Import
```bash
python3 scripts/osm_to_neo4j_travel_hierarchical.py /path/to/your-region.osm.pbf
```

## Done! 🎉

Open Neo4j Browser (http://localhost:7474) and query:
```cypher
MATCH (n:Attraction) RETURN n.name, n.city LIMIT 10
```

For detailed instructions, see `SETUP.md`
