from flask import Flask, request, jsonify, render_template, redirect, url_for, session
from flask_socketio import SocketIO, emit
import routing_logic
import json
import time
import threading
import random
from datetime import datetime
import os
import urllib.request
import urllib.parse
import ssl
from functools import wraps

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
socketio = SocketIO(app, cors_allowed_origins="*")
GOOGLE_MAPS_API_KEY = os.getenv('GOOGLE_MAPS_API_KEY')

# Simple login credentials (override via env in production)
LOGIN_USERNAME = os.getenv('LOGIN_USERNAME', 'admin')
LOGIN_PASSWORD = os.getenv('LOGIN_PASSWORD', 'admin')

def require_login(f):
    """Redirect to login if not in session."""
    @wraps(f)
    def wrapped(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapped

# Load initial data
ambulances_data = routing_logic.load_data('data/ambulances.json')
hospitals_data = routing_logic.load_data('data/hospitals.json')
traffic_factor = 1.0  # 1.0 = normal traffic; >1 slower, <1 faster

# Real-time data simulation
def simulate_real_time_updates():
    """Simulate real-time updates for ambulances and hospitals"""
    while True:
        time.sleep(5)  # Update every 5 seconds
        
        # Simulate ambulance status changes
        for ambulance in ambulances_data:
            if random.random() < 0.1:  # 10% chance of status change
                ambulance['status'] = random.choice(['available', 'busy', 'maintenance'])
                ambulance['last_update'] = datetime.now().isoformat()
        
        # Simulate hospital capacity changes
        for hospital in hospitals_data:
            if random.random() < 0.15:  # 15% chance of capacity change
                current_capacity = hospital.get('capacity', 5)
                change = random.randint(-1, 1)
                hospital['capacity'] = max(0, min(10, current_capacity + change))
                hospital['last_update'] = datetime.now().isoformat()
        
        # Emit updates to all connected clients
        socketio.emit('data_update', {
            'ambulances': ambulances_data,
            'hospitals': hospitals_data,
            'timestamp': datetime.now().isoformat(),
            'traffic_factor': traffic_factor
        })

        # Emit traffic update separately for clarity
        socketio.emit('traffic_update', {
            'traffic_factor': traffic_factor,
            'timestamp': datetime.now().isoformat()
        })

# Start real-time simulation in background
update_thread = threading.Thread(target=simulate_real_time_updates, daemon=True)
update_thread.start()

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if username == LOGIN_USERNAME and password == LOGIN_PASSWORD:
            session['logged_in'] = True
            session['username'] = username
            return redirect(url_for('index'))
        return render_template('login.html', error='Invalid username or password.')
    if session.get('logged_in'):
        return redirect(url_for('index'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/')
@require_login
def index():
    return render_template('index.html')

@app.route('/route_suggestion', methods=['POST'])
def route_suggestion():
    data = request.get_json()
    patient_location = data.get('patient_location')

    if not patient_location or not isinstance(patient_location, dict) or 'latitude' not in patient_location or 'longitude' not in patient_location:
        return jsonify({"error": "Invalid patient_location provided."}), 400

    suggestion = routing_logic.get_routing_suggestion(patient_location, list(ambulances_data), list(hospitals_data))
    # Adjust ETA based on current traffic_factor (simple scaling)
    try:
        if suggestion.get('eta_minutes') is not None:
            scaled = max(0, int(round(suggestion['eta_minutes'] * traffic_factor)))
            suggestion['eta_minutes'] = scaled
            suggestion['eta_text'] = f"{scaled} min"
    except Exception:
        pass
    
    # Emit real-time update to all clients
    socketio.emit('new_route_request', {
        'patient_location': patient_location,
        'suggestion': suggestion,
        'timestamp': datetime.now().isoformat()
    })
    
    return jsonify(suggestion)

@app.route('/add_hospital_by_name', methods=['POST'])
def add_hospital_by_name():
    data = request.get_json()
    name = data.get('name')
    latitude = data.get('latitude')
    longitude = data.get('longitude')
    capacity = data.get('capacity', 5)

    if not all([name, latitude, longitude]) or not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
        return jsonify({"success": False, "error": "Invalid hospital data provided."}), 400

    new_id = f"H{len(hospitals_data) + 1:03d}"
    new_hospital = {
        "id": new_id,
        "name": name,
        "location": {"latitude": latitude, "longitude": longitude},
        "capacity": capacity,
        "last_update": datetime.now().isoformat()
    }

    hospitals_data.append(new_hospital)
    print(f"Added new hospital: {new_hospital}")

    # Emit real-time update
    socketio.emit('hospital_added', {
        'hospital': new_hospital,
        'timestamp': datetime.now().isoformat()
    })

    return jsonify({"success": True, "hospital_id": new_id, "new_hospital_data": new_hospital})

@app.route('/update_ambulance_status', methods=['POST'])
def update_ambulance_status():
    data = request.get_json()
    ambulance_id = data.get('ambulance_id')
    new_status = data.get('status')
    
    if not ambulance_id or not new_status:
        return jsonify({"success": False, "error": "Missing ambulance_id or status"}), 400
    
    for ambulance in ambulances_data:
        if ambulance['id'] == ambulance_id:
            ambulance['status'] = new_status
            ambulance['last_update'] = datetime.now().isoformat()
            
            # Emit real-time update
            socketio.emit('ambulance_status_updated', {
                'ambulance_id': ambulance_id,
                'status': new_status,
                'timestamp': datetime.now().isoformat()
            })
            
            return jsonify({"success": True, "ambulance": ambulance})
    
    return jsonify({"success": False, "error": "Ambulance not found"}), 404

@app.route('/get_live_data', methods=['GET'])
def get_live_data():
    """Get current live data"""
    return jsonify({
        'ambulances': ambulances_data,
        'hospitals': hospitals_data,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/nearest_hospitals', methods=['POST'])
def nearest_hospitals():
    data = request.get_json()
    patient_location = data.get('patient_location') if isinstance(data, dict) else None
    limit = data.get('limit', 5) if isinstance(data, dict) else 5
    if not patient_location or not isinstance(patient_location, dict) or 'latitude' not in patient_location or 'longitude' not in patient_location:
        return jsonify({"error": "Invalid patient_location provided."}), 400
    results = routing_logic.get_nearest_hospitals(patient_location, list(hospitals_data), limit=limit)
    return jsonify({"hospitals": results, "count": len(results), "timestamp": datetime.now().isoformat()})

def _google_nearby_open_status(lat: float, lon: float, name_hint: str = None):
    if not GOOGLE_MAPS_API_KEY:
        return None
    try:
        base = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
        params = {
            'location': f"{lat},{lon}",
            'radius': 1500,
            'type': 'hospital',
            'key': GOOGLE_MAPS_API_KEY
        }
        if name_hint:
            params['keyword'] = name_hint
        url = base + "?" + urllib.parse.urlencode(params)
        ctx = ssl.create_default_context()
        with urllib.request.urlopen(url, context=ctx, timeout=10) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
        candidates = payload.get('results', [])
        if not candidates:
            return None
        top = candidates[0]
        opening = top.get('opening_hours', {}) if isinstance(top, dict) else {}
        return {
            'open_now': opening.get('open_now'),
            'business_status': top.get('business_status'),
            'place_id': top.get('place_id')
        }
    except Exception:
        return None

@app.route('/nearest_hospitals_live', methods=['POST'])
def nearest_hospitals_live():
    data = request.get_json()
    patient_location = data.get('patient_location') if isinstance(data, dict) else None
    limit = data.get('limit', 5) if isinstance(data, dict) else 5
    if not patient_location or not isinstance(patient_location, dict) or 'latitude' not in patient_location or 'longitude' not in patient_location:
        return jsonify({"error": "Invalid patient_location provided."}), 400
    results = routing_logic.get_nearest_hospitals(patient_location, list(hospitals_data), limit=limit)
    if not GOOGLE_MAPS_API_KEY:
        return jsonify({"hospitals": results, "count": len(results), "timestamp": datetime.now().isoformat(), "notice": "Set GOOGLE_MAPS_API_KEY to enrich open status."})
    # Enrich with Google open status
    enriched = []
    for h in results:
        status = _google_nearby_open_status(h['location']['latitude'], h['location']['longitude'], h.get('name'))
        if status:
            h = {**h, **{'open_now': status.get('open_now'), 'business_status': status.get('business_status'), 'place_id': status.get('place_id')}}
        enriched.append(h)
    return jsonify({"hospitals": enriched, "count": len(enriched), "timestamp": datetime.now().isoformat()})

@app.route('/priority_route', methods=['POST'])
def priority_route():
    """Compute a priority route using OSRM public API as a placeholder.
    Expects: { patient_location: {lat, lon}, hospital_id }
    Returns polyline coordinates, distance_km, eta_minutes (scaled by traffic_factor).
    """
    data = request.get_json()
    patient_location = data.get('patient_location') if isinstance(data, dict) else None
    hospital_id = data.get('hospital_id') if isinstance(data, dict) else None
    if not patient_location or not isinstance(patient_location, dict) or 'latitude' not in patient_location or 'longitude' not in patient_location:
        return jsonify({"error": "Invalid patient_location provided."}), 400
    target = next((h for h in hospitals_data if h.get('id') == hospital_id), None)
    if not target:
        return jsonify({"error": "Hospital not found"}), 404

    # Build OSRM route request: profile 'car'; coordinates lon,lat; overview=full
    start = f"{patient_location['longitude']},{patient_location['latitude']}"
    end = f"{target['location']['longitude']},{target['location']['latitude']}"
    url = f"https://router.project-osrm.org/route/v1/car/{start};{end}?overview=full&geometries=geojson"

    try:
        # Skip certificate verification to avoid local SSL issues
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with urllib.request.urlopen(url, context=ctx, timeout=10) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
        if not payload.get('routes'):
            raise Exception("No route found in OSRM response")
        route = payload['routes'][0]
        distance_km = max(0.0, float(route.get('distance', 0.0)) / 1000.0)
        duration_min = max(0.0, float(route.get('duration', 0.0)) / 60.0)
        # Apply traffic factor
        duration_min *= traffic_factor
        geometry = route.get('geometry', {})
        coords = geometry.get('coordinates', [])  # [[lon,lat], ...]
        # Convert to [lat, lon]
        path = [[latlon[1], latlon[0]] for latlon in coords if isinstance(latlon, list) and len(latlon) == 2]
        return jsonify({
            'hospital': {'id': target['id'], 'name': target.get('name')},
            'distance_km': round(distance_km, 2),
            'eta_minutes': int(round(duration_min)),
            'path': path
        })
    except Exception as e:
        # Fallback: use simple distance calculation when OSRM fails
        print(f"OSRM routing failed: {e}, using fallback calculation")
        try:
            # Calculate simple haversine distance
            import math
            lat1 = math.radians(patient_location['latitude'])
            lon1 = math.radians(patient_location['longitude'])
            lat2 = math.radians(target['location']['latitude'])
            lon2 = math.radians(target['location']['longitude'])
            
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
            c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
            earth_radius_km = 6371.0
            distance_km = earth_radius_km * c
            
            # Estimate duration (40 km/h average speed)
            duration_min = (distance_km / 40.0) * 60.0 * traffic_factor
            
            # Simple straight line path
            path = [
                [patient_location['latitude'], patient_location['longitude']],
                [target['location']['latitude'], target['location']['longitude']]
            ]
            
            return jsonify({
                'hospital': {'id': target['id'], 'name': target.get('name')},
                'distance_km': round(distance_km, 2),
                'eta_minutes': int(round(duration_min)),
                'path': path,
                'note': 'Using fallback calculation (OSRM unavailable)'
            })
        except Exception as fallback_error:
            return jsonify({"error": "Routing calculation failed", "detail": str(fallback_error)}), 502

@socketio.on('connect')
def handle_connect():
    print('Client connected')
    # Send initial data to newly connected client
    emit('initial_data', {
        'ambulances': ambulances_data,
        'hospitals': hospitals_data,
        'timestamp': datetime.now().isoformat()
    })

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

def _fetch_tn_hospitals_from_overpass(max_results=1000):
    """Fetch hospitals within Tamil Nadu via Overpass API and return normalized list."""
    overpass_url = "https://overpass-api.de/api/interpreter"
    # Overpass query: hospitals within Tamil Nadu admin area; include nodes/ways/relations; output center for non-nodes
    query = r"""
    [out:json][timeout:90];
    area["name"="Tamil Nadu"]["boundary"="administrative"]["admin_level"~"4|5"]->.searchArea;
    (
      node["amenity"="hospital"](area.searchArea);
      way["amenity"="hospital"](area.searchArea);
      relation["amenity"="hospital"](area.searchArea);
    );
    out center tags;
    """
    data = urllib.parse.urlencode({'data': query}).encode('utf-8')
    req = urllib.request.Request(overpass_url, data=data, headers={'User-Agent': 'AmbulanceRoutingPrototype/1.0'})
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(req, context=ctx, timeout=120) as resp:
        payload = json.loads(resp.read().decode('utf-8'))
    elements = payload.get('elements', [])
    hospitals = []
    for el in elements[:max_results]:
        tags = el.get('tags', {}) or {}
        name = tags.get('name') or tags.get('official_name') or 'Unnamed Hospital'
        # center for way/relation; lat/lon for node
        if 'lat' in el and 'lon' in el:
            lat = float(el['lat'])
            lon = float(el['lon'])
        else:
            center = el.get('center') or {}
            lat = float(center.get('lat', 0))
            lon = float(center.get('lon', 0))
        if lat == 0 and lon == 0:
            continue
        emergency_tag = (tags.get('emergency') == 'yes') or (tags.get('emergency:department') == 'yes')
        osm_type = el.get('type', 'node')
        osm_id = el.get('id')
        hid = f"OSM_{osm_type[0].upper()}{osm_id}"
        hospitals.append({
            'id': hid,
            'name': name,
            'location': {'latitude': lat, 'longitude': lon},
            'capacity': 5,
            'has_emergency': bool(emergency_tag),
            'last_update': datetime.now().isoformat()
        })
    return hospitals

@app.route('/refresh_hospitals_tamil_nadu', methods=['POST', 'GET'])
def refresh_hospitals_tn():
    """Refresh the hospitals list for Tamil Nadu from Overpass API.
    Optional query/body params: persist=1 to write to data/hospitals.json
    """
    try:
        new_list = _fetch_tn_hospitals_from_overpass()
        if not new_list:
            return jsonify({'success': False, 'error': 'No hospitals fetched'}), 502
        # Update in-memory
        global hospitals_data
        hospitals_data = new_list
        # Persist if requested
        persist_flag = False
        if request.method == 'GET':
            persist_flag = request.args.get('persist') in ('1', 'true', 'yes')
        else:
            body = request.get_json(silent=True) or {}
            persist_flag = str(body.get('persist')).lower() in ('1', 'true', 'yes')
        if persist_flag:
            with open('data/hospitals.json', 'w', encoding='utf-8') as f:
                json.dump(new_list, f, ensure_ascii=False, indent=2)
        # Notify clients
        socketio.emit('data_update', {
            'ambulances': ambulances_data,
            'hospitals': hospitals_data,
            'timestamp': datetime.now().isoformat(),
            'traffic_factor': traffic_factor
        })
        return jsonify({'success': True, 'count': len(new_list), 'persisted': persist_flag})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
if __name__ == '__main__':
    socketio.run(app, debug=True, host='127.0.0.1', port=5000)
