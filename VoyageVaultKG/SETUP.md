# Setup Instructions

Step-by-step guide to set up and run the Knowledge Graph importer.

## Prerequisites Checklist

- [ ] Python 3.8 or higher installed
- [ ] Neo4j database installed and running
- [ ] OSM PBF file downloaded (from Geofabrik)
- [ ] Terminal/Command prompt access

## Step-by-Step Setup

### Step 1: Install Python Dependencies

```bash
# Navigate to VoyageVaultKG directory
cd VoyageVaultKG

# Create virtual environment (recommended)
python3 -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate

# On Windows:
venv\Scripts\activate

# Install required packages
pip install -r requirements.txt
```

**Expected output:** All packages install successfully without errors.

### Step 2: Configure Neo4j Connection

```bash
# Copy the template file
cp config/neo4j_config.py.template config/neo4j_config.py

# Edit the config file with your Neo4j credentials
# On macOS/Linux:
nano config/neo4j_config.py
# or
vim config/neo4j_config.py

# On Windows:
notepad config\neo4j_config.py
```

**Update these values in `config/neo4j_config.py`:**
```python
NEO4J_URI = "bolt://127.0.0.1:7687"      # Your Neo4j URI
NEO4J_USER = "neo4j"                      # Your Neo4j username
NEO4J_PASSWORD = "your_actual_password"  # Your Neo4j password
NEO4J_DATABASE = "neo4j"                  # Your database name
```

**Alternative:** Use environment variables instead:
```bash
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="your_password"
export NEO4J_DATABASE="neo4j"
```

### Step 3: Verify Neo4j is Running

```bash
# Check Neo4j status (if installed locally)
neo4j status

# Or test connection via browser
# Open: http://localhost:7474
# Login with your credentials
```

**Expected:** Neo4j should be running and accessible.

### Step 4: Download OSM Data

1. Visit [Geofabrik Downloads](https://download.geofabrik.de/)
2. Navigate to your region (e.g., North America → United States → Massachusetts)
3. Download the `.osm.pbf` file
4. Note the file path (e.g., `/Users/username/Downloads/massachusetts-latest.osm.pbf`)

**File sizes:**
- Small region (city): 10-100 MB
- Medium region (state): 100-500 MB
- Large region (country): 1-10 GB

### Step 5: Run the Import

```bash
# Basic import (all cities in the file)
python3 scripts/osm_to_neo4j_travel_hierarchical.py /path/to/your-file.osm.pbf

# Example with Massachusetts file:
python3 scripts/osm_to_neo4j_travel_hierarchical.py ../massachusetts-latest.osm.pbf

# Import with state filter (optional)
python3 scripts/osm_to_neo4j_travel_hierarchical.py ../massachusetts-latest.osm.pbf Massachusetts
```

**What happens:**
1. Script connects to Neo4j
2. Asks if you want to clear existing data (yes/no)
3. Creates indexes for performance
4. Processes OSM file (this may take several minutes to hours)
5. Shows progress and final statistics

**Expected output:**
```
Connecting to Neo4j at bolt://127.0.0.1:7687...
Connected to database: neo4j

Clear existing data first? (yes/no): no
Creating indexes...
Indexes created

Processing OSM file: ../massachusetts-latest.osm.pbf
Processing tourism/attraction entities (nodes, ways, and relations)...
Creating geography hierarchy: Country -> State -> City -> Attractions

  Processed 5,000 tourism entities...
  Processed 10,000 tourism entities...
  ...

Import complete!
Processed 45,234 tourism entities:
  - Nodes: 38,456
  - Ways: 5,123
  - Relations: 1,655
Imported 45,234 attractions to Neo4j
Created/Updated geography:
  - Countries: 1
  - States: 1
  - Cities: 234 created, 12 updated

Total time: 1234.56 seconds (20.58 minutes)
```

### Step 6: Verify Import

Open Neo4j Browser (http://localhost:7474) and run:

```cypher
// Count total nodes
MATCH (n) RETURN count(n) as total_nodes

// Count by type
MATCH (n) 
RETURN labels(n)[0] as type, count(n) as count 
ORDER BY count DESC 
LIMIT 20

// View sample attractions
MATCH (n:Attraction)
WHERE n.name IS NOT NULL
RETURN n.name, n.city, labels(n) as types
LIMIT 10
```

## Common Issues & Solutions

### Issue: "ModuleNotFoundError: No module named 'osmium'"

**Solution:**
```bash
pip install osmium
# Or reinstall all dependencies
pip install -r requirements.txt
```

### Issue: "Connection refused" or "Unable to connect"

**Solutions:**
1. Verify Neo4j is running: `neo4j status`
2. Check URI format: Use `bolt://` not `http://`
3. Verify port: Default is `7687` for Bolt protocol
4. Check firewall settings

### Issue: "PBF file not found"

**Solution:**
- Use absolute path: `/full/path/to/file.osm.pbf`
- Or relative path from current directory
- Verify file exists: `ls -la /path/to/file.osm.pbf`

### Issue: "Out of memory" or very slow processing

**Solutions:**
1. Reduce batch size in config: `BATCH_SIZE = 1000`
2. Process smaller region or use state filter
3. Close other applications
4. Increase system RAM if possible

### Issue: "Permission denied" when creating config file

**Solution:**
```bash
# Make sure you have write permissions
chmod 755 config/
# Or create file manually and copy template content
```

## Next Steps

After successful import:

1. **Explore the data** in Neo4j Browser
2. **Run example queries** from README.md
3. **Build applications** using the knowledge graph
4. **Add relationships** between entities
5. **Enrich data** with external sources (optional)

## Performance Tips

- **Small files (< 100 MB):** Process directly, no filtering needed
- **Medium files (100-500 MB):** Use state filtering for faster processing
- **Large files (> 500 MB):** Process by state, one at a time
- **Very large files (> 2 GB):** Consider splitting or using more powerful hardware

## Getting Help

1. Check `REQUIRED_SCRIPTS_FOR_KG.md` for detailed documentation
2. Review Neo4j logs: Usually in `neo4j/logs/`
3. Check Python error messages for specific issues
4. Verify all prerequisites are met

---

**Ready?** Start with Step 1! 🚀
