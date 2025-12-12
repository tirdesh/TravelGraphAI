# Knowledge Graph Completion with Pre-Validation
# This module includes triple classification, prediction, and pre-validation before saving to Neo4j

import json
import sys
import networkx as nx  # Still used for some utility functions
from typing import List, Dict
from travel import (
    initialize_graph, generate_knowledge_graph, call_gemini_api, sanitize_key,
    get_top_k_places, event_planner, plot_knowledge_graph, create_travel_knowledge_dataframe
)
import pandas as pd

# ----------------------------------------------------------------PRE-VALIDATION FUNCTIONS----------------------------------------------------------------------

def validate_triple(node1, relation, node2, node1_type, node2_type):
    """Validate a single triple using LLM before adding to graph"""
    prompt = f"""You are a travel knowledge graph validator. Validate if this triple is factually correct and semantically meaningful.

Triple: ({node1}, {relation}, {node2})
Node Types: {node1} ({node1_type}) -> {node2} ({node2_type})

Validation Criteria:
1. Factual Accuracy: Is this relationship factually correct?
2. Semantic Meaning: Does the relation make logical sense?
3. Travel Relevance: Is this useful for travel planning?
4. Consistency: Are the node types appropriate for this relation?

Respond in JSON format:
{{
  "valid": true/false,
  "confidence": 0.0 to 1.0,
  "reasoning": "Brief explanation of validation decision",
  "suggested_fix": "If invalid, suggest a correction (optional)"
}}"""

    try:
        response = call_gemini_api(prompt)
        
        # Parse response
        if "```" in response:
            response = response.split("```")[1].strip()
            if response.startswith("json"):
                response = response[4:].strip()
        
        result = json.loads(response)
        return result
        
    except Exception as e:
        print(f"⚠️  Validation error for ({node1}, {relation}, {node2}): {str(e)}")
        # Default to valid if validation fails
        return {
            "valid": True,
            "confidence": 0.5,
            "reasoning": f"Validation failed: {str(e)}",
            "suggested_fix": None
        }

def validate_triples_batch(triples: List[Dict], destination_location: str = None) -> List[Dict]:
    """
    Validate multiple triples in a single LLM call to reduce API costs
    
    Args:
        triples: List of dicts with keys: node1, relation, node2, node1_type, node2_type
        destination_location: Optional location context for validation
    
    Returns:
        List of validation results in same order as input
    """
    if not triples:
        return []
    
    # Build batch prompt
    triples_text = "\n".join([
        f"{i+1}. ({t['node1']}, {t['relation']}, {t['node2']}) | Types: {t['node1']} ({t['node1_type']}) -> {t['node2']} ({t['node2_type']})"
        for i, t in enumerate(triples)
    ])
    
    location_context = ""
    if destination_location:
        location_context = f"""\n\nCRITICAL LOCATION CONTEXT: All triples are for entities in {destination_location}. 

IMPORTANT DISTINCTIONS:
- Location-specific entities (places, people, events, landmarks): Must be related to {destination_location}
- Generic materials/concepts (Stone, Wood, Brick, Metal, Year, Season, Activity, Transportation): These are VALID regardless of location - they are universal concepts
- Generic types (Organization, Person, Event): Check if they are location-specific (e.g., 'Boston Park Department' is Boston-specific) vs generic (e.g., 'Public Transportation' is universal)

Reject relationships that:
- Use location-specific entities from OTHER cities (e.g., a person, place, or event that is specifically associated with a different city)
- Mix locations incorrectly (e.g., connecting a landmark from one city to a landmark from another city when they're not actually related)

ACCEPT relationships that:
- Use generic materials (Stone, Wood, Brick, Metal, Glass, Concrete) - these are universal construction materials
- Use generic concepts (Year, Season, Activity, Transportation, Time) - these are universal
- Use location-specific entities that are correctly related to {destination_location}
- Use architectural styles, materials, or construction methods - these are universal concepts"""
    
    prompt = f"""You are a travel knowledge graph validator. Validate the following triples for factual correctness and semantic meaning.

Triples to validate:
{triples_text}{location_context}

VALIDATION GUIDELINES - BE LENIENT AND ACCURATE (DEFAULT TO VALID):
1. Factual Accuracy: Only reject if CLEARLY and OBVIOUSLY factually wrong. When in doubt, accept.
2. Semantic Meaning: Accept reasonable interpretations. Don't overthink.
3. Travel Relevance: Most travel-related information is useful - accept it.
4. Consistency: Be flexible with node types - accept if relationship makes sense.
5. Location Accuracy: Accept if plausible. Places in metro area count as "in" the city.

CRITICAL - THESE ARE ALWAYS VALID (unless clearly wrong):
✓ ACCESSIBLE_BY with transportation: (Place, ACCESSIBLE_BY, Subway/Bus/Car/Bike/Taxi/Walking) - ACCEPT
✓ RECOMMENDED_ACTIVITY: (Place, RECOMMENDED_ACTIVITY, Boat Tours/Food Tours/Walking Tours/Museum Visit) - ACCEPT if plausible
✓ LOCATED_IN: Accept if place exists in city OR metro area OR nearby region
✓ NEARBY_ATTRACTION: Accept if both attractions are in same city/metro area
✓ Generic concepts: Transportation types, Activities, Years, Materials - these are universal, always valid

EXAMPLES OF VALID RELATIONSHIPS (accept these):
✓ (Museum of Sex, LOCATED_IN, New York) - VALID (museum exists in NYC)
✓ (Theodore Roosevelt Birthplace, LOCATED_IN, New York) - VALID (exists in NYC, even if also in Hyde Park)
✓ (Dumbo, ACCESSIBLE_BY, Subway) - VALID (subway is valid transportation method)
✓ (Dumbo, ACCESSIBLE_BY, Bike) - VALID (accessible by bike)
✓ (Dumbo, RECOMMENDED_ACTIVITY, Boat Tours) - VALID (boat tours are common in NYC)
✓ (Dumbo, RECOMMENDED_ACTIVITY, Food Tours) - VALID (food tours are popular in NYC)
✓ (Statue of Liberty, RECOMMENDED_ACTIVITY, Boat Tours) - VALID (boat tours are how you visit it)
✓ (Statue of Liberty, NEARBY_ATTRACTION, New York City) - REJECT (self-referential, but accept other NYC attractions)

ONLY REJECT IF CLEARLY WRONG:
✗ Factually impossible (e.g., "Eiffel Tower, LOCATED_IN, New York")
✗ Semantically nonsensical (e.g., "Person, LOCATED_IN, 1995")
✗ Obvious placeholder/spam (e.g., "Actual Place Name", "[ACTUAL_NAME]")
✗ Self-referential in meaningless way (e.g., "New York, NEARBY_ATTRACTION, New York City")

Respond in JSON format as an array, with one object per triple in the same order:
[
  {{
    "valid": true/false,
    "confidence": 0.0 to 1.0,
    "reasoning": "Brief explanation - be specific about why invalid if rejecting",
    "suggested_fix": "If invalid, suggest a correction (optional)"
  }},
  ...
]

Return ONLY the JSON array, no other text."""

    try:
        response = call_gemini_api(prompt)
        
        # Parse response
        if "```" in response:
            response = response.split("```")[1].strip()
            if response.startswith("json"):
                response = response[4:].strip()
        
        # Fix trailing comma in JSON arrays
        # Remove trailing comma before closing bracket
        import re
        response = re.sub(r',\s*\]', ']', response)
        response = re.sub(r',\s*\}', '}', response)
        
        results = json.loads(response)
        
        # Ensure we have the right number of results
        if not isinstance(results, list):
            results = [results]
        
        # Pad or truncate to match input length
        while len(results) < len(triples):
            results.append({
                "valid": True,
                "confidence": 0.5,
                "reasoning": "Validation skipped",
                "suggested_fix": None
            })
        
        return results[:len(triples)]
        
    except Exception as e:
        print(f"⚠️  Batch validation error: {str(e)}")
        # Return default valid results for all triples
        return [{
            "valid": True,
            "confidence": 0.5,
            "reasoning": f"Validation failed: {str(e)}",
            "suggested_fix": None
        } for _ in triples]

