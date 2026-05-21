from flask import Flask, render_template, jsonify, request
import os
import sys

# Add the project root to the path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.storage import load_json, save_json
from utils.geo import haversine_distance
from core.models.mapgraph import MapGraph
from core.routing.shortest_path import find_shortest_path
from config.settings import ROAD_CLUSTERING_FACTOR

app = Flask(__name__, template_folder='templates', static_folder='static')

# Global variable to store the map graph
map_graph = None

def generate_map():
    global map_graph
    map_graph = MapGraph()

    # Load locations
    locations_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'locations.json')
    locations = load_json(locations_path)

    # Add all locations as nodes
    for loc in locations:
        map_graph.add_location(loc['id'])

    # Calculate distances between all pairs
    n = len(locations)
    distances = {}
    for i in range(n):
        for j in range(i + 1, n):
            loc1, loc2 = locations[i], locations[j]
            dist = haversine_distance(loc1['lat'], loc1['lon'], loc2['lat'], loc2['lon'])
            distances[(loc1['id'], loc2['id'])] = dist
            distances[(loc2['id'], loc1['id'])] = dist

    # Check if an edge would be redundant (indirect path is shorter/similar)
    def is_edge_redundant(loc_a_id, loc_b_id):
        dist_ab = distances.get((loc_a_id, loc_b_id), float('inf'))
        
        for loc_c in locations:
            loc_c_id = loc_c['id']
            if loc_c_id == loc_a_id or loc_c_id == loc_b_id:
                continue
            
            dist_ac = distances.get((loc_a_id, loc_c_id), float('inf'))
            dist_cb = distances.get((loc_c_id, loc_b_id), float('inf'))
            dist_through_c = dist_ac + dist_cb
            
            # If path through c is shorter or within 5% tolerance, edge is redundant
            if dist_through_c <= dist_ab / ROAD_CLUSTERING_FACTOR:
                return True
        
        return False

    # For each location, find 3 nearest non-redundant neighbors
    added_edges = set()
    for loc in locations:
        # Get distances to all other locations
        distances_from_loc = []
        for other_loc in locations:
            if loc['id'] != other_loc['id']:
                dist = distances.get((loc['id'], other_loc['id']), float('inf'))
                distances_from_loc.append((dist, other_loc['id']))
        
        distances_from_loc.sort()
        
        # Connect to 3 nearest neighbors that don't create redundant edges
        connected = 0
        for dist, other_id in distances_from_loc:
            if connected >= 3:
                break
            
            edge = tuple(sorted([loc['id'], other_id]))
            if edge not in added_edges:
                # Check if this edge would be redundant
                if not is_edge_redundant(loc['id'], other_id):
                    added_edges.add(edge)
                    connected += 1
                else:
                    # If marked as redundant, skip to next candidate
                    continue

    # Apply edges to graph
    for loc_a_id, loc_b_id in added_edges:
        try:
            map_graph.connect(loc_a_id, loc_b_id)
        except ValueError:
            pass

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/map')
def map_view():
    return render_template('map.html')

@app.route('/dashboard')
def dashboard_view():
    return render_template('dashboard.html')

@app.route('/fleet')
def fleet_view():
    return render_template('fleet.html')

@app.route('/plants')
def plants_view():
    return render_template('plants.html')

@app.route('/input')
def input_view():
    return render_template('input.html')

@app.route('/api/map-data')
def map_data():
    if map_graph is None:
        return jsonify({'error': 'Map not generated'}), 500

    # Load locations for details
    locations_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'locations.json')
    locations = load_json(locations_path)

    # Create location dict for quick lookup
    loc_dict = {loc['id']: loc for loc in locations}

    nodes = []
    for node_id in map_graph.nodes:
        loc = loc_dict.get(node_id, {})
        nodes.append({
            'id': node_id,
            'name': loc.get('name', ''),
            'lat': loc.get('lat', 0),
            'lon': loc.get('lon', 0),
            'type': loc.get('location_type', '')
        })

    edges = []
    for node_id, neighbors in map_graph.adj.items():
        for neighbor in neighbors:
            # Avoid duplicates
            if node_id < neighbor:
                edges.append({
                    'source': node_id,
                    'target': neighbor
                })

    return jsonify({
        'nodes': nodes,
        'edges': edges
    })

