#!/usr/bin/env python3
"""
Intelligent Knowledge Graph Validation Script
=============================================

This script uses LLM-based validation to ensure knowledge graph accuracy.
It validates relationships per city using intelligent validation rather than
simple heuristics.

Features:
- Validates relationships in batches using LLM (per city context)
- Identifies and removes invalid relationships
- Removes orphaned nodes (nodes left without connections)
- Provides detailed validation reports
- Saves progress and can resume

Usage:
    python validate_kg_intelligent.py [--dry-run] [--city CITY_NAME] [--batch-size N]
"""

import sys
import os
import argparse
import json
import time
from typing import List, Dict, Set, Optional
from pathlib import Path
from datetime import datetime

# Add parent directory and src directory to path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
src_dir = os.path.join(parent_dir, 'src')
sys.path.insert(0, src_dir)
sys.path.insert(0, parent_dir)

from neo4j_utils import Neo4jGraph
from travel_triples import validate_triples_batch
from travel import sanitize_key


# Checkpoint directory for saving validation progress
VALIDATION_CHECKPOINT_DIR = Path(".checkpoints/validation")
VALIDATION_CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)


def get_all_cities(G: Neo4jGraph) -> List[Dict]:
    """Get all cities in the knowledge graph"""
    query = """
    MATCH (city {type: "City"})
    RETURN city.name as name, city.key as key
    ORDER BY city.name
    """
    result = G.execute_query(query)
    return [dict(record) for record in result]


def get_relationships_for_city(G: Neo4jGraph, city_name: str) -> List[Dict]:
    """
    Get all relationships (triples) for entities in a specific city
    
    Returns list of dicts with: node1_name, node1_type, relation, node2_name, node2_type,
                                node1_key, node2_key, rel_id
    """
    city_key = sanitize_key(city_name)
    
    query = """
    MATCH (city {type: "City", key: $city_key})<-[:LOCATED_IN]-(place)
    MATCH (place)-[r]->(target)
    WHERE place.key IS NOT NULL 
      AND target.key IS NOT NULL
      AND place.name IS NOT NULL
      AND target.name IS NOT NULL
      AND r.relation IS NOT NULL
    RETURN place.name as node1_name,
           place.type as node1_type,
           place.key as node1_key,
           r.relation as relation,
           target.name as node2_name,
           target.type as node2_type,
           target.key as node2_key,
           elementId(r) as rel_id
    UNION
    MATCH (city {type: "City", key: $city_key})<-[:LOCATED_IN]-(place)
    MATCH (source)-[r]->(place)
    WHERE source.key IS NOT NULL 
      AND place.key IS NOT NULL
      AND source.name IS NOT NULL
      AND place.name IS NOT NULL
      AND r.relation IS NOT NULL
    RETURN source.name as node1_name,
           source.type as node1_type,
           source.key as node1_key,
           r.relation as relation,
           place.name as node2_name,
           place.type as node2_type,
           place.key as node2_key,
           elementId(r) as rel_id
    """
    
    result = G.execute_query(query, {"city_key": city_key})
    return [dict(record) for record in result]


def get_all_relationships(G: Neo4jGraph, limit: Optional[int] = None) -> List[Dict]:
    """
    Get all relationships in the graph (not just city-specific)
    
    Returns list of dicts with relationship information
    """
    limit_clause = f"LIMIT {limit}" if limit else ""
    
    query = f"""
    MATCH (n1)-[r]->(n2)
    WHERE n1.key IS NOT NULL 
      AND n2.key IS NOT NULL
      AND n1.name IS NOT NULL
      AND n2.name IS NOT NULL
      AND r.relation IS NOT NULL
      AND NOT (n1.type IN $system_types)
      AND NOT (n2.type IN $system_types)
    RETURN n1.name as node1_name,
           n1.type as node1_type,
           n1.key as node1_key,
           r.relation as relation,
           n2.name as node2_name,
           n2.type as node2_type,
           n2.key as node2_key,
           elementId(r) as rel_id
    ORDER BY n1.name, r.relation
    {limit_clause}
    """
    
    SYSTEM_NODE_TYPES = {"ValidationCache", "PlacesData", "WikipediaData", "ExtractionCache"}
    result = G.execute_query(query, {"system_types": list(SYSTEM_NODE_TYPES)})
    return [dict(record) for record in result]


