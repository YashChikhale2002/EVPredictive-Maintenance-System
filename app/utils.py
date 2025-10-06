from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user

def admin_required(f):
    """Decorator to require admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        
        if current_user.role != 'admin':
            flash('Admin access required.', 'error')
            abort(403)
        
        return f(*args, **kwargs)
    return decorated_function

def format_date(date_obj):
    """Format date for display"""
    if date_obj:
        return date_obj.strftime('%Y-%m-%d')
    return 'N/A'

def format_datetime(datetime_obj):
    """Format datetime for display"""
    if datetime_obj:
        return datetime_obj.strftime('%Y-%m-%d %H:%M')
    return 'N/A'

def get_status_badge_class(status):
    """Get CSS class for status badges"""
    status_classes = {
        'pending': 'bg-yellow-100 text-yellow-800',
        'approved': 'bg-blue-100 text-blue-800',
        'completed': 'bg-green-100 text-green-800',
        'rejected': 'bg-red-100 text-red-800',
        'cancelled': 'bg-gray-100 text-gray-800'
    }
    return status_classes.get(status, 'bg-gray-100 text-gray-800')

def get_priority_badge_class(priority):
    """Get CSS class for priority badges"""
    priority_classes = {
        'low': 'bg-green-100 text-green-800',
        'medium': 'bg-yellow-100 text-yellow-800',
        'high': 'bg-red-100 text-red-800'
    }
    return priority_classes.get(priority, 'bg-gray-100 text-gray-800')

def calculate_vehicle_age(purchase_date):
    """Calculate vehicle age in years"""
    if not purchase_date:
        return 'Unknown'
    
    from datetime import date
    today = date.today()
    age = today.year - purchase_date.year
    
    if today.month < purchase_date.month or (today.month == purchase_date.month and today.day < purchase_date.day):
        age -= 1
    
    return f"{age} years" if age > 0 else "Less than 1 year"

def format_currency(amount):
    """Format currency for display"""
    if amount is None:
        return 'N/A'
    return f"${amount:,.2f}"

def truncate_text(text, length=50):
    """Truncate text to specified length"""
    if not text:
        return ''
    
    if len(text) <= length:
        return text
    
    return text[:length-3] + '...'

def get_health_status_class(health_percentage):
    """Get CSS class based on health percentage"""
    if health_percentage >= 80:
        return 'text-green-600'
    elif health_percentage >= 60:
        return 'text-yellow-600'
    else:
        return 'text-red-600'

def generate_vin():
    """Generate a random VIN for testing purposes"""
    import random
    import string
    
    # VIN format: 1HGBH41JXMN109186 (17 characters)
    chars = string.ascii_uppercase + string.digits
    # Exclude I, O, Q to match real VIN standards
    chars = chars.replace('I', '').replace('O', '').replace('Q', '')
    
    return ''.join(random.choice(chars) for _ in range(17))