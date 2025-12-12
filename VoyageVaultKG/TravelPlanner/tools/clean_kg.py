#!/usr/bin/env python3
"""
Knowledge Graph Cleaning Script
================================

This script identifies and removes invalid nodes from the Neo4j knowledge graph.
It performs comprehensive validation to ensure a clean, high-quality graph.

Invalid nodes include:
1. Isolated nodes (no connections)
2. Text type nodes (descriptions should be in attributes, not separate nodes)
3. Nodes with missing required properties (no name, no type, etc.)
4. Nodes with truly generic/m meaningless names (conservative detection)
5. Actual duplicate nodes (same name with significant connection difference)

IMPROVED LOGIC (v2):
- Conservative generic name detection: Only flags truly generic words, not proper nouns
- Proper noun detection: Recognizes entities like "The Museum of Art" as valid
- Smart duplicate detection: Only flags duplicates with significant connection gaps
- Filters out legitimate place names that start with "The"

Usage:
    python clean_kg.py [--dry-run] [--validate-relationships] [--remove-system-nodes]
"""

import sys
import os
import argparse
import json
from typing import List, Dict, Set, Optional
from pathlib import Path

# Add parent directory and src directory to path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
src_dir = os.path.join(parent_dir, 'src')
sys.path.insert(0, src_dir)
sys.path.insert(0, parent_dir)

from neo4j_utils import Neo4jGraph
from main import (
    find_isolated_nodes,
    find_text_type_nodes,
    remove_isolated_nodes,
    remove_text_type_nodes,
    get_graph_statistics
)
from travel import sanitize_key

# System node types (cache/metadata nodes)
SYSTEM_NODE_TYPES = {"ValidationCache", "PlacesData", "WikipediaData", "ExtractionCache"}

# Truly generic/m meaningless node names (single words only, no proper nouns)
GENERIC_NAMES = {
    "actual", "unknown", "n/a", "none", "null", "", " ", "  ",
    "description", "info", "information", "data", "content",
    "text", "node", "entity", "item", "thing", "object"
}


def find_invalid_property_nodes(G: Neo4jGraph) -> List[Dict]:
    """
    Find nodes with missing or invalid required properties
    
    Args:
        G: Neo4j graph connection
    
    Returns:
        List of nodes with invalid properties
    """
    query = """
    MATCH (n)
    WHERE n.type IS NOT NULL
      AND (
        n.name IS NULL
        OR n.name = ""
        OR n.key IS NULL
        OR n.key = ""
        OR trim(n.name) = ""
        OR size(trim(n.name)) < 2  // Names should be at least 2 characters
      )
      AND NOT (n.type IN $system_types)
    RETURN n.name as name, n.type as type, n.key as key,
           CASE WHEN n.name IS NULL OR n.name = "" THEN 'missing_name' 
                WHEN n.key IS NULL OR n.key = "" THEN 'missing_key'
                WHEN size(trim(n.name)) < 2 THEN 'name_too_short'
                ELSE 'invalid_property'
           END as issue
    ORDER BY n.type, n.name
    """
    result = G.execute_query(query, {"system_types": list(SYSTEM_NODE_TYPES)})
    return [dict(record) for record in result]


def is_likely_proper_noun(name: str) -> bool:
    """
    Heuristic to determine if a name is likely a proper noun (entity name)
    Returns True if the name looks like a proper noun (e.g., "The Museum", "Academy of Sciences")
    """
    if not name or len(name.strip()) < 3:
        return False
    
    name = name.strip()
    
    # Multi-word names with proper capitalization are likely proper nouns
    words = name.split()
    if len(words) >= 2:
        # Check if first word is capitalized
        if words[0] and words[0][0].isupper():
            return True
        # Check if multiple words are capitalized (proper noun pattern)
        capitalized_count = sum(1 for w in words if w and w[0].isupper())
        if capitalized_count >= 2:
            return True
    
    # Names starting with "The" followed by capitalized word are proper nouns
    if name.startswith("The ") and len(name) > 4:
        if name[4].isupper():  # Character after "The " is capitalized
            return True
    
    # Contains common proper noun indicators
    proper_noun_indicators = [" of ", " in ", " and ", " & ", " Museum", " Academy", 
                             " Institute", " Gallery", " Park", " Center", " Theatre", " Theater"]
    if any(indicator in name for indicator in proper_noun_indicators):
        return True
    
    return False


