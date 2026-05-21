from utils.storage import load_json, save_json
from core.collection.bin_priority import generate_priority_bins
from core.collection.route_assignment import assign_routes
import os

def run_collection_cycle(graph):
    """
    Main entry point for running a collection cycle.
    - Generates priority for bins
    - Assigns routes to vehicles
    - Updates storage
    """
    # 1. Update bin priorities
    try:
        generate_priority_bins()
    except Exception as e:
        print(f"Failed to generate priority bins: {e}")
        pass
    
    # 2. Load latest data
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    priority_bins_path = os.path.join(base_dir, 'data', 'priority_bins.json')
    
    try:
        priority_bins = load_json(priority_bins_path)
    except:
        priority_bins = load_json(os.path.join(base_dir, 'data', 'raw_bins.json'))
        
    vehicles_path = os.path.join(base_dir, 'data', 'vehicles.json')
    vehicles = load_json(vehicles_path)
    locations = load_json(os.path.join(base_dir, 'data', 'locations.json'))
    
    locations_map = {loc['id']: loc for loc in locations}
    
    # 3. Filter bins that actually need collection (e.g. capacity > 75%)
    for b in priority_bins:
        if 'current_capacity' not in b:
            b['current_capacity'] = (40 + (hash(b['id']) % 50)) * b['max_capacity'] / 100.0
        b['current_percentage'] = min(100, (b['current_capacity'] / b['max_capacity']) * 100)
        
    high_priority_bins = sorted(
        [b for b in priority_bins if b.get('current_percentage', 0) > 75],
        key=lambda x: (x.get('priority', 0), x.get('current_percentage', 0)),
        reverse=True
    )
    
    # 4. Assign routes using the new intelligent routing module
    assign_routes(vehicles, high_priority_bins, graph, locations_map)
    
    # 5. Save state
    save_json(vehicles_path, vehicles)
    
    return vehicles
