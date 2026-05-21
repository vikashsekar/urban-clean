import random

def simulate_faults(vehicles: list[dict]) -> list[dict]:
    """
    Randomly injects faults into the vehicle fleet to test system resilience.
    For example: vehicle breakdowns.
    """
    for v in vehicles:
        if v.get('status') == 'en-route':
            # 2% chance of breakdown during transit
            if random.random() < 0.02:
                v['status'] = 'breakdown'
                v['route'] = 'Vehicle Breakdown - Requires Maintenance'
                v.pop('target_lat', None)
                v.pop('target_lon', None)
                v.pop('target_bin_id', None)
                v['assigned_route'] = []
                
    return vehicles
