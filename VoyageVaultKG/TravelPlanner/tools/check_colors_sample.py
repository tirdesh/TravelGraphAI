#!/usr/bin/env python3
"""
Query Neo4j to get a sample of nodes and relationships with their color properties
"""

import json
import os
import sys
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


def get_nodes_with_colors_sample(G: Neo4jGraph, limit: int = 20):
    """Get a sample of nodes with their color properties"""
    query = """
    MATCH (n)
    WHERE n.color IS NOT NULL
    RETURN 
        n.key as key,
        n.name as name,
        n.type as type,
        n.color as color,
        labels(n) as labels
    ORDER BY n.type, n.name
    LIMIT $limit
    """
    
    result = G.execute_query(query, {"limit": limit})
    return [dict(record) for record in result]


def get_nodes_by_type_sample(G: Neo4jGraph):
    """Get a sample of nodes grouped by type to show color distribution"""
    query = """
    MATCH (n)
    WHERE n.type IS NOT NULL AND n.color IS NOT NULL
    WITH n.type as type, n.color as color, collect({
        key: n.key,
        name: n.name,
        color: n.color
    })[0..3] as sample_nodes
    RETURN type, color, sample_nodes
    ORDER BY type
    LIMIT 15
    """
    
    result = G.execute_query(query)
    return [dict(record) for record in result]


def get_relationships_sample(G: Neo4jGraph, limit: int = 10):
    """Get a sample of relationships (to check if they have color properties)"""
    query = """
    MATCH (n1)-[r]->(n2)
    RETURN 
        n1.key as node1_key,
        n1.name as node1_name,
        n1.type as node1_type,
        n1.color as node1_color,
        type(r) as relationship_type,
        r.relation as relation,
        keys(r) as relationship_properties,
        n2.key as node2_key,
        n2.name as node2_name,
        n2.type as node2_type,
        n2.color as node2_color
    LIMIT $limit
    """
    
    result = G.execute_query(query, {"limit": limit})
    return [dict(record) for record in result]


def main():
    print("=" * 80)
    print("Neo4j Color Properties Sample")
    print("=" * 80)
    print()
    
    try:
        G = Neo4jGraph()
        
        # Get sample of nodes with colors
        print("📊 Sample of Nodes with Color Properties:")
        print("-" * 80)
        nodes_sample = get_nodes_with_colors_sample(G, limit=20)
        
        if nodes_sample:
            for i, node in enumerate(nodes_sample, 1):
                print(f"\n{i}. Node:")
                print(f"   Key: {node.get('key', 'N/A')}")
                print(f"   Name: {node.get('name', 'N/A')}")
                print(f"   Type: {node.get('type', 'N/A')}")
                print(f"   Color: {node.get('color', 'N/A')}")
                print(f"   Labels: {node.get('labels', [])}")
        else:
            print("   No nodes with color property found.")
        
        print("\n" + "=" * 80)
        print("📊 Color Distribution by Node Type:")
        print("-" * 80)
        
        # Get nodes grouped by type
        type_sample = get_nodes_by_type_sample(G)
        
        if type_sample:
            for type_info in type_sample:
                print(f"\nType: {type_info.get('type', 'N/A')}")
                print(f"  Color: {type_info.get('color', 'N/A')}")
                print(f"  Sample nodes:")
                for node in type_info.get('sample_nodes', [])[:3]:
                    print(f"    - {node.get('name', 'N/A')} (key: {node.get('key', 'N/A')}) - {node.get('color', 'N/A')}")
        else:
            print("   No data found.")
        
        print("\n" + "=" * 80)
        print("🔗 Sample of Relationships:")
        print("-" * 80)
        print("(Note: Relationships typically don't have color properties)")
        print("-" * 80)
        
        # Get sample relationships
        rels_sample = get_relationships_sample(G, limit=10)
        
        if rels_sample:
            for i, rel in enumerate(rels_sample, 1):
                print(f"\n{i}. Relationship:")
                print(f"   From: {rel.get('node1_name', 'N/A')} ({rel.get('node1_type', 'N/A')}) - Color: {rel.get('node1_color', 'N/A')}")
                print(f"   To: {rel.get('node2_name', 'N/A')} ({rel.get('node2_type', 'N/A')}) - Color: {rel.get('node2_color', 'N/A')}")
                print(f"   Relation: {rel.get('relation', rel.get('relationship_type', 'N/A'))}")
                print(f"   Relationship Properties: {rel.get('relationship_properties', [])}")
        else:
            print("   No relationships found.")
        
        print("\n" + "=" * 80)
        print("✅ Sample data retrieved successfully!")
        print("=" * 80)
        
        # Also save to JSON file for reference
        output = {
            "nodes_sample": nodes_sample,
            "type_distribution": type_sample,
            "relationships_sample": rels_sample
        }
        
        with open("color_sample_output.json", "w") as f:
            json.dump(output, f, indent=2)
        
        print(f"\n📄 Full output saved to: color_sample_output.json")
        
        G.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()