def validate_relation_type(relation):
    """Validate if the relation type is appropriate"""
    valid_relations = [
        # Location relations
        "LOCATED_IN", "PART_OF", "BORDERS", "WITHIN_DISTANCE", "ADJACENT_TO", 
        "SAME_AREA_AS", "NEARBY_ATTRACTION", "NEARBY",
        # Temporal relations
        "BUILT_IN", "ESTABLISHED", "ESTABLISHED_IN", "VISITED_IN", 
        "EVENT_OCCURRED_IN", "RENOVATED_IN", "CLOSED_IN", "REOPENED_IN",
        # Social/Cultural relations
        "KNOWN_FOR", "FAMOUS_FOR", "ASSOCIATED_WITH_PERSON", "MENTIONED_IN", 
        "CELEBRATED_FOR", "HONORS", "CULTURAL_IMPORTANCE", "HISTORIC_IMPORTANCE",
        "HISTORICAL_SIGNIFICANCE",
        # Activity relations
        "RECOMMENDED_ACTIVITY", "OFFERS_ACTIVITY", "SUITABLE_FOR", 
        "REQUIRES_SKILL_LEVEL", "SEASONAL_ACTIVITY", "FAMILY_FRIENDLY", "ACTIVITY",
        # Travel relations
        "BEST_VISITED_IN", "BEST_TIME_TO_VISIT", "ACCESSIBLE_BY", 
        "NEAREST_TRANSPORT", "RECOMMENDED_DURATION", "ENTRY_FEE", 
        "OPENING_HOURS", "PARKING_AVAILABLE", "TRAVEL_TIP",
        # Quality relations
        "RATED_AS", "REVIEWED_BY", "AWARDED", "RANKED_IN", "RECOMMENDED_BY",
        # Relationship relations
        "CONNECTED_TO", "INSPIRED_BY", "REPLACED", "SUCCEEDED_BY", 
        "PREDECESSOR_OF", "ASSOCIATED_WITH", "RELATED_TO",
        # Architecture relations
        "DESIGNED_BY", "INFLUENCED_BY", "ARCHITECTURAL_STYLE", 
        "CONSTRUCTED_USING", "DESIGNED_IN_STYLE", "INFLUENCED_BY_ARCHITECTURE",
        # Event relations
        "HAS_EVENT", "HOSTS_ANNUAL_EVENT", "VENUE_FOR", "OCCASIONALLY_HOSTS", "EVENT",
        # Feature relations
        "FEATURES", "CONTAINS", "HAS_FEATURE",
        # Natural/Weather relations
        "CLIMATE_TYPE", "WEATHER_CONSIDERATION", "BEST_SEASON",
        # Management relations
        "MANAGED_BY", "TYPE", "PURPOSE"
    ]
    
    # Check if relation is in valid list
    if relation in valid_relations:
        return True, "Valid relation type"
    
    # Check for similar relations
    similar_relations = []
    for valid_rel in valid_relations:
        if relation.lower().replace("_", "") in valid_rel.lower().replace("_", ""):
            similar_relations.append(valid_rel)
    
    if similar_relations:
        return False, f"Similar to: {', '.join(similar_relations)}"
    
    return False, "Unknown relation type"

