from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from datetime import datetime, date
import sqlite3

# Import models and utility functions
from app.models import (
    Vehicle, MaintenanceRequest, SensorData, Prediction, 
    safe_date_parse, safe_datetime_parse, get_db_connection
)
from app.ml_models import MLPredictor

user_bp = Blueprint('user', __name__)

@user_bp.route('/dashboard')
@login_required
def dashboard():
    conn = get_db_connection()
    
    # Get user's vehicles
    vehicles = conn.execute(
        'SELECT * FROM vehicles WHERE user_id = ? ORDER BY created_at DESC',
        (current_user.id,)
    ).fetchall()
    
    # Get user's maintenance requests
    maintenance_requests = conn.execute('''
        SELECT mr.*, v.make, v.model, v.vin
        FROM maintenance_requests mr
        JOIN vehicles v ON mr.vehicle_id = v.id
        WHERE mr.user_id = ?
        ORDER BY mr.created_at DESC
        LIMIT 5
    ''', (current_user.id,)).fetchall()
    
    # Get statistics
    stats = {
        'total_vehicles': len(vehicles),
        'pending_maintenance': conn.execute(
            'SELECT COUNT(*) as count FROM maintenance_requests WHERE user_id = ? AND status = "pending"',
            (current_user.id,)
        ).fetchone()['count'],
        'completed_maintenance': conn.execute(
            'SELECT COUNT(*) as count FROM maintenance_requests WHERE user_id = ? AND status = "completed"',
            (current_user.id,)
        ).fetchone()['count']
    }
    
    # Get recent predictions for user's vehicles
    recent_predictions = conn.execute('''
        SELECT p.*, v.make, v.model, v.vin
        FROM predictions p
        JOIN vehicles v ON p.vehicle_id = v.id
        WHERE v.user_id = ?
        ORDER BY p.prediction_date DESC
        LIMIT 3
    ''', (current_user.id,)).fetchall()
    
    conn.close()
    
    return render_template('user/dashboard.html', 
                         vehicles=vehicles, 
                         maintenance_requests=maintenance_requests,
                         stats=stats,
                         predictions=recent_predictions)

