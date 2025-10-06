from flask import Flask, render_template, redirect, url_for, flash, request, jsonify
from flask_login import LoginManager, login_required, current_user, logout_user
from werkzeug.security import generate_password_hash
import sqlite3
import os
from datetime import datetime, date

from config import Config
from app.models import init_db, User, get_user_by_id
from app.auth import auth_bp
from app.admin import admin_bp
from app.user import user_bp
from app.ml_models import MLPredictor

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

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Initialize Login Manager
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'warning'
    
    @login_manager.user_loader
    def load_user(user_id):
        try:
            return User.get(int(user_id))
        except (TypeError, ValueError):
            return None
    
    # Template filters for safe date handling
    @app.template_filter('safe_strftime')
    def safe_strftime_filter(date_obj, format='%Y-%m-%d'):
        """Safely format date objects, handling strings and None values"""
        if not date_obj:
            return 'N/A'
        
        # If it's already a string, return as is (assuming it's already formatted)
        if isinstance(date_obj, str):
            try:
                # Try to parse and reformat
                parsed_date = safe_date_parse(date_obj)
                if parsed_date:
                    return parsed_date.strftime(format)
                return date_obj  # Return original if parsing fails
            except:
                return date_obj
        
        # If it's a date or datetime object
        if isinstance(date_obj, (date, datetime)):
            try:
                return date_obj.strftime(format)
            except:
                return str(date_obj)
        
        return str(date_obj)
    
    @app.template_filter('safe_datetime')
    def safe_datetime_filter(datetime_obj, format='%Y-%m-%d %H:%M'):
        """Safely format datetime objects"""
        if not datetime_obj:
            return 'N/A'
        
        if isinstance(datetime_obj, str):
            try:
                parsed_datetime = safe_datetime_parse(datetime_obj)
                if parsed_datetime:
                    return parsed_datetime.strftime(format)
                return datetime_obj
            except:
                return datetime_obj
        
        if isinstance(datetime_obj, (date, datetime)):
            try:
                return datetime_obj.strftime(format)
            except:
                return str(datetime_obj)
        
        return str(datetime_obj)
    
    @app.template_filter('format_date')
    def format_date_filter(date_obj):
        """Format date in a user-friendly way"""
        return safe_strftime_filter(date_obj, '%B %d, %Y')
    
    @app.template_filter('format_short_date')
    def format_short_date_filter(date_obj):
        """Format date in short format"""
        return safe_strftime_filter(date_obj, '%m/%d/%Y')
    
    @app.template_filter('average')
    def average_filter(values):
        """Calculate average of a list of numbers"""
        if not values:
            return 0
        
        # Filter out None values and convert to numbers
        numeric_values = []
        for value in values:
            try:
                if value is not None:
                    numeric_values.append(float(value))
            except (ValueError, TypeError):
                continue
        
        if not numeric_values:
            return 0
        
        return sum(numeric_values) / len(numeric_values)
    
    # Initialize database
    init_db()
    
    # Register blueprints
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(user_bp, url_prefix='/user')
    
    @app.route('/')
    def index():
        if current_user.is_authenticated:
            if current_user.role == 'admin':
                return redirect(url_for('admin.dashboard'))
            else:
                return redirect(url_for('user.dashboard'))
        return render_template('index.html')
    
    @app.route('/logout')
    @login_required
    def logout():
        logout_user()
        flash('You have been logged out successfully.', 'success')
        return redirect(url_for('index'))
    
    @app.errorhandler(404)
    def not_found(error):
        return render_template('404.html'), 404
    
    @app.errorhandler(403)
    def forbidden(error):
        return render_template('403.html'), 403
    
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)