from core.models.segregation_plant import SegregationPlant
from core.models.location import Location
from core.segregation.plant_selector import find_best_processing_plant
from core.processing.pollution_check import can_process_safely
from utils.storage import load_json, save_json
import os

def process_segregation_cycle():
    """
    Simulates the segregation of unclassified waste at segregation plants,
    and forwards it to processing plants.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    seg_plants_path = os.path.join(base_dir, 'data', 'plants', 'segregation_plants.json')
    proc_plants_path = os.path.join(base_dir, 'data', 'plants', 'processing_plants.json')
    locations_path = os.path.join(base_dir, 'data', 'locations.json')
    
    try:
        seg_plants = load_json(seg_plants_path)
        proc_plants = load_json(proc_plants_path)
        locations = load_json(locations_path)
    except Exception as e:
        print(f"Error loading files for segregation flow: {e}")
        return
        
    locations_map = {loc['id']: loc for loc in locations}
    modified = False
    
    for s_data in seg_plants:
        max_cap = s_data.get('max_capacity', 1000)
        avail_cap = s_data.get('available_capacity', max_cap)
        
        if avail_cap >= max_cap - 1:
            continue # empty, nothing to segregate
            
        # Instantiate model to use segregate method logic
        loc_data = locations_map.get(s_data.get('location_id'), {})
        loc = Location(loc_data.get('id', ''), loc_data.get('name', ''), loc_data.get('lat', 0), loc_data.get('lon', 0), loc_data.get('location_type', ''))
        
        s_model = SegregationPlant(s_data['id'], loc, s_data.get('accuracy', 0.9), max_cap)
        s_model.available_capacity = avail_cap
        
        # Segregate into specific waste types
        segregated_wastes = s_model.segregate()
        
        # Route segregated wastes to processing plants
        for w in segregated_wastes:
            best_proc = find_best_processing_plant(w.waste_type, loc.lat, loc.lon, proc_plants, locations_map)
            
            if best_proc:
                # Standard pollution factor for simulation
                pollution_factor = 0.5 
                if can_process_safely(best_proc, w.volume, pollution_factor):
                    current_avail = best_proc.get('available_capacity', best_proc.get('max_capacity', 0))
                    best_proc['available_capacity'] = current_avail - w.volume
                    best_proc['current_pollution'] = best_proc.get('current_pollution', 0) + (w.volume * pollution_factor)
                else:
                    print(f"Warning: Processing plant {best_proc['id']} cannot safely process {w.waste_type}")
            else:
                print(f"Warning: No available processing plant for {w.waste_type}")
                
        # Empty the segregation plant after batch processing
        s_data['available_capacity'] = max_cap
        modified = True
        
    if modified:
        save_json(seg_plants_path, seg_plants)
        save_json(proc_plants_path, proc_plants)