def find_generic_name_nodes(G: Neo4jGraph) -> List[Dict]:
    """
    Find nodes with truly generic/m meaningless names
    More conservative: only flags obviously invalid names, not proper nouns
    
    Args:
        G: Neo4j graph connection
    
    Returns:
        List of nodes with generic names
    """
    query = """
    MATCH (n)
    WHERE n.type IS NOT NULL
      AND n.name IS NOT NULL
      AND NOT (n.type IN $system_types)
      AND (
        toLower(trim(n.name)) IN $generic_names
        OR n.name CONTAINS "["
        OR n.name CONTAINS "]"
        OR n.name CONTAINS "http://"
        OR n.name CONTAINS "https://"
        OR n.name CONTAINS "www."
        OR (size(trim(n.name)) <= 2 AND toLower(trim(n.name)) IN $generic_names)
        OR trim(n.name) =~ '^[0-9\\s\\-]+$'
      )
    OPTIONAL MATCH (n)-[r]-()
    WITH n, count(r) as degree
    RETURN n.name as name, n.type as type, n.key as key, degree
    ORDER BY degree ASC, n.name
    """
    result = G.execute_query(query, {
        "system_types": list(SYSTEM_NODE_TYPES),
        "generic_names": list(GENERIC_NAMES)
    })
    
    # Filter out proper nouns (legitimate entity names)
    filtered_result = []
    for record in result:
        name = record.get("name", "")
        # Skip if it looks like a proper noun (legitimate entity)
        if not is_likely_proper_noun(name):
            filtered_result.append(dict(record))
    
    return filtered_result


def find_duplicate_nodes(G: Neo4jGraph) -> List[Dict]:
    """
    Find actual duplicate nodes (same normalized name)
    More conservative: only flags nodes that are truly duplicates with significant difference in connections
    
    Args:
        G: Neo4j graph connection
    
    Returns:
        List of duplicate nodes with their keys and connection counts
    """
    query = """
    MATCH (n)
    WHERE n.type IS NOT NULL
      AND n.name IS NOT NULL
      AND n.name <> ""
      AND NOT (n.type IN $system_types)
    WITH toLower(trim(n.name)) as normalized_name, 
         collect(n) as nodes
    WHERE size(nodes) > 1
    UNWIND nodes as node
    OPTIONAL MATCH (node)-[r]-()
    WITH normalized_name, node, count(r) as degree
    ORDER BY normalized_name, degree DESC
    WITH normalized_name, 
         collect({key: node.key, name: node.name, type: node.type, degree: degree}) as node_versions
    WHERE size(node_versions) > 1
    RETURN normalized_name, node_versions
    ORDER BY normalized_name
    LIMIT 50
    """
    result = G.execute_query(query, {"system_types": list(SYSTEM_NODE_TYPES)})
    
    duplicates = []
    for record in result:
        normalized_name = record.get("normalized_name")
        versions = record.get("node_versions", [])
        
        if len(versions) > 1:
            # Sort by degree (connections)
            versions_sorted = sorted(versions, key=lambda x: x.get("degree", 0), reverse=True)
            
            # Only flag if there's a significant difference in connections
            max_degree = versions_sorted[0].get("degree", 0)
            min_degree = versions_sorted[-1].get("degree", 0)
            
            # Only consider it a duplicate situation if:
            # 1. At least one version has substantial connections (>2)
            # 2. There's a significant gap between versions (one has many, others have few)
            if max_degree > 2 and (max_degree - min_degree) >= 3:
                # Mark all versions except the most connected one as duplicates
                for version in versions_sorted[1:]:
                    version_degree = version.get("degree", 0)
                    # Only mark as duplicate if it has significantly fewer connections
                    if version_degree < max_degree * 0.6:  # Less than 60% of max connections
                        duplicates.append({
                            "name": version.get("name", normalized_name),
                            "key": version.get("key"),
                            "type": version.get("type"),
                            "degree": version_degree,
                            "max_degree": max_degree,
                            "issue": "duplicate"
                        })
    
    return duplicates


