# Neo4j Aura Connection and Graph Operations
# This module provides Neo4j connection management and graph operations

import os
import re
from dotenv import load_dotenv
from neo4j import GraphDatabase
from typing import Dict, List, Any, Optional, Tuple
import json

load_dotenv()


class Neo4jGraph:
    """Neo4j Aura connection manager and graph operations wrapper"""
    
    def __init__(self, uri: Optional[str] = None, user: Optional[str] = None, password: Optional[str] = None):
        """
        Initialize Neo4j connection
        
        Args:
            uri: Neo4j Aura URI (defaults to NEO4J_URI env var)
            user: Neo4j username (defaults to NEO4J_USER env var)
            password: Neo4j password (defaults to NEO4J_PASSWORD env var)
        """
        self.uri = uri or os.getenv("NEO4J_URI")
        self.user = user or os.getenv("NEO4J_USER")
        self.password = password or os.getenv("NEO4J_PASSWORD")
        
        if not all([self.uri, self.user, self.password]):
            raise ValueError(
                "Neo4j credentials not provided. Set NEO4J_URI, NEO4J_USER, and NEO4J_PASSWORD "
                "environment variables or pass them as arguments."
            )
        
        self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))
        print(f"✅ Connected to Neo4j Aura: {self.uri}")
    
    def close(self):
        """Close the Neo4j driver connection"""
        if self.driver:
            self.driver.close()
            print("✅ Neo4j connection closed")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
    
    def execute_query(self, query: str, parameters: Dict = None) -> List[Dict]:
        """
        Execute a Cypher query and return results
        
        Args:
            query: Cypher query string
            parameters: Query parameters
        
        Returns:
            List of result records as dictionaries
        """
        with self.driver.session() as session:
            result = session.run(query, parameters or {})
            # Consume the result to ensure transaction commits (important for write operations)
            records = [record.data() for record in result]
            # For write-only queries, ensure we consume even if no records returned
            if not records:
                # Consume the result anyway to commit the transaction
                list(result)
            return records
    
    def has_node(self, node_key: str) -> bool:
        """Check if a node exists in the graph"""
        query = "MATCH (n {key: $key}) RETURN n LIMIT 1"
        result = self.execute_query(query, {"key": node_key})
        return len(result) > 0
    
    def add_node(self, node_key: str, name: str, node_type: str = None, **properties) -> bool:
        """
        Add or update a node in the graph
        
        Args:
            node_key: Unique key for the node
            name: Display name
            node_type: Type of the node (can also be passed as 'type' in properties)
            **properties: Additional properties
        
        Returns:
            True if node was added/updated
        """
        # Handle both node_type parameter and type in properties
        # Ensure type is never None or empty
        node_type_value = node_type or properties.get('type', 'Unknown')
        if not node_type_value or (isinstance(node_type_value, str) and not node_type_value.strip()):
            node_type_value = 'Unknown'
        
        # Sanitize label name (labels can't have spaces, hyphens, or special chars)
        # Replace spaces and hyphens with underscores, remove other special chars
        label_name = re.sub(r'[^a-zA-Z0-9_]', '_', str(node_type_value))
        # Remove leading/trailing underscores and collapse multiple underscores
        label_name = re.sub(r'_+', '_', label_name).strip('_')
        # Ensure label starts with a letter
        if not label_name or label_name[0].isdigit():
            label_name = f"Type_{label_name}" if label_name else "Unknown"
        
        # MERGE on key only (without label constraint) to prevent duplicates
        # This ensures we match existing nodes regardless of their current labels
        # Then update all properties
        query = f"""
        MERGE (n {{key: $key}})
        SET n.name = $name,
            n.type = COALESCE($type, 'Unknown'),
            n.key = $key
        """
        
        # Add additional properties (excluding 'type' if it was already set)
        # Sanitize property keys to prevent Cypher injection
        for prop_key, prop_value in properties.items():
            if prop_key != 'type':  # Already handled above
                # Sanitize property key: only allow alphanumeric and underscore
                safe_key = re.sub(r'[^a-zA-Z0-9_]', '_', str(prop_key))
                if not safe_key or safe_key[0].isdigit():
                    safe_key = f"prop_{safe_key}"
                query += f", n.{safe_key} = ${safe_key}"
        
        # Try to add label using APOC if available (for Neo4j Aura)
        # If APOC fails, the node will still be created/updated, just without the label
        query_with_label = query + f"""
        WITH n
        CALL apoc.create.addLabels(n, [$label_name]) YIELD node
        RETURN node
        """
        
        params = {"key": node_key, "name": name, "type": node_type_value, "label_name": label_name}
        # Update params with sanitized keys
        for k, v in properties.items():
            if k != 'type':
                safe_key = re.sub(r'[^a-zA-Z0-9_]', '_', str(k))
                if not safe_key or safe_key[0].isdigit():
                    safe_key = f"prop_{safe_key}"
                params[safe_key] = v
        
        # Try with APOC first, fallback to without label if APOC unavailable
        try:
            self.execute_query(query_with_label, params)
        except Exception:
            # APOC not available or failed - just update properties without label
            # Node will still be unique by key, preventing duplicates
            self.execute_query(query, {k: v for k, v in params.items() if k != "label_name"})
        
        return True
    
    def get_node(self, node_key: str) -> Optional[Dict]:
        """Get node data by key"""
        query = "MATCH (n {key: $key}) RETURN n"
        result = self.execute_query(query, {"key": node_key})
        if result:
            return dict(result[0]["n"])
        return None
    
    def has_edge(self, node1_key: str, node2_key: str, relation: Optional[str] = None) -> bool:
        """Check if an edge exists between two nodes"""
        if relation:
            query = """
            MATCH (n1 {key: $key1})-[r {relation: $relation}]->(n2 {key: $key2})
            RETURN r LIMIT 1
            """
            result = self.execute_query(query, {"key1": node1_key, "key2": node2_key, "relation": relation})
        else:
            query = """
            MATCH (n1 {key: $key1})-[r]-(n2 {key: $key2})
            RETURN r LIMIT 1
            """
            result = self.execute_query(query, {"key1": node1_key, "key2": node2_key})
        return len(result) > 0
    
    def add_edge(self, node1_key: str, node2_key: str, relation: str, attributes: str = "{}", **properties) -> bool:
        """
        Add or update an edge (relationship) between two nodes
        
        Args:
            node1_key: Source node key
            node2_key: Target node key
            relation: Relationship type
            attributes: JSON string of attributes
            **properties: Additional edge properties
        
        Returns:
            True if edge was added/updated
        """
        # Parse attributes if it's a string
        try:
            if isinstance(attributes, str):
                attrs_dict = json.loads(attributes) if attributes else {}
            else:
                attrs_dict = attributes if isinstance(attributes, dict) else {}
        except:
            attrs_dict = {}
        
        # Create relationship type from relation (replace spaces/special chars with underscores)
        # Neo4j relationship types must be valid identifiers
        rel_type = re.sub(r'[^A-Z0-9_]', '_', relation.upper().replace(" ", "_").replace("-", "_"))
        if not rel_type or rel_type[0].isdigit():
            rel_type = "RELATED_TO"  # Fallback to default if invalid
        
        query = f"""
        MATCH (n1 {{key: $key1}}), (n2 {{key: $key2}})
        MERGE (n1)-[r:`{rel_type}`]->(n2)
        SET r.relation = $relation,
            r.attributes = $attributes
        """
        
        # Add additional properties (sanitize keys to prevent Cypher injection)
        for prop_key, prop_value in properties.items():
            # Sanitize property key: only allow alphanumeric and underscore
            safe_key = re.sub(r'[^a-zA-Z0-9_]', '_', str(prop_key))
            if not safe_key or safe_key[0].isdigit():
                safe_key = f"prop_{safe_key}"
            query += f", r.{safe_key} = ${safe_key}"
        
        params = {
            "key1": node1_key,
            "key2": node2_key,
            "relation": relation,
            "attributes": json.dumps(attrs_dict)
        }
        # Update params with sanitized keys
        for k, v in properties.items():
            safe_key = re.sub(r'[^a-zA-Z0-9_]', '_', str(k))
            if not safe_key or safe_key[0].isdigit():
                safe_key = f"prop_{safe_key}"
            params[safe_key] = v
        
        self.execute_query(query, params)
        return True
    
    def get_edge_data(self, node1_key: str, node2_key: str, relation: Optional[str] = None) -> Optional[Dict]:
        """Get edge data between two nodes"""
        if relation:
            query = """
            MATCH (n1 {key: $key1})-[r {relation: $relation}]->(n2 {key: $key2})
            RETURN r
            """
            result = self.execute_query(query, {"key1": node1_key, "key2": node2_key, "relation": relation})
        else:
            query = """
            MATCH (n1 {key: $key1})-[r]-(n2 {key: $key2})
            RETURN r
            LIMIT 1
            """
            result = self.execute_query(query, {"key1": node1_key, "key2": node2_key})
        
        if result:
            return dict(result[0]["r"])
        return None
    
    def get_neighbors(self, node_key: str) -> List[Tuple[str, Dict]]:
        """
        Get all neighbors of a node
        
        Returns:
            List of tuples (neighbor_key, edge_data)
        """
        query = """
        MATCH (n {key: $key})-[r]-(neighbor)
        RETURN neighbor.key as neighbor_key, r
        """
        result = self.execute_query(query, {"key": node_key})
        return [(record["neighbor_key"], dict(record["r"])) for record in result]
    
    def shortest_path(self, node1_key: str, node2_key: str, max_depth: int = 10) -> Optional[List[str]]:
        """
        Find shortest path between two nodes
        
        Returns:
            List of node keys in the path, or None if no path exists
        """
        query = """
        MATCH path = shortestPath((n1 {key: $key1})-[*..{max_depth}]-(n2 {key: $key2}))
        RETURN [node in nodes(path) | node.key] as path_keys
        LIMIT 1
        """.replace("{max_depth}", str(max_depth))
        
        result = self.execute_query(query, {"key1": node1_key, "key2": node2_key})
        if result and result[0]["path_keys"]:
            return result[0]["path_keys"]
        return None
    
    def get_nodes_within_distance(self, node_key: str, max_distance: int) -> List[str]:
        """
        Get all nodes within a certain distance from a node
        
        Returns:
            List of node keys
        """
        query = """
        MATCH (n {key: $key})-[*1..{max_distance}]-(other)
        WHERE other.key <> $key
        RETURN DISTINCT other.key as node_key
        """.replace("{max_distance}", str(max_distance))
        
        result = self.execute_query(query, {"key": node_key})
        return [record["node_key"] for record in result]
    
    def number_of_nodes(self) -> int:
        """Get total number of nodes in the graph"""
        query = "MATCH (n) RETURN count(n) as count"
        result = self.execute_query(query)
        return result[0]["count"] if result else 0
    
    def number_of_edges(self) -> int:
        """Get total number of edges in the graph"""
        query = "MATCH ()-[r]->() RETURN count(r) as count"
        result = self.execute_query(query)
        return result[0]["count"] if result else 0
    
    def get_all_edges(self, limit: Optional[int] = None) -> List[Tuple[str, str, Dict]]:
        """
        Get all edges in the graph
        
        Returns:
            List of tuples (node1_key, node2_key, edge_data)
        """
        limit_clause = f"LIMIT {limit}" if limit else ""
        query = f"""
        MATCH (n1)-[r]->(n2)
        RETURN n1.key as node1_key, n2.key as node2_key, r
        {limit_clause}
        """
        result = self.execute_query(query)
        return [(record["node1_key"], record["node2_key"], dict(record["r"])) for record in result]
    
    def clear_graph(self):
        """Clear all nodes and relationships from the graph"""
        query = "MATCH (n) DETACH DELETE n"
        self.execute_query(query)
        print("✅ Graph cleared")
    
    def get_relation_types(self) -> Dict[str, int]:
        """Get distribution of relation types"""
        query = """
        MATCH ()-[r]->()
        RETURN r.relation as relation, count(*) as count
        ORDER BY count DESC
        """
        result = self.execute_query(query)
        return {record["relation"]: record["count"] for record in result if record["relation"]}
    
    def get_node_degree(self, node_key: str) -> int:
        """Get the degree (number of connections) of a node"""
        query = """
        MATCH (n {key: $key})-[r]-()
        RETURN count(r) as degree
        """
        result = self.execute_query(query, {"key": node_key})
        return result[0]["degree"] if result else 0
    
    def add_nodes_batch(self, nodes: List[Dict]) -> int:
        """
        Add multiple nodes in a single transaction for better performance
        
        Args:
            nodes: List of dicts with keys: node_key, name, node_type, and optional properties
        
        Returns:
            Number of nodes added
        """
        if not nodes:
            return 0
        
        # Build batch query
        query_parts = []
        params = {}
        
        for i, node in enumerate(nodes):
            node_key = node.get("node_key", f"node_{i}")
            name = node.get("name", "")
            node_type = node.get("node_type", "Unknown")
            
            # Ensure type is never None or empty
            if not node_type or (isinstance(node_type, str) and not node_type.strip()):
                node_type = 'Unknown'
            
            # Sanitize label name (labels can't have spaces, hyphens, or special chars)
            label_name = re.sub(r'[^a-zA-Z0-9_]', '_', str(node_type))
            # Remove leading/trailing underscores and collapse multiple underscores
            label_name = re.sub(r'_+', '_', label_name).strip('_')
            # Ensure label starts with a letter
            if not label_name or label_name[0].isdigit():
                label_name = f"Type_{label_name}" if label_name else "Unknown"
            
            # Build MERGE query for this node (match by key only to prevent duplicates)
            # MERGE on key only ensures we match existing nodes regardless of labels
            base_query = f"""
            MERGE (n{i} {{key: $key{i}}})
            SET n{i}.name = $name{i},
                n{i}.type = COALESCE($type{i}, 'Unknown'),
                n{i}.key = $key{i}
            """
            
            # Add additional properties
            for prop_key, prop_value in node.items():
                if prop_key not in ["node_key", "name", "node_type", "type"]:
                    # Sanitize property key for Cypher
                    safe_key = prop_key.replace(" ", "_").replace("-", "_")
                    # Only add if it's a valid property
                    if safe_key and (safe_key.replace("_", "").isalnum()):
                        base_query += f", n{i}.{safe_key} = ${safe_key}{i}"
                        params[f"{safe_key}{i}"] = prop_value
            
            query_parts.append(base_query)
            
            params[f"key{i}"] = node_key
            params[f"name{i}"] = name
            params[f"type{i}"] = node_type
        
        # Build final query
        query = " ".join(query_parts)
        
        # Execute the MERGE queries (nodes matched by key only, preventing duplicates)
        self.execute_query(query, params)
        
        # Try to add labels using APOC in a separate pass (if available)
        # This is done separately to avoid complex WITH clause chains in batch operations
        try:
            for i, node in enumerate(nodes):
                node_type = node.get("node_type", "Unknown")
                if not node_type or (isinstance(node_type, str) and not node_type.strip()):
                    node_type = 'Unknown'
                label_name = re.sub(r'[^a-zA-Z0-9_]', '_', str(node_type))
                label_name = re.sub(r'_+', '_', label_name).strip('_')
                if not label_name or label_name[0].isdigit():
                    label_name = f"Type_{label_name}" if label_name else "Unknown"
                
                node_key = node.get("node_key", f"node_{i}")
                label_query = """
                MATCH (n {key: $key})
                CALL apoc.create.addLabels(n, [$label_name]) YIELD node
                RETURN node
                """
                self.execute_query(label_query, {"key": node_key, "label_name": label_name})
        except Exception:
            # APOC not available - nodes will still be created/updated, just without labels
            # This is fine - labels are for visualization, not for preventing duplicates
            pass
        
        return len(nodes)
    
    def add_edges_batch(self, edges: List[Dict]) -> int:
        """
        Add multiple edges in a single transaction for better performance
        
        Args:
            edges: List of dicts with keys: node1_key, node2_key, relation, and optional attributes/properties
        
        Returns:
            Number of edges added
        """
        if not edges:
            return 0
        
        # Execute all edges in a single transaction for better performance
        # This avoids the WITH clause issue when concatenating queries
        with self.driver.session() as session:
            def add_edge(tx, edge):
                node1_key = edge.get("node1_key")
                node2_key = edge.get("node2_key")
                relation = edge.get("relation", "RELATED_TO")
                attributes = edge.get("attributes", "{}")
                
                # Parse attributes
                try:
                    if isinstance(attributes, str):
                        attrs_dict = json.loads(attributes) if attributes else {}
                    else:
                        attrs_dict = attributes if isinstance(attributes, dict) else {}
                except:
                    attrs_dict = {}
                
                # Create relationship type from relation
                rel_type = re.sub(r'[^A-Z0-9_]', '_', relation.upper().replace(" ", "_").replace("-", "_"))
                if not rel_type or rel_type[0].isdigit():
                    rel_type = "RELATED_TO"
                
                # Build query for this edge
                rel_type_escaped = rel_type.replace("`", "\\`")
                query = f"""
                MATCH (n1 {{key: $key1}}), (n2 {{key: $key2}})
                MERGE (n1)-[r:`{rel_type_escaped}`]->(n2)
                SET r.relation = $relation,
                    r.attributes = $attributes
                """
                
                edge_params = {
                    "key1": node1_key,
                    "key2": node2_key,
                    "relation": relation,
                    "attributes": json.dumps(attrs_dict) if attrs_dict else "{}"
                }
                
                # Add additional properties
                for prop_key, prop_value in edge.items():
                    if prop_key not in ["node1_key", "node2_key", "relation", "attributes"]:
                        safe_key = prop_key.replace(" ", "_").replace("-", "_")
                        query += f", r.{safe_key} = ${safe_key}"
                        edge_params[safe_key] = prop_value
                
                result = tx.run(query, edge_params)
                list(result)  # Consume result to ensure commit
            
            # Execute all edges in a single transaction
            session.execute_write(lambda tx: [add_edge(tx, edge) for edge in edges])
        
        return len(edges)

