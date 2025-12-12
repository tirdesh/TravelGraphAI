#!/usr/bin/env python3
"""
Import JSON Data to Neo4j
Restores nodes and relationships from JSON export files
Ensures all data is restored exactly as exported
"""

import os
import sys
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

# Add parent directory and src directory to path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
src_dir = os.path.join(parent_dir, 'src')
sys.path.insert(0, src_dir)
sys.path.insert(0, parent_dir)

from neo4j_utils import Neo4jGraph

# Load environment variables
load_dotenv()

# Import directory
IMPORT_DIR = Path("data/llm_json")


def find_latest_export() -> Optional[Path]:
    """Find the latest complete export file"""
    if not IMPORT_DIR.exists():
        return None
    
    # Look for complete export files
    export_files = list(IMPORT_DIR.glob("*_complete.json"))
    
    if not export_files:
        return None
    
    # Sort by modification time, return most recent
    export_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return export_files[0]


def load_export_data(file_path: Path) -> Dict[str, Any]:
    """Load export data from JSON file"""
    print(f"📂 Loading export file: {file_path}")
    
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    print(f"✅ Loaded export file")
    print(f"   Nodes: {len(data.get('nodes', []))}")
    print(f"   Relationships: {len(data.get('relationships', []))}")
    
    return data


def restore_nodes(G: Neo4jGraph, nodes: List[Dict], batch_size: int = 100):
    """
    Restore all nodes to Neo4j
    Uses batch processing for better performance
    """
    print(f"\n📊 Restoring {len(nodes)} nodes...")
    
    total_restored = 0
    batch = []
    
    for i, node in enumerate(nodes, 1):
        # Extract node properties
        node_key = node.get('key')
        node_name = node.get('name', '')
        node_type = node.get('type', 'Unknown')
        
        if not node_key:
            print(f"⚠️  Skipping node {i}: missing key")
            continue
        
        # Get all other properties (excluding internal_id and labels)
        properties = {k: v for k, v in node.items() 
                     if k not in ['key', 'name', 'type', 'internal_id', 'labels']}
        
        # Create node record for batch processing
        node_record = {
            "node_key": node_key,
            "name": node_name,
            "node_type": node_type,
            **properties
        }
        
        batch.append(node_record)
        
        # Process batch when it reaches batch_size
        if len(batch) >= batch_size:
            G.add_nodes_batch(batch)
            total_restored += len(batch)
            print(f"   ✅ Restored {total_restored}/{len(nodes)} nodes...", end='\r')
            batch = []
    
    # Process remaining nodes
    if batch:
        G.add_nodes_batch(batch)
        total_restored += len(batch)
    
    print(f"   ✅ Restored {total_restored}/{len(nodes)} nodes")
    return total_restored


def restore_relationships(G: Neo4jGraph, relationships: List[Dict], batch_size: int = 100):
    """
    Restore all relationships to Neo4j
    Uses batch processing for better performance
    """
    print(f"\n🔗 Restoring {len(relationships)} relationships...")
    
    total_restored = 0
    batch = []
    
    for i, rel in enumerate(relationships, 1):
        # Extract relationship properties
        node1_key = rel.get('node1_key')
        node2_key = rel.get('node2_key')
        relation = rel.get('relation', rel.get('relationship_type', 'RELATED_TO'))
        attributes = rel.get('attributes', '{}')
        
        if not node1_key or not node2_key:
            print(f"⚠️  Skipping relationship {i}: missing node keys")
            continue
        
        # Get all other properties
        properties = {k: v for k, v in rel.items() 
                     if k not in ['node1_key', 'node2_key', 'relation', 'relationship_type', 
                                 'attributes', 'internal_id', 'node1_name', 'node2_name',
                                 'start_key', 'end_key']}
        
        # Create relationship record for batch processing
        rel_record = {
            "node1_key": node1_key,
            "node2_key": node2_key,
            "relation": relation,
            "attributes": attributes if isinstance(attributes, str) else json.dumps(attributes),
            **properties
        }
        
        batch.append(rel_record)
        
        # Process batch when it reaches batch_size
        if len(batch) >= batch_size:
            G.add_edges_batch(batch)
            total_restored += len(batch)
            print(f"   ✅ Restored {total_restored}/{len(relationships)} relationships...", end='\r')
            batch = []
    
    # Process remaining relationships
    if batch:
        G.add_edges_batch(batch)
        total_restored += len(batch)
    
    print(f"   ✅ Restored {total_restored}/{len(relationships)} relationships")
    return total_restored


