from flask import render_template, Blueprint, redirect, url_for, flash, request
from flask_login import login_required, current_user
from stockdiary.services.portfolio_service import PortfolioService
from stockdiary.models.entries import Entry
from decimal import Decimal

portfolio_bp = Blueprint('portfolio', __name__)

def make_json_serializable(obj):
    """Convert non-serializable types to serializable ones"""
    if isinstance(obj, Decimal):
        return float(obj)
    elif isinstance(obj, bool):
        return obj
    elif isinstance(obj, dict):
        return {k: make_json_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [make_json_serializable(item) for item in obj]
    return obj

@portfolio_bp.route("/portfolio_analysis")
@login_required
def portfolio_analysis():
    """
    Breaks down portfolio into various graphs....
    TODO: move business logic into model
    """
    print("LOADING PORTFOLIO ANALYSIS...")
    try:
        # Get portfolio service
        portfolio_service = PortfolioService()
        
        # Get enhanced portfolio data WITH PROPER CURRENCY CONVERSION
        portfolio_data = portfolio_service.get_enhanced_portfolio_with_conversion(current_user.id)
        
        # Get timeline data for charts
        timeline_data = portfolio_service.get_simple_daily_timeline(current_user.id, days=90)
        
        # Prepare data for pie chart (asset allocation) - USING CAD VALUES
        allocation_data = []
        if portfolio_data['portfolio_items']:
            for item in portfolio_data['portfolio_items']:
                allocation_data.append({
                    'symbol': item['symbol'],
                    'value': float(item['current_value_cad']),  # Use CAD value
                    'percentage': (float(item['current_value_cad']) / portfolio_data['total_current_value_cad'] * 100) 
                                  if portfolio_data['total_current_value_cad'] > 0 else 0
                })
        
        # Prepare data for performance bar chart - USING CAD VALUES
        performance_data = []
        if portfolio_data['portfolio_items']:
            for item in portfolio_data['portfolio_items']:
                performance_data.append({
                    'symbol': item['symbol'],
                    'gain_loss_pct': float(item['gain_loss_percentage_cad']),  # Use CAD percentage
                    'gain_loss_amount': float(item['total_gain_loss_cad'])     # Use CAD amount
                })
        
        # Convert portfolio items for JSON serialization - USE CAD VALUES FOR DISPLAY
        portfolio_items_json = []
        if portfolio_data['portfolio_items']:
            for item in portfolio_data['portfolio_items']:
                portfolio_items_json.append({
                    'symbol': item['symbol'],
                    'quantity': int(item['quantity']),
                    'avg_price': float(item.get('avg_price_cad', item['avg_price'])),  # Use CAD price if available
                    'current_price': float(item.get('current_price_cad', item['current_price'])),  # Use CAD price
                    'total_invested': float(item.get('total_invested_cad', item['total_invested'])),  # Use CAD invested
                    'current_value': float(item.get('current_value_cad', item['current_value'])),  # Use CAD value
                    'total_gain_loss': float(item.get('total_gain_loss_cad', item['total_gain_loss'])),  # Use CAD gain/loss
                    'gain_loss_percentage': float(item.get('gain_loss_percentage_cad', item['gain_loss_percentage']))  # Use CAD percentage
                })
        
        # Pass all the data to the template - USING CAD TOTALS FOR DISPLAY
        return render_template(
            "portfolio_analysis.html", 
            user=current_user,
            portfolio_data={
                'portfolio_items': portfolio_data['portfolio_items'],
                'total_invested': portfolio_data['total_invested_cad'],  # Use CAD total
                'total_current_value': portfolio_data['total_current_value_cad'],  # Use CAD total
                'total_gain_loss': portfolio_data['total_gain_loss_cad'],  # Use CAD total
                'total_gain_loss_percentage': portfolio_data['total_gain_loss_percentage_cad']  # Use CAD total
            },
            timeline_data=timeline_data,
            allocation_data=allocation_data,
            performance_data=performance_data,
            portfolio_items_json=portfolio_items_json
        )
    
    except Exception as e:
        print(f"Error loading portfolio analysis: {e}")
        # Log the error properly in production
        import traceback
        traceback.print_exc()
        
        # Show user-friendly error page
        flash('Unable to load portfolio data. Please try again later.', 'error')
        
        # Return empty portfolio state
        return render_template(
            "portfolio_analysis.html", 
            user=current_user,
            portfolio_data={
                'portfolio_items': [],
                'total_invested': 0,
                'total_current_value': 0,
                'total_gain_loss': 0,
                'total_gain_loss_percentage': 0
            },
            timeline_data=[],
            allocation_data=[],
            performance_data=[],
            portfolio_items_json=[]
        )