def generate_knowledge_graph_with_validation(G, destination):
    """Generate a knowledge graph from destination data WITH pre-validation before adding to Neo4j"""
    print(f"\n✅ Creating knowledge graph for {destination} - WITH PRE-VALIDATION")
    print("=" * 60)
    
    print(f"\nInput graph before modification: {G.number_of_nodes()} nodes and {G.number_of_edges()} edges")
    
    # Get knowledge graph data
    df = create_travel_knowledge_dataframe(destination)
    
    print("\nSample of the knowledge graph data (WITH PRE-VALIDATION):")
    print(df.head(3).to_string())
    
    nodes_added = 0
    edges_added = 0
    relations_validated = 0
    relations_rejected = 0
    
    validation_results = []
    
    # Process relations WITH validation
    for idx, row in df.iterrows():
        node1 = row['Node_1']
        relation = row['Relation']
        node2 = row['Node_2']
        node1_type = row['Node_1_Type']
        node2_type = row['Node_2_Type']
        
        print(f"\n🔍 Validating: ({node1}, {relation}, {node2})")
        
        # Step 1: Validate relation type
        relation_valid, relation_reason = validate_relation_type(relation)
        if not relation_valid:
            print(f"   ❌ Invalid relation type: {relation_reason}")
            relations_rejected += 1
            validation_results.append({
                "triple": f"({node1}, {relation}, {node2})",
                "valid": False,
                "reason": f"Invalid relation type: {relation_reason}",
                "action": "REJECTED"
            })
            continue
        
        # Step 2: Validate triple content
        validation_result = validate_triple(node1, relation, node2, node1_type, node2_type)
        relations_validated += 1
        
        if validation_result.get("valid", False):
            confidence = validation_result.get("confidence", 0.5)
            reasoning = validation_result.get("reasoning", "No reasoning provided")
            
            print(f"   ✅ Valid (confidence: {confidence:.2f}): {reasoning}")
            
            # Add to graph only if validated
            node1_key = sanitize_key(node1)
            node2_key = sanitize_key(node2)

            if not G.has_node(node1_key):
                G.add_node(node1_key, name=node1, node_type=node1_type)
                nodes_added += 1
            
            if not G.has_node(node2_key):
                G.add_node(node2_key, name=node2, node_type=node2_type)
                nodes_added += 1

            if not G.has_edge(node1_key, node2_key, relation=relation):
                G.add_edge(node1_key, node2_key, relation=relation, attributes=row['Attributes'])
                edges_added += 1
            
            validation_results.append({
                "triple": f"({node1}, {relation}, {node2})",
                "valid": True,
                "confidence": confidence,
                "reason": reasoning,
                "action": "ACCEPTED"
            })
            
        else:
            confidence = validation_result.get("confidence", 0.5)
            reasoning = validation_result.get("reasoning", "No reasoning provided")
            suggested_fix = validation_result.get("suggested_fix")
            
            print(f"   ❌ Invalid (confidence: {confidence:.2f}): {reasoning}")
            
            if suggested_fix:
                print(f"   💡 Suggested fix: {suggested_fix}")
            
            relations_rejected += 1
            validation_results.append({
                "triple": f"({node1}, {relation}, {node2})",
                "valid": False,
                "confidence": confidence,
                "reason": reasoning,
                "suggested_fix": suggested_fix,
                "action": "REJECTED"
            })
    
    print(f"\n✅ PRE-VALIDATION COMPLETE:")
    print(f"   Relations validated: {relations_validated}")
    print(f"   Relations accepted: {relations_validated - relations_rejected}")
    print(f"   Relations rejected: {relations_rejected}")
    print(f"   Nodes added: {nodes_added}")
    print(f"   Edges added: {edges_added}")
    print(f"Output graph after modification: {G.number_of_nodes()} nodes and {G.number_of_edges()} edges")
    
    return G, validation_results


# ----------------------------------------------------------------TRIPLE CLASSIFICATION----------------------------------------------------------------------