def verify_restoration(G: Neo4jGraph, expected_nodes: int, expected_relationships: int):
    """Verify that all data was restored correctly"""
    print(f"\n🔍 Verifying restoration...")
    
    actual_nodes = G.number_of_nodes()
    actual_relationships = G.number_of_edges()
    
    print(f"   Expected nodes: {expected_nodes}, Actual: {actual_nodes}")
    print(f"   Expected relationships: {expected_relationships}, Actual: {actual_relationships}")
    
    if actual_nodes >= expected_nodes and actual_relationships >= expected_relationships:
        print(f"✅ Verification passed!")
        if actual_nodes > expected_nodes:
            print(f"   Note: Database has {actual_nodes - expected_nodes} more nodes (may include existing data)")
        if actual_relationships > expected_relationships:
            print(f"   Note: Database has {actual_relationships - expected_relationships} more relationships (may include existing data)")
        return True
    else:
        print(f"⚠️  Verification warning:")
        if actual_nodes < expected_nodes:
            print(f"   Missing {expected_nodes - actual_nodes} nodes")
        if actual_relationships < expected_relationships:
            print(f"   Missing {expected_relationships - actual_relationships} relationships")
        return False


def import_data(file_path: Optional[Path] = None, clear_existing: bool = False):
    """
    Import data from JSON file to Neo4j
    
    Args:
        file_path: Path to export file (if None, uses latest)
        clear_existing: Whether to clear existing data before import
    """
    print("=" * 80)
    print("Neo4j Import Tool")
    print("=" * 80)
    print()
    
    # Find export file
    if file_path is None:
        file_path = find_latest_export()
    
    if file_path is None or not file_path.exists():
        print(f"❌ No export file found in {IMPORT_DIR}/")
        print(f"\nAvailable files:")
        if IMPORT_DIR.exists():
            for f in IMPORT_DIR.glob("*.json"):
                print(f"  - {f.name}")
        return
    
    print(f"📁 Using export file: {file_path.name}")
    
    # Load export data
    export_data = load_export_data(file_path)
    
    # Connect to Neo4j
    try:
        G = Neo4jGraph()
        print("✅ Connected to Neo4j\n")
    except Exception as e:
        print(f"❌ Error connecting to Neo4j: {e}")
        print("\nPlease check your .env file has:")
        print("  - NEO4J_URI")
        print("  - NEO4J_USER")
        print("  - NEO4J_PASSWORD")
        return
    
    try:
        # Clear existing data if requested
        if clear_existing:
            print("🗑️  Clearing existing data...")
            G.clear_graph()
            print("✅ Existing data cleared\n")
        
        # Get expected counts
        expected_nodes = export_data['metadata'].get('total_nodes', len(export_data.get('nodes', [])))
        expected_relationships = export_data['metadata'].get('total_relationships', len(export_data.get('relationships', [])))
        
        # Restore nodes
        nodes_restored = restore_nodes(G, export_data.get('nodes', []))
        
        # Restore relationships
        relationships_restored = restore_relationships(G, export_data.get('relationships', []))
        
        # Verify restoration
        verify_restoration(G, expected_nodes, expected_relationships)
        
        print("\n" + "=" * 80)
        print("✅ IMPORT COMPLETE")
        print("=" * 80)
        print(f"\n📊 Summary:")
        print(f"  - Nodes restored: {nodes_restored}")
        print(f"  - Relationships restored: {relationships_restored}")
        print(f"  - Source export: {export_data['metadata'].get('export_date', 'Unknown')}")
        
    except Exception as e:
        print(f"\n❌ Import failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        G.close()
        print("\n✅ Connection closed")


def main():
    """Main import function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Import Neo4j data from JSON export')
    parser.add_argument('--file', type=str, help='Path to export JSON file (default: latest)')
    parser.add_argument('--clear', action='store_true', help='Clear existing data before import')
    
    args = parser.parse_args()
    
    file_path = Path(args.file) if args.file else None
    
    if file_path and not file_path.is_absolute():
        file_path = IMPORT_DIR / file_path
    
    import_data(file_path, clear_existing=args.clear)


if __name__ == "__main__":
    main()