def save_validation_checkpoint(city_name: Optional[str], validated_count: int, 
                               invalid_relationships: List[Dict], stats: Dict):
    """Save validation progress to checkpoint file"""
    checkpoint_file = VALIDATION_CHECKPOINT_DIR / f"{city_name or 'all'}_validation.json"
    
    checkpoint_data = {
        "city": city_name,
        "validated_count": validated_count,
        "invalid_relationships": invalid_relationships,
        "stats": stats,
        "timestamp": datetime.now().isoformat()
    }
    
    with open(checkpoint_file, "w") as f:
        json.dump(checkpoint_data, f, indent=2, default=str)


def load_validation_checkpoint(city_name: Optional[str]) -> Optional[Dict]:
    """Load validation checkpoint if exists"""
    checkpoint_file = VALIDATION_CHECKPOINT_DIR / f"{city_name or 'all'}_validation.json"
    
    if checkpoint_file.exists():
        with open(checkpoint_file, "r") as f:
            return json.load(f)
    return None


def remove_relationships(G: Neo4jGraph, rel_ids: List[str]) -> int:
    """Remove relationships by their Neo4j elementIds"""
    if not rel_ids:
        return 0
    
    removed_count = 0
    batch_size = 100
    
    for i in range(0, len(rel_ids), batch_size):
        batch = rel_ids[i:i + batch_size]
        
        query = """
        MATCH ()-[r]->()
        WHERE elementId(r) IN $rel_ids
        DELETE r
        RETURN count(r) as deleted_count
        """
        
        try:
            result = G.execute_query(query, {"rel_ids": batch})
            if result and len(result) > 0:
                deleted_count = result[0].get("deleted_count", 0)
                removed_count += deleted_count
        except Exception as e:
            print(f"   ⚠️  Error removing batch {i//batch_size + 1}: {e}")
    
    return removed_count


def remove_orphaned_nodes(G: Neo4jGraph, exclude_system_types: bool = True) -> int:
    """Remove nodes that are no longer connected after relationship removal"""
    SYSTEM_NODE_TYPES = {"ValidationCache", "PlacesData", "WikipediaData", "ExtractionCache"}
    
    if exclude_system_types:
        query = """
        MATCH (n)
        WHERE NOT (n)-[]-()
          AND n.type IS NOT NULL
          AND NOT (n.type IN $system_types)
        DETACH DELETE n
        RETURN count(n) as deleted_count
        """
        result = G.execute_query(query, {"system_types": list(SYSTEM_NODE_TYPES)})
    else:
        query = """
        MATCH (n)
        WHERE NOT (n)-[]-()
          AND n.type IS NOT NULL
        DETACH DELETE n
        RETURN count(n) as deleted_count
        """
        result = G.execute_query(query, {})
    
    deleted_count = 0
    if result and len(result) > 0:
        deleted_count = result[0].get("deleted_count", 0)
    
    return deleted_count


