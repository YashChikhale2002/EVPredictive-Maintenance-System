import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, mean_squared_error
import joblib
import os
from datetime import datetime, timedelta

from app.models import get_db_connection


class MLPredictor:
    def __init__(self):
        self.model_path = 'ml_data/models/'
        self.battery_model = None
        self.failure_model = None
        self.scaler = None
        self.feature_names = ['battery_voltage', 'battery_current', 'battery_temperature', 
                             'motor_temperature', 'motor_rpm', 'speed', 'odometer']
        self.load_or_train_models()
    
    def load_or_train_models(self):
        """Load existing models or train new ones"""
        try:
            # Try to load existing models
            if (os.path.exists(os.path.join(self.model_path, 'battery_health_model.pkl')) and
                os.path.exists(os.path.join(self.model_path, 'failure_prediction_model.pkl')) and
                os.path.exists(os.path.join(self.model_path, 'scaler.pkl'))):
                
                self.battery_model = joblib.load(os.path.join(self.model_path, 'battery_health_model.pkl'))
                self.failure_model = joblib.load(os.path.join(self.model_path, 'failure_prediction_model.pkl'))
                self.scaler = joblib.load(os.path.join(self.model_path, 'scaler.pkl'))
                print("Existing ML models loaded successfully")
            else:
                raise FileNotFoundError("Models not found, need to train")
        except Exception as e:
            # Train new models if loading fails
            print(f"Training new ML models... ({e})")
            self.train_models()
    
    def prepare_training_data(self):
        """Generate synthetic training data"""
        print("Generating synthetic training data...")
        
        np.random.seed(42)
        n_samples = 2000
        
        # Generate realistic EV sensor data
        data = {
            'battery_voltage': np.random.normal(400, 25, n_samples),          # 350-450V
            'battery_current': np.random.normal(60, 20, n_samples),           # 20-100A  
            'battery_temperature': np.random.normal(28, 8, n_samples),        # 15-40°C
            'motor_temperature': np.random.normal(65, 18, n_samples),         # 30-90°C
            'motor_rpm': np.random.normal(3200, 800, n_samples),              # 1000-5000 RPM
            'speed': np.random.gamma(2, 20, n_samples),                       # 0-120 mph (realistic distribution)
            'odometer': np.random.uniform(1000, 150000, n_samples),           # 1k-150k miles
        }
        
        # Ensure realistic ranges
        data['battery_voltage'] = np.clip(data['battery_voltage'], 320, 480)
        data['battery_current'] = np.clip(data['battery_current'], 0, 120)
        data['battery_temperature'] = np.clip(data['battery_temperature'], 5, 50)
        data['motor_temperature'] = np.clip(data['motor_temperature'], 20, 100)
        data['motor_rpm'] = np.clip(data['motor_rpm'], 0, 8000)
        data['speed'] = np.clip(data['speed'], 0, 150)
        
        df = pd.DataFrame(data)
        
        # Calculate battery health based on realistic factors
        age_factor = (df['odometer'] / 100000) * 20  # 0-30% degradation based on mileage
        temp_stress = np.where(df['battery_temperature'] > 35, 
                              (df['battery_temperature'] - 35) * 2, 0)  # Heat stress
        usage_stress = (df['battery_current'] / 100) * 5  # High current stress
        
        df['battery_health'] = 100 - age_factor - temp_stress - usage_stress + np.random.normal(0, 3, n_samples)
        df['battery_health'] = np.clip(df['battery_health'], 30, 100)
        
        # Failure probability based on multiple factors
        df['failure'] = ((df['battery_health'] < 60) | 
                        (df['battery_temperature'] > 40) |
                        (df['motor_temperature'] > 85) |
                        (df['odometer'] > 120000)).astype(int)
        
        print(f"Generated {len(df)} training samples")
        print(f"   Battery health range: {df['battery_health'].min():.1f}% - {df['battery_health'].max():.1f}%")
        print(f"   Failure rate: {df['failure'].mean()*100:.1f}%")
        
        return df
    
    def train_models(self):
        """Train ML models for battery health and failure prediction"""
        
        # Create models directory
        os.makedirs(self.model_path, exist_ok=True)
        
        # Prepare training data
        df = self.prepare_training_data()
        
        # Features and targets
        X = df[self.feature_names].copy()
        
        # Scale features
        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)
        
        print("Training battery health model...")
        # Train battery health model (regression)
        y_battery = df['battery_health']
        X_train, X_test, y_train, y_test = train_test_split(X_scaled, y_battery, test_size=0.2, random_state=42)
        
        self.battery_model = RandomForestRegressor(n_estimators=150, random_state=42, max_depth=15)
        self.battery_model.fit(X_train, y_train)
        
        # Evaluate battery model
        battery_predictions = self.battery_model.predict(X_test)
        battery_mse = mean_squared_error(y_test, battery_predictions)
        battery_r2 = self.battery_model.score(X_test, y_test)
        print(f"   Battery Health Model - MSE: {battery_mse:.2f}, R²: {battery_r2:.3f}")
        
        print("Training failure prediction model...")
        # Train failure prediction model (classification)
        y_failure = df['failure']
        X_train, X_test, y_train, y_test = train_test_split(X_scaled, y_failure, test_size=0.2, random_state=42)
        
        self.failure_model = RandomForestClassifier(n_estimators=150, random_state=42, max_depth=15)
        self.failure_model.fit(X_train, y_train)
        
        # Evaluate failure model
        failure_predictions = self.failure_model.predict(X_test)
        failure_accuracy = accuracy_score(y_test, failure_predictions)
        print(f"   Failure Prediction Model - Accuracy: {failure_accuracy:.3f}")
        
        # Save models
        joblib.dump(self.battery_model, os.path.join(self.model_path, 'battery_health_model.pkl'))
        joblib.dump(self.failure_model, os.path.join(self.model_path, 'failure_prediction_model.pkl'))
        joblib.dump(self.scaler, os.path.join(self.model_path, 'scaler.pkl'))
        
        print("Models trained and saved successfully!")
    
    def predict_vehicle_health(self, vehicle_id):
        """Predict health metrics for a specific vehicle"""
        
        print(f"\nGenerating prediction for vehicle {vehicle_id}...")
        
        conn = get_db_connection()
        
        # Get recent sensor data
        sensor_data = conn.execute('''
            SELECT *
            FROM sensor_data 
            WHERE vehicle_id = ? 
            ORDER BY timestamp DESC 
            LIMIT 20
        ''', (vehicle_id,)).fetchall()
        
        # If no sensor data, generate some
        if not sensor_data:
            print("No sensor data found, generating sample data...")
            self.generate_realistic_sensor_data(vehicle_id, conn)
            
            # Try again after generating data
            sensor_data = conn.execute('''
                SELECT *
                FROM sensor_data 
                WHERE vehicle_id = ? 
                ORDER BY timestamp DESC 
                LIMIT 20
            ''', (vehicle_id,)).fetchall()
        
        if not sensor_data:
            print("Could not generate sensor data")
            conn.close()
            return None
            
        print(f"Found {len(sensor_data)} sensor readings")
        
        # Get vehicle info for defaults
        vehicle_info = conn.execute('SELECT * FROM vehicles WHERE id = ?', (vehicle_id,)).fetchone()
        conn.close()
        
        # Convert sensor data to usable format
        latest_reading = dict(sensor_data[0])
        print(f"Available sensor columns: {list(latest_reading.keys())}")
        
        # Build feature vector with safe defaults
        features = self.extract_features_safely(latest_reading, vehicle_info)
        print(f"Extracted features: {features}")
        
        try:
            # Make prediction
            feature_array = np.array([features]).reshape(1, -1)
            X_scaled = self.scaler.transform(feature_array)
            
            # Predict battery health
            battery_health = float(self.battery_model.predict(X_scaled)[0])
            battery_health = max(20, min(100, battery_health))
            
            # Predict failure probability
            failure_prob = float(self.failure_model.predict_proba(X_scaled)[0][1])
            
            # Calculate confidence
            confidence = min(95, 70 + (len(sensor_data) / 10) * 5)
            
            result = {
                'battery_health': battery_health,
                'failure_probability': failure_prob * 100,
                'confidence': confidence,
                'recommendation': self.get_recommendation(battery_health, failure_prob)
            }
            
            print(f"Prediction successful: {result}")
            return result
            
        except Exception as e:
            print(f"Prediction failed: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def extract_features_safely(self, sensor_reading, vehicle_info):
        """Extract features with safe fallbacks"""
        
        # Column mapping - handle different possible column names
        column_mappings = {
            'battery_voltage': ['battery_voltage', 'voltage', 'batt_voltage'],
            'battery_current': ['battery_current', 'current', 'batt_current'],
            'battery_temperature': ['battery_temperature', 'battery_temp', 'batt_temp', 'batt_temperature'],
            'motor_temperature': ['motor_temperature', 'motor_temp'],
            'motor_rpm': ['motor_rpm', 'rpm'],
            'speed': ['speed', 'velocity'],
            'odometer': ['odometer', 'mileage', 'miles']
        }
        
        # Default values for each feature
        defaults = {
            'battery_voltage': 400.0,
            'battery_current': 50.0,
            'battery_temperature': 25.0,
            'motor_temperature': 60.0,
            'motor_rpm': 2500.0,
            'speed': 0.0,
            'odometer': float(vehicle_info['mileage'] if vehicle_info and vehicle_info['mileage'] else 25000)
        }
        
        features = []
        
        for feature_name in self.feature_names:
            value = None
            
            # Try to find the value using column mappings
            for possible_column in column_mappings[feature_name]:
                if possible_column in sensor_reading and sensor_reading[possible_column] is not None:
                    try:
                        value = float(sensor_reading[possible_column])
                        break
                    except (ValueError, TypeError):
                        continue
            
            # Use default if no value found
            if value is None:
                value = defaults[feature_name]
                print(f"Using default for {feature_name}: {value}")
            
            features.append(value)
        
        return features
    
    def generate_realistic_sensor_data(self, vehicle_id, conn):
        """Generate realistic sensor data for a specific vehicle"""
        
        print(f"Generating realistic sensor data for vehicle {vehicle_id}...")
        
        # Get vehicle info for realistic data generation
        vehicle = conn.execute('SELECT * FROM vehicles WHERE id = ?', (vehicle_id,)).fetchone()
        
        # Tesla Model 3 specific parameters (adjust based on vehicle)
        if vehicle:
            base_voltage = 380 if 'tesla' in vehicle['make'].lower() else 400
            base_current = 70 if 'tesla' in vehicle['make'].lower() else 50
        else:
            base_voltage = 400
            base_current = 50
        
        # Generate 48 readings (last 2 days, hourly)
        base_time = datetime.now() - timedelta(hours=48)
        
        for i in range(48):
            timestamp = base_time + timedelta(hours=i)
            
            # Generate realistic readings with some variation
            battery_voltage = base_voltage + np.random.normal(0, 15)
            battery_current = max(0, base_current + np.random.normal(0, 20))
            battery_temperature = 25 + np.random.normal(0, 8)  # 15-35°C typical
            motor_temperature = 60 + np.random.normal(0, 15)   # 40-80°C typical
            motor_rpm = max(0, 2500 + np.random.normal(0, 800))
            speed = max(0, np.random.gamma(2, 15))  # Realistic speed distribution
            odometer = (vehicle['mileage'] if vehicle and vehicle['mileage'] else 25000) + i * 0.5
            
            charging_status = np.random.choice(['not_charging', 'charging', 'fast_charging'], 
                                             p=[0.8, 0.15, 0.05])
            
            conn.execute('''
                INSERT INTO sensor_data 
                (vehicle_id, battery_voltage, battery_current, battery_temperature,
                 motor_temperature, motor_rpm, speed, odometer, charging_status, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (vehicle_id, battery_voltage, battery_current, battery_temperature,
                  motor_temperature, motor_rpm, speed, odometer, charging_status, timestamp))
        
        conn.commit()
        print(f"Generated 48 realistic sensor readings")
    
    def get_recommendation(self, battery_health, failure_prob):
        """Generate maintenance recommendations"""
        
        if battery_health < 60 or failure_prob > 0.4:
            return "Immediate maintenance required - High risk detected"
        elif battery_health < 75 or failure_prob > 0.25:
            return "Schedule maintenance within 2 weeks"
        elif battery_health < 85 or failure_prob > 0.15:
            return "Schedule maintenance within 1 month"
        else:
            return "Vehicle in good condition - Continue regular monitoring"
    
    def batch_predict_all_vehicles(self):
        """Generate predictions for all vehicles with sensor data"""
        
        print("Starting batch prediction for all vehicles...")
        
        conn = get_db_connection()
        
        # Get all vehicles that have sensor data
        vehicles_with_data = conn.execute('''
            SELECT DISTINCT v.id, v.make, v.model, v.vin, u.username
            FROM vehicles v
            JOIN users u ON v.user_id = u.id
            LEFT JOIN sensor_data sd ON v.id = sd.vehicle_id
            GROUP BY v.id
            HAVING COUNT(sd.id) > 0
        ''').fetchall()
        
        conn.close()
        
        if not vehicles_with_data:
            print("No vehicles with sensor data found")
            return []
        
        print(f"Found {len(vehicles_with_data)} vehicles with sensor data")
        
        predictions = []
        successful_predictions = 0
        
        for vehicle in vehicles_with_data:
            try:
                print(f"Generating prediction for {vehicle['make']} {vehicle['model']} (ID: {vehicle['id']})")
                
                # Generate prediction for this vehicle
                prediction_result = self.predict_vehicle_health(vehicle['id'])
                
                if prediction_result:
                    # Store prediction in database
                    conn = get_db_connection()
                    conn.execute('''
                        INSERT INTO predictions (vehicle_id, prediction_type, predicted_value, confidence)
                        VALUES (?, ?, ?, ?)
                    ''', (vehicle['id'], 'battery_health', 
                          prediction_result['battery_health'], 
                          prediction_result['confidence']))
                    conn.commit()
                    conn.close()
                    
                    predictions.append({
                        'vehicle_id': vehicle['id'],
                        'vehicle': f"{vehicle['make']} {vehicle['model']}",
                        'owner': vehicle['username'],
                        'battery_health': prediction_result['battery_health'],
                        'confidence': prediction_result['confidence'],
                        'recommendation': prediction_result['recommendation']
                    })
                    
                    successful_predictions += 1
                    print(f"✓ Prediction successful: {prediction_result['battery_health']:.1f}% health")
                else:
                    print(f"✗ Failed to generate prediction for vehicle {vehicle['id']}")
                    
            except Exception as e:
                print(f"✗ Error predicting for vehicle {vehicle['id']}: {e}")
                continue
        
        print(f"\nBatch prediction complete: {successful_predictions}/{len(vehicles_with_data)} successful")
        return predictions
    
    def simulate_sensor_data(self, vehicle_id, days=7):
        """Public method to generate sensor data for testing"""
        conn = get_db_connection()
        self.generate_realistic_sensor_data(vehicle_id, conn)
        conn.close()
        print(f"Generated {days} days of sensor data for vehicle {vehicle_id}")


def get_maintenance_recommendations(vehicle_id):
    """Get AI-powered maintenance recommendations"""
    
    predictor = MLPredictor()
    prediction = predictor.predict_vehicle_health(vehicle_id)
    
    if not prediction:
        return ["Unable to analyze - no sensor data available"]
    
    recommendations = []
    
    battery_health = prediction['battery_health']
    failure_prob = prediction['failure_probability']
    
    # Battery-specific recommendations
    if battery_health < 50:
        recommendations.append("Battery replacement strongly recommended")
    elif battery_health < 70:
        recommendations.append("Battery health check required soon")
    elif battery_health < 85:
        recommendations.append("Monitor battery performance closely")
    
    # Failure probability recommendations
    if failure_prob > 50:
        recommendations.append("High failure risk - immediate inspection needed")
    elif failure_prob > 30:
        recommendations.append("Elevated failure risk - schedule maintenance")
    elif failure_prob > 15:
        recommendations.append("Monitor vehicle closely for issues")
    
    if not recommendations:
        recommendations.append("Vehicle appears to be in excellent condition")
    
    return recommendations
