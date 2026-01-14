from flask import render_template, Blueprint, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from stockdiary.services.portfolio_service import PortfolioService
from stockdiary.models.entries import Entry
from decimal import Decimal
from stockdiary import cache
from time import time



main_bp = Blueprint('main', __name__)   

def make_json_serializable(obj):
    """Convert non-serializable types to serializable ones"""
    if isinstance(obj, Decimal):
        return float(obj)
    elif isinstance(obj, bool):
        return obj  # bools are actually fine, but we'll convert the dict
    elif isinstance(obj, dict):
        return {k: make_json_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [make_json_serializable(item) for item in obj]
    return obj



#Main route for the home page
@main_bp.route("/")
def home():
    return render_template("home.html")

# Terms and Conditions route
@main_bp.route("/terms")
def terms():
    """
    Route to terms page
    """
    return render_template("terms.html")


#Route for dashboard
@main_bp.route("/dashboard")
@login_required  # This decorator protects the route
def dashboard():
    """
    Main user dashboard page
    """

    
    #  FIX: Safety check - ensure user is verified
    if not current_user.is_verified:
        flash("Please verify your email address before accessing the dashboard.", 'warning')
        return redirect(url_for('auth.login'))
    
    #get api service
    portfolio_service = PortfolioService()

    #Used for current holdings and displays stats on dashboard - WITH CONVERSION
    portfolio_data = portfolio_service.get_enhanced_portfolio_with_conversion(current_user.id)

    # Get the selected time range from query parameters
    time_range = request.args.get('range', '1Y')  # Default to 1 year
    
    # Map time ranges to days
    range_days = {
        '1W': 7,
        '1M': 30,
        '3M': 90,
        '6M': 180,
        '1Y': 365,
        'ALL': 365 * 5  # 5 years max for "ALL"
    }

    days = range_days.get(time_range, 365)  # Default to 1 year if invalid


    # Get simple daily timeline (like a brokerage chart)
    timeline_data = portfolio_service.get_simple_daily_timeline(current_user.id, days)

    # Get recent entries for activity feed
    recent_entries = Entry.get_by_user_id(current_user.id)[:5]  # Last 5 entries

    # Convert portfolio data for JSON serialization
    portfolio_for_json = []
    for item in portfolio_data['portfolio_items']:
        portfolio_for_json.append({
            'stock': item['symbol'],
            'current_price': float(item['current_price']) if item['current_price'] else 0,
            'quantity': item['quantity'],
            'current_value': float(item['current_value']) if item['current_value'] else 0,
        })

    # current_user is automatically available from Flask-Login
    return render_template("dashboard.html",
                            user=current_user,
                            portfolio=portfolio_data['portfolio_items'],
                            portfolio_json=portfolio_for_json,
                            total_invested=portfolio_data['total_invested_cad'],  # Use CAD values
                            total_current_value=portfolio_data['total_current_value_cad'],  # Use CAD values
                            total_gain_loss=portfolio_data['total_gain_loss_cad'],  # Use CAD values
                            total_gain_loss_percentage=portfolio_data['total_gain_loss_percentage_cad'],  # Use CAD values
                            total_stocks=portfolio_data['total_stocks'],
                            recent_entries=recent_entries,
                            timeline_data=timeline_data,
                            selected_range=time_range)



# # Add this to your main.py temporarily
# @main_bp.route('/test-cache-only')
# def test_cache_only():
#     from stockdiary import cache
    
#     # Test if cache works without touching your main app
#     cache.set('simple_test', 'Cache is working!', timeout=60)
#     result = cache.get('simple_test')
    
#     return f"""
#     <h3>Cache Test (Safe)</h3>
#     Cache set: ✅<br>
#     Cache get: {result}<br>
#     <br>
#     <strong>If this shows "Cache is working!", your cache is set up correctly without breaking anything.</strong>
#     """




# @main_bp.route('/cache-status')
# def cache_status():
#     from stockdiary import cache
#     import os
    
#     # Test basic cache functionality
#     cache.set('test_key', 'Hello from cache!', timeout=60)
#     test_value = cache.get('test_key')
    
#     # Get cache info
#     cache_type = current_app.config.get('CACHE_TYPE')
#     cache_dir = current_app.config.get('CACHE_DIR')
    
#     # Check if cache directory exists (for FileSystemCache)
#     dir_exists = os.path.exists(cache_dir) if cache_dir else False
#     dir_files = len(os.listdir(cache_dir)) if dir_exists and os.path.exists(cache_dir) else 0
    
#     return f"""
#     <h3>✅ Cache Status - Working!</h3>
#     Cache Type: {cache_type}<br>
#     Cache Directory: {cache_dir}<br>
#     Directory Exists: {dir_exists}<br>
#     Cache Files: {dir_files}<br>
#     Test Result: {test_value}<br>
#     Environment: {'Production' if os.environ.get('PYTHONANYWHERE_DOMAIN') else 'Local'}<br>
#     <br>
#     <strong>Your cache is properly configured! 🎉</strong>
    