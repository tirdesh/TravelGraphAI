# Travel Planner Project Structure

## 📁 Directory Organization

The project has been organized into a clear folder structure:

```
TravelPlanner/
├── src/                    # Core application scripts
│   ├── __init__.py
│   ├── main.py             # Main entry point (CLI)
│   ├── app.py              # Streamlit web application
│   ├── travel.py           # Core travel functions
│   ├── travel_triples.py   # KG validation & completion
│   └── neo4j_utils.py      # Neo4j database operations
│
├── tools/                  # Maintenance & utility scripts
│   ├── __init__.py
│   ├── clean_kg.py         # Clean invalid nodes
│   ├── validate_kg_intelligent.py  # LLM-based validation
│   ├── export_neo4j_to_json.py    # Export data
│   ├── import_json_to_neo4j.py     # Import data
│   ├── verify_export_data.py       # Verify exports
│   ├── verify_export_import.py     # Round-trip verification
│   ├── check_colors_sample.py      # Color utility
│   └── generate_large_kg.py        # Large KG generation
│
├── data/                   # All data files
│   ├── json_data/          # Source JSON data files
│   └── llm_json/           # Exported Neo4j data
│
├── docs/                   # All documentation
│   ├── README.md           # Documentation index
│   ├── IMPORTANT_SCRIPTS.md    # Script documentation
│   ├── PROJECT_STRUCTURE.md    # This file
│   ├── OLLAMA_SETUP.md         # Ollama setup guide
│   └── llm_json_README.md      # Data format documentation
│
├── venv/                   # Virtual environment
├── requirements.txt        # Python dependencies
└── README.md               # Main project README
```

## 🚀 Quick Start

### Running the Application

**Web Interface:**
```bash
streamlit run src/app.py
```

**Command Line:**
```bash
python src/main.py
```

### Using Tools

**Clean Knowledge Graph:**
```bash
python tools/clean_kg.py --dry-run
```

**Export Data:**
```bash
python tools/export_neo4j_to_json.py
```

**Validate KG:**
```bash
python tools/validate_kg_intelligent.py --city Boston
```

## 📦 Import Structure

### Within `src/` directory:
Scripts can import from each other directly:
```python
from neo4j_utils import Neo4jGraph
from travel import get_maps_places
from main import get_or_fetch_places
```

### From `tools/` directory:
Scripts import from `src/` using path manipulation:
```python
import os
import sys

# Add parent and src directories to path
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
src_dir = os.path.join(parent_dir, 'src')
sys.path.insert(0, src_dir)
sys.path.insert(0, parent_dir)

from neo4j_utils import Neo4jGraph
from main import get_or_fetch_places
```

## 🔄 Organization Notes

The project has been fully reorganized:
- ✅ Core scripts in `src/`
- ✅ Utility scripts in `tools/`
- ✅ All documentation in `docs/`
- ✅ All data files in `data/`
- ✅ All imports updated to work with new structure
- ✅ Path references updated (e.g., `llm_json` → `data/llm_json`)

## 📝 Next Steps

1. Test the application: `streamlit run src/app.py`
2. Verify imports work correctly
3. Update any external documentation that references old paths
4. Consider updating CI/CD scripts if applicable

