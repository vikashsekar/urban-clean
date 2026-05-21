def can_process_safely(processing_plant: dict, waste_volume: float, waste_pollution_factor: float) -> bool:
    """
    Checks if a processing plant can process the waste without exceeding
    its pollution limit and capacity.
    """
    available_capacity = processing_plant.get('available_capacity', processing_plant.get('max_capacity', 0))
    
    if available_capacity < waste_volume:
        return False
        
    current_pollution = processing_plant.get('current_pollution', 0)
    pollution_limit = processing_plant.get('pollution_limit', float('inf'))
    
    # Calculate expected pollution from this waste
    expected_pollution = waste_volume * waste_pollution_factor
    
    if current_pollution + expected_pollution > pollution_limit:
        return False
        
    return True