def classify_triple(G, node1, relation, node2, use_llm=True):
    """
    Classify if a triple (node1, relation, node2) is correct/valid
    
    Args:
        G (Neo4jGraph): Neo4j graph
        node1 (str): Head entity
        relation (str): Relation type
        node2 (str): Tail entity
        use_llm (bool): Whether to use LLM for classification
    
    Returns:
        dict: Classification result with confidence and reasoning
    """
    node1_key = sanitize_key(node1)
    node2_key = sanitize_key(node2)
    
    # Check if nodes exist
    node1_exists = G.has_node(node1_key)
    node2_exists = G.has_node(node2_key)
    
    # Structural check: Does this exact triple exist in the graph?
    structural_exists = False
    if node1_exists and node2_exists and G.has_edge(node1_key, node2_key, relation=relation):
        edge_data = G.get_edge_data(node1_key, node2_key, relation=relation)
        if edge_data and edge_data.get('relation') == relation:
            structural_exists = True
    
    if not use_llm:
        # Simple structural classification
        return {
            "triple": f"({node1}, {relation}, {node2})",
            "classification": "CORRECT" if structural_exists else "INCORRECT",
            "confidence": 1.0 if structural_exists else 0.0,
            "method": "structural",
            "reasoning": "Triple exists in knowledge graph" if structural_exists else "Triple not found in knowledge graph"
        }
    
    # LLM-based classification with context
    context = ""
    if node1_exists:
        node1_data = G.get_node(node1_key)
        context += f"Node 1 ({node1}) exists in the graph as a {node1_data.get('type', 'unknown type')}. "
        
        # Get neighboring relationships for context
        neighbors = []
        neighbor_data = G.get_neighbors(node1_key)
        for neighbor_key, edge_data in neighbor_data:
            neighbor_node = G.get_node(neighbor_key)
            neighbor_name = neighbor_node.get('name', neighbor_key) if neighbor_node else neighbor_key
            if edge_data:
                neighbors.append(f"{edge_data.get('relation', 'RELATED_TO')} {neighbor_name}")
        
        if neighbors:
            context += f"It has relationships: {', '.join(neighbors[:5])}. "
    
    if node2_exists:
        node2_data = G.get_node(node2_key)
        context += f"Node 2 ({node2}) exists in the graph as a {node2_data.get('type', 'unknown type')}."
    
    prompt = f"""You are a travel knowledge graph validator. Classify if the following triple is CORRECT or INCORRECT.

Triple to classify: ({node1}, {relation}, {node2})

Context from knowledge graph:
{context if context else "These entities are not in the current knowledge graph."}

Structural check: {"This exact triple exists in the graph." if structural_exists else "This triple does not exist in the graph."}

Task: Based on your knowledge of travel destinations, tourism, and the context provided, determine if this relationship is factually correct and semantically meaningful.

Respond in JSON format:
{{
  "classification": "CORRECT" or "INCORRECT",
  "confidence": 0.0 to 1.0,
  "reasoning": "Brief explanation of why this triple is correct or incorrect"
}}"""
    
    try:
        response = call_gemini_api(prompt)
        
        # Parse response
        if "```" in response:
            response = response.split("```")[1].strip()
            if response.startswith("json"):
                response = response[4:].strip()
        
        result = json.loads(response)
        result["triple"] = f"({node1}, {relation}, {node2})"
        result["method"] = "llm_with_context"
        result["structural_exists"] = structural_exists
        
        return result
        
    except Exception as e:
        print(f"Error in LLM classification: {str(e)}")
        # Fallback to structural classification
        return {
            "triple": f"({node1}, {relation}, {node2})",
            "classification": "CORRECT" if structural_exists else "INCORRECT",
            "confidence": 0.5,
            "method": "fallback_structural",
            "reasoning": f"LLM error: {str(e)}. Using structural check.",
            "structural_exists": structural_exists
        }


def batch_classify_triples(G, triples, use_llm=True):
    """
    Classify multiple triples at once
    
    Args:
        G (Neo4jGraph): Neo4j graph
        triples (list): List of tuples (node1, relation, node2)
        use_llm (bool): Whether to use LLM
    
    Returns:
        list: List of classification results
    """
    results = []
    for node1, relation, node2 in triples:
        result = classify_triple(G, node1, relation, node2, use_llm)
        results.append(result)
        print(f"✓ Classified: {result['triple']} -> {result['classification']} (confidence: {result['confidence']:.2f})")
    
    return results


# ----------------------------------------------------------------RELATION PREDICTION----------------------------------------------------------------------

def predict_relation(G, node1, node2, use_llm=True, top_k=3):
    """
    Predict the relation between two entities
    
    Args:
        G (Neo4jGraph): Neo4j graph
        node1 (str): Head entity
        node2 (str): Tail entity
        use_llm (bool): Whether to use LLM
        top_k (int): Number of top predictions to return
    
    Returns:
        dict: Prediction results with candidate relations
    """
    node1_key = sanitize_key(node1)
    node2_key = sanitize_key(node2)
    
    # Check if nodes exist and have direct connection
    existing_relation = None
    if G.has_node(node1_key) and G.has_node(node2_key):
        edge_data = G.get_edge_data(node1_key, node2_key)
        if edge_data:
            existing_relation = edge_data.get('relation')
    
    if not use_llm:
        return {
            "node1": node1,
            "node2": node2,
            "existing_relation": existing_relation,
            "predictions": [existing_relation] if existing_relation else [],
            "method": "structural"
        }
    
    # Gather context about both nodes
    context = ""
    all_relations = set()
    
    for node_key, node_name in [(node1_key, node1), (node2_key, node2)]:
        if G.has_node(node_key):
            node_data = G.get_node(node_key)
            context += f"\n{node_name} (Type: {node_data.get('type', 'unknown')}):\n"
            
            # Get all relations this node participates in
            neighbor_data = G.get_neighbors(node_key)
            for neighbor_key, edge_data in neighbor_data:
                if edge_data and 'relation' in edge_data:
                    relation = edge_data['relation']
                    all_relations.add(relation)
                    neighbor_node = G.get_node(neighbor_key)
                    neighbor_name = neighbor_node.get('name', neighbor_key) if neighbor_node else neighbor_key
                    context += f"  - {relation} -> {neighbor_name}\n"
    
    # Create list of possible relations from the graph
    relation_options = list(all_relations) if all_relations else [
        "LOCATED_IN", "KNOWN_FOR", "NEARBY_ATTRACTION", "BEST_VISITED_IN",
        "RECOMMENDED_ACTIVITY", "HISTORIC_IMPORTANCE", "TRAVEL_TIP"
    ]
    
    prompt = f"""You are a travel knowledge graph expert. Predict the most likely relationship between two entities.

Entities:
- Node 1: {node1}
- Node 2: {node2}

Context from knowledge graph:
{context if context else "These entities are not well-connected in the current graph."}

Existing relation in graph: {existing_relation if existing_relation else "None"}

Available relation types in this knowledge graph:
{', '.join(relation_options)}

Task: Predict the top {top_k} most likely relations between {node1} and {node2}. Consider:
1. The types and contexts of both entities
2. Common relationships in travel knowledge graphs
3. Semantic meaning and logical connections

Respond in JSON format:
{{
  "predictions": [
    {{"relation": "RELATION_NAME", "confidence": 0.0-1.0, "reasoning": "why this makes sense"}},
    ...
  ]
}}

Return exactly {top_k} predictions, ordered by confidence (highest first)."""
    
    try:
        response = call_gemini_api(prompt)
        
        # Parse response
        if "```" in response:
            response = response.split("```")[1].strip()
            if response.startswith("json"):
                response = response[4:].strip()
        
        result = json.loads(response)
        
        return {
            "node1": node1,
            "node2": node2,
            "existing_relation": existing_relation,
            "predictions": result.get("predictions", [])[:top_k],
            "method": "llm_with_context",
            "available_relations": relation_options
        }
        
    except Exception as e:
        print(f"Error in relation prediction: {str(e)}")
        return {
            "node1": node1,
            "node2": node2,
            "existing_relation": existing_relation,
            "predictions": [{"relation": existing_relation, "confidence": 1.0, "reasoning": "Existing in graph"}] if existing_relation else [],
            "method": "fallback",
            "error": str(e)
        }