@user_bp.route('/add_vehicle', methods=['GET', 'POST'])
@login_required
def add_vehicle():
    if request.method == 'POST':
        make = request.form.get('make', '').strip()
        model = request.form.get('model', '').strip()
        year = request.form.get('year', type=int)
        vin = request.form.get('vin', '').strip().upper()
        battery_capacity = request.form.get('battery_capacity', type=float)
        motor_type = request.form.get('motor_type', '').strip()
        mileage = request.form.get('mileage', type=float, default=0)
        purchase_date = request.form.get('purchase_date')
        
        # Validation
        errors = []
        
        if not make or not model:
            errors.append('Make and model are required.')
        
        if not year or year < 1900 or year > datetime.now().year + 1:
            errors.append('Please enter a valid year.')
        
        if not vin or len(vin) != 17:
            errors.append('VIN must be exactly 17 characters.')
        
        if purchase_date:
            try:
                purchase_date = datetime.strptime(purchase_date, '%Y-%m-%d').date()
            except ValueError:
                errors.append('Invalid purchase date.')
        
        # Check if VIN already exists
        if not errors:
            conn = get_db_connection()
            existing_vin = conn.execute(
                'SELECT id FROM vehicles WHERE vin = ?', (vin,)
            ).fetchone()
            
            if existing_vin:
                errors.append('A vehicle with this VIN already exists.')
            
            conn.close()
        
        if errors:
            for error in errors:
                flash(error, 'error')
            return render_template('user/add_vehicle.html')
        
        # Add vehicle
        try:
            conn = get_db_connection()
            conn.execute('''
                INSERT INTO vehicles (user_id, make, model, year, vin, battery_capacity, 
                                    motor_type, mileage, purchase_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (current_user.id, make, model, year, vin, battery_capacity, 
                  motor_type, mileage, purchase_date))
            conn.commit()
            conn.close()
            
            flash('Vehicle added successfully!', 'success')
            return redirect(url_for('user.vehicles'))
            
        except sqlite3.Error as e:
            flash('Failed to add vehicle. Please try again.', 'error')
    
    return render_template('user/add_vehicle.html')

@user_bp.route('/vehicles')
@login_required
def vehicles():
    vehicles = Vehicle.get_by_user(current_user.id)
    return render_template('user/vehicles.html', vehicles=vehicles)

@user_bp.route('/vehicle_details/<int:vehicle_id>')
@login_required
def vehicle_details(vehicle_id):
    # Use the Vehicle model method that returns a proper Vehicle object
    vehicle = Vehicle.get_by_id(vehicle_id)
    
    if not vehicle or vehicle.user_id != current_user.id:
        flash('Vehicle not found.', 'error')
        return redirect(url_for('user.vehicles'))
    
    conn = get_db_connection()
    
    # Get maintenance history for this vehicle
    maintenance_data = conn.execute('''
        SELECT * FROM maintenance_requests 
        WHERE vehicle_id = ? 
        ORDER BY created_at DESC
    ''', (vehicle_id,)).fetchall()
    
    maintenance_history = []
    for request_data in maintenance_data:
        request_dict = dict(request_data)
        request_dict['requested_date'] = safe_date_parse(request_data['requested_date'])
        request_dict['approved_date'] = safe_date_parse(request_data['approved_date'])
        request_dict['completed_date'] = safe_date_parse(request_data['completed_date'])
        request_dict['created_at'] = safe_datetime_parse(request_data['created_at'])
        maintenance_history.append(request_dict)
    
    # Get recent sensor data
    sensor_data_raw = conn.execute('''
        SELECT * FROM sensor_data 
        WHERE vehicle_id = ? 
        ORDER BY timestamp DESC 
        LIMIT 10
    ''', (vehicle_id,)).fetchall()
    
    sensor_data = []
    for data in sensor_data_raw:
        data_dict = dict(data)
        data_dict['timestamp'] = safe_datetime_parse(data['timestamp'])
        sensor_data.append(data_dict)
    
    # Get predictions for this vehicle
    predictions_data = conn.execute('''
        SELECT * FROM predictions 
        WHERE vehicle_id = ? 
        ORDER BY prediction_date DESC
        LIMIT 5
    ''', (vehicle_id,)).fetchall()
    
    predictions = []
    for prediction_data in predictions_data:
        prediction_dict = dict(prediction_data)
        prediction_dict['prediction_date'] = safe_datetime_parse(prediction_data['prediction_date'])
        predictions.append(prediction_dict)
    
    conn.close()
    
    return render_template('user/vehicle_details.html', 
                         vehicle=vehicle,
                         maintenance_history=maintenance_history,
                         sensor_data=sensor_data,
                         predictions=predictions)

@user_bp.route('/schedule_maintenance', methods=['GET', 'POST'])
@login_required
def schedule_maintenance():
    if request.method == 'POST':
        vehicle_id = request.form.get('vehicle_id', type=int)
        maintenance_type = request.form.get('maintenance_type', '').strip()
        description = request.form.get('description', '').strip()
        priority = request.form.get('priority', 'medium')
        requested_date = request.form.get('requested_date')
        
        # Validation
        errors = []
        
        if not vehicle_id:
            errors.append('Please select a vehicle.')
        
        if not maintenance_type:
            errors.append('Maintenance type is required.')
        
        if not requested_date:
            errors.append('Requested date is required.')
        else:
            try:
                requested_date = datetime.strptime(requested_date, '%Y-%m-%d').date()
                if requested_date < date.today():
                    errors.append('Requested date cannot be in the past.')
            except ValueError:
                errors.append('Invalid requested date.')
        
        # Check if vehicle belongs to current user
        if vehicle_id and not errors:
            conn = get_db_connection()
            vehicle = conn.execute(
                'SELECT id FROM vehicles WHERE id = ? AND user_id = ?',
                (vehicle_id, current_user.id)
            ).fetchone()
            
            if not vehicle:
                errors.append('Selected vehicle not found.')
            
            conn.close()
        
        if errors:
            for error in errors:
                flash(error, 'error')
        else:
            # Create maintenance request
            try:
                conn = get_db_connection()
                conn.execute('''
                    INSERT INTO maintenance_requests (vehicle_id, user_id, maintenance_type, 
                                                    description, priority, requested_date)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (vehicle_id, current_user.id, maintenance_type, description, 
                      priority, requested_date))
                conn.commit()
                conn.close()
                
                flash('Maintenance request scheduled successfully!', 'success')
                return redirect(url_for('user.maintenance_history'))
                
            except sqlite3.Error as e:
                flash('Failed to schedule maintenance. Please try again.', 'error')
    
    # Get user's vehicles for the form
    vehicles = Vehicle.get_by_user(current_user.id)
    
    return render_template('user/schedule_maintenance.html', vehicles=vehicles)

