#!/usr/bin/env python3
"""
Export ALL Neo4j Data to JSON
Exports every node and relationship from Neo4j to JSON files
Ensures no data is skipped - all entities/nodes/relations are saved
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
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

# Create export directory
EXPORT_DIR = Path("data/llm_json")
EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def export_all_nodes(G: Neo4jGraph) -> List[Dict]:
    """
    Export ALL nodes from Neo4j
    Captures every property of every node, including nodes without keys
    """
    print("📊 Exporting all nodes...")
    
    # Query to get ALL nodes with ALL properties
    # Use properties(n) to get ALL properties dynamically
    query = """
    MATCH (n)
    RETURN 
        id(n) as internal_id,
        labels(n) as labels,
        properties(n) as properties,
        keys(n) as property_keys
    ORDER BY COALESCE(n.key, toString(id(n))), COALESCE(n.name, '')
    """
    
    result = G.execute_query(query)
    nodes = []
    
    for record in result:
        properties_dict = record.get("properties", {})
        labels = record.get("labels", [])
        internal_id = record.get("internal_id")
        property_keys = record.get("property_keys", [])
        
        # Create comprehensive node record with all properties
        node_record = {
            "internal_id": internal_id,
            "labels": labels,
            "property_keys": property_keys,
            **properties_dict  # Include all properties (key, name, type, etc.)
        }
        
        nodes.append(node_record)
    
    print(f"✅ Exported {len(nodes)} nodes")
    return nodes


def export_all_relationships(G: Neo4jGraph) -> List[Dict]:
    """
    Export ALL relationships from Neo4j
    Captures every property of every relationship, including all types
    """
    print("🔗 Exporting all relationships...")
    
    # Query to get ALL relationships with ALL properties
    # Use properties(r) to get ALL properties dynamically
    query = """
    MATCH (n1)-[r]->(n2)
    RETURN 
        id(r) as internal_id,
        type(r) as relationship_type,
        id(n1) as node1_internal_id,
        COALESCE(n1.key, toString(id(n1))) as node1_key,
        COALESCE(n1.name, '') as node1_name,
        id(n2) as node2_internal_id,
        COALESCE(n2.key, toString(id(n2))) as node2_key,
        COALESCE(n2.name, '') as node2_name,
        properties(r) as properties,
        keys(r) as property_keys
    ORDER BY node1_key, node2_key, relationship_type
    """
    
    result = G.execute_query(query)
    relationships = []
    
    seen_relationships = set()  # Track to avoid duplicates based on internal IDs
    
    for record in result:
        properties_dict = record.get("properties", {})
        internal_id = record.get("internal_id")
        
        # Create unique identifier using internal IDs (most reliable)
        rel_id = (
            record.get("node1_internal_id"),
            record.get("node2_internal_id"),
            record.get("relationship_type"),
            internal_id
        )
        
        # Skip if we've seen this exact relationship before
        if rel_id in seen_relationships:
            continue
        seen_relationships.add(rel_id)
        
        # Create comprehensive relationship record
        rel_record = {
            "internal_id": internal_id,
            "node1_internal_id": record.get("node1_internal_id"),
            "node1_key": record.get("node1_key"),
            "node1_name": record.get("node1_name"),
            "node2_internal_id": record.get("node2_internal_id"),
            "node2_key": record.get("node2_key"),
            "node2_name": record.get("node2_name"),
            "relationship_type": record.get("relationship_type"),
            "property_keys": record.get("property_keys", []),
            **properties_dict  # Include all relationship properties (relation, attributes, etc.)
        }
        
        relationships.append(rel_record)
    
    print(f"✅ Exported {len(relationships)} relationships")
    return relationships


def export_all_data(G: Neo4jGraph) -> Dict[str, Any]:
    """
    Export ALL data from Neo4j to a comprehensive dictionary
    """
    print("=" * 80)
    print("🚀 Starting Neo4j Export")
    print("=" * 80)
    
    # Get statistics
    total_nodes = G.number_of_nodes()
    total_edges = G.number_of_edges()
    
    print(f"\n📈 Database Statistics:")
    print(f"   Total Nodes: {total_nodes}")
    print(f"   Total Edges: {total_edges}")
    print()
    
    # Export nodes
    nodes = export_all_nodes(G)
    
    # Export relationships
    relationships = export_all_relationships(G)
    
    # Create comprehensive export data structure
    export_data = {
        "metadata": {
            "export_date": datetime.now().isoformat(),
            "total_nodes": len(nodes),
            "total_relationships": len(relationships),
            "source_nodes_count": total_nodes,
            "source_edges_count": total_edges,
            "export_version": "1.0"
        },
        "nodes": nodes,
        "relationships": relationships
    }
    
    # Verify no data was lost
    print(f"\n🔍 Verifying export completeness...")
    node_match = len(nodes) == total_nodes
    edge_match = len(relationships) == total_edges
    
    if not node_match:
        print(f"⚠️  WARNING: Node count mismatch!")
        print(f"   Expected: {total_nodes}, Exported: {len(nodes)}")
        print(f"   Difference: {abs(len(nodes) - total_nodes)} nodes")
    else:
        print(f"✅ Node count matches: {len(nodes)}/{total_nodes}")
    
    if not edge_match:
        print(f"⚠️  WARNING: Relationship count mismatch!")
        print(f"   Expected: {total_edges}, Exported: {len(relationships)}")
        print(f"   Difference: {abs(len(relationships) - total_edges)} relationships")
    else:
        print(f"✅ Relationship count matches: {len(relationships)}/{total_edges}")
    
    if node_match and edge_match:
        print(f"\n✅ Export verification: All data accounted for!")
    else:
        print(f"\n⚠️  Export verification: Some discrepancies detected")
        print(f"   Please review the counts above")
    
    return export_data


def save_export_to_json(export_data: Dict[str, Any], filename: str = None):
    """
    Save export data to JSON files
    Creates multiple files for better organization
    """
    if filename is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"neo4j_export_{timestamp}"
    
    # Main export file (complete data)
    main_file = EXPORT_DIR / f"{filename}_complete.json"
    print(f"\n💾 Saving complete export to: {main_file}")
    with open(main_file, 'w', encoding='utf-8') as f:
        json.dump(export_data, f, indent=2, ensure_ascii=False)
    print(f"✅ Saved complete export ({os.path.getsize(main_file) / 1024 / 1024:.2f} MB)")
    
    # Separate files for nodes and relationships (easier to handle)
    nodes_file = EXPORT_DIR / f"{filename}_nodes.json"
    print(f"💾 Saving nodes to: {nodes_file}")
    with open(nodes_file, 'w', encoding='utf-8') as f:
        json.dump(export_data["nodes"], f, indent=2, ensure_ascii=False)
    print(f"✅ Saved {len(export_data['nodes'])} nodes")
    
    relationships_file = EXPORT_DIR / f"{filename}_relationships.json"
    print(f"💾 Saving relationships to: {relationships_file}")
    with open(relationships_file, 'w', encoding='utf-8') as f:
        json.dump(export_data["relationships"], f, indent=2, ensure_ascii=False)
    print(f"✅ Saved {len(export_data['relationships'])} relationships")
    
    # Metadata file
    metadata_file = EXPORT_DIR / f"{filename}_metadata.json"
    print(f"💾 Saving metadata to: {metadata_file}")
    with open(metadata_file, 'w', encoding='utf-8') as f:
        json.dump(export_data["metadata"], f, indent=2, ensure_ascii=False)
    print(f"✅ Saved metadata")
    
    return {
        "main_file": str(main_file),
        "nodes_file": str(nodes_file),
        "relationships_file": str(relationships_file),
        "metadata_file": str(metadata_file)
    }


def main():
    """Main export function"""
    print("=" * 80)
    print("Neo4j to JSON Export Tool")
    print("=" * 80)
    print()
    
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
        # Export all data
        export_data = export_all_data(G)
        
        # Save to JSON files
        saved_files = save_export_to_json(export_data)
        
        print("\n" + "=" * 80)
        print("✅ EXPORT COMPLETE")
        print("=" * 80)
        print(f"\n📁 Files saved to: {EXPORT_DIR}/")
        print(f"\nFiles created:")
        for file_type, file_path in saved_files.items():
            print(f"  - {file_type}: {file_path}")
        
        print(f"\n📊 Summary:")
        print(f"  - Nodes exported: {len(export_data['nodes'])}")
        print(f"  - Relationships exported: {len(export_data['relationships'])}")
        print(f"  - Export date: {export_data['metadata']['export_date']}")
        
    except Exception as e:
        print(f"\n❌ Export failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        G.close()
        print("\n✅ Connection closed")


if __name__ == "__main__":
    main()

