from flask import Flask, render_template, request, redirect, session, jsonify
import sqlite3
import math
import random
import urllib.request
import urllib.parse
import json
import os

app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = "secret123"

DB_PATH = os.path.join(os.path.dirname(__file__), 'database.db')


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT,
                  email TEXT,
                  password TEXT)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS parking_lots
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT,
                  address TEXT,
                  city TEXT,
                  country TEXT,
                  lat REAL,
                  lng REAL,
                  total_spots INTEGER,
                  available INTEGER,
                  price_per_hr REAL,
                  electric INTEGER DEFAULT 0,
                  covered INTEGER DEFAULT 0,
                  image_url TEXT,
                  hours TEXT,
                  rating REAL DEFAULT 4.0)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS parking_slots
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  lot_id INTEGER,
                  slot_label TEXT,
                  status TEXT DEFAULT 'free')''')
    conn.execute('''CREATE TABLE IF NOT EXISTS reservations
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  lot_id INTEGER,
                  slot_id INTEGER,
                  slot_label TEXT,
                  status TEXT,
                  hours REAL,
                  amount REAL,
                  payment_status TEXT DEFAULT 'pending',
                  created DATETIME DEFAULT CURRENT_TIMESTAMP)''')

    # Add new columns if missing (migration)
    try:
        conn.execute('ALTER TABLE parking_lots ADD COLUMN city TEXT')
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute('ALTER TABLE parking_lots ADD COLUMN hours TEXT')
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute('ALTER TABLE parking_lots ADD COLUMN rating REAL')
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute('ALTER TABLE parking_lots ADD COLUMN country TEXT')
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute('ALTER TABLE reservations ADD COLUMN hours REAL')
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute('ALTER TABLE reservations ADD COLUMN amount REAL')
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute('ALTER TABLE reservations ADD COLUMN payment_status TEXT')
    except sqlite3.OperationalError:
        pass
    try:
        conn.execute('ALTER TABLE reservations ADD COLUMN slot_label TEXT')
    except sqlite3.OperationalError:
        pass

    cur = conn.execute('SELECT COUNT(*) FROM parking_lots').fetchone()[0]
    if cur == 0:
        # Multi-country parking: (name, address, city, country, lat, lng, total, avail, price, elec, cov, img, hours, rating)
        seed_lots = [
            # India - Andhra Pradesh
            ('Benz Circle Parking', 'Benz Circle, Vijayawada', 'Vijayawada', 'India', 16.5062, 80.6480, 80, 25, 40, 1, 1, '', '6AM–10PM', 4.5),
            ('MG Road Parking', 'MG Road, Vijayawada', 'Vijayawada', 'India', 16.5085, 80.6420, 50, 12, 35, 0, 1, '', '24 hours', 4.3),
            ('Tirupati Temple Parking', 'Tirumala Bypass, Tirupati', 'Tirupati', 'India', 13.6288, 79.4192, 200, 65, 60, 1, 1, '', '24 hours', 4.7),
            # India - Delhi
            ('Connaught Place Parking', 'Connaught Place, New Delhi', 'New Delhi', 'India', 28.6315, 77.2167, 150, 45, 50, 1, 1, '', '24 hours', 4.5),
            ('India Gate Parking', 'Rajpath, New Delhi', 'New Delhi', 'India', 28.6129, 77.2295, 80, 22, 40, 0, 0, '', '6AM–10PM', 4.3),
            # USA
            ('Downtown San Francisco Garage', '123 Main St, SF', 'San Francisco', 'USA', 37.7749, -122.4194, 120, 35, 8, 1, 1, '', '24 hours', 4.5),
            ('Times Square Parking', '42nd St, New York', 'New York', 'USA', 40.7580, -73.9855, 200, 58, 15, 1, 1, '', '24 hours', 4.4),
            # UK
            ('Westminster Parking', 'Victoria St, London', 'London', 'UK', 51.5007, -0.1246, 90, 28, 12, 1, 1, '', '7AM–11PM', 4.6),
            # UAE
            ('Dubai Mall Parking', 'Downtown Dubai', 'Dubai', 'UAE', 25.1972, 55.2744, 300, 120, 25, 1, 1, '', '24 hours', 4.7),
            # Australia
            ('Sydney Opera Parking', 'Bennelong Point, Sydney', 'Sydney', 'Australia', -33.8568, 151.2153, 100, 32, 15, 1, 1, '', '24 hours', 4.5),
            # Singapore
            ('Marina Bay Parking', 'Marina Bay, Singapore', 'Singapore', 'Singapore', 1.2831, 103.8603, 150, 48, 10, 1, 1, '', '24 hours', 4.6),
        ]
        for lot in seed_lots:
            conn.execute('''INSERT INTO parking_lots (name,address,city,country,lat,lng,total_spots,available,price_per_hr,electric,covered,image_url,hours,rating)
                         VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', lot)
        lot_ids = conn.execute('SELECT id, total_spots FROM parking_lots').fetchall()
        for lot_id, total in lot_ids:
            avail = conn.execute('SELECT available FROM parking_lots WHERE id=?', (lot_id,)).fetchone()[0]
            used = total - avail
            for i in range(1, total + 1):
                status = 'busy' if i <= used else 'free'
                conn.execute('INSERT INTO parking_slots (lot_id, slot_label, status) VALUES (?,?,?)',
                             (lot_id, f'P{i}', status))

    conn.commit()
    conn.close()