@user_bp.route('/maintenance_history')
@login_required
def maintenance_history():
    conn = get_db_connection()
    requests_data = conn.execute('''
        SELECT mr.*, v.make, v.model, v.vin
        FROM maintenance_requests mr
        JOIN vehicles v ON mr.vehicle_id = v.id
        WHERE mr.user_id = ?
        ORDER BY mr.created_at DESC
    ''', (current_user.id,)).fetchall()
    
    # Convert to list with safe date parsing
    requests = []
    for request_data in requests_data:
        request_dict = dict(request_data)
        request_dict['requested_date'] = safe_date_parse(request_data['requested_date'])
        request_dict['approved_date'] = safe_date_parse(request_data['approved_date'])
        request_dict['completed_date'] = safe_date_parse(request_data['completed_date'])
        request_dict['created_at'] = safe_datetime_parse(request_data['created_at'])
        requests.append(request_dict)
    
    conn.close()
    return render_template('user/maintenance_history.html', requests=requests)

@user_bp.route('/cancel_maintenance/<int:request_id>')
@login_required
def cancel_maintenance(request_id):
    conn = get_db_connection()
    
    # Check if request belongs to current user and is still pending
    request_data = conn.execute(
        'SELECT status FROM maintenance_requests WHERE id = ? AND user_id = ?',
        (request_id, current_user.id)
    ).fetchone()
    
    if not request_data:
        flash('Maintenance request not found.', 'error')
    elif request_data['status'] != 'pending':
        flash('Only pending maintenance requests can be cancelled.', 'warning')
    else:
        conn.execute(
            'UPDATE maintenance_requests SET status = "cancelled" WHERE id = ?',
            (request_id,)
        )
        conn.commit()
        flash('Maintenance request cancelled successfully.', 'success')
    
    conn.close()
    return redirect(url_for('user.maintenance_history'))

