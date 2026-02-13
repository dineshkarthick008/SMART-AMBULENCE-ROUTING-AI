import json
import math

# Smart Ambulance Routing System Prototype

def load_data(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def calculate_distance(loc1, loc2):
    # Using Euclidean distance without external dependencies
    dx = (loc1['latitude'] - loc2['latitude'])
    dy = (loc1['longitude'] - loc2['longitude'])
    return math.hypot(dx, dy)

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

def visualize_map(ambulances, hospitals, patient_location, assigned_ambulance_id, assigned_hospital_id, grid_size=20):
    all_latitudes = [loc['latitude'] for amb in ambulances for loc in [amb['location']]] \
                    + [loc['latitude'] for hosp in hospitals for loc in [hosp['location']]] \
                    + [patient_location['latitude']]
    all_longitudes = [loc['longitude'] for amb in ambulances for loc in [amb['location']]] \
                     + [loc['longitude'] for hosp in hospitals for loc in [hosp['location']]] \
                     + [patient_location['longitude']]

    min_lat, max_lat = min(all_latitudes), max(all_latitudes)
    min_lon, max_lon = min(all_longitudes), max(all_longitudes)

    lat_range = max_lat - min_lat
    lon_range = max_lon - min_lon

    # Handle cases where range is zero (all points are identical or very close)
    lat_scale = (grid_size - 1) / lat_range if lat_range > 0 else 0
    lon_scale = (grid_size - 1) / lon_range if lon_range > 0 else 0

    grid = [['.' for _ in range(grid_size)] for _ in range(grid_size)]

    def map_to_grid(location):
        if lat_range == 0 and lon_range == 0:
            return grid_size // 2, grid_size // 2
        grid_x = int((location['longitude'] - min_lon) * lon_scale)
        grid_y = int((location['latitude'] - min_lat) * lat_scale)
        return grid_x, grid_y

    # Place entities on grid
    for amb in ambulances:
        x, y = map_to_grid(amb['location'])
        grid[y][x] = 'A' if amb['id'] != assigned_ambulance_id else '@' # @ for assigned ambulance
    
    for hosp in hospitals:
        x, y = map_to_grid(hosp['location'])
        grid[y][x] = 'H' if hosp['id'] != assigned_hospital_id else '#' # # for assigned hospital

    px, py = map_to_grid(patient_location)
    grid[py][px] = 'P'

    # Simple path drawing (straight line between points)
    if assigned_ambulance_id and assigned_hospital_id:
        assigned_amb_loc = next(amb['location'] for amb in ambulances if amb['id'] == assigned_ambulance_id)
        assigned_hosp_loc = next(hosp['location'] for hosp in hospitals if hosp['id'] == assigned_hospital_id)

        # Draw line from ambulance to patient
        amb_x, amb_y = map_to_grid(assigned_amb_loc)
        draw_line(grid, amb_x, amb_y, px, py, '*')

        # Draw line from patient to hospital
        draw_line(grid, px, py, map_to_grid(assigned_hosp_loc)[0], map_to_grid(assigned_hosp_loc)[1], '*')

    print("\n--- Map Visualization ---")
    for row in reversed(grid): # Reverse rows to have latitude increase upwards
        print(" ".join(row))
    print(f"A: Ambulance, H: Hospital, P: Patient, @: Assigned Ambulance, #: Assigned Hospital, *: Route")

def draw_line(grid, x1, y1, x2, y2, char):
    dx = abs(x2 - x1)
    dy = abs(y2 - y1)
    sx = 1 if x1 < x2 else -1
    sy = 1 if y1 < y2 else -1
    err = dx - dy

    while True:
        if 0 <= y1 < len(grid) and 0 <= x1 < len(grid[0]):
            if grid[y1][x1] == '.': # Only draw if it's an empty spot
                grid[y1][x1] = char
        if x1 == x2 and y1 == y2:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x1 += sx
        if e2 < dx:
            err += dx
            y1 += sy


def main():
    print("Hello from Smart Ambulance Routing System!")

    ambulances = load_data('data/ambulances.json')
    hospitals = load_data('data/hospitals.json')

    print("\n--- Ambulances ---")
    for amb in ambulances:
        print(f"ID: {amb['id']}, Location: {amb['location']}")

    print("\n--- Hospitals ---")
    for hosp in hospitals:
        print(f"ID: {hosp['id']}, Name: {hosp['name']}, Location: {hosp['location']}, Capacity: {hosp['capacity']}")

    # Simulate a patient emergency
    print("\n--- Simulating Patient Emergency ---")
    patient_location = {"latitude": 34.055000, "longitude": -118.245000}
    patient_severity = "high"
    print(f"Patient Location: {patient_location}, Severity: {patient_severity}")

    # Find closest ambulance
    assigned_ambulance, amb_distance = find_closest_ambulance(patient_location, ambulances)
    assigned_ambulance_id = None
    assigned_hospital_id = None

    if assigned_ambulance:
        assigned_ambulance_id = assigned_ambulance['id']
        print(f"Closest Ambulance: {assigned_ambulance['id']} (Distance: {amb_distance:.2f})")
        # In a real system, update ambulance status to 'en-route'
        assigned_ambulance['status'] = 'en-route'

        # Find best hospital
        assigned_hospital, hosp_distance = find_best_hospital(patient_location, hospitals)
        if assigned_hospital:
            assigned_hospital_id = assigned_hospital['id']
            print(f"Best Hospital: {assigned_hospital['name']} (Distance: {hosp_distance:.2f})")
            print(f"Route: Ambulance {assigned_ambulance['id']} -> Patient -> Hospital {assigned_hospital['id']}")
            # In a real system, decrease hospital capacity
            assigned_hospital['capacity'] -= 1
        else:
            print("No hospitals available with capacity.")
    else:
        print("No available ambulances.")

    # Visualize the map
    visualize_map(ambulances, hospitals, patient_location, assigned_ambulance_id, assigned_hospital_id)

    print("\n--- Updated Ambulances (for demo) ---")
    for amb in ambulances:
        print(f"ID: {amb['id']}, Status: {amb['status']}")

    print("\n--- Updated Hospitals (for demo) ---")
    for hosp in hospitals:
        print(f"ID: {hosp['id']}, Capacity: {hosp['capacity']}")

if __name__ == "__main__":
    main()