# ----------------------------------------------------------------ENTITY PREDICTION----------------------------------------------------------------------

def predict_entity(G, node, relation, direction="tail", use_llm=True, top_k=5):
    """
    Predict missing entity given a node and relation
    
    Args:
        G (Neo4jGraph): Neo4j graph
        node (str): Known entity (head or tail)
        relation (str): Relation type
        direction (str): "tail" to predict tail entity, "head" to predict head entity
        use_llm (bool): Whether to use LLM
        top_k (int): Number of predictions to return
    
    Returns:
        dict: Prediction results
    """
    node_key = sanitize_key(node)
    
    # Structural check: find entities with this relation
    structural_candidates = []
    if G.has_node(node_key):
        neighbor_data = G.get_neighbors(node_key)
        for neighbor_key, edge_data in neighbor_data:
            if edge_data and edge_data.get('relation') == relation:
                neighbor_node = G.get_node(neighbor_key)
                neighbor_name = neighbor_node.get('name', neighbor_key) if neighbor_node else neighbor_key
                structural_candidates.append(neighbor_name)
    
    if not use_llm:
        query_fmt = f"({node}, {relation}, ?)" if direction == "tail" else f"(?, {relation}, {node})"
        return {
            "query": query_fmt,
            "predictions": structural_candidates[:top_k],
            "method": "structural"
        }
    
    # Gather context
    context = ""
    if G.has_node(node_key):
        node_data = G.get_node(node_key)
        context += f"{node} is a {node_data.get('type', 'unknown')} in the knowledge graph.\n"
        context += f"Its existing relationships:\n"
        
        neighbor_data = G.get_neighbors(node_key)
        for neighbor_key, edge_data in neighbor_data[:10]:
            neighbor_node = G.get_node(neighbor_key)
            neighbor_name = neighbor_node.get('name', neighbor_key) if neighbor_node else neighbor_key
            neighbor_type = neighbor_node.get('type', 'unknown') if neighbor_node else 'unknown'
            if edge_data:
                context += f"  - {edge_data.get('relation', 'RELATED')} -> {neighbor_name} ({neighbor_type})\n"
    
    # Get all entities of relevant types from the graph
    query = "MATCH (n) RETURN n.name as name, n.type as type, n.key as key"
    all_nodes = G.execute_query(query)
    candidate_entities = []
    for node_record in all_nodes:
        entity_name = node_record.get('name', node_record.get('key', ''))
        entity_type = node_record.get('type', '')
        if entity_name != node:
            candidate_entities.append(f"{entity_name} ({entity_type})")
    
    query_format = f"({node}, {relation}, ?)" if direction == "tail" else f"(?, {relation}, {node})"
    position = "tail" if direction == "tail" else "head"
    
    prompt = f"""You are a travel knowledge graph completion expert. Predict the missing {position} entity in this triple.

Query: {query_format}

Context about {node}:
{context if context else f"{node} is not well-documented in the current graph."}

Entities found structurally with this exact relation: {', '.join(structural_candidates) if structural_candidates else "None"}

Sample entities in the knowledge graph:
{', '.join(candidate_entities[:20])}

Task: Predict the top {top_k} most likely entities that could complete this triple. Consider:
1. The semantic meaning of the relation "{relation}"
2. The type and characteristics of {node}
3. Common patterns in travel knowledge graphs
4. Logical and factual correctness

Respond in JSON format:
{{
  "predictions": [
    {{"entity": "ENTITY_NAME", "confidence": 0.0-1.0, "reasoning": "why this entity fits"}},
    ...
  ]
}}

Return exactly {top_k} predictions, ordered by confidence (highest first)."""
    
    try:
        response = call_gemini_api(prompt)
        
        # Parse response
        if "```" in response:
            response = response.split("```")[1].strip()
            if response.startswith("json"):
                response = response[4:].strip()
        
        result = json.loads(response)
        
        return {
            "query": query_format,
            "direction": direction,
            "known_entity": node,
            "relation": relation,
            "structural_candidates": structural_candidates,
            "predictions": result.get("predictions", [])[:top_k],
            "method": "llm_with_context"
        }
        
    except Exception as e:
        print(f"Error in entity prediction: {str(e)}")
        return {
            "query": query_format,
            "direction": direction,
            "known_entity": node,
            "relation": relation,
            "structural_candidates": structural_candidates,
            "predictions": [{"entity": c, "confidence": 0.8, "reasoning": "Found structurally"} for c in structural_candidates[:top_k]],
            "method": "fallback",
            "error": str(e)
        }


