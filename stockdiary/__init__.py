from flask import Flask
from flask_login import LoginManager, current_user
import os
from flask_caching import Cache
from datetime import timedelta

"""This creates the Flask application with a secret key, login manager, and blueprints for authentication, main, entries, and settings."""

# Initialize extensions
login_manager = LoginManager()
cache = Cache() 




# Create the Flask application
# @param config_name: The name of the configuration to use, defaults to None
def create_app(config_name=None):
    app = Flask(__name__)
    
    # Load configurations
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'fallback-secret-key')
        # Session security (won't break anything)
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=1)
    
    # Only force HTTPS cookies in production
    if os.environ.get('FLASK_ENV') == 'production' or os.environ.get('PYTHONANYWHERE_DOMAIN'):
        app.config['SESSION_COOKIE_SECURE'] = True
    

 # CACHE CONFIGURATION FOR BOTH LOCAL AND PRODUCTION
    if os.environ.get('PYTHONANYWHERE_DOMAIN'):
        # Production on PythonAnywhere
        app.config['CACHE_TYPE'] = 'FileSystemCache'
        app.config['CACHE_DIR'] = '/home/stockdiaryapp/capstone-project-ajamores/stockdiary/cache'
        app.config['CACHE_DEFAULT_TIMEOUT'] = 300
        app.config['CACHE_THRESHOLD'] = 500
        print(" Configured FileSystemCache for production")
    else:
        # Local development
        app.config['CACHE_TYPE'] = 'FileSystemCache'
        app.config['CACHE_DIR'] = './instance/cache'
        app.config['CACHE_DEFAULT_TIMEOUT'] = 300
        app.config['CACHE_THRESHOLD'] = 500
        print(" Configured FileSystemCache for local development")

    # ✅ Initialize extensions with app
    login_manager.init_app(app)
    cache.init_app(app)  # ← Cache initialization
    
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'

  
    # Import models to register the user_loader
    from stockdiary.models.users import load_user
    login_manager.user_loader(load_user)


    # Register blueprints
    # Blueprints are used to separate the application into different modules
    # avoid circular imports and improve code organization
    from stockdiary.routes.auth import auth_bp
    from stockdiary.routes.main import main_bp
    from stockdiary.routes.entries import entries_bp
    from stockdiary.routes.settings import settings_bp
    from stockdiary.routes.portfolio_analysis import portfolio_bp
    from stockdiary.routes.search import search_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(entries_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(portfolio_bp)
    app.register_blueprint(search_bp)

    @app.after_request
    def add_security_headers(response):
        """Basic security headers that won't break styles"""
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        
        # Remove server header
        response.headers.pop('Server', None)
        
        # Your existing caching logic
        if current_user.is_authenticated:
            response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            response.headers['Pragma'] = 'no-cache'
            response.headers['Expires'] = '0'
        
        return response

    return app

