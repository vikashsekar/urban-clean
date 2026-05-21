from core.routing.fuel_optimizer import optimize_collection_route
from core.vehicles.capacity_manager import can_vehicle_collect_bin

def assign_routes(vehicles: list[dict], high_priority_bins: list[dict], graph, locations_map: dict):
    """
    Assigns high priority bins to available vehicles.
    Modifies the vehicle dictionaries directly to set their routes.
    """
    assigned_bins = set()
    
    for v in vehicles:
        # Only assign if vehicle is active/idle and has capacity
        if v.get('status', 'active') != 'active' or v.get('available_capacity', v.get('max_capacity', 100)) <= 0:
            continue
            
        bins_to_collect = []
        for b in high_priority_bins:
            if b['id'] in assigned_bins:
                continue
                
            if can_vehicle_collect_bin(v, b):
                bins_to_collect.append(b)
                assigned_bins.add(b['id'])
                
                # Check if we have gathered enough bins to fill ~80% of capacity
                total_capacity = sum(bin_data.get('current_capacity', 0) for bin_data in bins_to_collect)
                if total_capacity >= v.get('available_capacity', v.get('max_capacity', 100)) * 0.8:
                    break

        if bins_to_collect:
            bin_locations = [b['location_id'] for b in bins_to_collect if 'location_id' in b]
            
            # Find nearest node in map for vehicle's lat/lon
            v_start_loc = None
            shortest_dist = float('inf')
            for loc_id, loc_data in locations_map.items():
                dist = (v.get('lat', 13.0) - loc_data['lat'])**2 + (v.get('lon', 80.2) - loc_data['lon'])**2
                if dist < shortest_dist:
                    shortest_dist = dist
                    v_start_loc = loc_id
                    
            if not v_start_loc:
                continue
                
            optimized_route = optimize_collection_route(graph, v_start_loc, bin_locations, locations_map)
            
            # Update vehicle state
            v['status'] = 'en-route'
            v['assigned_route'] = optimized_route
            
            # The immediate target is the first bin in the optimized route
            if optimized_route:
                first_target_loc_id = optimized_route[0]
                target_loc = locations_map.get(first_target_loc_id)
                if target_loc:
                    v['target_lat'] = target_loc['lat']
                    v['target_lon'] = target_loc['lon']
                    # Link to specific bin
                    for b in bins_to_collect:
                        if b['location_id'] == first_target_loc_id:
                            v['target_bin_id'] = b['id']
                            v['route'] = f"Heading to bin at {target_loc.get('name', 'location')}"
                            break
