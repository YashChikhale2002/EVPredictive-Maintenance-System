import sqlite3
from flask_login import UserMixin
from werkzeug.security import check_password_hash
from datetime import datetime, date

DATABASE = 'ev_maintenance.db'

def safe_date_parse(date_str):
    """Safely parse date string to date object"""
    if not date_str:
        return None
    if isinstance(date_str, (date, datetime)):
        return date_str
    if isinstance(date_str, str):
        try:
            # Try different date formats
            for fmt in ['%Y-%m-%d', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M:%S.%f']:
                try:
                    parsed = datetime.strptime(date_str, fmt)
                    return parsed.date() if fmt == '%Y-%m-%d' else parsed
                except ValueError:
                    continue
            return None
        except:
            return None
    return None

def safe_datetime_parse(datetime_str):
    """Safely parse datetime string to datetime object"""
    if not datetime_str:
        return None
    if isinstance(datetime_str, datetime):
        return datetime_str
    if isinstance(datetime_str, date):
        return datetime.combine(datetime_str, datetime.min.time())
    if isinstance(datetime_str, str):
        try:
            # Try different datetime formats
            for fmt in ['%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d']:
                try:
                    return datetime.strptime(datetime_str, fmt)
                except ValueError:
                    continue
            return None
        except:
            return None
    return None

def get_db_connection():
    """Get database connection"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize database tables"""
    # Database initialization is handled by setup_database.py
    pass

class User(UserMixin):
    def __init__(self, id, username, email, password_hash, role='user', is_active=True):
        self.id = id
        self.username = username
        self.email = email
        self.password_hash = password_hash
        self.role = role
        self._is_active = bool(is_active)  # Store as private attribute
    
    @property
    def is_active(self):
        """Flask-Login requires this property"""
        return self._is_active
    
    @is_active.setter
    def is_active(self, value):
        """Setter for is_active property"""
        self._is_active = bool(value)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_admin(self):
        return self.role == 'admin'
    
    def get_id(self):
        """Return the user ID as a string (required by Flask-Login)"""
        return str(self.id)
    
    @staticmethod
    def get(user_id):
        conn = get_db_connection()
        user_data = conn.execute(
            'SELECT * FROM users WHERE id = ?', (user_id,)
        ).fetchone()
        conn.close()
        
        if user_data:
            return User(
                id=user_data['id'],
                username=user_data['username'],
                email=user_data['email'],
                password_hash=user_data['password_hash'],
                role=user_data['role'],
                is_active=bool(user_data['is_active'])
            )
        return None
    
    @staticmethod
    def get_by_email(email):
        conn = get_db_connection()
        user_data = conn.execute(
            'SELECT * FROM users WHERE email = ?', (email,)
        ).fetchone()
        conn.close()
        
        if user_data:
            return User(
                id=user_data['id'],
                username=user_data['username'],
                email=user_data['email'],
                password_hash=user_data['password_hash'],
                role=user_data['role'],
                is_active=bool(user_data['is_active'])
            )
        return None
    
    @staticmethod
    def get_by_username(username):
        conn = get_db_connection()
        user_data = conn.execute(
            'SELECT * FROM users WHERE username = ?', (username,)
        ).fetchone()
        conn.close()
        
        if user_data:
            return User(
                id=user_data['id'],
                username=user_data['username'],
                email=user_data['email'],
                password_hash=user_data['password_hash'],
                role=user_data['role'],
                is_active=bool(user_data['is_active'])
            )
        return None
    
    @staticmethod
    def create(username, email, password_hash, role='user'):
        """Create a new user"""
        conn = get_db_connection()
        try:
            cursor = conn.execute('''
                INSERT INTO users (username, email, password_hash, role)
                VALUES (?, ?, ?, ?)
            ''', (username, email, password_hash, role))
            user_id = cursor.lastrowid
            conn.commit()
            conn.close()
            return User.get(user_id)
        except sqlite3.Error:
            conn.close()
            return None
    
    def update_status(self, is_active):
        """Update user active status"""
        conn = get_db_connection()
        conn.execute(
            'UPDATE users SET is_active = ? WHERE id = ?',
            (is_active, self.id)
        )
        conn.commit()
        conn.close()
        self._is_active = bool(is_active)
    
    def __repr__(self):
        return f'<User {self.username}>'

def get_user_by_id(user_id):
    """Get user by ID for Flask-Login"""
    return User.get(user_id)

class Vehicle:
    def __init__(self, id, user_id, make, model, year, vin, battery_capacity=None, 
                 motor_type=None, mileage=0, purchase_date=None, last_service_date=None, created_at=None):
        self.id = id
        self.user_id = user_id
        self.make = make
        self.model = model
        self.year = year
        self.vin = vin
        self.battery_capacity = battery_capacity
        self.motor_type = motor_type
        self.mileage = mileage
        self.purchase_date = safe_date_parse(purchase_date)
        self.last_service_date = safe_date_parse(last_service_date)
        self.created_at = safe_datetime_parse(created_at)
    
    @staticmethod
    def get_all():
        conn = get_db_connection()
        vehicles = conn.execute('''
            SELECT v.*, u.username 
            FROM vehicles v 
            JOIN users u ON v.user_id = u.id 
            ORDER BY v.created_at DESC
        ''').fetchall()
        conn.close()
        return vehicles
    
    @staticmethod
    def get_by_user(user_id):
        conn = get_db_connection()
        vehicles = conn.execute(
            'SELECT * FROM vehicles WHERE user_id = ? ORDER BY created_at DESC',
            (user_id,)
        ).fetchall()
        conn.close()
        return vehicles
    
    @staticmethod
    def get_by_id(vehicle_id):
        conn = get_db_connection()
        vehicle_data = conn.execute(
            'SELECT * FROM vehicles WHERE id = ?', (vehicle_id,)
        ).fetchone()
        conn.close()
        
        if vehicle_data:
            return Vehicle(
                id=vehicle_data['id'],
                user_id=vehicle_data['user_id'],
                make=vehicle_data['make'],
                model=vehicle_data['model'],
                year=vehicle_data['year'],
                vin=vehicle_data['vin'],
                battery_capacity=vehicle_data['battery_capacity'],
                motor_type=vehicle_data['motor_type'],
                mileage=vehicle_data['mileage'],
                purchase_date=vehicle_data['purchase_date'],
                last_service_date=vehicle_data['last_service_date'],
                created_at=vehicle_data['created_at']
            )
        return None
    
    @staticmethod
    def create(user_id, make, model, year, vin, battery_capacity=None, 
               motor_type=None, mileage=0, purchase_date=None):
        """Create a new vehicle"""
        conn = get_db_connection()
        try:
            cursor = conn.execute('''
                INSERT INTO vehicles (user_id, make, model, year, vin, battery_capacity, 
                                    motor_type, mileage, purchase_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, make, model, year, vin, battery_capacity, 
                  motor_type, mileage, purchase_date))
            vehicle_id = cursor.lastrowid
            conn.commit()
            conn.close()
            return Vehicle.get_by_id(vehicle_id)
        except sqlite3.Error as e:
            conn.close()
            raise e
    
    def update_mileage(self, new_mileage):
        """Update vehicle mileage"""
        conn = get_db_connection()
        conn.execute(
            'UPDATE vehicles SET mileage = ? WHERE id = ?',
            (new_mileage, self.id)
        )
        conn.commit()
        conn.close()
        self.mileage = new_mileage
    
    def update_last_service(self, service_date):
        """Update last service date"""
        conn = get_db_connection()
        conn.execute(
            'UPDATE vehicles SET last_service_date = ? WHERE id = ?',
            (service_date, self.id)
        )
        conn.commit()
        conn.close()
        self.last_service_date = service_date

class MaintenanceRequest:
    def __init__(self, id, vehicle_id, user_id, maintenance_type, description, 
                 priority='medium', status='pending', requested_date=None):
        self.id = id
        self.vehicle_id = vehicle_id
        self.user_id = user_id
        self.maintenance_type = maintenance_type
        self.description = description
        self.priority = priority
        self.status = status
        self.requested_date = requested_date or datetime.now().date()
    
    @staticmethod
    def get_all():
        conn = get_db_connection()
        requests = conn.execute('''
            SELECT mr.*, v.make, v.model, v.vin, u.username
            FROM maintenance_requests mr
            JOIN vehicles v ON mr.vehicle_id = v.id
            JOIN users u ON mr.user_id = u.id
            ORDER BY mr.created_at DESC
        ''').fetchall()
        conn.close()
        return requests
    
    @staticmethod
    def get_by_user(user_id):
        conn = get_db_connection()
        requests = conn.execute('''
            SELECT mr.*, v.make, v.model, v.vin
            FROM maintenance_requests mr
            JOIN vehicles v ON mr.vehicle_id = v.id
            WHERE mr.user_id = ?
            ORDER BY mr.created_at DESC
        ''', (user_id,)).fetchall()
        conn.close()
        return requests
    
    @staticmethod
    def get_by_vehicle(vehicle_id):
        conn = get_db_connection()
        requests = conn.execute('''
            SELECT * FROM maintenance_requests 
            WHERE vehicle_id = ? 
            ORDER BY created_at DESC
        ''', (vehicle_id,)).fetchall()
        conn.close()
        return requests
    
    @staticmethod
    def get_pending_count():
        conn = get_db_connection()
        count = conn.execute(
            "SELECT COUNT(*) as count FROM maintenance_requests WHERE status = 'pending'"
        ).fetchone()['count']
        conn.close()
        return count
    
    @staticmethod
    def create(vehicle_id, user_id, maintenance_type, description, priority='medium', requested_date=None):
        """Create a new maintenance request"""
        if requested_date is None:
            requested_date = datetime.now().date()
        
        conn = get_db_connection()
        try:
            cursor = conn.execute('''
                INSERT INTO maintenance_requests (vehicle_id, user_id, maintenance_type, 
                                                description, priority, requested_date)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (vehicle_id, user_id, maintenance_type, description, priority, requested_date))
            request_id = cursor.lastrowid
            conn.commit()
            conn.close()
            return request_id
        except sqlite3.Error as e:
            conn.close()
            raise e
    
    def update_status(self, new_status, notes=None, cost=None):
        """Update maintenance request status"""
        conn = get_db_connection()
        
        # Prepare update fields based on status
        if new_status == 'approved':
            conn.execute('''
                UPDATE maintenance_requests 
                SET status = ?, approved_date = ?, notes = ?
                WHERE id = ?
            ''', (new_status, datetime.now().date(), notes, self.id))
        elif new_status == 'completed':
            conn.execute('''
                UPDATE maintenance_requests 
                SET status = ?, completed_date = ?, cost = ?, notes = ?
                WHERE id = ?
            ''', (new_status, datetime.now().date(), cost, notes, self.id))
        else:
            conn.execute('''
                UPDATE maintenance_requests 
                SET status = ?, notes = ?
                WHERE id = ?
            ''', (new_status, notes, self.id))
        
        conn.commit()
        conn.close()
        self.status = new_status

class SensorData:
    @staticmethod
    def add_reading(vehicle_id, battery_voltage, battery_current, battery_temp, 
                   motor_temp, motor_rpm, speed, odometer, charging_status='not_charging'):
        conn = get_db_connection()
        cursor = conn.execute('''
            INSERT INTO sensor_data (vehicle_id, battery_voltage, battery_current, 
                                   battery_temperature, motor_temperature, motor_rpm, 
                                   speed, odometer, charging_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (vehicle_id, battery_voltage, battery_current, battery_temp, 
              motor_temp, motor_rpm, speed, odometer, charging_status))
        reading_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return reading_id
    
    @staticmethod
    def get_latest_by_vehicle(vehicle_id, limit=100):
        conn = get_db_connection()
        data = conn.execute('''
            SELECT * FROM sensor_data 
            WHERE vehicle_id = ? 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (vehicle_id, limit)).fetchall()
        conn.close()
        return data
    
    @staticmethod
    def get_by_date_range(vehicle_id, start_date, end_date):
        conn = get_db_connection()
        data = conn.execute('''
            SELECT * FROM sensor_data 
            WHERE vehicle_id = ? AND timestamp BETWEEN ? AND ?
            ORDER BY timestamp DESC
        ''', (vehicle_id, start_date, end_date)).fetchall()
        conn.close()
        return data
    
    @staticmethod
    def get_average_by_vehicle(vehicle_id, days=30):
        """Get average sensor readings for a vehicle over specified days"""
        conn = get_db_connection()
        data = conn.execute('''
            SELECT 
                AVG(battery_voltage) as avg_battery_voltage,
                AVG(battery_current) as avg_battery_current,
                AVG(battery_temperature) as avg_battery_temperature,
                AVG(motor_temperature) as avg_motor_temperature,
                AVG(motor_rpm) as avg_motor_rpm,
                AVG(speed) as avg_speed,
                COUNT(*) as reading_count
            FROM sensor_data 
            WHERE vehicle_id = ? AND timestamp >= datetime('now', '-{} days')
        '''.format(days), (vehicle_id,)).fetchone()
        conn.close()
        return data

class Prediction:
    @staticmethod
    def create(vehicle_id, prediction_type, predicted_value, confidence):
        """Create a new prediction"""
        conn = get_db_connection()
        cursor = conn.execute('''
            INSERT INTO predictions (vehicle_id, prediction_type, predicted_value, confidence)
            VALUES (?, ?, ?, ?)
        ''', (vehicle_id, prediction_type, predicted_value, confidence))
        prediction_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return prediction_id
    
    @staticmethod
    def get_by_vehicle(vehicle_id, limit=10):
        conn = get_db_connection()
        predictions = conn.execute('''
            SELECT * FROM predictions 
            WHERE vehicle_id = ? AND status = 'active'
            ORDER BY prediction_date DESC 
            LIMIT ?
        ''', (vehicle_id, limit)).fetchall()
        conn.close()
        return predictions
    
    @staticmethod
    def get_latest_by_type(vehicle_id, prediction_type):
        conn = get_db_connection()
        prediction = conn.execute('''
            SELECT * FROM predictions 
            WHERE vehicle_id = ? AND prediction_type = ? AND status = 'active'
            ORDER BY prediction_date DESC 
            LIMIT 1
        ''', (vehicle_id, prediction_type)).fetchone()
        conn.close()
        return prediction
    
    @staticmethod
    def get_all_recent(limit=50):
        conn = get_db_connection()
        predictions = conn.execute('''
            SELECT p.*, v.make, v.model, v.vin, u.username
            FROM predictions p
            JOIN vehicles v ON p.vehicle_id = v.id
            JOIN users u ON v.user_id = u.id
            WHERE p.status = 'active'
            ORDER BY p.prediction_date DESC
            LIMIT ?
        ''', (limit,)).fetchall()
        conn.close()
        return predictions
    
    def expire(self):
        """Mark prediction as expired"""
        conn = get_db_connection()
        conn.execute(
            'UPDATE predictions SET status = ? WHERE id = ?',
            ('expired', self.id)
        )
        conn.commit()
        conn.close()