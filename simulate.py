import os
import sys
import time
import random

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from utils.storage import load_json, save_json
from utils.geo import haversine_distance
from core.models.mapgraph import MapGraph
from core.routing.shortest_path import find_shortest_path
from config.settings import ROAD_CLUSTERING_FACTOR

def generate_map(locations):
    map_graph = MapGraph()
    for loc in locations:
        map_graph.add_location(loc['id'])

    n = len(locations)
    distances = {}
    for i in range(n):
        for j in range(i + 1, n):
            loc1, loc2 = locations[i], locations[j]
            dist = haversine_distance(loc1['lat'], loc1['lon'], loc2['lat'], loc2['lon'])
            distances[(loc1['id'], loc2['id'])] = dist
            distances[(loc2['id'], loc1['id'])] = dist

    def is_edge_redundant(loc_a_id, loc_b_id):
        dist_ab = distances.get((loc_a_id, loc_b_id), float('inf'))
        for loc_c in locations:
            loc_c_id = loc_c['id']
            if loc_c_id == loc_a_id or loc_c_id == loc_b_id:
                continue
            dist_ac = distances.get((loc_a_id, loc_c_id), float('inf'))
            dist_cb = distances.get((loc_c_id, loc_b_id), float('inf'))
            if dist_ac + dist_cb <= dist_ab / ROAD_CLUSTERING_FACTOR:
                return True
        return False

    added_edges = set()
    for loc in locations:
        distances_from_loc = []
        for other_loc in locations:
            if loc['id'] != other_loc['id']:
                dist = distances.get((loc['id'], other_loc['id']), float('inf'))
                distances_from_loc.append((dist, other_loc['id']))
        distances_from_loc.sort()
        connected = 0
        for dist, other_id in distances_from_loc:
            if connected >= 3:
                break
            edge = tuple(sorted([loc['id'], other_id]))
            if edge not in added_edges:
                if not is_edge_redundant(loc['id'], other_id):
                    added_edges.add(edge)
                    connected += 1
                else:
                    continue

    for loc_a_id, loc_b_id in added_edges:
        try:
            map_graph.connect(loc_a_id, loc_b_id)
        except ValueError:
            pass
            
    return map_graph

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    locations_path = os.path.join(base_dir, 'data', 'locations.json')
    bins_path = os.path.join(base_dir, 'data', 'raw_bins.json')
    vehicles_path = os.path.join(base_dir, 'data', 'vehicles.json')
    seg_path = os.path.join(base_dir, 'data', 'plants', 'segregation_plants.json')
    proc_path = os.path.join(base_dir, 'data', 'plants', 'processing_plants.json')
    
    locations_list = load_json(locations_path)
    locations = {loc['id']: loc for loc in locations_list}
    map_graph = generate_map(locations_list)
    
    print("Map Graph generated. Starting real-time simulation...")
    
    while True:
        try:
            bins = load_json(bins_path)
            vehicles = load_json(vehicles_path)
            seg_plants = load_json(seg_path)
            proc_plants = load_json(proc_path)
            
            # --- Bin Simulation ---
            if not bins:
                bins = []
                for i, loc in enumerate(locations_list):
                    bins.append({
                        "id": f"BIN-{i+1:03d}",
                        "location_id": loc['id'],
                        "waste_type": "bio-degradable" if i % 2 == 0 else "recyclable",
                        "max_capacity": 200 + (i % 5) * 50,
                        "current_capacity": 0.0,
                        "current_percentage": 0.0
                    })
                    
            for b in bins:
                if 'current_capacity' not in b:
                    b['current_capacity'] = (40 + (hash(b['id']) % 50)) * b['max_capacity'] / 100.0
                
                added_waste = random.uniform(0.1, 2.5)
                if b['current_capacity'] + added_waste <= b['max_capacity']:
                    b['current_capacity'] += added_waste
                
                b['current_percentage'] = min(100, (b['current_capacity'] / b['max_capacity']) * 100)
                
            # --- Vehicle Routing Simulation ---
            def assign_path(v_dict, t_lat, t_lon):
                closest_start = min(locations.values(), key=lambda l: haversine_distance(v_dict.get('lat', 13.0), v_dict.get('lon', 80.2), l['lat'], l['lon']))
                closest_end = min(locations.values(), key=lambda l: haversine_distance(t_lat, t_lon, l['lat'], l['lon']))
                path_nodes, _ = find_shortest_path(map_graph, closest_start['id'], closest_end['id'], locations)
                
                path_coords = []
                for node_id in path_nodes:
                    loc = locations[node_id]
                    path_coords.append({'lat': loc['lat'], 'lon': loc['lon']})
                path_coords.append({'lat': t_lat, 'lon': t_lon})
                v_dict['path_coords'] = path_coords

            high_priority = sorted([b for b in bins if b['current_percentage'] > 70], key=lambda x: x['current_percentage'], reverse=True)
            medium_priority = sorted([b for b in bins if b['current_percentage'] > 30], key=lambda x: x['current_percentage'], reverse=True)
            
            assigned_bins = set()
            
            active_vehicles = [v for v in vehicles if v.get('status') != 'terminated']
            while len(active_vehicles) < 5:
                new_truck = {
                    "id": f"TN-{random.randint(10,99)}-NEW-{random.randint(1000,9999)}",
                    "type": "multiple",
                    "capacity": 500,
                    "status": "active",
                    "route": "Idle / Patrolling",
                    "lat": 13.0827,
                    "lon": 80.2757,
                    "available_capacity": 500,
                    "max_capacity": 500
                }
                vehicles.append(new_truck)
                active_vehicles.append(new_truck)
                
            while len(active_vehicles) > 5:
                truck_to_terminate = active_vehicles.pop()
                truck_to_terminate['status'] = 'terminated'
                
            for v in vehicles:
                if 'available' in v:
                    v['available_capacity'] = v.pop('available')
                if 'max_capacity' not in v:
                    v['max_capacity'] = v.get('capacity', 500)

                # Move vehicle
                if v.get('status') == 'en-route' and 'target_lat' in v and 'target_lon' in v:
                    if 'path_coords' in v and len(v['path_coords']) > 0:
                        next_pt = v['path_coords'][0]
                        v_lat = v.get('lat', 13.0)
                        v_lon = v.get('lon', 80.2)
                        
                        dist_lat = next_pt['lat'] - v_lat
                        dist_lon = next_pt['lon'] - v_lon
                        dist_abs = (dist_lat**2 + dist_lon**2)**0.5
                        speed = 0.015
                        
                        if dist_abs <= speed:
                            v['lat'] = next_pt['lat']
                            v['lon'] = next_pt['lon']
                            v['path_coords'].pop(0)
                        else:
                            v['lat'] = v_lat + (dist_lat / dist_abs) * speed
                            v['lon'] = v_lon + (dist_lon / dist_abs) * speed
                            
                    if not v.get('path_coords'):
                        # Reached destination!
                        v['lat'] = v['target_lat']
                        v['lon'] = v['target_lon']
                        
                        target_type = v.get('target_type')
                        
                        if target_type == 'bin':
                            target_bin_id = v.get('target_bin_id')
                            for b in bins:
                                if b['id'] == target_bin_id:
                                    waste_amount = b['current_capacity']
                                    if v['available_capacity'] >= waste_amount:
                                        v['available_capacity'] -= waste_amount
                                        b['current_capacity'] = 0.0
                                    else:
                                        b['current_capacity'] -= v['available_capacity']
                                        v['available_capacity'] = 0.0
                                    b['current_percentage'] = min(100, (b['current_capacity'] / b['max_capacity']) * 100)
                                    break
                            v['status'] = 'active'
                            v['route'] = 'Idle / Patrolling'

                        elif target_type == 'segregation':
                            v['available_capacity'] = v['max_capacity']
                            v['available_capacity'] -= (v['max_capacity'] * 0.5)
                            v['status'] = 'active'
                            v['route'] = 'Unloaded. Awaiting orders.'

                        elif target_type == 'processing':
                            v['available_capacity'] = v['max_capacity']
                            v['status'] = 'active'
                            v['route'] = 'Waste Terminated. Idle.'

                        v.pop('target_lat', None)
                        v.pop('target_lon', None)
                        v.pop('target_bin_id', None)
                        v.pop('target_type', None)
                        v.pop('path_coords', None)
                        
            for v in vehicles:
                if v.get('status') == 'en-route':
                    continue
                    
                if v.get('available_capacity', v.get('max_capacity')) < (v.get('max_capacity') * 0.15):
                    available_seg = [p for p in seg_plants if p.get('status') not in ['terminated', 'maintenance'] and p.get('usage', 0) < p.get('capacity', float('inf'))]
                    if not available_seg:
                        available_seg = seg_plants
                    best_seg = min(available_seg, key=lambda p: haversine_distance(v.get('lat', 13.0), v.get('lon', 80.2), p['lat'], p['lon']))
                    v['route'] = f"Heading to {best_seg['name']}"
                    v['status'] = 'en-route'
                    v['target_lat'] = best_seg['lat']
                    v['target_lon'] = best_seg['lon']
                    v['target_type'] = 'segregation'
                    assign_path(v, best_seg['lat'], best_seg['lon'])
                    continue

                if v.get('route') == 'Unloaded. Awaiting orders.':
                    available_proc = [p for p in proc_plants if p.get('status') not in ['terminated', 'maintenance'] and p.get('usage', 0) < p.get('capacity', float('inf'))]
                    if not available_proc:
                        available_proc = proc_plants
                    proc = min(available_proc, key=lambda p: haversine_distance(v.get('lat', 13.0), v.get('lon', 80.2), p['lat'], p['lon']))
                    v['route'] = f"Transporting to {proc['name']}"
                    v['status'] = 'en-route'
                    v['target_lat'] = proc['lat']
                    v['target_lon'] = proc['lon']
                    v['target_type'] = 'processing'
                    assign_path(v, proc['lat'], proc['lon'])
                    continue

                candidate_bins = high_priority + medium_priority + [b for b in bins if 5 < b['current_percentage'] <= 30]
                
                if candidate_bins:
                    best_b = None
                    best_score = float('inf')
                    for b in candidate_bins:
                        if b['id'] in assigned_bins:
                            continue
                        loc = locations.get(b['location_id'])
                        if not loc: continue
                        
                        dist = haversine_distance(v.get('lat', 13.0), v.get('lon', 80.2), loc['lat'], loc['lon'])
                        urgency_discount = max(0.01, b['current_percentage'] / 100.0) 
                        score = dist / urgency_discount
                        
                        if score < best_score:
                            best_score = score
                            best_b = b
                            
                    if best_b:
                        loc = locations.get(best_b['location_id'], {})
                        v['route'] = f"Collecting {loc.get('name', 'Bin')}"
                        v['status'] = 'en-route'
                        v['target_lat'] = loc['lat']
                        v['target_lon'] = loc['lon']
                        v['target_bin_id'] = best_b['id']
                        v['target_type'] = 'bin'
                        assign_path(v, loc['lat'], loc['lon'])
                        assigned_bins.add(best_b['id'])

            save_json(bins_path, bins)
            save_json(vehicles_path, vehicles)
            
            time.sleep(1)
        except Exception as e:
            print(f"Error during simulation cycle: {e}")
            time.sleep(1)

if __name__ == "__main__":
    main()