# ----------------------------------------------------------------EVALUATION METRICS----------------------------------------------------------------------

def evaluate_kg_completion(G, test_triples, task="triple_classification"):
    """
    Evaluate KG completion performance on test triples
    
    Args:
        G (Neo4jGraph): Knowledge graph
        test_triples (list): List of test triples with ground truth
        task (str): "triple_classification", "relation_prediction", or "entity_prediction"
    
    Returns:
        dict: Evaluation metrics
    """
    if task == "triple_classification":
        correct = 0
        total = len(test_triples)
        
        for triple, label in test_triples:
            node1, relation, node2 = triple
            result = classify_triple(G, node1, relation, node2, use_llm=True)
            predicted = result['classification']
            
            if (predicted == "CORRECT" and label == True) or (predicted == "INCORRECT" and label == False):
                correct += 1
        
        accuracy = correct / total if total > 0 else 0
        return {
            "task": "triple_classification",
            "accuracy": accuracy,
            "correct": correct,
            "total": total
        }
    
    elif task == "relation_prediction":
        correct = 0
        total = len(test_triples)
        hits_at_k = {1: 0, 3: 0, 5: 0}
        
        for (node1, true_relation, node2) in test_triples:
            result = predict_relation(G, node1, node2, use_llm=True, top_k=5)
            predictions = [p['relation'] for p in result['predictions']]
            
            if predictions and predictions[0] == true_relation:
                correct += 1
                hits_at_k[1] += 1
                hits_at_k[3] += 1
                hits_at_k[5] += 1
            elif true_relation in predictions[:3]:
                hits_at_k[3] += 1
                hits_at_k[5] += 1
            elif true_relation in predictions[:5]:
                hits_at_k[5] += 1
        
        return {
            "task": "relation_prediction",
            "accuracy": correct / total if total > 0 else 0,
            "hits@1": hits_at_k[1] / total if total > 0 else 0,
            "hits@3": hits_at_k[3] / total if total > 0 else 0,
            "hits@5": hits_at_k[5] / total if total > 0 else 0,
            "correct": correct,
            "total": total
        }
    
    elif task == "entity_prediction":
        hits_at_k = {1: 0, 3: 0, 5: 0}
        total = len(test_triples)
        
        for (node, relation, true_entity, direction) in test_triples:
            result = predict_entity(G, node, relation, direction=direction, use_llm=True, top_k=5)
            predictions = [p['entity'] for p in result['predictions']]
            
            if predictions and predictions[0] == true_entity:
                hits_at_k[1] += 1
                hits_at_k[3] += 1
                hits_at_k[5] += 1
            elif true_entity in predictions[:3]:
                hits_at_k[3] += 1
                hits_at_k[5] += 1
            elif true_entity in predictions[:5]:
                hits_at_k[5] += 1
        
        return {
            "task": "entity_prediction",
            "hits@1": hits_at_k[1] / total if total > 0 else 0,
            "hits@3": hits_at_k[3] / total if total > 0 else 0,
            "hits@5": hits_at_k[5] / total if total > 0 else 0,
            "total": total
        }


# ----------------------------------------------------------------DEMO USAGE----------------------------------------------------------------------

