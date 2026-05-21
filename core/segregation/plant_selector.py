from utils.geo import haversine_distance

def find_best_processing_plant(waste_type: str, current_lat: float, current_lon: float, processing_plants: list[dict], locations_map: dict) -> dict:
    """
    Finds the nearest processing plant that can handle the given waste_type
    and has available capacity.
    """
    best_plant = None
    shortest_dist = float('inf')
    
    for p in processing_plants:
        if p.get('type') != waste_type:
            continue
            
        if p.get('available_capacity', p.get('max_capacity', 0)) <= 0:
            continue
            
        loc_id = p.get('location_id')
        loc = locations_map.get(loc_id)
        if not loc:
            continue
            
        dist = haversine_distance(current_lat, current_lon, loc['lat'], loc['lon'])
        if dist < shortest_dist:
            shortest_dist = dist
            best_plant = p
            
    return best_plant
