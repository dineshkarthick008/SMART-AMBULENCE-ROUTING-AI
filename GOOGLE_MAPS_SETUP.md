# Connecting Google Maps API

You can connect this app to Google Maps API so the backend can use **Google Places** for hospital open status (e.g. “Open now”, business status).

## 1. Get an API key

1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Create a project or select an existing one.
3. Open **APIs & Services** → **Library** and enable:
   - **Places API** (required for hospital open-status enrichment).
   - Optionally for future use: **Maps JavaScript API**, **Geocoding API**.
4. Go to **APIs & Services** → **Credentials** → **Create credentials** → **API key**.
5. (Recommended) Restrict the key:
   - **Application restrictions**: e.g. “IP addresses” for backend-only, or “HTTP referrers” if you later use the key in the browser.
   - **API restrictions**: restrict to “Places API” (and any other APIs you enabled).

## 2. Set the key in the app

**Option A – Environment variable (recommended)**

- **Windows (PowerShell):**
  ```powershell
  $env:GOOGLE_MAPS_API_KEY = "YOUR_API_KEY_HERE"
  python app.py
  ```
- **Windows (Command Prompt):**
  ```cmd
  set GOOGLE_MAPS_API_KEY=YOUR_API_KEY_HERE
  python app.py
  ```
- **Linux / macOS:**
  ```bash
  export GOOGLE_MAPS_API_KEY=YOUR_API_KEY_HERE
  python app.py
  ```

**Option B – `.env` file**

1. Copy `.env.example` to `.env`.
2. Set `GOOGLE_MAPS_API_KEY=YOUR_API_KEY_HERE` in `.env`.
3. Load `.env` before starting the app (e.g. with `python-dotenv` in `app.py`).

## 3. What changes when the key is set

- **Nearest hospitals (with open status):**  
  The `/nearest_hospitals_live` endpoint uses Google Places (Nearby Search) to add:
  - `open_now` (e.g. whether the place is open now)
  - `business_status`
  - `place_id`  
  for each hospital when you search for nearby hospitals.

- **Map tiles and geocoding:**  
  The map and address search currently use **OpenStreetMap** (Leaflet + Nominatim). To use Google Maps for the map and/or geocoding, the app would need to be updated to use the Maps JavaScript API and/or Geocoding API with the same key.

## 4. Billing

Google Cloud offers a free tier. Places API and other map APIs have usage limits and may incur charges beyond the free quota. Check [Google Maps Platform pricing](https://developments.google.com/maps/billing-and-pricing) and set billing alerts in the Cloud Console if needed.