def validate_relationships_for_city(G: Neo4jGraph, city_name: str, 
                                   batch_size: int = 5,
                                   dry_run: bool = False,
                                   resume: bool = True) -> Dict:
    """
    Validate all relationships for a specific city using LLM
    
    Returns:
        Dictionary with validation statistics and invalid relationships
    """
    print(f"\n{'='*70}")
    print(f"VALIDATING RELATIONSHIPS FOR: {city_name}")
    print(f"{'='*70}")
    
    # Load checkpoint if resuming
    invalid_relationships = []
    validated_count = 0
    
    if resume:
        checkpoint = load_validation_checkpoint(city_name)
        if checkpoint:
            print(f"📂 Resuming from checkpoint...")
            validated_count = checkpoint.get("validated_count", 0)
            invalid_relationships = checkpoint.get("invalid_relationships", [])
            print(f"   Already validated: {validated_count} relationships")
    
    # Get all relationships for this city
    print(f"\n📊 Fetching relationships for {city_name}...")
    relationships = get_relationships_for_city(G, city_name)
    
    if not relationships:
        print(f"   ℹ️  No relationships found for {city_name}")
        return {
            "city": city_name,
            "total_relationships": 0,
            "validated": 0,
            "invalid": 0,
            "invalid_relationships": []
        }
    
    print(f"   Found {len(relationships)} relationships")
    
    # Skip already validated relationships
    if resume and validated_count > 0:
        relationships = relationships[validated_count:]
        print(f"   Validating remaining {len(relationships)} relationships...")
    
    # Validate in batches
    invalid_rel_ids = set()
    total_validated = validated_count
    
    for i in range(0, len(relationships), batch_size):
        batch = relationships[i:i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (len(relationships) + batch_size - 1) // batch_size
        
        print(f"\n   Validating batch {batch_num}/{total_batches} ({len(batch)} relationships)...")
        
        # Prepare triples for validation
        triples = []
        for rel in batch:
            triples.append({
                "node1": rel.get("node1_name", ""),
                "relation": rel.get("relation", ""),
                "node2": rel.get("node2_name", ""),
                "node1_type": rel.get("node1_type", ""),
                "node2_type": rel.get("node2_type", "")
            })
        
        # Validate batch
        try:
            validation_results = validate_triples_batch(triples, destination_location=city_name)
            
            # Process validation results
            for j, result in enumerate(validation_results):
                if j < len(batch):
                    rel = batch[j]
                    is_valid = result.get("valid", True)
                    confidence = result.get("confidence", 1.0)
                    reasoning = result.get("reasoning", "")
                    
                    # Only flag as invalid if explicitly marked invalid AND low confidence in validity
                    # Be conservative - default to keeping relationships
                    # Only remove if LLM is very confident it's wrong (confidence < 0.3 means high confidence in invalidity)
                    if not is_valid and confidence < 0.3:
                        invalid_rel_ids.add(rel.get("rel_id"))
                        invalid_relationships.append({
                            "rel_id": rel.get("rel_id"),
                            "node1_name": rel.get("node1_name"),
                            "node1_type": rel.get("node1_type"),
                            "relation": rel.get("relation"),
                            "node2_name": rel.get("node2_name"),
                            "node2_type": rel.get("node2_type"),
                            "confidence": confidence,
                            "reasoning": reasoning,
                            "suggested_fix": result.get("suggested_fix")
                        })
                        
                        print(f"      ❌ INVALID: ({rel.get('node1_name')}, {rel.get('relation')}, {rel.get('node2_name')})")
                        print(f"         Reason: {reasoning[:100]}...")
            
            total_validated += len(batch)
            
            # Save checkpoint after each batch
            if not dry_run:
                stats = {
                    "total_relationships": len(relationships),
                    "validated": total_validated,
                    "invalid": len(invalid_relationships)
                }
                save_validation_checkpoint(city_name, total_validated, invalid_relationships, stats)
            
            # Small delay to avoid overwhelming the LLM
            if i + batch_size < len(relationships):
                time.sleep(1)
                
        except Exception as e:
            print(f"      ⚠️  Error validating batch {batch_num}: {e}")
            # Continue with next batch
            continue
    
    # Summary
    print(f"\n📊 Validation Summary for {city_name}:")
    print(f"   Total relationships: {len(relationships) + validated_count}")
    print(f"   Validated: {total_validated}")
    print(f"   Invalid: {len(invalid_relationships)}")
    print(f"   Invalid percentage: {len(invalid_relationships) / max(total_validated, 1) * 100:.1f}%")
    
    return {
        "city": city_name,
        "total_relationships": len(relationships) + validated_count,
        "validated": total_validated,
        "invalid": len(invalid_relationships),
        "invalid_relationships": invalid_relationships,
        "invalid_rel_ids": list(invalid_rel_ids)
    }


def validate_all_relationships(G: Neo4jGraph, batch_size: int = 5,
                              dry_run: bool = False,
                              limit: Optional[int] = None) -> Dict:
    """
    Validate all relationships in the graph (not city-specific)
    
    Useful when cities are not clearly separated or for global validation
    """
    print(f"\n{'='*70}")
    print(f"VALIDATING ALL RELATIONSHIPS IN GRAPH")
    print(f"{'='*70}")
    
    # Get all relationships
    print(f"\n📊 Fetching relationships...")
    relationships = get_all_relationships(G, limit=limit)
    
    if not relationships:
        print(f"   ℹ️  No relationships found")
        return {
            "total_relationships": 0,
            "validated": 0,
            "invalid": 0,
            "invalid_relationships": []
        }
    
    print(f"   Found {len(relationships)} relationships")
    
    # Validate in batches
    invalid_relationships = []
    invalid_rel_ids = set()
    
    for i in range(0, len(relationships), batch_size):
        batch = relationships[i:i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (len(relationships) + batch_size - 1) // batch_size
        
        print(f"\n   Validating batch {batch_num}/{total_batches} ({len(batch)} relationships)...")
        
        # Prepare triples for validation
        triples = []
        for rel in batch:
            triples.append({
                "node1": rel.get("node1_name", ""),
                "relation": rel.get("relation", ""),
                "node2": rel.get("node2_name", ""),
                "node1_type": rel.get("node1_type", ""),
                "node2_type": rel.get("node2_type", "")
            })
        
        # Validate batch (no city context)
        try:
            validation_results = validate_triples_batch(triples, destination_location=None)
            
            # Process validation results
            for j, result in enumerate(validation_results):
                if j < len(batch):
                    rel = batch[j]
                    is_valid = result.get("valid", True)
                    confidence = result.get("confidence", 1.0)
                    reasoning = result.get("reasoning", "")
                    
                    # Only flag as invalid if explicitly marked invalid AND high confidence in invalidity
                    # Be conservative - default to keeping relationships, only remove clearly wrong ones
                    # Low confidence score (< 0.3) when invalid means LLM is confident it's wrong
                    if not is_valid and confidence < 0.3:
                        invalid_rel_ids.add(rel.get("rel_id"))
                        invalid_relationships.append({
                            "rel_id": rel.get("rel_id"),
                            "node1_name": rel.get("node1_name"),
                            "relation": rel.get("relation"),
                            "node2_name": rel.get("node2_name"),
                            "confidence": confidence,
                            "reasoning": reasoning
                        })
                        
                        print(f"      ❌ INVALID: ({rel.get('node1_name')}, {rel.get('relation')}, {rel.get('node2_name')})")
            
            # Small delay
            if i + batch_size < len(relationships):
                time.sleep(1)
                
        except Exception as e:
            print(f"      ⚠️  Error validating batch {batch_num}: {e}")
            continue
    
    print(f"\n📊 Validation Summary:")
    print(f"   Total relationships: {len(relationships)}")
    print(f"   Invalid: {len(invalid_relationships)}")
    print(f"   Invalid percentage: {len(invalid_relationships) / max(len(relationships), 1) * 100:.1f}%")
    
    return {
        "total_relationships": len(relationships),
        "validated": len(relationships),
        "invalid": len(invalid_relationships),
        "invalid_relationships": invalid_relationships,
        "invalid_rel_ids": list(invalid_rel_ids)
    }


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Intelligent LLM-based knowledge graph validation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only validate, don't remove invalid relationships"
    )
    
    parser.add_argument(
        "--city",
        type=str,
        help="Validate relationships for a specific city only"
    )
    
    parser.add_argument(
        "--batch-size",
        type=int,
        default=5,
        help="Number of relationships to validate per LLM call (default: 5)"
    )
    
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Don't resume from checkpoint (start fresh)"
    )
    
    parser.add_argument(
        "--limit",
        type=int,
        help="Limit number of relationships to validate (for testing)"
    )
    
    parser.add_argument(
        "--remove-orphaned",
        action="store_true",
        help="Remove orphaned nodes after removing invalid relationships"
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
        # Get initial statistics
        print("\n📊 Initial Graph Statistics:")
        total_nodes = G.number_of_nodes()
        total_edges = G.number_of_edges()
        print(f"   Total nodes: {total_nodes:,}")
        print(f"   Total edges: {total_edges:,}")
        
        # Validate relationships
        if args.city:
            # Validate for specific city
            validation_result = validate_relationships_for_city(
                G,
                args.city,
                batch_size=args.batch_size,
                dry_run=args.dry_run,
                resume=not args.no_resume
            )
        else:
            # Get all cities or validate all relationships
            cities = get_all_cities(G)
            
            if cities:
                print(f"\n🏙️  Found {len(cities)} cities in graph")
                
                # Validate each city
                all_results = []
                for city in cities:
                    city_name = city.get("name")
                    result = validate_relationships_for_city(
                        G,
                        city_name,
                        batch_size=args.batch_size,
                        dry_run=args.dry_run,
                        resume=not args.no_resume
                    )
                    all_results.append(result)
                
                # Aggregate results
                all_invalid_ids = []
                for r in all_results:
                    invalid_ids = r.get("invalid_rel_ids", [])
                    if invalid_ids:
                        all_invalid_ids.extend(invalid_ids)
                
                validation_result = {
                    "cities_validated": len(all_results),
                    "total_relationships": sum(r.get("total_relationships", 0) for r in all_results),
                    "total_validated": sum(r.get("validated", 0) for r in all_results),
                    "total_invalid": sum(r.get("invalid", 0) for r in all_results),
                    "invalid_rel_ids": all_invalid_ids,
                    "city_results": all_results
                }
            else:
                # No cities found, validate all relationships
                print("\n⚠️  No cities found, validating all relationships...")
                validation_result = validate_all_relationships(
                    G,
                    batch_size=args.batch_size,
                    dry_run=args.dry_run,
                    limit=args.limit
                )
        
        # Remove invalid relationships if not dry-run
        if not args.dry_run:
            invalid_ids = validation_result.get("invalid_rel_ids", [])
            
            if invalid_ids:
                print(f"\n🧹 Removing {len(invalid_ids)} invalid relationships...")
                removed = remove_relationships(G, invalid_ids)
                print(f"   ✅ Removed {removed} relationships")
            
            # Remove orphaned nodes
            if args.remove_orphaned:
                print(f"\n🧹 Removing orphaned nodes...")
                orphaned_removed = remove_orphaned_nodes(G)
                print(f"   ✅ Removed {orphaned_removed} orphaned nodes")
        
        # Final statistics
        if not args.dry_run:
            print("\n📊 Final Graph Statistics:")
            final_nodes = G.number_of_nodes()
            final_edges = G.number_of_edges()
            print(f"   Total nodes: {final_nodes:,} ({final_nodes - total_nodes:+d})")
            print(f"   Total edges: {final_edges:,} ({final_edges - total_edges:+d})")
        
        # Save final results
        results_file = VALIDATION_CHECKPOINT_DIR / "final_validation_results.json"
        with open(results_file, "w") as f:
            json.dump(validation_result, f, indent=2, default=str)
        
        print(f"\n💾 Results saved to: {results_file}")
        print("\n" + "="*70)
        print("✅ VALIDATION COMPLETE")
        print("="*70)
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        print("💾 Progress saved in checkpoint files")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error during validation: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        G.close()


if __name__ == "__main__":
    main()

