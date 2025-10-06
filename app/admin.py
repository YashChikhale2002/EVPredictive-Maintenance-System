from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from functools import wraps
from datetime import datetime, timedelta
from collections import Counter
import sqlite3

from app.models import get_db_connection, Vehicle, MaintenanceRequest
from app.ml_models import MLPredictor
from app.utils import admin_required

admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    conn = get_db_connection()
    
    # Get statistics
    stats = {
        'total_users': conn.execute('SELECT COUNT(*) as count FROM users WHERE role = "user"').fetchone()['count'],
        'total_vehicles': conn.execute('SELECT COUNT(*) as count FROM vehicles').fetchone()['count'],
        'pending_maintenance': conn.execute('SELECT COUNT(*) as count FROM maintenance_requests WHERE status = "pending"').fetchone()['count'],
        'completed_maintenance': conn.execute('SELECT COUNT(*) as count FROM maintenance_requests WHERE status = "completed"').fetchone()['count']
    }
    
    # Get recent maintenance requests
    recent_requests = conn.execute('''
        SELECT mr.*, v.make, v.model, v.vin, u.username
        FROM maintenance_requests mr
        JOIN vehicles v ON mr.vehicle_id = v.id
        JOIN users u ON mr.user_id = u.id
        ORDER BY mr.created_at DESC
        LIMIT 5
    ''').fetchall()
    
    # Get recent users
    recent_users = conn.execute('''
        SELECT * FROM users WHERE role = "user"
        ORDER BY created_at DESC
        LIMIT 5
    ''').fetchall()
    
    conn.close()
    
    return render_template('admin/dashboard.html', 
                         stats=stats, 
                         recent_requests=recent_requests,
                         recent_users=recent_users)

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    conn = get_db_connection()
    users = conn.execute('''
        SELECT u.*, COUNT(v.id) as vehicle_count
        FROM users u
        LEFT JOIN vehicles v ON u.id = v.user_id
        WHERE u.role = "user"
        GROUP BY u.id
        ORDER BY u.created_at DESC
    ''').fetchall()
    conn.close()
    
    return render_template('admin/users.html', users=users)

@admin_bp.route('/vehicles')
@login_required
@admin_required
def vehicles():
    vehicles = Vehicle.get_all()
    
    # Calculate statistics for the template
    make_counts = Counter(vehicle['make'] for vehicle in vehicles if vehicle['make'])
    
    # Calculate age groups
    current_year = 2025
    age_groups = {'0-2 years': 0, '3-5 years': 0, '6-10 years': 0, '10+ years': 0}
    
    for vehicle in vehicles:
        if vehicle['year']:
            age = current_year - vehicle['year']
            if age <= 2:
                age_groups['0-2 years'] += 1
            elif age <= 5:
                age_groups['3-5 years'] += 1
            elif age <= 10:
                age_groups['6-10 years'] += 1
            else:
                age_groups['10+ years'] += 1
    
    return render_template('admin/vehicles.html', 
                         vehicles=vehicles,
                         make_counts=make_counts,
                         age_groups=age_groups)


@admin_bp.route('/maintenance')
@login_required
@admin_required
def maintenance():
    status_filter = request.args.get('status', 'all')
    
    conn = get_db_connection()
    
    if status_filter == 'all':
        requests = conn.execute('''
            SELECT mr.*, v.make, v.model, v.vin, u.username
            FROM maintenance_requests mr
            JOIN vehicles v ON mr.vehicle_id = v.id
            JOIN users u ON mr.user_id = u.id
            ORDER BY mr.created_at DESC
        ''').fetchall()
    else:
        requests = conn.execute('''
            SELECT mr.*, v.make, v.model, v.vin, u.username
            FROM maintenance_requests mr
            JOIN vehicles v ON mr.vehicle_id = v.id
            JOIN users u ON mr.user_id = u.id
            WHERE mr.status = ?
            ORDER BY mr.created_at DESC
        ''', (status_filter,)).fetchall()
    
    conn.close()
    
    # Calculate maintenance type distribution
    from collections import Counter
    maintenance_types = Counter(request['maintenance_type'] for request in requests if request['maintenance_type'])
    
    return render_template('admin/maintenance.html', 
                         requests=requests, 
                         status_filter=status_filter,
                         maintenance_types=maintenance_types)