def find_low_degree_nodes(G: Neo4jGraph, min_degree: int = 1) -> List[Dict]:
    """
    Find nodes with very few connections (potentially less valuable)
    Only returns nodes with 0 or very low degree
    
    Args:
        G: Neo4j graph connection
        min_degree: Minimum degree threshold
    
    Returns:
        List of low-degree nodes
    """
    query = """
    MATCH (n)
    WHERE n.type IS NOT NULL
      AND NOT (n.type IN $system_types)
    OPTIONAL MATCH (n)-[r]-()
    WITH n, count(r) as degree
    WHERE degree < $min_degree
      AND n.name IS NOT NULL
      AND n.name <> ""
    RETURN n.name as name, n.type as type, n.key as key, degree
    ORDER BY degree ASC, n.type, n.name
    LIMIT 500
    """
    result = G.execute_query(query, {
        "system_types": list(SYSTEM_NODE_TYPES),
        "min_degree": min_degree
    })
    return [dict(record) for record in result]


def remove_nodes_by_keys(G: Neo4jGraph, node_keys: List[str], reason: str = "invalid") -> int:
    """
    Remove nodes by their keys
    
    Args:
        G: Neo4j graph connection
        node_keys: List of node keys to remove
        reason: Reason for removal (for logging)
    
    Returns:
        Number of nodes removed
    """
    if not node_keys:
        return 0
    
    print(f"\n🧹 Removing {len(node_keys)} nodes ({reason})...")
    
    # Remove in batches to avoid query size limits
    batch_size = 100
    total_removed = 0
    
    for i in range(0, len(node_keys), batch_size):
        batch = node_keys[i:i + batch_size]
        
        query = """
        MATCH (n)
        WHERE n.key IN $keys
        DETACH DELETE n
        RETURN count(n) as deleted_count
        """
        
        try:
            result = G.execute_query(query, {"keys": batch})
            if result and len(result) > 0:
                deleted_count = result[0].get("deleted_count", 0)
                total_removed += deleted_count
        except Exception as e:
            print(f"   ⚠️  Error removing batch {i//batch_size + 1}: {e}")
    
    if total_removed > 0:
        print(f"   ✅ Removed {total_removed} nodes")
    else:
        print(f"   ℹ️  No nodes removed")
    
    return total_removed


def validate_relationship_batch(G: Neo4jGraph, relationships: List[Dict], batch_size: int = 5) -> List[Dict]:
    """
    Validate relationships using LLM (optional, can be expensive)
    
    Args:
        G: Neo4j graph connection
        relationships: List of relationship dicts with node1, node2, relation, etc.
        batch_size: Number of relationships to validate at once
    
    Returns:
        List of validation results
    """
    # Import validation function
    try:
        from travel_triples import validate_triples_batch
    except ImportError:
        print("   ⚠️  travel_triples module not available, skipping LLM validation")
        return []
    
    validated = []
    
    for i in range(0, len(relationships), batch_size):
        batch = relationships[i:i + batch_size]
        
        triples = []
        for rel in batch:
            triples.append({
                "node1": rel.get("node1_name", ""),
                "relation": rel.get("relation", ""),
                "node2": rel.get("node2_name", ""),
                "node1_type": rel.get("node1_type", ""),
                "node2_type": rel.get("node2_type", "")
            })
        
        try:
            results = validate_triples_batch(triples)
            for j, result in enumerate(results):
                if j < len(batch):
                    validated.append({
                        **batch[j],
                        "validation": result
                    })
        except Exception as e:
            print(f"   ⚠️  Error validating batch {i//batch_size + 1}: {e}")
    
    return validated


