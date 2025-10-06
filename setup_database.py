import sqlite3
import os
from werkzeug.security import generate_password_hash
from datetime import datetime, date
import pandas as pd
import numpy as np

def create_database():
    """Initialize the SQLite database with all required tables"""
    
    # Database file path
    db_path = 'ev_maintenance.db'
    
    # Remove existing database if it exists
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
            print(f"✅ Removed existing database: {db_path}")
        except PermissionError:
            print(f"❌ Error: Cannot remove existing database. Please close any applications using the database and try again.")
            return False
    
    try:
        # Create database connection
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("🗄️  Creating database tables...")
        
        # Enable foreign key constraints
        cursor.execute('PRAGMA foreign_keys = ON')
        
        # Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username VARCHAR(80) UNIQUE NOT NULL,
                email VARCHAR(120) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                role VARCHAR(20) DEFAULT 'user' CHECK (role IN ('user', 'admin')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN DEFAULT 1
            )
        ''')
        print("✅ Created users table")
        
        # Vehicles table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                make VARCHAR(50) NOT NULL,
                model VARCHAR(50) NOT NULL,
                year INTEGER NOT NULL,
                vin VARCHAR(17) UNIQUE NOT NULL,
                battery_capacity REAL,
                motor_type VARCHAR(50),
                mileage REAL DEFAULT 0,
                purchase_date DATE,
                last_service_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        ''')
        print("✅ Created vehicles table")
        
        # Maintenance requests table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS maintenance_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                maintenance_type VARCHAR(50) NOT NULL,
                description TEXT,
                priority VARCHAR(20) DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high')),
                status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'completed', 'rejected', 'cancelled')),
                requested_date DATE NOT NULL,
                approved_date DATE,
                completed_date DATE,
                cost REAL,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (vehicle_id) REFERENCES vehicles (id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        ''')
        print("✅ Created maintenance_requests table")
        
        # Vehicle sensors data table (for ML predictions)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sensor_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id INTEGER NOT NULL,
                battery_voltage REAL,
                battery_current REAL,
                battery_temperature REAL,
                motor_temperature REAL,
                motor_rpm REAL,
                speed REAL,
                odometer REAL,
                charging_status VARCHAR(20) DEFAULT 'not_charging' CHECK (charging_status IN ('not_charging', 'charging', 'fast_charging')),
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (vehicle_id) REFERENCES vehicles (id) ON DELETE CASCADE
            )
        ''')
        print("✅ Created sensor_data table")
        
        # Predictions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id INTEGER NOT NULL,
                prediction_type VARCHAR(50) NOT NULL,
                predicted_value REAL,
                confidence REAL,
                prediction_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'expired')),
                FOREIGN KEY (vehicle_id) REFERENCES vehicles (id) ON DELETE CASCADE
            )
        ''')
        print("✅ Created predictions table")
        
        # Create indexes for better performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_vehicles_user_id ON vehicles(user_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_vehicles_vin ON vehicles(vin)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_maintenance_vehicle_id ON maintenance_requests(vehicle_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_maintenance_user_id ON maintenance_requests(user_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_maintenance_status ON maintenance_requests(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_sensor_vehicle_id ON sensor_data(vehicle_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_sensor_timestamp ON sensor_data(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_predictions_vehicle_id ON predictions(vehicle_id)')
        print("✅ Created database indexes")
        
        # Create admin user
        admin_password = generate_password_hash('admin123')
        cursor.execute('''
            INSERT INTO users (username, email, password_hash, role)
            VALUES (?, ?, ?, ?)
        ''', ('admin', 'admin@evmaintenance.com', admin_password, 'admin'))
        admin_id = cursor.lastrowid
        print("✅ Created admin user")
        
        # Create test user
        user_password = generate_password_hash('user123')
        cursor.execute('''
            INSERT INTO users (username, email, password_hash, role)
            VALUES (?, ?, ?, ?)
        ''', ('testuser', 'user@test.com', user_password, 'user'))
        user_id = cursor.lastrowid
        print("✅ Created test user")
        
        # Add sample vehicles for test user
        sample_vehicles = [
            (user_id, 'Tesla', 'Model 3', 2022, '1HGBH41JXMN109186', 75.0, 'AC Induction', 25000, '2022-01-15'),
            (user_id, 'Nissan', 'Leaf', 2021, '2HGBH41JXMN109187', 62.0, 'Permanent Magnet', 18500, '2021-06-20'),
            (admin_id, 'BMW', 'i4', 2023, '3HGBH41JXMN109188', 83.9, 'Permanent Magnet', 12000, '2023-03-10')
        ]
        
        for vehicle_data in sample_vehicles:
            cursor.execute('''
                INSERT INTO vehicles (user_id, make, model, year, vin, battery_capacity, motor_type, mileage, purchase_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', vehicle_data)
        print("✅ Added sample vehicles")
        
        # Add sample maintenance requests
        sample_maintenance = [
            (1, user_id, 'Battery Check', 'Regular battery health inspection', 'medium', 'pending', date.today()),
            (2, user_id, 'Tire Rotation', 'Rotate tires for even wear', 'low', 'completed', date(2024, 12, 15)),
            (1, user_id, 'Software Update', 'Update vehicle firmware', 'high', 'approved', date.today())
        ]
        
        for maintenance_data in sample_maintenance:
            cursor.execute('''
                INSERT INTO maintenance_requests (vehicle_id, user_id, maintenance_type, description, priority, status, requested_date)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', maintenance_data)
        print("✅ Added sample maintenance requests")
        
        # Commit all changes
        conn.commit()
        conn.close()
        
        print(f"\n🎉 Database '{db_path}' created successfully!")
        return True
        
    except sqlite3.Error as e:
        print(f"❌ Database error: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

def create_sample_ml_data():
    """Create sample sensor data for ML model training"""
    
    try:
        # Create ml_data directories
        os.makedirs('ml_data/models', exist_ok=True)
        os.makedirs('ml_data/datasets', exist_ok=True)
        print("✅ Created ML data directories")
        
        # Generate sample sensor data for ML training
        np.random.seed(42)
        n_samples = 1000
        
        print("🤖 Generating sample ML training data...")
        
        data = {
            'battery_voltage': np.random.normal(400, 20, n_samples),
            'battery_current': np.random.normal(50, 10, n_samples),
            'battery_temperature': np.random.normal(25, 5, n_samples),
            'motor_temperature': np.random.normal(60, 15, n_samples),
            'motor_rpm': np.random.normal(3000, 500, n_samples),
            'speed': np.random.normal(50, 20, n_samples),
            'odometer': np.random.uniform(0, 100000, n_samples),
            'failure': np.random.choice([0, 1], n_samples, p=[0.9, 0.1])  # 10% failure rate
        }
        
        df = pd.DataFrame(data)
        
        # Ensure no negative values for certain fields
        df['battery_voltage'] = np.clip(df['battery_voltage'], 300, 500)
        df['battery_current'] = np.clip(df['battery_current'], 0, 100)
        df['speed'] = np.clip(df['speed'], 0, 120)
        df['motor_rpm'] = np.clip(df['motor_rpm'], 0, 8000)
        
        # Save to CSV
        df.to_csv('ml_data/datasets/sample_data.csv', index=False)
        print("✅ Generated sample ML training data")
        
        # Add some real sensor data to the database for demo
        conn = sqlite3.connect('ev_maintenance.db')
        cursor = conn.cursor()
        
        # Add sensor data for the sample vehicles
        print("📡 Adding sample sensor data to database...")
        
        for vehicle_id in [1, 2, 3]:  # For each sample vehicle
            for i in range(10):  # 10 sensor readings per vehicle
                timestamp = datetime.now().replace(hour=i*2, minute=i*5)
                
                # Generate realistic sensor readings
                battery_voltage = np.random.normal(400, 10)
                battery_current = np.random.normal(50, 15)
                battery_temp = np.random.normal(25, 8)
                motor_temp = np.random.normal(60, 20)
                motor_rpm = np.random.normal(3000, 800)
                speed = max(0, np.random.normal(45, 25))
                odometer = 50000 + (i * 100)
                charging_status = np.random.choice(['not_charging', 'charging', 'fast_charging'], p=[0.7, 0.2, 0.1])
                
                cursor.execute('''
                    INSERT INTO sensor_data 
                    (vehicle_id, battery_voltage, battery_current, battery_temperature,
                     motor_temperature, motor_rpm, speed, odometer, charging_status, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (vehicle_id, battery_voltage, battery_current, battery_temp,
                      motor_temp, motor_rpm, speed, odometer, charging_status, timestamp))
        
        conn.commit()
        conn.close()
        print("✅ Added sample sensor data to database")
        
        return True
        
    except Exception as e:
        print(f"❌ Error creating ML data: {e}")
        return False

def verify_database():
    """Verify that all tables were created correctly"""
    
    try:
        conn = sqlite3.connect('ev_maintenance.db')
        cursor = conn.cursor()
        
        print("\n🔍 Verifying database structure...")
        
        # Get list of tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        expected_tables = ['users', 'vehicles', 'maintenance_requests', 'sensor_data', 'predictions']
        
        print("📋 Tables found:")
        for table in tables:
            table_name = table[0]
            print(f"   ✅ {table_name}")
            
            # Count records in each table
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"      📊 {count} records")
        
        # Verify all expected tables exist
        existing_tables = [table[0] for table in tables]
        missing_tables = [table for table in expected_tables if table not in existing_tables]
        
        if missing_tables:
            print(f"❌ Missing tables: {missing_tables}")
            return False
        
        print("✅ All required tables found")
        
        # Test basic queries
        cursor.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM vehicles")
        vehicle_count = cursor.fetchone()[0]
        
        print(f"👥 Users: {user_count}")
        print(f"🚗 Vehicles: {vehicle_count}")
        
        conn.close()
        return True
        
    except sqlite3.Error as e:
        print(f"❌ Database verification error: {e}")
        return False

def main():
    """Main setup function"""
    print("🚀 EV Predictive Maintenance System - Database Setup")
    print("=" * 60)
    
    # Step 1: Create database and tables
    if not create_database():
        print("❌ Database creation failed!")
        return False
    
    # Step 2: Create ML sample data
    if not create_sample_ml_data():
        print("❌ ML data creation failed!")
        return False
    
    # Step 3: Verify everything was created correctly
    if not verify_database():
        print("❌ Database verification failed!")
        return False
    
    print("\n" + "=" * 60)
    print("🎉 DATABASE SETUP COMPLETED SUCCESSFULLY!")
    print("=" * 60)
    print("\n📋 Default Login Credentials:")
    print("   👑 Admin: admin@evmaintenance.com / admin123")
    print("   👤 User:  user@test.com / user123")
    print("\n🚀 Next Steps:")
    print("   1. Run: python app.py")
    print("   2. Open: http://localhost:5000")
    print("   3. Login with the credentials above")
    print("\n✨ Sample data included:")
    print("   • 2 user accounts (1 admin, 1 regular user)")
    print("   • 3 sample vehicles")
    print("   • Sample maintenance requests")
    print("   • Sample sensor data for ML")
    print("   • ML training dataset")
    
    return True

if __name__ == '__main__':
    try:
        success = main()
        if not success:
            print("\n❌ Setup failed. Please check the errors above and try again.")
            exit(1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Setup interrupted by user")
        exit(1)
    except Exception as e:
        print(f"\n\n❌ Unexpected error during setup: {e}")
        exit(1)