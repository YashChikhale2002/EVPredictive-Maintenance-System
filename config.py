import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'ev-maintenance-secret-key-2024'
    DATABASE_URL = os.environ.get('DATABASE_URL') or 'sqlite:///ev_maintenance.db'
    WTF_CSRF_ENABLED = True
    PERMANENT_SESSION_LIFETIME = timedelta(hours=24)
    
    # ML Model Configuration
    ML_MODEL_PATH = 'ml_data/models/trained_model.pkl'
    DATASET_PATH = 'ml_data/datasets/sample_data.csv'
    
    # File Upload Configuration
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    UPLOAD_FOLDER = 'uploads'
    
    # Pagination
    USERS_PER_PAGE = 10
    VEHICLES_PER_PAGE = 10
    MAINTENANCE_PER_PAGE = 10