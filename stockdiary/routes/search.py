from flask import render_template, Blueprint, redirect, url_for, flash, request
from flask_login import login_required, current_user
from stockdiary.services.yfinanceapi import YahooFinanceAPI
import yfinance as yf
from datetime import datetime, timedelta

search_bp = Blueprint('search', __name__)
@search_bp.route("/search", methods=['GET', 'POST'])
@login_required
def search():
    """
    Search page route for looking up stocks
    """
    results = None
    query = None
    error_message = None
    success_message = None
    
    # Handle both POST (from search page form) and GET (from navbar)
    if request.method == 'POST':
        query = request.form.get('query', '').strip().upper()
    else:  # GET request from navbar
        query = request.args.get('query', '').strip().upper()
    
    if query:
        try:
            # Use your existing API service to validate and get stock info
            service = YahooFinanceAPI()
            validation_result = service.validate_symbol(query)
            
            if validation_result and validation_result.success:
                # Get the ticker object for detailed info
                ticker = yf.Ticker(query)
                info = ticker.info
                
                # Get historical data for performance metrics
                hist_1d = ticker.history(period="1d")
                hist_5d = ticker.history(period="5d")
                hist_1mo = ticker.history(period="1mo")
                hist_3mo = ticker.history(period="3mo")
                hist_1y = ticker.history(period="1y")
                hist_ytd = ticker.history(period="ytd")
                
                # Calculate performance percentages
                current_price = service.get_latest_closing_price(query)
                
                def calc_performance(hist_data):
                    if not hist_data.empty and len(hist_data) > 0:
                        start_price = hist_data['Close'].iloc[0]
                        end_price = hist_data['Close'].iloc[-1]
                        return round(((end_price - start_price) / start_price) * 100, 2)
                    return None
                
                # Get key stats from info
                market_cap = info.get('marketCap', 0)
                pe_ratio = info.get('trailingPE', None)
                dividend_yield = info.get('dividendYield', None)
                fifty_two_week_high = info.get('fiftyTwoWeekHigh', None)
                fifty_two_week_low = info.get('fiftyTwoWeekLow', None)
                volume = info.get('volume', 0)
                avg_volume = info.get('averageVolume', 0)
                
                results = {
                    'symbol': validation_result.symbol,
                    'name': validation_result.name,
                    'currency': validation_result.currency,
                    'current_price': current_price,
                    'found': True,
                    
                    # Performance metrics
                    'performance': {
                        '1d': calc_performance(hist_1d),
                        '5d': calc_performance(hist_5d),
                        '1mo': calc_performance(hist_1mo),
                        '3mo': calc_performance(hist_3mo),
                        '1y': calc_performance(hist_1y),
                        'ytd': calc_performance(hist_ytd)
                    },
                    
                    # Key statistics
                    'stats': {
                        'market_cap': market_cap,
                        'pe_ratio': pe_ratio,
                        'dividend_yield': dividend_yield * 100 if dividend_yield else None,
                        '52w_high': fifty_two_week_high,
                        '52w_low': fifty_two_week_low,
                        'volume': volume,
                        'avg_volume': avg_volume
                    },
                    
                    # Historical data for chart (last year)
                    'historical_data': {
                        'dates': [date.strftime('%Y-%m-%d') for date in hist_1y.index],
                        'prices': [round(price, 2) for price in hist_1y['Close'].tolist()]
                    }
                }
                
                # flash(f'Stock {validation_result.symbol} found successfully!', 'success')
                # NEW: Set success message directly
                success_message = f'Stock {validation_result.symbol} found successfully!'
            else:
                error_message = validation_result.error_message if validation_result else f'Stock symbol "{query}" not found'
 # Set error message directly
                success_message = None
                results = {
                    'found': False,
                    'error': error_message
                }
                
        except Exception as e:
            error_message = f'Error searching for stock: {str(e)}'
# Set error message directly
            success_message = error_message
            results = {
                'found': False,
                'error': error_message
            }
    
    return render_template(
        "search.html", 
        user=current_user, 
        results=results, 
        query=query,
        success_message=success_message,  # NEW: Pass to template
        message_category='danger' if error_message else 'success'  
    )