# Smart Parking Finder — Implementation Plan

## 1. Architecture Overview

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Frontend      │────▶│   Flask API      │────▶│   SQLite DB     │
│   (HTML/JS)     │     │   (REST + Auth)  │     │   + Parking     │
└─────────────────┘     └──────────────────┘     └─────────────────┘
         │                        │
         │                        │ (optional)
         ▼                        ▼
┌─────────────────┐     ┌──────────────────┐
│  Leaflet/OSM    │     │  Geocoding API   │
│  (Map tiles)    │     │  (Nominatim)     │
└─────────────────┘     └──────────────────┘
```

---

## 2. Data Model

### Users (existing)
| Column   | Type    |
|----------|---------|
| id       | INTEGER |
| username | TEXT    |
| email    | TEXT    |
| password | TEXT    |

### Parking Lots (new)
| Column       | Type     | Description                    |
|--------------|----------|--------------------------------|
| id           | INTEGER  | Primary key                    |
| name         | TEXT     | Lot/garage name                |
| address      | TEXT     | Street address                 |
| lat          | REAL     | Latitude                       |
| lng          | REAL     | Longitude                      |
| total_spots  | INTEGER  | Total capacity                 |
| available    | INTEGER  | Available spots (live)         |
| price_per_hr | REAL     | Price in local currency        |
| electric     | BOOLEAN  | Has EV charging                |
| covered      | BOOLEAN  | Covered parking                |
| image_url    | TEXT     | Thumbnail (optional)           |

### Reservations (new)
| Column   | Type    |
|----------|---------|
| id       | INTEGER |
| user_id  | INTEGER |
| lot_id   | INTEGER |
| slot_id  | TEXT    |
| status   | TEXT    | (reserved, active, completed)  |
| created  | DATETIME|

---

## 3. API Endpoints

| Method | Endpoint              | Auth | Description                          |
|--------|-----------------------|------|--------------------------------------|
| GET    | `/api/geocode`        | No   | `?q=address` → lat, lng              |
| GET    | `/api/parking/nearby` | No   | `?lat=&lng=&radius_km=` → lots       |
| GET    | `/api/parking/:id`    | No   | Lot details + live availability      |
| POST   | `/api/parking/:id/reserve` | Yes | Reserve a spot                       |
| POST   | `/api/parking/sync`   | No   | Simulate sensor refresh (dev)        |

---

## 4. Geocoding

- **Option A:** OpenStreetMap Nominatim (free, no API key)
- **Option B:** Google Geocoding API (requires API key)
- **Implementation:** Call Nominatim from backend to avoid CORS; cache results in Redis (optional).

---

## 5. Radius Search

- Use Haversine formula or SQLite `acos` for distance:
  ```sql
  SELECT *, (6371 * acos(cos(radians(?)) * cos(radians(lat)) * cos(radians(lng) - radians(?)) + sin(radians(?)) * sin(radians(lat)))) AS distance
  FROM parking_lots
  WHERE distance < ?
  ORDER BY distance;
  ```

---

## 6. Live Sync Strategy

- **Polling:** Frontend calls `/api/parking/nearby` every 30 seconds.
- **WebSocket (future):** Push updates when availability changes.
- **Sensor simulator:** Background job or `/api/parking/sync` endpoint to randomize `available` for demo.

---

## 7. Component Breakdown

| Component        | Tech          | Notes                                      |
|------------------|---------------|--------------------------------------------|
| Map              | Leaflet.js    | Free, OSM tiles, custom markers            |
| Search bar       | HTML + fetch  | Debounce 300ms, call geocode               |
| Filters          | HTML chips    | Client-side filter on fetched results      |
| Results list     | HTML + JS     | Sorted by distance/price/availability      |
| Reserve button   | Form + fetch  | POST to API, update UI optimistically      |

---

## 8. Security Checklist

- [ ] Hash passwords (bcrypt)
- [ ] Validate/sanitize geocode input
- [ ] Rate-limit geocode and nearby endpoints
- [ ] Use HTTPS in production
- [ ] CORS if frontend on different origin

---

## 9. Deployment Notes

- Run `init_db()` to create parking_lots + reservations tables
- Seed `parking_lots` with sample data
- Set `FLASK_ENV=production` and use gunicorn