@admin_bp.route('/approve_maintenance/<int:request_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def approve_maintenance(request_id):
    conn = get_db_connection()
    conn.execute('''
        UPDATE maintenance_requests 
        SET status = 'approved', approved_date = ?
        WHERE id = ?
    ''', (datetime.now().date(), request_id))
    conn.commit()
    conn.close()
    
    flash('Maintenance request approved successfully.', 'success')
    return redirect(url_for('admin.maintenance'))

@admin_bp.route('/complete_maintenance/<int:request_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def complete_maintenance(request_id):
    conn = get_db_connection()
    
    # Handle completion data
    actual_cost = request.form.get('actual_cost')
    completion_notes = request.form.get('completion_notes', '')
    
    conn.execute('''
        UPDATE maintenance_requests 
        SET status = 'completed', completed_date = ?, cost = ?, notes = ?
        WHERE id = ?
    ''', (datetime.now().date(), actual_cost, completion_notes, request_id))
    conn.commit()
    conn.close()
    
    flash('Maintenance request marked as completed.', 'success')
    return redirect(url_for('admin.maintenance'))

@admin_bp.route('/reject_maintenance/<int:request_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def reject_maintenance(request_id):
    conn = get_db_connection()
    conn.execute('''
        UPDATE maintenance_requests 
        SET status = 'rejected'
        WHERE id = ?
    ''', (request_id,))
    conn.commit()
    conn.close()
    
    flash('Maintenance request rejected.', 'warning')
    return redirect(url_for('admin.maintenance'))


@admin_bp.route('/predictions')
@login_required
@admin_required
def predictions():
    conn = get_db_connection()
    
    # Get vehicles with recent sensor data for predictions
    vehicles_with_data = conn.execute('''
        SELECT DISTINCT v.*, u.username, COUNT(sd.id) as sensor_count
        FROM vehicles v
        JOIN users u ON v.user_id = u.id
        LEFT JOIN sensor_data sd ON v.id = sd.vehicle_id
        GROUP BY v.id
        HAVING sensor_count > 0
        ORDER BY v.created_at DESC
    ''').fetchall()
    
    # Get recent predictions
    recent_predictions = conn.execute('''
        SELECT p.*, v.make, v.model, v.vin, u.username
        FROM predictions p
        JOIN vehicles v ON p.vehicle_id = v.id
        JOIN users u ON v.user_id = u.id
        ORDER BY p.prediction_date DESC
        LIMIT 10
    ''').fetchall()
    
    conn.close()
    
    return render_template('admin/predictions.html', 
                         vehicles=vehicles_with_data,
                         predictions=recent_predictions)

@admin_bp.route('/generate_prediction/<int:vehicle_id>')
@login_required
@admin_required
def generate_prediction(vehicle_id):
    try:
        predictor = MLPredictor()
        prediction_result = predictor.predict_vehicle_health(vehicle_id)
        
        if prediction_result:
            conn = get_db_connection()
            conn.execute('''
                INSERT INTO predictions (vehicle_id, prediction_type, predicted_value, confidence)
                VALUES (?, ?, ?, ?)
            ''', (vehicle_id, 'battery_health', prediction_result['battery_health'], prediction_result['confidence']))
            conn.commit()
            conn.close()
            
            flash(f'Prediction generated successfully. Battery health: {prediction_result["battery_health"]:.1f}%', 'success')
        else:
            flash('Unable to generate prediction. Insufficient sensor data.', 'warning')
            
    except Exception as e:
        flash(f'Error generating prediction: {str(e)}', 'error')
    
    return redirect(url_for('admin.predictions'))

@admin_bp.route('/user_details/<int:user_id>')
@login_required
@admin_required
def user_details(user_id):
    conn = get_db_connection()
    
    user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    if not user:
        flash('User not found.', 'error')
        return redirect(url_for('admin.users'))
    
    vehicles = conn.execute('SELECT * FROM vehicles WHERE user_id = ?', (user_id,)).fetchall()
    
    maintenance_requests = conn.execute('''
        SELECT mr.*, v.make, v.model, v.vin
        FROM maintenance_requests mr
        JOIN vehicles v ON mr.vehicle_id = v.id
        WHERE mr.user_id = ?
        ORDER BY mr.created_at DESC
    ''', (user_id,)).fetchall()
    
    conn.close()
    
    return render_template('admin/user_details.html', 
                         user=user, 
                         vehicles=vehicles,
                         maintenance_requests=maintenance_requests)

@admin_bp.route('/toggle_user_status/<int:user_id>')
@login_required
@admin_required
def toggle_user_status(user_id):
    conn = get_db_connection()
    
    user = conn.execute('SELECT is_active FROM users WHERE id = ?', (user_id,)).fetchone()
    if user:
        new_status = not bool(user['is_active'])
        conn.execute('UPDATE users SET is_active = ? WHERE id = ?', (new_status, user_id))
        conn.commit()
        
        status_text = 'activated' if new_status else 'deactivated'
        flash(f'User {status_text} successfully.', 'success')
    else:
        flash('User not found.', 'error')
    
    conn.close()
    return redirect(url_for('admin.users'))

@admin_bp.route('/delete_user/<int:user_id>')
@login_required
@admin_required
def delete_user(user_id):
    conn = get_db_connection()
    
    # Check if user exists and is not an admin
    user = conn.execute('SELECT role FROM users WHERE id = ?', (user_id,)).fetchone()
    if not user:
        flash('User not found.', 'error')
    elif user['role'] == 'admin':
        flash('Cannot delete admin users.', 'error')
    else:
        # Delete user and related data
        conn.execute('DELETE FROM maintenance_requests WHERE user_id = ?', (user_id,))
        conn.execute('DELETE FROM vehicles WHERE user_id = ?', (user_id,))
        conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()
        flash('User deleted successfully.', 'success')
    
    conn.close()
    return redirect(url_for('admin.users'))

@admin_bp.route('/simulate_sensor_data/<int:vehicle_id>')
@login_required
@admin_required
def simulate_sensor_data(vehicle_id):
    try:
        predictor = MLPredictor()
        predictor.simulate_sensor_data(vehicle_id, days=7)
        flash('Sensor data simulation completed for 7 days.', 'success')
    except Exception as e:
        flash(f'Error simulating sensor data: {str(e)}', 'error')
    
    return redirect(url_for('admin.predictions'))

@admin_bp.route('/batch_generate_predictions')
@login_required
@admin_required
def batch_generate_predictions():
    try:
        predictor = MLPredictor()
        predictions = predictor.batch_predict_all_vehicles()
        flash(f'Generated predictions for {len(predictions)} vehicles.', 'success')
    except Exception as e:
        flash(f'Error generating batch predictions: {str(e)}', 'error')
    
    return redirect(url_for('admin.predictions'))

@admin_bp.route('/api/dashboard_stats')
@login_required
@admin_required
def api_dashboard_stats():
    conn = get_db_connection()
    
    # Get maintenance requests by status for chart
    maintenance_stats = conn.execute('''
        SELECT status, COUNT(*) as count
        FROM maintenance_requests
        GROUP BY status
    ''').fetchall()
    
    # Get vehicles by make for chart
    vehicle_stats = conn.execute('''
        SELECT make, COUNT(*) as count
        FROM vehicles
        GROUP BY make
        ORDER BY count DESC
        LIMIT 5
    ''').fetchall()
    
    # Get monthly maintenance trends
    monthly_trends = conn.execute('''
        SELECT 
            strftime('%Y-%m', created_at) as month,
            COUNT(*) as count
        FROM maintenance_requests
        WHERE created_at >= datetime('now', '-6 months')
        GROUP BY strftime('%Y-%m', created_at)
        ORDER BY month
    ''').fetchall()
    
    conn.close()
    
    return jsonify({
        'maintenance_stats': [dict(row) for row in maintenance_stats],
        'vehicle_stats': [dict(row) for row in vehicle_stats],
        'monthly_trends': [dict(row) for row in monthly_trends]
    })
