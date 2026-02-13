import json
import math

# Smart Ambulance Routing System Prototype - Core Routing Logic

def load_data(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def calculate_distance(loc1, loc2):
    """Haversine distance in kilometers between two lat/lon points."""
    lat1 = math.radians(loc1['latitude'])
    lon1 = math.radians(loc1['longitude'])
    lat2 = math.radians(loc2['latitude'])
    lon2 = math.radians(loc2['longitude'])

    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    earth_radius_km = 6371.0
    return earth_radius_km * c

def find_closest_ambulance(patient_location, ambulances):
    closest_ambulance = None
    min_distance = float('inf')

    for amb in ambulances:
        if amb['status'] == 'available':
            distance = calculate_distance(patient_location, amb['location'])
            if distance < min_distance:
                min_distance = distance
                closest_ambulance = amb

    return closest_ambulance, min_distance

def find_best_hospital(patient_location, hospitals):
    best_hospital = None
    min_distance = float('inf')

    for hosp in hospitals:
        if hosp['capacity'] > 0:
            distance = calculate_distance(patient_location, hosp['location'])
            if distance < min_distance:
                min_distance = distance
                best_hospital = hosp

    return best_hospital, min_distance

def get_routing_suggestion(patient_location, ambulances, hospitals):
    assigned_ambulance, amb_distance = find_closest_ambulance(patient_location, ambulances)
    assigned_hospital = None
    hosp_distance = None
    route_info = {
        "ambulance_id": None,
        "ambulance_distance": None,  # km
        "hospital_id": None,
        "hospital_name": None,
        "hospital_distance": None,  # km from patient to hospital
        "route_description": "No route found.",
        "success": False,
        "ambulance_location": None,
        "hospital_location": None,
        "total_distance_km": None,
        "eta_minutes": None,
        "eta_text": None,
        "steps": []
    }

    if assigned_ambulance:
        route_info["ambulance_id"] = assigned_ambulance['id']
        route_info["ambulance_distance"] = round(amb_distance, 2)
        route_info["ambulance_location"] = assigned_ambulance['location']
        # In a real system, update ambulance status to 'en-route' - this won't persist in this stateless API call for now
        # assigned_ambulance['status'] = 'en-route'

        assigned_hospital, hosp_distance = find_best_hospital(patient_location, hospitals)
        if assigned_hospital:
            route_info["hospital_id"] = assigned_hospital['id']
            route_info["hospital_name"] = assigned_hospital['name']
            route_info["hospital_distance"] = round(hosp_distance, 2)
            route_info["hospital_location"] = assigned_hospital['location']
            route_info["route_description"] = f"Ambulance {assigned_ambulance['id']} -> Patient -> Hospital {assigned_hospital['id']}"
            route_info["success"] = True
            # Compute total distance and ETA
            total_distance_km = (route_info["ambulance_distance"] or 0) + (route_info["hospital_distance"] or 0)
            route_info["total_distance_km"] = round(total_distance_km, 2)
            average_speed_kmh = 40.0
            eta_minutes = (total_distance_km / average_speed_kmh) * 60 if total_distance_km > 0 else 0
            route_info["eta_minutes"] = round(eta_minutes)
            route_info["eta_text"] = f"{route_info['eta_minutes']} min"
            # Steps
            route_info["steps"] = [
                {
                    "instruction": f"Proceed to patient from Ambulance {assigned_ambulance['id']}",
                    "distance_km": round(route_info["ambulance_distance"], 2),
                    "from": assigned_ambulance['location'],
                    "to": patient_location,
                },
                {
                    "instruction": f"Continue to Hospital {assigned_hospital['name']}",
                    "distance_km": round(route_info["hospital_distance"], 2),
                    "from": patient_location,
                    "to": assigned_hospital['location'],
                }
            ]
            # In a real system, decrease hospital capacity - this won't persist in this stateless API call for now
            # assigned_hospital['capacity'] -= 1
        else:
            route_info["route_description"] = "No hospitals available with capacity."
    else:
        route_info["route_description"] = "No available ambulances."

    return route_info

def get_nearest_hospitals(patient_location, hospitals, limit=5, only_with_capacity=True):
    """Return the nearest hospitals to the patient with distances in km.

    Args:
        patient_location (dict): {latitude, longitude}
        hospitals (list): list of hospital dicts
        limit (int): number of results
        only_with_capacity (bool): if True, exclude capacity <= 0
    Returns:
        list[dict]: [{id, name, distance_km, location, capacity}]
    """
    results = []
    for hosp in hospitals:
        if only_with_capacity and hosp.get('capacity', 0) <= 0:
            continue
        distance_km = calculate_distance(patient_location, hosp['location'])
        results.append({
            'id': hosp.get('id'),
            'name': hosp.get('name'),
            'distance_km': round(distance_km, 2),
            'location': hosp.get('location'),
            'capacity': hosp.get('capacity')
        })

    results.sort(key=lambda h: h['distance_km'])
    return results[:max(0, int(limit))]