def find_all_invalid_nodes(G: Neo4jGraph, 
                           include_system_nodes: bool = False,
                           min_degree: int = 1) -> Dict[str, List[Dict]]:
    """
    Find all types of invalid nodes
    
    Args:
        G: Neo4j graph connection
        include_system_nodes: Whether to include system cache nodes
        min_degree: Minimum degree for low-degree node detection
    
    Returns:
        Dictionary mapping issue type to list of invalid nodes
    """
    print("\n🔍 Scanning for invalid nodes...")
    
    invalid_nodes = {
        "isolated": [],
        "text_type": [],
        "invalid_properties": [],
        "generic_names": [],
        "duplicates": [],
        "low_degree": []
    }
    
    # Find isolated nodes
    print("   Checking for isolated nodes...")
    invalid_nodes["isolated"] = find_isolated_nodes(G, exclude_system_types=not include_system_nodes)
    print(f"      Found {len(invalid_nodes['isolated'])} isolated nodes")
    
    # Find Text type nodes
    print("   Checking for Text type nodes...")
    invalid_nodes["text_type"] = find_text_type_nodes(G)
    print(f"      Found {len(invalid_nodes['text_type'])} Text type nodes")
    
    # Find nodes with invalid properties
    print("   Checking for nodes with invalid properties...")
    invalid_nodes["invalid_properties"] = find_invalid_property_nodes(G)
    print(f"      Found {len(invalid_nodes['invalid_properties'])} nodes with invalid properties")
    
    # Find nodes with generic names
    print("   Checking for nodes with generic/m meaningless names...")
    invalid_nodes["generic_names"] = find_generic_name_nodes(G)
    print(f"      Found {len(invalid_nodes['generic_names'])} nodes with generic names")
    
    # Find duplicate nodes
    print("   Checking for duplicate nodes...")
    invalid_nodes["duplicates"] = find_duplicate_nodes(G)
    print(f"      Found {len(invalid_nodes['duplicates'])} duplicate nodes")
    
    # Find low-degree nodes (only if min_degree is 0)
    if min_degree == 0:
        print("   Checking for low-degree nodes...")
        invalid_nodes["low_degree"] = find_low_degree_nodes(G, min_degree=0)
        print(f"      Found {len(invalid_nodes['low_degree'])} low-degree nodes")
    
    return invalid_nodes


def consolidate_invalid_nodes(invalid_nodes: Dict[str, List[Dict]]) -> Set[str]:
    """
    Consolidate all invalid node keys into a single set (removing duplicates)
    
    Args:
        invalid_nodes: Dictionary of invalid nodes by issue type
    
    Returns:
        Set of unique node keys to remove
    """
    all_keys = set()
    
    for issue_type, nodes in invalid_nodes.items():
        for node in nodes:
            key = node.get("key")
            if key:
                all_keys.add(key)
    
    return all_keys


def print_invalid_nodes_report(invalid_nodes: Dict[str, List[Dict]], limit: int = 5):
    """
    Print a report of invalid nodes found
    
    Args:
        invalid_nodes: Dictionary of invalid nodes by issue type
        limit: Maximum number of examples to show per category
    """
    print("\n" + "=" * 70)
    print("INVALID NODES REPORT")
    print("=" * 70)
    
    total_invalid = sum(len(nodes) for nodes in invalid_nodes.values())
    print(f"\n📊 Total invalid nodes found: {total_invalid}\n")
    
    for issue_type, nodes in invalid_nodes.items():
        if not nodes:
            continue
        
        print(f"\n{issue_type.upper().replace('_', ' ')} ({len(nodes)} nodes):")
        print("-" * 70)
        
        for i, node in enumerate(nodes[:limit]):
            name = node.get("name", "Unknown")
            node_type = node.get("type", "Unknown")
            key = node.get("key", "Unknown")
            degree = node.get("degree", "N/A")
            
            print(f"  {i+1}. {name} ({node_type})")
            print(f"     Key: {key}")
            if degree != "N/A":
                print(f"     Connections: {degree}")
        
        if len(nodes) > limit:
            print(f"  ... and {len(nodes) - limit} more")


