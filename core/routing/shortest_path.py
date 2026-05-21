import heapq
from core.models.mapgraph import MapGraph
from utils.geo import haversine_distance

def find_shortest_path(graph: MapGraph, start_id: str, target_id: str, locations_map: dict) -> tuple[list[str], float]:
    """
    Finds the shortest path between start_id and target_id using Dijkstra's algorithm.
    locations_map is a dictionary mapping location_id -> location dict (with 'lat' and 'lon').
    
    Returns:
        tuple(path: list[str], distance: float)
    """
    if start_id not in graph.nodes or target_id not in graph.nodes:
        return [], float('inf')
        
    if start_id == target_id:
        return [start_id], 0.0

    # Priority queue stores tuples of (distance, current_node)
    pq = [(0.0, start_id)]
    
    # Distances dictionary
    distances = {node: float('inf') for node in graph.nodes}
    distances[start_id] = 0.0
    
    # Previous nodes dictionary to reconstruct path
    previous = {node: None for node in graph.nodes}
    
    while pq:
        current_distance, current_node = heapq.heappop(pq)
        
        # If we reached the target, we can reconstruct the path and return
        if current_node == target_id:
            path = []
            curr = current_node
            while curr is not None:
                path.append(curr)
                curr = previous[curr]
            return path[::-1], current_distance
            
        # If we found a longer path than already recorded, skip
        if current_distance > distances[current_node]:
            continue
            
        # Check neighbors
        for neighbor in graph.neighbors(current_node):
            loc1 = locations_map.get(current_node)
            loc2 = locations_map.get(neighbor)
            
            if not loc1 or not loc2:
                continue
                
            edge_weight = haversine_distance(loc1['lat'], loc1['lon'], loc2['lat'], loc2['lon'])
            distance = current_distance + edge_weight
            
            if distance < distances[neighbor]:
                distances[neighbor] = distance
                previous[neighbor] = current_node
                heapq.heappush(pq, (distance, neighbor))
                
    # If no path found
    return [], float('inf')