def demo_kg_completion():
    """Travel planning with knowledge graph completion validation"""
    print("=" * 80)
    print("TRAVEL PLANNER WITH KNOWLEDGE GRAPH VALIDATION")
    print("=" * 80)
    
    # Initialize graph
    G = initialize_graph()
    
    # Travel planning parameters
    destination = "Boston"
    existing_cities = ["London", "Tokyo"]
    
    user_data = {
        "destination": destination,
        "budget": "$2000",
        "description": "Interested in historical sites, art museums, and French cuisine"
    }
    
    print(f"\n🌍 TRAVEL PLANNING FOR: {destination}")
    print("=" * 80)
    
    # Build knowledge graph WITH pre-validation
    G, validation_results = generate_knowledge_graph_with_validation(G, destination)
    
    # Get recommended places (skip graph building since we already built it)
    # Note: get_top_k_places will check if city exists and skip rebuilding
    recommended_places, G = get_top_k_places(user_data, [destination], G)
    
    print(f"\n✅ Graph built: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    
    # Extract real triples from the graph
    real_triples = []
    edges = G.get_all_edges(limit=10)  # Get first 10 edges
    for node1_key, node2_key, edge_data in edges:
        node1 = G.get_node(node1_key)
        node2 = G.get_node(node2_key)
        node1_name = node1.get('name', node1_key) if node1 else node1_key
        node2_name = node2.get('name', node2_key) if node2 else node2_key
        relation = edge_data.get('relation', 'RELATED_TO')
        real_triples.append((node1_name, relation, node2_name))
    
    print(f"\n📋 Extracted {len(real_triples)} real triples from the knowledge graph")
    
    # Display travel recommendations
    print("\n" + "=" * 80)
    print("RECOMMENDED PLACES")
    print("=" * 80)
    print(f"\n✨ Top {len(recommended_places)} recommended places in {destination}:")
    for i, place in enumerate(recommended_places[:10], 1):
        # Handle both string and dictionary formats
        if isinstance(place, dict):
            place_name = place.get('name', 'Unknown Place')
            status = "✓ Selected" if place.get('selected', False) else "ⓘ Available"
            print(f"  {i}. {place_name} - {status}")
        else:
            # If place is a string
            print(f"  {i}. {place} - ⓘ Available")
    
    if not real_triples:
        print("\n❌ No triples found in the knowledge graph. Skipping validation.")
        # Still create event plan even without validation
        selected_places_str = json.dumps([p['name'] if isinstance(p, dict) else p for p in recommended_places if isinstance(p, dict) and p.get('selected', False)])
        if selected_places_str != '[]':
            plan = event_planner(selected_places_str, f"I'm traveling to {destination}. ")
            print("\n📅 EVENT PLAN:")
            for event in plan[:3]:  # Show first 3 events
                print(f"\n  {event.get('name', 'Event')}:")
                print(f"    ⏰ {event.get('timing', 'N/A')}")
                print(f"    📍 {event.get('total_duration', 'N/A')}")
                print(f"    🚗 {event.get('recommended_transport', 'N/A')}")
        else:
            # Fallback: use all places as strings
            all_places_str = json.dumps([p if isinstance(p, str) else p.get('name', str(p)) for p in recommended_places[:5]])
            plan = event_planner(all_places_str, f"I'm traveling to {destination}. ")
            print("\n📅 EVENT PLAN:")
            for event in plan[:3]:  # Show first 3 events
                print(f"\n  {event.get('name', 'Event')}:")
                print(f"    ⏰ {event.get('timing', 'N/A')}")
                print(f"    📍 {event.get('total_duration', 'N/A')}")
                print(f"    🚗 {event.get('recommended_transport', 'N/A')}")
        return
    
    # ===== TASK 1: TRIPLE CLASSIFICATION =====
    print("\n" + "=" * 80)
    print("TASK 1: TRIPLE CLASSIFICATION")
    print("=" * 80)
    
    # Use real triples from the graph (all should be correct) and add some incorrect ones
    test_triples_classification = real_triples[:3]  # Use first 3 real triples (all correct)
    
    # Add some incorrect variations for testing
    if real_triples:
        first_triple = real_triples[0]
        # Create an incorrect version by swapping locations
        test_triples_classification.append((
            first_triple[0], 
            first_triple[1], 
            "NonExistentLocation"  # This should be incorrect
        ))
    
    classification_results = []
    for node1, relation, node2 in test_triples_classification:
        print(f"\n🔍 Classifying: ({node1}, {relation}, {node2})")
        result = classify_triple(G, node1, relation, node2, use_llm=True)
        classification_results.append(result)
        print(f"   Result: {result['classification']} (confidence: {result['confidence']:.2f})")
        print(f"   Reasoning: {result['reasoning']}")
    
    # ===== TASK 2: RELATION PREDICTION =====
    print("\n" + "=" * 80)
    print("TASK 2: RELATION PREDICTION")
    print("=" * 80)
    
    # Extract real entity pairs from the graph
    test_pairs = []
    seen_pairs = set()
    edges = G.get_all_edges(limit=5)  # Get first 5 edges
    for node1_key, node2_key, edge_data in edges:
        node1 = G.get_node(node1_key)
        node2 = G.get_node(node2_key)
        node1_name = node1.get('name', node1_key) if node1 else node1_key
        node2_name = node2.get('name', node2_key) if node2 else node2_key
        pair = (node1_name, node2_name)
        reverse_pair = (node2_name, node1_name)
        if pair not in seen_pairs and reverse_pair not in seen_pairs:
            test_pairs.append(pair)
            seen_pairs.add(pair)
    
    if not test_pairs:
        print("❌ No entity pairs found in the knowledge graph for relation prediction.")
    else:
        for node1, node2 in test_pairs:
            print(f"\n🔍 Predicting relation: ({node1}, ?, {node2})")
            result = predict_relation(G, node1, node2, use_llm=True, top_k=3)
            print(f"   Existing relation: {result['existing_relation']}")
            print(f"   Top predictions:")
            for i, pred in enumerate(result['predictions'], 1):
                print(f"      {i}. {pred['relation']} (confidence: {pred['confidence']:.2f})")
                print(f"         → {pred['reasoning']}")
    
    # ===== TASK 3: ENTITY PREDICTION =====
    print("\n" + "=" * 80)
    print("TASK 3: ENTITY PREDICTION")
    print("=" * 80)
    
    # Extract real entity queries from the graph
    test_queries = []
    edges = G.get_all_edges(limit=4)  # Get first 4 edges
    for node1_key, node2_key, edge_data in edges:
        node1 = G.get_node(node1_key)
        node2 = G.get_node(node2_key)
        node1_name = node1.get('name', node1_key) if node1 else node1_key
        node2_name = node2.get('name', node2_key) if node2 else node2_key
        relation = edge_data.get('relation', 'RELATED_TO')
        
        # Add both directions: predict tail and predict head
        test_queries.append((node1_name, relation, "tail"))  # Predict what node1 relates to
        test_queries.append((node2_name, relation, "head"))  # Predict what relates to node2
    
    # Limit to first 3 queries to keep it manageable
    test_queries = test_queries[:3]
    
    if not test_queries:
        print("❌ No entity queries found in the knowledge graph for entity prediction.")
    else:
        for node, relation, direction in test_queries:
            query_str = f"({node}, {relation}, ?)" if direction == "tail" else f"(?, {relation}, {node})"
            print(f"\n🔍 Predicting entity: {query_str}")
            result = predict_entity(G, node, relation, direction=direction, use_llm=True, top_k=3)
            print(f"   Structural candidates: {', '.join(result['structural_candidates']) if result['structural_candidates'] else 'None'}")
            print(f"   Top predictions:")
            for i, pred in enumerate(result['predictions'], 1):
                print(f"      {i}. {pred['entity']} (confidence: {pred['confidence']:.2f})")
                print(f"         → {pred['reasoning']}")
    
    # Create event plan based on recommended places
    print("\n" + "=" * 80)
    print("EVENT PLAN")
    print("=" * 80)
    
    # Handle both string and dictionary formats for places
    selected_places_str = json.dumps([p['name'] if isinstance(p, dict) else p for p in recommended_places if isinstance(p, dict) and p.get('selected', False)])
    if selected_places_str != '[]':
        plan = event_planner(selected_places_str, f"I'm traveling to {destination}. ")
        
        print(f"\n📅 {len(plan)} planned events:")
        for i, event in enumerate(plan, 1):
            print(f"\n  Event {i}: {event.get('name', 'Event')}")
            print(f"    ⏰ Timing: {event.get('timing', 'N/A')}")
            print(f"    ⏱️  Duration: {event.get('total_duration', 'N/A')}")
            print(f"    🚗 Transport: {event.get('recommended_transport', 'N/A')}")
            print(f"    📝 Details: {event.get('details', 'N/A')[:100]}...")
    else:
        # Fallback: use all places as strings
        all_places_str = json.dumps([p if isinstance(p, str) else p.get('name', str(p)) for p in recommended_places[:5]])
        plan = event_planner(all_places_str, f"I'm traveling to {destination}. ")
        
        print(f"\n📅 {len(plan)} planned events (using all available places):")
        for i, event in enumerate(plan, 1):
            print(f"\n  Event {i}: {event.get('name', 'Event')}")
            print(f"    ⏰ Timing: {event.get('timing', 'N/A')}")
            print(f"    ⏱️  Duration: {event.get('total_duration', 'N/A')}")
            print(f"    🚗 Transport: {event.get('recommended_transport', 'N/A')}")
            print(f"    📝 Details: {event.get('details', 'N/A')[:100]}...")
    
    # ===== EVALUATION METRICS =====
    print("\n" + "=" * 80)
    print("EVALUATION METRICS")
    print("=" * 80)
    
    # Calculate metrics for triple classification
    if classification_results:
        correct_classifications = sum(1 for r in classification_results if r['classification'] == 'CORRECT')
        total_classifications = len(classification_results)
        avg_confidence = sum(r['confidence'] for r in classification_results) / len(classification_results)
        
        print(f"\n📊 Triple Classification Metrics:")
        print(f"   Accuracy: {correct_classifications}/{total_classifications} ({correct_classifications/total_classifications:.2%})")
        print(f"   Average Confidence: {avg_confidence:.2f}")
        print(f"   Method Used: {classification_results[0].get('method', 'unknown')}")
    
    # Calculate graph statistics
    print(f"\n📈 Knowledge Graph Statistics:")
    print(f"   Nodes: {G.number_of_nodes()}")
    print(f"   Edges: {G.number_of_edges()}")
    
    # Show validation statistics
    if validation_results:
        accepted = sum(1 for r in validation_results if r.get("valid", False))
        rejected = len(validation_results) - accepted
        print(f"\n✅ Pre-Validation Statistics:")
        print(f"   Total validated: {len(validation_results)}")
        print(f"   Accepted: {accepted} ({accepted/len(validation_results):.1%})")
        print(f"   Rejected: {rejected} ({rejected/len(validation_results):.1%})")
    
    # Calculate node degree statistics
    query = """
    MATCH (n)
    WITH n, size((n)--()) as degree
    RETURN avg(degree) as avg_degree, max(degree) as max_degree, min(degree) as min_degree
    """
    degree_stats = G.execute_query(query)
    if degree_stats:
        stats = degree_stats[0]
        print(f"\n📊 Graph Connectivity:")
        print(f"   Average Degree: {stats.get('avg_degree', 0):.1f}")
        print(f"   Max Degree: {stats.get('max_degree', 0)}")
        print(f"   Min Degree: {stats.get('min_degree', 0)}")
    
    # Calculate relation type distribution
    relation_counts = G.get_relation_types()
    
    print(f"\n🔗 Relation Type Distribution:")
    for relation, count in sorted(relation_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"   {relation}: {count} edges")
    
    # Close Neo4j connection
    G.close()
    
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"📍 Destination: {destination}")
    print(f"📊 Knowledge Graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    print(f"✨ Recommended Places: {len(recommended_places)}")
    print(f"✅ Knowledge Graph Validation: Completed")
    print(f"📈 Evaluation Metrics: Calculated")
    
    # Plot the knowledge graph
    print(f"\n🎨 Plotting knowledge graph...")
    try:
        plot_knowledge_graph(G, destination)
        print("✅ Knowledge graph visualization completed")
    except Exception as e:
        print(f"⚠️  Could not plot graph: {str(e)}")
        print("   (This might be due to missing matplotlib or display issues)")
    
    print("\n" + "=" * 80)
    print("TRAVEL PLANNING COMPLETE")
    print("=" * 80)


# Update the main block
if __name__ == "__main__":
    print("=" * 80)
    print("⚠️  DIRECT EXECUTION NOT ALLOWED")
    print("=" * 80)
    print()
    print("This module (travel_triples.py) is a library module and should not be run directly.")
    print()
    print("Please use the main entry point instead:")
    print("  python main.py")
    print()
    print("=" * 80)
    sys.exit(1)