def clean_knowledge_graph(G: Neo4jGraph,
                         dry_run: bool = False,
                         validate_relationships: bool = False,
                         include_system_nodes: bool = False,
                         min_degree: int = 1,
                         remove_isolated: bool = True,
                         remove_text_type: bool = True,
                         remove_invalid_properties: bool = True,
                         remove_generic_names: bool = True,
                         remove_duplicates: bool = True,
                         remove_low_degree: bool = False) -> Dict:
    """
    Clean the knowledge graph by removing invalid nodes
    
    Args:
        G: Neo4j graph connection
        dry_run: If True, only report issues without removing nodes
        validate_relationships: If True, validate relationships using LLM (expensive)
        include_system_nodes: If True, include system cache nodes in cleaning
        min_degree: Minimum degree threshold for low-degree nodes
        remove_isolated: Remove isolated nodes
        remove_text_type: Remove Text type nodes
        remove_invalid_properties: Remove nodes with invalid properties
        remove_generic_names: Remove nodes with generic names
        remove_duplicates: Remove duplicate nodes
        remove_low_degree: Remove low-degree nodes
    
    Returns:
        Dictionary with cleaning statistics
    """
    print("=" * 70)
    print("KNOWLEDGE GRAPH CLEANING")
    print("=" * 70)
    
    if dry_run:
        print("\n🔍 DRY RUN MODE - No nodes will be removed\n")
    
    # Get initial statistics
    print("\n📊 Initial Graph Statistics:")
    initial_stats = get_graph_statistics(G)
    print(f"   Total nodes: {initial_stats['total_nodes']:,}")
    print(f"   Total edges: {initial_stats['total_edges']:,}")
    print(f"   Node types: {len(initial_stats['nodes_by_type'])}")
    print(f"   Relation types: {len(initial_stats['edges_by_relation'])}")
    
    # Find all invalid nodes
    invalid_nodes = find_all_invalid_nodes(G, 
                                          include_system_nodes=include_system_nodes,
                                          min_degree=min_degree if remove_low_degree else 1)
    
    # Print report
    print_invalid_nodes_report(invalid_nodes)
    
    # Consolidate nodes to remove
    nodes_to_remove = set()
    
    if remove_isolated:
        for node in invalid_nodes["isolated"]:
            nodes_to_remove.add(node.get("key"))
    
    if remove_text_type:
        for node in invalid_nodes["text_type"]:
            nodes_to_remove.add(node.get("key"))
    
    if remove_invalid_properties:
        for node in invalid_nodes["invalid_properties"]:
            nodes_to_remove.add(node.get("key"))
    
    if remove_generic_names:
        # Only remove generic names with very few connections AND truly generic names
        # Skip proper nouns (they've already been filtered out in find_generic_name_nodes)
        for node in invalid_nodes["generic_names"]:
            name = node.get("name", "")
            degree = node.get("degree", 0)
            
            # Double-check: skip if it looks like a proper noun
            if is_likely_proper_noun(name):
                continue
            
            # Only remove if:
            # 1. Has 0-1 connections (low value)
            # AND
            # 2. Is a truly generic word/phrase (not a proper noun)
            if degree <= 1:
                name_lower = name.lower().strip()
                words = name_lower.split()
                
                # Single generic word
                if len(words) == 1 and name_lower in GENERIC_NAMES:
                    nodes_to_remove.add(node.get("key"))
                # Contains URL or brackets = invalid
                elif any(marker in name for marker in ["[", "]", "http://", "https://", "www."]):
                    nodes_to_remove.add(node.get("key"))
                # Very short generic phrases
                elif len(words) == 2 and words[0] in ["actual"] and words[1] in GENERIC_NAMES:
                    nodes_to_remove.add(node.get("key"))
    
    if remove_duplicates:
        for node in invalid_nodes["duplicates"]:
            nodes_to_remove.add(node.get("key"))
    
    if remove_low_degree:
        for node in invalid_nodes["low_degree"]:
            nodes_to_remove.add(node.get("key"))
    
    # Remove nodes (or just report in dry-run mode)
    total_removed = 0
    
    if nodes_to_remove:
        print(f"\n📋 Summary: {len(nodes_to_remove)} unique nodes will be removed")
        
        if not dry_run:
            # Remove nodes by category for better reporting
            if remove_isolated:
                removed = remove_isolated_nodes(G, exclude_system_types=not include_system_nodes)
                total_removed += removed
            
            if remove_text_type:
                removed = remove_text_type_nodes(G)
                total_removed += removed
            
            # Remove other invalid nodes
            other_nodes_to_remove = nodes_to_remove.copy()
            
            # Remove isolated and text nodes from the set (already handled above)
            for node in invalid_nodes["isolated"]:
                other_nodes_to_remove.discard(node.get("key"))
            for node in invalid_nodes["text_type"]:
                other_nodes_to_remove.discard(node.get("key"))
            
            if other_nodes_to_remove:
                removed = remove_nodes_by_keys(G, list(other_nodes_to_remove), reason="invalid properties/duplicates/generic")
                total_removed += removed
        else:
            print(f"\n🔍 DRY RUN: Would remove {len(nodes_to_remove)} nodes")
    
    # Get final statistics
    if not dry_run and total_removed > 0:
        print("\n📊 Final Graph Statistics:")
        final_stats = get_graph_statistics(G)
        print(f"   Total nodes: {final_stats['total_nodes']:,} ({final_stats['total_nodes'] - initial_stats['total_nodes']:+d})")
        print(f"   Total edges: {final_stats['total_edges']:,} ({final_stats['total_edges'] - initial_stats['total_edges']:+d})")
        print(f"   Node types: {len(final_stats['nodes_by_type'])} ({len(final_stats['nodes_by_type']) - len(initial_stats['nodes_by_type']):+d})")
        print(f"   Relation types: {len(final_stats['edges_by_relation'])} ({len(final_stats['edges_by_relation']) - len(initial_stats['edges_by_relation']):+d})")
    
    print("\n" + "=" * 70)
    print("✅ CLEANING COMPLETE")
    print("=" * 70)
    
    return {
        "initial_stats": initial_stats,
        "final_stats": get_graph_statistics(G) if not dry_run else initial_stats,
        "invalid_nodes": {k: len(v) for k, v in invalid_nodes.items()},
        "total_removed": total_removed if not dry_run else len(nodes_to_remove),
        "dry_run": dry_run
    }


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Clean the knowledge graph by removing invalid nodes",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only report issues without removing nodes"
    )
    
    parser.add_argument(
        "--validate-relationships",
        action="store_true",
        help="Validate relationships using LLM (expensive, slow)"
    )
    
    parser.add_argument(
        "--remove-system-nodes",
        action="store_true",
        help="Include system cache nodes in cleaning (default: exclude)"
    )
    
    parser.add_argument(
        "--min-degree",
        type=int,
        default=1,
        help="Minimum degree threshold for low-degree node detection (default: 1)"
    )
    
    parser.add_argument(
        "--remove-low-degree",
        action="store_true",
        help="Remove low-degree nodes (use with caution)"
    )
    
    parser.add_argument(
        "--skip-isolated",
        action="store_true",
        help="Skip removing isolated nodes"
    )
    
    parser.add_argument(
        "--skip-text-type",
        action="store_true",
        help="Skip removing Text type nodes"
    )
    
    parser.add_argument(
        "--skip-invalid-properties",
        action="store_true",
        help="Skip removing nodes with invalid properties"
    )
    
    parser.add_argument(
        "--skip-generic-names",
        action="store_true",
        help="Skip removing nodes with generic names"
    )
    
    parser.add_argument(
        "--skip-duplicates",
        action="store_true",
        help="Skip removing duplicate nodes"
    )
    
    args = parser.parse_args()
    
    # Connect to Neo4j
    try:
        G = Neo4jGraph()
        print("✅ Connected to Neo4j")
    except Exception as e:
        print(f"❌ Error connecting to Neo4j: {e}")
        sys.exit(1)
    
    try:
        # Clean the graph
        results = clean_knowledge_graph(
            G,
            dry_run=args.dry_run,
            validate_relationships=args.validate_relationships,
            include_system_nodes=args.remove_system_nodes,
            min_degree=args.min_degree,
            remove_isolated=not args.skip_isolated,
            remove_text_type=not args.skip_text_type,
            remove_invalid_properties=not args.skip_invalid_properties,
            remove_generic_names=not args.skip_generic_names,
            remove_duplicates=not args.skip_duplicates,
            remove_low_degree=args.remove_low_degree
        )
        
        # Save results to file
        results_file = Path(".checkpoints/cleaning_results.json")
        results_file.parent.mkdir(exist_ok=True)
        
        with open(results_file, "w") as f:
            json.dump(results, f, indent=2, default=str)
        
        print(f"\n💾 Results saved to: {results_file}")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error during cleaning: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        G.close()


if __name__ == "__main__":
    main()