@user_bp.route('/add_sensor_data/<int:vehicle_id>', methods=['POST'])
@login_required
def add_sensor_data(vehicle_id):
    # Check if vehicle belongs to current user
    conn = get_db_connection()
    vehicle = conn.execute(
        'SELECT id FROM vehicles WHERE id = ? AND user_id = ?',
        (vehicle_id, current_user.id)
    ).fetchone()
    
    if not vehicle:
        return jsonify({'error': 'Vehicle not found'}), 404
    
    try:
        data = request.get_json()
        
        SensorData.add_reading(
            vehicle_id=vehicle_id,
            battery_voltage=data.get('battery_voltage', 0),
            battery_current=data.get('battery_current', 0),
            battery_temp=data.get('battery_temperature', 0),
            motor_temp=data.get('motor_temperature', 0),
            motor_rpm=data.get('motor_rpm', 0),
            speed=data.get('speed', 0),
            odometer=data.get('odometer', 0),
            charging_status=data.get('charging_status', 'not_charging')
        )
        
        return jsonify({'message': 'Sensor data added successfully'}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@user_bp.route('/debug_sensor_data/<int:vehicle_id>')
@login_required
def debug_sensor_data(vehicle_id):
    """Debug route to see what sensor data exists"""
    try:
        conn = get_db_connection()
        
        # Check if sensor data exists
        sensor_data = conn.execute('''
            SELECT *
            FROM sensor_data 
            WHERE vehicle_id = ? 
            ORDER BY timestamp DESC 
            LIMIT 5
        ''', (vehicle_id,)).fetchall()
        
        print(f"\n=== DEBUG SENSOR DATA FOR VEHICLE {vehicle_id} ===")
        print(f"Number of sensor readings: {len(sensor_data)}")
        
        if sensor_data:
            print("Available columns:", list(sensor_data[0].keys()))
            print("Latest reading:")
            for key in sensor_data[0].keys():
                print(f"  {key}: {sensor_data[0][key]}")
        else:
            print("No sensor data found")
        
        # Check vehicle info
        vehicle = conn.execute('SELECT * FROM vehicles WHERE id = ?', (vehicle_id,)).fetchone()
        if vehicle:
            print(f"\nVehicle info:")
            print(f"  Make/Model: {vehicle['make']} {vehicle['model']}")
            print(f"  Mileage: {vehicle['mileage']}")
        
        conn.close()
        
        flash(f'Debug info printed to console. Sensor readings: {len(sensor_data)}', 'info')
        
    except Exception as e:
        print(f"Debug error: {e}")
        flash(f'Debug error: {str(e)}', 'error')
    
    return redirect(url_for('user.vehicle_details', vehicle_id=vehicle_id))

@user_bp.route('/generate_sensor_data/<int:vehicle_id>')
@login_required
def generate_sensor_data_route(vehicle_id):
    """Generate sample sensor data for testing"""
    try:
        # Check vehicle exists and user has access
        vehicle = Vehicle.get_by_id(vehicle_id)
        if not vehicle:
            flash('Vehicle not found.', 'error')
            return redirect(url_for('user.vehicles'))
        
        if current_user.role != 'admin' and vehicle.user_id != current_user.id:
            flash('Access denied.', 'error')
            return redirect(url_for('user.vehicles'))
        
        # Generate sensor data
        predictor = MLPredictor()
        predictor.simulate_sensor_data(vehicle_id, days=7)
        
        flash('Generated 7 days of sensor data for testing', 'success')
        
    except Exception as e:
        print(f"Error generating sensor data: {e}")
        flash(f'Error generating sensor data: {str(e)}', 'error')
    
    return redirect(url_for('user.vehicle_details', vehicle_id=vehicle_id))

@user_bp.route('/generate_vehicle_prediction/<int:vehicle_id>')
@login_required
def generate_vehicle_prediction(vehicle_id):
    try:
        # Check if vehicle belongs to current user (unless admin)
        vehicle = Vehicle.get_by_id(vehicle_id)
        if not vehicle:
            flash('Vehicle not found.', 'error')
            return redirect(url_for('user.vehicles'))
        
        if current_user.role != 'admin' and vehicle.user_id != current_user.id:
            flash('Access denied.', 'error')
            return redirect(url_for('user.vehicles'))
        
        print(f"\n=== GENERATING PREDICTION FOR VEHICLE {vehicle_id} ===")
        
        # Generate prediction
        predictor = MLPredictor()
        prediction_result = predictor.predict_vehicle_health(vehicle_id)
        
        if prediction_result:
            print(f"Prediction successful: {prediction_result}")
            
            # Store predictions in database
            Prediction.create(
                vehicle_id=vehicle_id,
                prediction_type='battery_health',
                predicted_value=prediction_result['battery_health'],
                confidence=prediction_result['confidence']
            )
            
            Prediction.create(
                vehicle_id=vehicle_id,
                prediction_type='failure_probability', 
                predicted_value=prediction_result['failure_probability'],
                confidence=prediction_result['confidence']
            )
            
            flash(f'Health prediction generated! Battery Health: {prediction_result["battery_health"]:.1f}%, Failure Risk: {prediction_result["failure_probability"]:.1f}%', 'success')
        else:
            print("Prediction failed - no result returned")
            flash('Could not generate prediction. Check the console for debugging information.', 'error')
    
    except Exception as e:
        print(f"Error generating prediction: {e}")
        import traceback
        traceback.print_exc()
        flash(f'Error generating prediction: {str(e)}', 'error')
    
    return redirect(url_for('user.vehicle_details', vehicle_id=vehicle_id))