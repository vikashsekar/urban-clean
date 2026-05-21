def can_vehicle_collect_bin(vehicle: dict, bin_data: dict) -> bool:
    """
    Checks if a vehicle has enough capacity and supports the waste types of the bin.
    """
    # If the vehicle hasn't been initialized with available capacity, assume max
    v_cap = vehicle.get('available_capacity', vehicle.get('max_capacity', 100))
    v_types = vehicle.get('waste_types', [])
    
    # Check bin current capacity
    b_cap = bin_data.get('current_capacity', 0)
    b_types = bin_data.get('waste_type', [])
    
    if v_cap < b_cap:
        return False
        
    # If vehicle accepts unclassified waste, it can take anything
    if "unclassified" in v_types:
        return True
        
    # Otherwise it must support all waste types present in the bin
    for w_type in b_types:
        if w_type not in v_types:
            return False
            
    return True
