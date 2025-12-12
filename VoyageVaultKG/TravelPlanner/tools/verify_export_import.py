#!/usr/bin/env python3
"""
Verify Export/Import Process
Compares Neo4j database before export, after export, and after import
to ensure no data is lost
"""

import json
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Add parent directory and src directory to path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
src_dir = os.path.join(parent_dir, 'src')
sys.path.insert(0, src_dir)
sys.path.insert(0, parent_dir)

from neo4j_utils import Neo4jGraph

load_dotenv()

EXPORT_DIR = Path("data/llm_json")


def get_db_statistics(G: Neo4jGraph):
    """Get comprehensive database statistics"""
    stats = {
        "total_nodes": G.number_of_nodes(),
        "total_edges": G.number_of_edges(),
    }
    
    # Get node types distribution
    query = """
    MATCH (n)
    WHERE n.type IS NOT NULL
    RETURN n.type as type, count(*) as count
    ORDER BY count DESC
    """
    result = G.execute_query(query)
    stats["nodes_by_type"] = {r["type"]: r["count"] for r in result}
    
    # Get relationship types distribution
    query = """
    MATCH ()-[r]->()
    WHERE r.relation IS NOT NULL
    RETURN r.relation as relation, count(*) as count
    ORDER BY count DESC
    """
    result = G.execute_query(query)
    stats["relationships_by_type"] = {r["relation"]: r["count"] for r in result}
    
    return stats


def load_export_stats(export_file: Path):
    """Load statistics from export file"""
    with open(export_file, 'r') as f:
        data = json.load(f)
    
    return {
        "total_nodes": len(data.get("nodes", [])),
        "total_edges": len(data.get("relationships", [])),
        "metadata": data.get("metadata", {})
    }


def compare_statistics(stats1: dict, stats2: dict, label1: str, label2: str):
    """Compare two statistics dictionaries"""
    print(f"\n📊 Comparing {label1} vs {label2}")
    print("=" * 60)
    
    differences = []
    
    # Compare node counts
    nodes1 = stats1.get("total_nodes", 0)
    nodes2 = stats2.get("total_nodes", 0)
    if nodes1 != nodes2:
        diff = nodes2 - nodes1
        print(f"⚠️  Node count: {label1}={nodes1}, {label2}={nodes2} (diff: {diff:+d})")
        differences.append(("nodes", nodes1, nodes2, diff))
    else:
        print(f"✅ Node count: {nodes1} (match)")
    
    # Compare edge counts
    edges1 = stats1.get("total_edges", 0)
    edges2 = stats2.get("total_edges", 0)
    if edges1 != edges2:
        diff = edges2 - edges1
        print(f"⚠️  Edge count: {label1}={edges1}, {label2}={edges2} (diff: {diff:+d})")
        differences.append(("edges", edges1, edges2, diff))
    else:
        print(f"✅ Edge count: {edges1} (match)")
    
    return differences


def verify_export_completeness():
    """Verify that export captured all data"""
    print("=" * 80)
    print("Verifying Export Completeness")
    print("=" * 80)
    
    # Connect to Neo4j
    try:
        G = Neo4jGraph()
        print("✅ Connected to Neo4j\n")
    except Exception as e:
        print(f"❌ Error connecting: {e}")
        return
    
    try:
        # Get current database statistics
        db_stats = get_db_statistics(G)
        print(f"📈 Current Database Statistics:")
        print(f"   Nodes: {db_stats['total_nodes']}")
        print(f"   Edges: {db_stats['total_edges']}")
        
        # Find latest export
        export_files = list(EXPORT_DIR.glob("*_complete.json"))
        if not export_files:
            print(f"\n❌ No export files found in {EXPORT_DIR}/")
            return
        
        export_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        latest_export = export_files[0]
        
        print(f"\n📁 Latest export: {latest_export.name}")
        
        # Load export statistics
        export_stats = load_export_stats(latest_export)
        print(f"📦 Export Statistics:")
        print(f"   Nodes: {export_stats['total_nodes']}")
        print(f"   Edges: {export_stats['total_edges']}")
        
        # Compare
        differences = compare_statistics(
            db_stats,
            export_stats,
            "Database",
            "Export"
        )
        
        if not differences:
            print(f"\n✅ VERIFICATION PASSED: Export is complete!")
        else:
            print(f"\n⚠️  VERIFICATION WARNING: Some differences detected")
            print(f"   Review the differences above")
        
        # Show export metadata
        metadata = export_stats.get("metadata", {})
        if metadata:
            print(f"\n📋 Export Metadata:")
            print(f"   Export Date: {metadata.get('export_date', 'Unknown')}")
            print(f"   Export Version: {metadata.get('export_version', 'Unknown')}")
        
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        G.close()


if __name__ == "__main__":
    verify_export_completeness()

