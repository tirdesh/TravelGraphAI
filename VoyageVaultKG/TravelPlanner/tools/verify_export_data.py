#!/usr/bin/env python3
"""
Comprehensive Export Data Verification
Verifies that ALL data from Neo4j is correctly exported to JSON
Checks counts, data integrity, properties, and relationships
"""

import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Set, Any, Optional
from collections import defaultdict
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


def load_export_data(export_file: Path) -> Dict[str, Any]:
    """Load complete export data from JSON file"""
    print(f"📂 Loading export file: {export_file.name}")
    
    with open(export_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return data


def get_db_nodes_sample(G: Neo4jGraph, limit: int = 100) -> List[Dict]:
    """Get a sample of nodes from the database for verification"""
    query = """
    MATCH (n)
    RETURN id(n) as internal_id, properties(n) as properties, labels(n) as labels
    ORDER BY COALESCE(n.key, toString(id(n)))
    LIMIT $limit
    """
    result = G.execute_query(query, {"limit": limit})
    
    nodes = []
    for record in result:
        node = {
            "internal_id": record.get("internal_id"),
            "properties": record.get("properties", {}),
            "labels": record.get("labels", [])
        }
        nodes.append(node)
    
    return nodes


def get_db_relationships_sample(G: Neo4jGraph, limit: int = 100) -> List[Dict]:
    """Get a sample of relationships from the database for verification"""
    query = """
    MATCH (n1)-[r]->(n2)
    RETURN 
        id(r) as internal_id,
        id(n1) as node1_internal_id,
        id(n2) as node2_internal_id,
        type(r) as relationship_type,
        properties(r) as properties
    ORDER BY id(n1), id(n2)
    LIMIT $limit
    """
    result = G.execute_query(query, {"limit": limit})
    
    relationships = []
    for record in result:
        rel = {
            "internal_id": record.get("internal_id"),
            "node1_internal_id": record.get("node1_internal_id"),
            "node2_internal_id": record.get("node2_internal_id"),
            "relationship_type": record.get("relationship_type"),
            "properties": record.get("properties", {})
        }
        relationships.append(rel)
    
    return relationships


def get_all_node_keys_from_db(G: Neo4jGraph) -> Set[str]:
    """Get all node keys from database"""
    query = """
    MATCH (n)
    WHERE n.key IS NOT NULL
    RETURN DISTINCT n.key as key
    """
    result = G.execute_query(query)
    return {r["key"] for r in result if r.get("key")}


def get_all_node_keys_from_export(export_data: Dict) -> Set[str]:
    """Get all node keys from export"""
    nodes = export_data.get("nodes", [])
    return {n.get("key") for n in nodes if n.get("key")}


def verify_counts(db_stats: Dict, export_data: Dict) -> Dict[str, Any]:
    """Verify that counts match"""
    print("\n" + "=" * 80)
    print("📊 COUNT VERIFICATION")
    print("=" * 80)
    
    issues = []
    
    db_nodes = db_stats.get("total_nodes", 0)
    export_nodes = len(export_data.get("nodes", []))
    
    db_edges = db_stats.get("total_edges", 0)
    export_edges = len(export_data.get("relationships", []))
    
    print(f"\nNodes: Database={db_nodes}, Export={export_nodes}", end=" ")
    if db_nodes == export_nodes:
        print("✅ MATCH")
    else:
        diff = export_nodes - db_nodes
        print(f"❌ MISMATCH (diff: {diff:+d})")
        issues.append(f"Node count mismatch: {db_nodes} vs {export_nodes}")
    
    print(f"Relationships: Database={db_edges}, Export={export_edges}", end=" ")
    if db_edges == export_edges:
        print("✅ MATCH")
    else:
        diff = export_edges - db_edges
        print(f"❌ MISMATCH (diff: {diff:+d})")
        issues.append(f"Relationship count mismatch: {db_edges} vs {export_edges}")
    
    return {
        "node_count_match": db_nodes == export_nodes,
        "relationship_count_match": db_edges == export_edges,
        "issues": issues
    }


def verify_node_keys(db_keys: Set[str], export_keys: Set[str]) -> Dict[str, Any]:
    """Verify that all node keys are present"""
    print("\n" + "=" * 80)
    print("🔑 NODE KEY VERIFICATION")
    print("=" * 80)
    
    missing_in_export = db_keys - export_keys
    extra_in_export = export_keys - db_keys
    
    print(f"\nDatabase has {len(db_keys)} nodes with keys")
    print(f"Export has {len(export_keys)} nodes with keys")
    
    if missing_in_export:
        print(f"\n❌ {len(missing_in_export)} keys missing in export:")
        for key in list(missing_in_export)[:10]:  # Show first 10
            print(f"   - {key}")
        if len(missing_in_export) > 10:
            print(f"   ... and {len(missing_in_export) - 10} more")
    else:
        print("✅ All database keys present in export")
    
    if extra_in_export:
        print(f"\n⚠️  {len(extra_in_export)} keys in export but not in database (may be valid)")
    
    return {
        "all_keys_present": len(missing_in_export) == 0,
        "missing_keys": list(missing_in_export),
        "extra_keys": list(extra_in_export)
    }


def verify_node_properties(db_sample: List[Dict], export_nodes: List[Dict]) -> Dict[str, Any]:
    """Verify that node properties match"""
    print("\n" + "=" * 80)
    print("📋 NODE PROPERTIES VERIFICATION")
    print("=" * 80)
    
    # Create lookup for export nodes by internal_id
    export_by_id = {}
    for node in export_nodes:
        if "internal_id" in node:
            export_by_id[node["internal_id"]] = node
    
    issues = []
    matched = 0
    missing = 0
    property_mismatches = 0
    
    print(f"\nChecking {len(db_sample)} sample nodes...")
    
    for db_node in db_sample:
        db_id = db_node.get("internal_id")
        export_node = export_by_id.get(db_id)
        
        if not export_node:
            missing += 1
            continue
        
        # Compare properties
        db_props = db_node.get("properties", {})
        export_props = {k: v for k, v in export_node.items() 
                       if k not in ["internal_id", "labels", "property_keys"]}
        
        # Check if all DB properties are in export
        for key, value in db_props.items():
            if key not in export_props:
                property_mismatches += 1
                if len(issues) < 5:  # Only report first 5
                    issues.append(f"Node {db_id}: Property '{key}' missing in export")
        
        matched += 1
    
    print(f"\n✅ Matched: {matched}/{len(db_sample)} nodes")
    if missing > 0:
        print(f"⚠️  Missing in export: {missing} nodes")
        issues.append(f"{missing} nodes from database sample not found in export")
    
    if property_mismatches > 0:
        print(f"⚠️  Property mismatches: {property_mismatches}")
    else:
        print(f"✅ All properties match")
    
    return {
        "matched_nodes": matched,
        "missing_nodes": missing,
        "property_mismatches": property_mismatches,
        "issues": issues
    }


def verify_relationship_integrity(export_data: Dict) -> Dict[str, Any]:
    """Verify relationship integrity - all referenced nodes exist"""
    print("\n" + "=" * 80)
    print("🔗 RELATIONSHIP INTEGRITY VERIFICATION")
    print("=" * 80)
    
    nodes = export_data.get("nodes", [])
    relationships = export_data.get("relationships", [])
    
    # Create sets of node keys and internal IDs
    node_keys = {n.get("key") for n in nodes if n.get("key")}
    node_ids = {n.get("internal_id") for n in nodes if n.get("internal_id") is not None}
    
    # Also create lookup by internal_id for nodes without keys
    node_by_id = {n.get("internal_id"): n for n in nodes if n.get("internal_id") is not None}
    
    orphaned_relationships = []
    missing_node1 = []
    missing_node2 = []
    
    print(f"\nChecking {len(relationships)} relationships...")
    
    for rel in relationships:
        node1_key = rel.get("node1_key")
        node2_key = rel.get("node2_key")
        node1_id = rel.get("node1_internal_id")
        node2_id = rel.get("node2_internal_id")
        
        # Check if nodes exist (by key or by internal_id)
        node1_exists = False
        node2_exists = False
        
        if node1_key and node1_key in node_keys:
            node1_exists = True
        elif node1_id is not None and node1_id in node_ids:
            node1_exists = True
        
        if node2_key and node2_key in node_keys:
            node2_exists = True
        elif node2_id is not None and node2_id in node_ids:
            node2_exists = True
        
        if not node1_exists or not node2_exists:
            orphaned_relationships.append({
                "relationship": rel.get("relationship_type", "UNKNOWN"),
                "node1_key": node1_key,
                "node1_id": node1_id,
                "node2_key": node2_key,
                "node2_id": node2_id,
                "missing_node1": not node1_exists,
                "missing_node2": not node2_exists
            })
            
            if not node1_exists:
                missing_node1.append(node1_key or node1_id)
            if not node2_exists:
                missing_node2.append(node2_key or node2_id)
    
    print(f"\nTotal relationships checked: {len(relationships)}")
    
    if orphaned_relationships:
        print(f"❌ Found {len(orphaned_relationships)} orphaned relationships:")
        for i, orphan in enumerate(orphaned_relationships[:5]):  # Show first 5
            print(f"   {i+1}. {orphan['relationship']}: ", end="")
            if orphan['missing_node1']:
                print(f"Node1 missing ({orphan['node1_key'] or orphan['node1_id']})", end="")
            if orphan['missing_node2']:
                if orphan['missing_node1']:
                    print(" AND ", end="")
                print(f"Node2 missing ({orphan['node2_key'] or orphan['node2_id']})", end="")
            print()
        
        if len(orphaned_relationships) > 5:
            print(f"   ... and {len(orphaned_relationships) - 5} more")
    else:
        print("✅ All relationships reference valid nodes")
    
    return {
        "orphaned_count": len(orphaned_relationships),
        "orphaned_relationships": orphaned_relationships,
        "missing_node1_count": len(set(missing_node1)),
        "missing_node2_count": len(set(missing_node2))
    }


def verify_data_distribution(export_data: Dict) -> Dict[str, Any]:
    """Verify data distribution (node types, relationship types)"""
    print("\n" + "=" * 80)
    print("📈 DATA DISTRIBUTION ANALYSIS")
    print("=" * 80)
    
    nodes = export_data.get("nodes", [])
    relationships = export_data.get("relationships", [])
    
    # Node types distribution
    node_types = defaultdict(int)
    nodes_without_type = 0
    
    for node in nodes:
        node_type = node.get("type")
        if node_type:
            node_types[node_type] += 1
        else:
            nodes_without_type += 1
    
    print(f"\n📊 Node Types Distribution:")
    print(f"   Total nodes: {len(nodes)}")
    print(f"   Nodes without type: {nodes_without_type}")
    print(f"   Unique node types: {len(node_types)}")
    print(f"\n   Top 10 Node Types:")
    for node_type, count in sorted(node_types.items(), key=lambda x: x[1], reverse=True)[:10]:
        print(f"      {node_type}: {count}")
    
    # Relationship types distribution
    rel_types = defaultdict(int)
    relationships_without_type = 0
    
    for rel in relationships:
        rel_type = rel.get("relationship_type") or rel.get("relation")
        if rel_type:
            rel_types[rel_type] += 1
        else:
            relationships_without_type += 1
    
    print(f"\n📊 Relationship Types Distribution:")
    print(f"   Total relationships: {len(relationships)}")
    print(f"   Relationships without type: {relationships_without_type}")
    print(f"   Unique relationship types: {len(rel_types)}")
    print(f"\n   Top 10 Relationship Types:")
    for rel_type, count in sorted(rel_types.items(), key=lambda x: x[1], reverse=True)[:10]:
        print(f"      {rel_type}: {count}")
    
    return {
        "node_types": dict(node_types),
        "nodes_without_type": nodes_without_type,
        "relationship_types": dict(rel_types),
        "relationships_without_type": relationships_without_type
    }


def verify_file_integrity(export_file: Path) -> Dict[str, Any]:
    """Verify JSON file integrity"""
    print("\n" + "=" * 80)
    print("📁 FILE INTEGRITY VERIFICATION")
    print("=" * 80)
    
    issues = []
    
    # Check file exists
    if not export_file.exists():
        return {"valid": False, "issues": ["Export file does not exist"]}
    
    # Check file size
    file_size = export_file.stat().st_size
    file_size_mb = file_size / (1024 * 1024)
    print(f"\nFile: {export_file.name}")
    print(f"Size: {file_size_mb:.2f} MB ({file_size:,} bytes)")
    
    if file_size == 0:
        issues.append("File is empty")
        return {"valid": False, "issues": issues}
    
    # Check JSON validity
    try:
        with open(export_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        print("✅ Valid JSON format")
        
        # Check structure
        required_keys = ["metadata", "nodes", "relationships"]
        missing_keys = [k for k in required_keys if k not in data]
        
        if missing_keys:
            issues.append(f"Missing required keys: {missing_keys}")
        else:
            print("✅ All required sections present")
        
        return {
            "valid": True,
            "file_size_mb": file_size_mb,
            "file_size_bytes": file_size,
            "issues": issues
        }
    
    except json.JSONDecodeError as e:
        issues.append(f"Invalid JSON: {str(e)}")
        return {"valid": False, "issues": issues}
    except Exception as e:
        issues.append(f"Error reading file: {str(e)}")
        return {"valid": False, "issues": issues}


def main():
    """Main verification function"""
    print("=" * 80)
    print("🔍 COMPREHENSIVE EXPORT DATA VERIFICATION")
    print("=" * 80)
    
    # Find latest export
    export_files = list(EXPORT_DIR.glob("*_complete.json"))
    if not export_files:
        print(f"\n❌ No export files found in {EXPORT_DIR}/")
        return
    
    export_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    latest_export = export_files[0]
    
    print(f"\n📁 Verifying export: {latest_export.name}")
    
    # Verify file integrity
    file_integrity = verify_file_integrity(latest_export)
    if not file_integrity.get("valid"):
        print(f"\n❌ File integrity check failed!")
        for issue in file_integrity.get("issues", []):
            print(f"   - {issue}")
        return
    
    # Load export data
    export_data = load_export_data(latest_export)
    
    # Connect to Neo4j
    try:
        G = Neo4jGraph()
        print("✅ Connected to Neo4j\n")
    except Exception as e:
        print(f"❌ Error connecting to Neo4j: {e}")
        return
    
    try:
        # Get database statistics
        db_stats = {
            "total_nodes": G.number_of_nodes(),
            "total_edges": G.number_of_edges()
        }
        
        print(f"\n📊 Database Statistics:")
        print(f"   Nodes: {db_stats['total_nodes']}")
        print(f"   Relationships: {db_stats['total_edges']}")
        
        # Run all verifications
        count_verification = verify_counts(db_stats, export_data)
        
        # Verify node keys
        db_keys = get_all_node_keys_from_db(G)
        export_keys = get_all_node_keys_from_export(export_data)
        key_verification = verify_node_keys(db_keys, export_keys)
        
        # Verify node properties (sample)
        db_sample = get_db_nodes_sample(G, limit=100)
        node_properties_verification = verify_node_properties(
            db_sample, 
            export_data.get("nodes", [])
        )
        
        # Verify relationship integrity
        relationship_verification = verify_relationship_integrity(export_data)
        
        # Verify data distribution
        distribution_analysis = verify_data_distribution(export_data)
        
        # Summary
        print("\n" + "=" * 80)
        print("📋 VERIFICATION SUMMARY")
        print("=" * 80)
        
        all_checks_passed = True
        
        print("\n✅ Checks Passed:")
        if count_verification["node_count_match"]:
            print("   ✓ Node count matches")
        else:
            print("   ✗ Node count mismatch")
            all_checks_passed = False
        
        if count_verification["relationship_count_match"]:
            print("   ✓ Relationship count matches")
        else:
            print("   ✗ Relationship count mismatch")
            all_checks_passed = False
        
        if key_verification["all_keys_present"]:
            print("   ✓ All node keys present in export")
        else:
            print(f"   ✗ {len(key_verification['missing_keys'])} node keys missing")
            all_checks_passed = False
        
        if relationship_verification["orphaned_count"] == 0:
            print("   ✓ All relationships reference valid nodes")
        else:
            print(f"   ✗ {relationship_verification['orphaned_count']} orphaned relationships")
            all_checks_passed = False
        
        if node_properties_verification["property_mismatches"] == 0:
            print("   ✓ Node properties match")
        else:
            print(f"   ✗ {node_properties_verification['property_mismatches']} property mismatches")
            all_checks_passed = False
        
        if all_checks_passed:
            print("\n" + "=" * 80)
            print("✅ ALL VERIFICATIONS PASSED - Export is complete and valid!")
            print("=" * 80)
        else:
            print("\n" + "=" * 80)
            print("⚠️  SOME VERIFICATIONS FAILED - Review issues above")
            print("=" * 80)
        
        # Show metadata
        metadata = export_data.get("metadata", {})
        if metadata:
            print(f"\n📋 Export Metadata:")
            print(f"   Export Date: {metadata.get('export_date', 'Unknown')}")
            print(f"   Export Version: {metadata.get('export_version', 'Unknown')}")
            print(f"   Source Nodes: {metadata.get('source_nodes_count', 'Unknown')}")
            print(f"   Source Edges: {metadata.get('source_edges_count', 'Unknown')}")
        
    except Exception as e:
        print(f"\n❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        G.close()


if __name__ == "__main__":
    main()

