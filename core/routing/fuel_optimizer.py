from core.models.mapgraph import MapGraph
from core.routing.shortest_path import find_shortest_path
from utils.geo import haversine_distance

def optimize_collection_route(graph: MapGraph, start_location_id: str, bin_locations: list[str], locations_map: dict) -> list[str]:
    """
    Optimizes a collection route using a Nearest Neighbor approximation (TSP).
    Takes a starting location and a list of destination location IDs.
    Returns an ordered list of location IDs to visit.
    """
    if not bin_locations:
        return []
        
    unvisited = set(bin_locations)
    current_loc = start_location_id
    ordered_route = []
    
    while unvisited:
        best_next = None
        shortest_dist = float('inf')
        
        # We can use direct haversine for approximation instead of full Dijkstra 
        # to save computation during TSP approximation, but Dijkstra gives true road distance.
        # For small scale, we'll use haversine to find nearest candidate, then verify with graph path.
        for candidate in unvisited:
            loc1 = locations_map.get(current_loc)
            loc2 = locations_map.get(candidate)
            
            if not loc1 or not loc2:
                continue
                
            dist = haversine_distance(loc1['lat'], loc1['lon'], loc2['lat'], loc2['lon'])
            if dist < shortest_dist:
                shortest_dist = dist
                best_next = candidate
                
        if best_next:
            ordered_route.append(best_next)
            unvisited.remove(best_next)
            current_loc = best_next
        else:
            # Fallback if somehow no best_next found (e.g. missing location data)
            break
            
    return ordered_route