init_db()


def haversine(lat1, lng1, lat2, lng2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng/2)**2
    c = 2 * math.asin(math.sqrt(a))
    return R * c


def km_to_miles(km):
    return km * 0.621371


def row_to_dict(row):
    return dict(row) if row else None


# ---------- Pages ----------

@app.route('/')
def home():
    return redirect('/login')


@app.route('/find-parking')
def find_parking():
    city = request.args.get('city', '')
    country = request.args.get('country', '')
    return render_template('find_parking.html', city=city, country=country)


@app.route('/cities')
def cities():
    return render_template('cities.html')


@app.route('/countries')
def countries():
    return render_template('countries.html')


@app.route('/select-lot/<int:lot_id>')
def select_lot(lot_id):
    """Select a parking lot for dashboard and redirect."""
    conn = sqlite3.connect(DB_PATH)
    exists = conn.execute('SELECT id FROM parking_lots WHERE id=?', (lot_id,)).fetchone()
    conn.close()
    if not exists:
        return redirect('/find-parking')
    if 'user' not in session:
        session['redirect_after_login'] = f'/select-lot/{lot_id}'
        return redirect('/login')
    session['selected_lot_id'] = lot_id
    return redirect('/dashboard')


@app.route('/parking-slots/<int:lot_id>')
def parking_slots(lot_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    lot = conn.execute('SELECT * FROM parking_lots WHERE id=?', (lot_id,)).fetchone()
    conn.close()
    if not lot:
        return redirect('/find-parking')
    # Store as selected for dashboard (if logged in)
    if 'user' in session:
        session['selected_lot_id'] = lot_id
    return render_template('parking_slots.html', lot=dict(lot))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect(DB_PATH)
        conn.execute("INSERT INTO users (username,email,password) VALUES (?,?,?)",
                     (username, email, password))
        conn.commit()
        conn.close()

        return redirect('/login')
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect(DB_PATH)
        user = conn.execute("SELECT * FROM users WHERE email=? AND password=?",
                            (email, password)).fetchone()
        conn.close()

        if user:
            session['user'] = user[1]
            session['user_id'] = user[0]
            redirect_to = session.pop('redirect_after_login', None) or '/dashboard'
            return redirect(redirect_to)
        else:
            return "Invalid Credentials"

    return render_template('login.html')


@app.route('/booking-confirmed/<int:reservation_id>')
def booking_confirmed(reservation_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    r = conn.execute('''SELECT r.id, r.slot_label, r.hours, r.amount, r.payment_status, l.name, l.address, l.city
                        FROM reservations r JOIN parking_lots l ON r.lot_id=l.id WHERE r.id=?''', (reservation_id,)).fetchone()
    conn.close()
    if not r:
        return redirect('/find-parking')
    res = dict(r)
    if res.get('payment_status') != 'paid':
        return redirect(f'/payment/{reservation_id}')
    return render_template('booking_confirmed.html', booking=res)


@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/login')
    user_id = session.get('user_id')
    if not user_id and session.get('user'):
        conn = sqlite3.connect(DB_PATH)
        u = conn.execute("SELECT id FROM users WHERE username=?", (session['user'],)).fetchone()
        conn.close()
        user_id = u[0] if u else 0
        session['user_id'] = user_id
    user_id = user_id or 0
    lot = None
    slots = []
    bookings = []
    if user_id and user_id > 0:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        rows = conn.execute('''SELECT r.id, r.slot_label, r.hours, r.amount, r.status, l.name, l.address, l.city, l.id as lot_id
                               FROM reservations r JOIN parking_lots l ON r.lot_id=l.id
                               WHERE r.user_id=? AND r.payment_status="paid" ORDER BY r.created DESC LIMIT 10''',
                            (user_id,)).fetchall()
        conn.close()
        bookings = [dict(row) for row in rows]
    lot_id = session.get('selected_lot_id')
    if lot_id:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        lot = conn.execute('SELECT * FROM parking_lots WHERE id=?', (lot_id,)).fetchone()
        if lot:
            lot = dict(lot)
            slots = [dict(s) for s in conn.execute(
                'SELECT id, slot_label, status FROM parking_slots WHERE lot_id=? ORDER BY slot_label',
                (lot_id,)
            ).fetchall()]
        conn.close()
    return render_template('dashboard.html', user=session['user'], lot=lot, slots=slots, bookings=bookings)


@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/login')


# ---------- API ----------

@app.route('/api/geocode')
def api_geocode():
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify({'error': 'Missing query'}), 400
    url = f'https://nominatim.openstreetmap.org/search?{urllib.parse.urlencode({"q": q, "format": "json", "limit": 1})}'
    req = urllib.request.Request(url, headers={'User-Agent': 'SmartParking/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            if data:
                lat = float(data[0]['lat'])
                lon = float(data[0]['lon'])
                return jsonify({'lat': lat, 'lng': lon})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    return jsonify({'error': 'Not found'}), 404


@app.route('/api/cities')
def api_cities():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute('''
        SELECT COALESCE(NULLIF(TRIM(city),''), 'Other') as city,
               COALESCE(NULLIF(TRIM(country),''), 'Other') as country,
               COUNT(*) as count, COALESCE(SUM(available),0) as total_available
        FROM parking_lots GROUP BY COALESCE(NULLIF(TRIM(city),''), 'Other'),
               COALESCE(NULLIF(TRIM(country),''), 'Other') ORDER BY count DESC
    ''').fetchall()
    conn.close()
    cities_list = [{'city': r[0], 'country': r[1], 'lot_count': r[2], 'available': r[3]} for r in rows]
    return jsonify({'cities': cities_list})


@app.route('/api/countries')
def api_countries():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute('''
        SELECT COALESCE(NULLIF(TRIM(country),''), 'Other') as country,
               COUNT(*) as lot_count, COALESCE(SUM(available),0) as available
        FROM parking_lots GROUP BY COALESCE(NULLIF(TRIM(country),''), 'Other') ORDER BY lot_count DESC
    ''').fetchall()
    conn.close()
    return jsonify({'countries': [{'country': r[0], 'lot_count': r[1], 'available': r[2]} for r in rows]})


@app.route('/api/parking/nearby')
def api_parking_nearby():
    try:
        lat = float(request.args.get('lat', 16.5062))
        lng = float(request.args.get('lng', 80.648))
        radius_km = float(request.args.get('radius_km', 150))
        city = request.args.get('city', '').strip()
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid params'}), 400

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute('''SELECT id, name, address, city, lat, lng, total_spots, available, price_per_hr, electric, covered, image_url, hours, rating
                           FROM parking_lots''').fetchall()
    conn.close()

    lots = []
    for r in rows:
        if city and r['city'] and city.lower() != str(r['city']).lower():
            continue
        d_km = haversine(lat, lng, r['lat'], r['lng'])
        if d_km <= radius_km:
            lot = dict(r)
            lot['distance'] = round(km_to_miles(d_km), 2)
            lot['distance_km'] = round(d_km, 2)
            lot['electric'] = bool(lot.get('electric', 0))
            lot['covered'] = bool(lot.get('covered', 0))
            lot['rating'] = float(lot.get('rating') or 4.0)
            lots.append(lot)

    lots.sort(key=lambda x: x['distance'])
    return jsonify({'lots': lots})


@app.route('/api/parking/all')
def api_parking_all():
    """Return all parking lots (for default display when no location)."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute('''SELECT id, name, address, city, lat, lng, total_spots, available, price_per_hr, electric, covered, image_url, hours, rating
                           FROM parking_lots''').fetchall()
    conn.close()
    lots = []
    for r in rows:
        lot = dict(r)
        lot['electric'] = bool(lot.get('electric', 0))
        lot['covered'] = bool(lot.get('covered', 0))
        lot['rating'] = float(lot.get('rating') or 4.0)
        if 'distance_km' not in lot and lot.get('lat') and lot.get('lng'):
            d = haversine(16.5062, 80.648, lot['lat'], lot['lng'])
            lot['distance_km'] = round(d, 2)
        lots.append(lot)
    return jsonify({'lots': lots})


@app.route('/api/user/select-lot/<int:lot_id>', methods=['POST'])
def api_select_lot(lot_id):
    """Store selected parking lot for dashboard (requires login)."""
    conn = sqlite3.connect(DB_PATH)
    exists = conn.execute('SELECT id FROM parking_lots WHERE id=?', (lot_id,)).fetchone()
    conn.close()
    if not exists:
        return jsonify({'error': 'Lot not found'}), 404
    session['selected_lot_id'] = lot_id
    return jsonify({'ok': True})


@app.route('/api/parking/by-country/<path:country_name>')
def api_parking_by_country(country_name):
    country_decoded = urllib.parse.unquote(country_name)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute('SELECT * FROM parking_lots WHERE country=?', (country_decoded,)).fetchall()
    conn.close()
    lots = []
    for r in rows:
        lot = dict(r)
        lot['electric'] = bool(lot.get('electric', 0))
        lot['covered'] = bool(lot.get('covered', 0))
        lot['rating'] = float(lot.get('rating') or 4.0)
        lots.append(lot)
    return jsonify({'lots': lots, 'country': country_decoded})


@app.route('/api/parking/by-city/<path:city_name>')
def api_parking_by_city(city_name):
    city_decoded = urllib.parse.unquote(city_name)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute('SELECT * FROM parking_lots WHERE city=?', (city_decoded,)).fetchall()
    conn.close()
    lots = []
    for r in rows:
        lot = dict(r)
        lot['electric'] = bool(lot.get('electric', 0))
        lot['covered'] = bool(lot.get('covered', 0))
        lot['rating'] = float(lot.get('rating') or 4.0)
        lots.append(lot)
    return jsonify({'lots': lots, 'city': city_decoded})


@app.route('/api/parking/<int:lot_id>')
def api_parking_detail(lot_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute('SELECT * FROM parking_lots WHERE id=?', (lot_id,)).fetchone()
    conn.close()
    if not row:
        return jsonify({'error': 'Not found'}), 404
    lot = dict(row)
    lot['electric'] = bool(lot.get('electric', 0))
    lot['covered'] = bool(lot.get('covered', 0))
    lot['rating'] = float(lot.get('rating') or 4.0)
    return jsonify(lot)


@app.route('/api/parking/<int:lot_id>/slots')
def api_parking_slots(lot_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    slots = conn.execute('SELECT id, slot_label, status FROM parking_slots WHERE lot_id=? ORDER BY slot_label', (lot_id,)).fetchall()
    conn.close()
    return jsonify({'slots': [dict(s) for s in slots]})


@app.route('/api/parking/<int:lot_id>/reserve', methods=['POST'])
def api_reserve(lot_id):
    try:
        data = request.get_json(silent=True) or {}
        slot_id = data.get('slot_id')
        if slot_id is not None:
            slot_id = int(slot_id)
    except (TypeError, ValueError):
        slot_id = None

    conn = sqlite3.connect(DB_PATH)
    try:
        if slot_id:
            slot_row = conn.execute('SELECT id, slot_label FROM parking_slots WHERE lot_id=? AND id=? AND status="free"',
                                    (lot_id, slot_id)).fetchone()
        else:
            slot_row = conn.execute('SELECT id, slot_label FROM parking_slots WHERE lot_id=? AND status="free" LIMIT 1',
                                    (lot_id,)).fetchone()
        lot = conn.execute('SELECT available, total_spots, price_per_hr, name FROM parking_lots WHERE id=?', (lot_id,)).fetchone()
        if not lot or not slot_row:
            return jsonify({'error': 'No spots available. This slot may have been taken.'}), 400

        sid, slot_label = slot_row[0], slot_row[1]
        conn.execute('UPDATE parking_slots SET status="busy" WHERE id=?', (sid,))
        conn.execute('UPDATE parking_lots SET available = available - 1 WHERE id=?', (lot_id,))
        conn.execute('INSERT INTO reservations (user_id, lot_id, slot_id, slot_label, status) VALUES (?,?,?,?,?)',
                     (0, lot_id, sid, slot_label or f'P{sid}', 'pending_payment'))
        conn.commit()
        rid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        return jsonify({'ok': True, 'reservation_id': rid, 'lot_id': lot_id, 'slot_label': slot_label, 'price_per_hr': lot[2], 'lot_name': lot[3]})
    except Exception as e:
        conn.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()


@app.route('/payment/<int:reservation_id>')
def payment_page(reservation_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    r = conn.execute('''SELECT r.id, r.lot_id, r.slot_label, r.status, r.payment_status, r.hours, r.amount, l.name, l.price_per_hr
                        FROM reservations r JOIN parking_lots l ON r.lot_id=l.id WHERE r.id=?''', (reservation_id,)).fetchone()
    conn.close()
    res = dict(r) if r else None
    if not res or res.get('payment_status') == 'paid':
        return redirect('/find-parking')
    return render_template('payment.html', res=res)


@app.route('/api/payment/<int:reservation_id>', methods=['POST'])
def api_payment(reservation_id):
    data = request.get_json() or {}
    hours = float(data.get('hours', 1))
    if hours < 0.5:
        hours = 1
    conn = sqlite3.connect(DB_PATH)
    r = conn.execute('SELECT id, lot_id, status FROM reservations WHERE id=?', (reservation_id,)).fetchone()
    if not r or r[2] == 'paid':
        conn.close()
        return jsonify({'error': 'Invalid reservation'}), 400
    price = conn.execute('SELECT price_per_hr FROM parking_lots WHERE id=?', (r[1],)).fetchone()[0]
    amount = round(price * hours, 2)
    user_id = session.get('user_id', 0)
    conn.execute('UPDATE reservations SET hours=?, amount=?, payment_status="paid", status="reserved", user_id=? WHERE id=?',
                 (hours, amount, user_id, reservation_id))
    conn.commit()
    conn.close()
    return jsonify({'ok': True, 'amount': amount, 'hours': hours, 'reservation_id': reservation_id})


@app.route('/api/parking/sync', methods=['POST'])
def api_sync():
    conn = sqlite3.connect(DB_PATH)
    lot_ids = conn.execute('SELECT id, total_spots FROM parking_lots').fetchall()
    for lot_id, total in lot_ids:
        new_avail = max(0, min(total, random.randint(0, total)))
        conn.execute('UPDATE parking_lots SET available = ? WHERE id = ?', (new_avail, lot_id))
        busy_count = total - new_avail
        conn.execute('UPDATE parking_slots SET status = "free" WHERE lot_id = ?', (lot_id,))
        busy_rows = conn.execute('SELECT id FROM parking_slots WHERE lot_id=? ORDER BY RANDOM() LIMIT ?', (lot_id, busy_count)).fetchall()
        for (bid,) in busy_rows:
            conn.execute('UPDATE parking_slots SET status = "busy" WHERE id = ?', (bid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


def migrate_db():
    """Backfill city, country and parking_slots for existing DBs."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("UPDATE parking_lots SET city='Vijayawada' WHERE city IS NULL OR city = ''")
    conn.execute("UPDATE parking_lots SET country='India' WHERE country IS NULL OR country = ''")
    for row in conn.execute('SELECT id, total_spots FROM parking_lots').fetchall():
        lot_id, total = row
        count = conn.execute('SELECT COUNT(*) FROM parking_slots WHERE lot_id=?', (lot_id,)).fetchone()[0]
        if count == 0:
            avail = conn.execute('SELECT available FROM parking_lots WHERE id=?', (lot_id,)).fetchone()[0]
            used = total - avail
            for i in range(1, total + 1):
                status = 'busy' if i <= used else 'free'
                conn.execute('INSERT INTO parking_slots (lot_id, slot_label, status) VALUES (?,?,?)',
                             (lot_id, f'P{i}', status))
    conn.commit()
    conn.close()


# Run migration on startup
try:
    migrate_db()
except Exception:
    pass

if __name__ == '__main__':
    app.run(debug=True)