@app.route('/api/bins-stats')
def bins_stats():
    bins_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'raw_bins.json')
    bins = load_json(bins_path)
    
    if not bins:
        locations_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'locations.json')
        locations = load_json(locations_path)
        bins = []
        for i, loc in enumerate(locations):
            bins.append({
                "id": f"BIN-{i+1:03d}",
                "location_id": loc['id'],
                "waste_type": "bio-degradable" if i % 2 == 0 else "recyclable",
                "max_capacity": 200 + (i % 5) * 50,
                "current_capacity": 0.0,
                "current_percentage": 0.0
            })
        modified = True

    import random
    for b in bins:
        if 'current_capacity' not in b:
            b['current_capacity'] = (40 + (hash(b['id']) % 50)) * b['max_capacity'] / 100.0
            modified = True
            
        # Simulate real-time garbage accumulation
        added_waste = random.uniform(0.1, 2.5)
        if b['current_capacity'] + added_waste <= b['max_capacity']:
            b['current_capacity'] += added_waste
            modified = True
        
        b['current_percentage'] = min(100, (b['current_capacity'] / b['max_capacity']) * 100)
    
    if modified:
        save_json(bins_path, bins)
        
    return jsonify(bins)

@app.route('/api/vehicles-stats')
def vehicles_stats():
    vehicles_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'vehicles.json')
    vehicles = load_json(vehicles_path)
    
    bins_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'raw_bins.json')
    bins = load_json(bins_path)
    
    locations_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'locations.json')
    locations = {loc['id']: loc for loc in load_json(locations_path)}

    seg_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'plants', 'segregation_plants.json')
    seg_plants = load_json(seg_path)

    proc_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'plants', 'processing_plants.json')
    proc_plants = load_json(proc_path)

    for b in bins:
        if 'current_capacity' not in b:
            b['current_capacity'] = (40 + (hash(b['id']) % 50)) * b['max_capacity'] / 100.0
        b['current_percentage'] = min(100, (b['current_capacity'] / b['max_capacity']) * 100)
        
    def assign_path(v_dict, t_lat, t_lon):
        if map_graph and locations:
            closest_start = min(locations.values(), key=lambda l: haversine_distance(v_dict.get('lat', 13.0), v_dict.get('lon', 80.2), l['lat'], l['lon']))
            closest_end = min(locations.values(), key=lambda l: haversine_distance(t_lat, t_lon, l['lat'], l['lon']))
            path_nodes, _ = find_shortest_path(map_graph, closest_start['id'], closest_end['id'], locations)
            
            path_coords = []
            for node_id in path_nodes:
                loc = locations[node_id]
                path_coords.append({'lat': loc['lat'], 'lon': loc['lon']})
            path_coords.append({'lat': t_lat, 'lon': t_lon})
            v_dict['path_coords'] = path_coords
            
    # Priority queues
    high_priority = sorted([b for b in bins if b['current_percentage'] > 70], key=lambda x: x['current_percentage'], reverse=True)
    medium_priority = sorted([b for b in bins if b['current_percentage'] > 30], key=lambda x: x['current_percentage'], reverse=True)
                           
    assigned_bins = set()
    active_trucks_count = 0
    import random
    
    # Ensure exactly 5 active trucks at any given time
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
        # Migrate json keys
        if 'available' in v:
            v['available_capacity'] = v.pop('available')
            
        if 'max_capacity' not in v:
            v['max_capacity'] = v.get('capacity', 500)

        if v.get('status') == 'en-route' and 'target_lat' in v and 'target_lon' in v:
            active_trucks_count += 1
            
            if 'path_coords' in v and len(v['path_coords']) > 0:
                next_pt = v['path_coords'][0]
                v_lat = v.get('lat', 13.0)
                v_lon = v.get('lon', 80.2)
                
                dist_lat = next_pt['lat'] - v_lat
                dist_lon = next_pt['lon'] - v_lon
                dist_abs = (dist_lat**2 + dist_lon**2)**0.5
                speed = 0.015 # Faster movement
                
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
                            # Truck collects waste
                            if v['available_capacity'] >= waste_amount:
                                v['available_capacity'] -= waste_amount
                                b['current_capacity'] = 0.0
                            else:
                                b['current_capacity'] -= v['available_capacity']
                                v['available_capacity'] = 0.0
                            b['current_percentage'] = min(100, (b['current_capacity'] / b['max_capacity']) * 100)
                            break
                    save_json(bins_path, bins)
                    v['status'] = 'active'
                    v['route'] = 'Idle / Patrolling'

                elif target_type == 'segregation':
                    # Unload raw waste
                    v['available_capacity'] = v['max_capacity']
                    # Now carry segregated waste to processing plant
                    v['available_capacity'] -= (v['max_capacity'] * 0.5)
                    v['status'] = 'active'
                    v['route'] = 'Unloaded. Awaiting orders.'

                elif target_type == 'processing':
                    # Terminate waste
                    v['available_capacity'] = v['max_capacity']
                    v['status'] = 'active'
                    v['route'] = 'Waste Terminated. Idle.'

                v.pop('target_lat', None)
                v.pop('target_lon', None)
                v.pop('target_bin_id', None)
                v.pop('target_type', None)
                v.pop('path_coords', None)
                
    # Now assign new tasks to idle trucks
    for v in vehicles:
        if v.get('status') == 'en-route':
            continue
            
        # Is truck full? Go to segregation plant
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
            active_trucks_count += 1
            continue

        # If truck just left segregation, go to processing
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
            active_trucks_count += 1
            continue

        # Assign bins. Ensure exactly 5 trucks are running
        candidate_bins = high_priority + medium_priority + [b for b in bins if b['current_percentage'] <= 30]
        
        if candidate_bins:
            best_b = None
            best_score = float('inf')
            
            for b in candidate_bins:
                if b['id'] in assigned_bins:
                    continue
                loc = locations.get(b['location_id'])
                if not loc: continue
                
                dist = haversine_distance(v.get('lat', 13.0), v.get('lon', 80.2), loc['lat'], loc['lon'])
                urgency_discount = (b['current_percentage'] / 100.0) 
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
                active_trucks_count += 1
                
    save_json(vehicles_path, vehicles)
    return jsonify(vehicles)

@app.route('/api/plants-stats')
def plants_stats():
    seg_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'plants', 'segregation_plants.json')
    proc_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'plants', 'processing_plants.json')
    
    return jsonify({
        "segregation": load_json(seg_path),
        "processing": load_json(proc_path)
    })

@app.route('/api/penalties')
def get_penalties():
    bins_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'raw_bins.json')
    bins = load_json(bins_path)
    penalties = []
    for b in bins:
        if b.get('current_percentage', 0) > 90:
            penalties.append({
                "type": "Overflow Violation", 
                "source": b['id'], 
                "amount": f"${int((b.get('current_percentage', 0) - 90) * 10)}", 
                "status": "Pending"
            })
    return jsonify(penalties)

@app.route('/api/notifications')
def get_notifications():
    return jsonify([
        {"message": "Fleet utilization is optimal (3+ active trucks)", "type": "info"},
        {"message": "Adyar Recycling Center is operating nominally", "type": "success"},
        {"message": "Manali Hazardous Waste Management in maintenance", "type": "warning"}
    ])

if __name__ == '__main__':
    generate_map()
    app.run(debug=True)
