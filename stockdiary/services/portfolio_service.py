# services/portfolio_service.py
from stockdiary.services.yfinanceapi import YahooFinanceAPI
from stockdiary.models.portfolio import Portfolio
from stockdiary.models.db import get_db_connection
import traceback
from datetime import datetime, timedelta
from stockdiary import cache



class PortfolioService:
    """
    Service class for portfolio operations. 
    Calculates portfolio performance metrics such as total invested, current value, gain/loss, etc.
    """
    def __init__(self):
        self.yf_service = YahooFinanceAPI()
    
    def get_enhanced_portfolio(self, user_id):
        """
        Get portfolio with current prices and performance metrics.
        """

        portfolio_items = Portfolio.get_by_user_id(user_id)
        enhanced_portfolio = []
        total_current_value = 0
        total_invested = 0
        
        for item in portfolio_items:
            symbol = item['symbol']
            quantity = item['quantity']
            avg_price = item['avg_price']
            total_invested_item = item['total_invested']
            
            current_price = self.yf_service.get_latest_closing_price(symbol)
            
            # Calculate performance metrics
            if current_price:
                # CONVERT EVERYTHING TO FLOAT FOR CONSISTENT MATH
                current_value = round(float(quantity) * current_price, 2)
                total_gain_loss = round(current_value - float(total_invested_item), 2)
                gain_loss_percentage = round((total_gain_loss / float(total_invested_item)) * 100, 2) if float(total_invested_item) > 0 else 0
            else:
                current_price = 0
                current_value = 0
                total_gain_loss = 0
                gain_loss_percentage = 0
            
            total_current_value += current_value
            total_invested += float(total_invested_item)  # Convert to float here too
            
            enhanced_item = {
                # ** adds all key-value pairs from item to enhanced_item, then the rest also included in enhanced_item
                **item,
                'current_price': current_price,
                'current_value': current_value,
                'total_gain_loss': total_gain_loss,
                'gain_loss_percentage': gain_loss_percentage,
                'price_updated': current_price > 0
            }
            enhanced_portfolio.append(enhanced_item)
        
        #Total Gain/Loss
        #Current Value − Total Invested
        #$4316.55 − $2395.00 = $1921.55
        # Calculate overall portfolio metrics
        total_gain_loss = round(total_current_value - total_invested, 2)


        #Return %
        #(Gain ÷ Total Invested) × 100
        #$1921.55 ÷ $2395.00 ≈ 0.8023 → 80.23%
        total_gain_loss_percentage = round((total_gain_loss / total_invested) * 100, 2) if total_invested > 0 else 0
        
        return {
            'portfolio_items': enhanced_portfolio,
            'total_invested': total_invested,
            'total_current_value': total_current_value,
            'total_gain_loss': total_gain_loss,
            'total_gain_loss_percentage': total_gain_loss_percentage,
            'total_stocks': len(enhanced_portfolio)
        }
    
    def get_enhanced_portfolio_with_conversion(self, user_id):
        """
        Get portfolio with USD to CAD conversion for accurate totals.
        """
        # Get the base portfolio data
        portfolio_data = self.get_enhanced_portfolio(user_id)
        
        # Get exchange rate with caching
        exchange_rate = cache.get('usd_cad_exchange_rate')
        if not exchange_rate:
            try:
                exchange_rate = self.yf_service.get_exchange_rate('USD', 'CAD')
                # Cache for 24 hours (86400 seconds)
                cache.set('usd_cad_exchange_rate', exchange_rate, timeout=86400)
            except Exception as e:
                print(f"Exchange rate API error: {e}")
                exchange_rate = 1.35  # Safe fallback rate
        
        # detect if stock is usd or cad
        for item in portfolio_data['portfolio_items']:

            
            if item['currency'] == 'USD':
                # Convert USD values to CAD
                item['current_price_cad'] = round(item['current_price'] * exchange_rate, 2)
                item['current_value_cad'] = round(item['current_value'] * exchange_rate, 2)
                item['total_invested_cad'] = round(float(item['total_invested']) * exchange_rate, 2)
                item['exchange_rate'] = exchange_rate
                
                # Calculate gains/losses in CAD
                item['total_gain_loss_cad'] = round(item['current_value_cad'] - item['total_invested_cad'], 2)
                if item['total_invested_cad'] > 0:
                    item['gain_loss_percentage_cad'] = round((item['total_gain_loss_cad'] / item['total_invested_cad']) * 100, 2)
                else:
                    item['gain_loss_percentage_cad'] = 0
            else:
                # For CAD stocks, values remain the same
                item['current_price_cad'] = item['current_price']
                item['current_value_cad'] = item['current_value']
                item['total_invested_cad'] = float(item['total_invested'])
                item['exchange_rate'] = 1.0
                item['total_gain_loss_cad'] = item['total_gain_loss']
                item['gain_loss_percentage_cad'] = item['gain_loss_percentage']
        
        # Update totals with CAD conversions
        portfolio_data['total_current_value_cad'] = sum(
            item['current_value_cad'] for item in portfolio_data['portfolio_items']
        )
        portfolio_data['total_invested_cad'] = sum(
            item['total_invested_cad'] for item in portfolio_data['portfolio_items']
        )
        portfolio_data['total_gain_loss_cad'] = round(
            portfolio_data['total_current_value_cad'] - portfolio_data['total_invested_cad'], 2
        )
        
        if portfolio_data['total_invested_cad'] > 0:
            portfolio_data['total_gain_loss_percentage_cad'] = round(
                (portfolio_data['total_gain_loss_cad'] / portfolio_data['total_invested_cad']) * 100, 2
            )
        else:
            portfolio_data['total_gain_loss_percentage_cad'] = 0
        
        portfolio_data['exchange_rate'] = exchange_rate
        
        return portfolio_data
    
    @staticmethod
    def portfolio_performance_timeline(user_id):
        """
        SAFE timeline using only purchase history - no API calls!
        Shows cumulative investment growth over time.
        """
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        
        try:
            # Get all buy entries in date order - using your actual column names
            cursor.execute("""
                SELECT entry_date, symbol, amount, quantity, currency
                FROM entries 
                WHERE user_id = %s AND entry_type = 'buy'
                ORDER BY entry_date ASC
            """, (user_id,))
            
            entries = cursor.fetchall()
            if not entries:
                return []
            
            # Calculate running portfolio value
            timeline = []
            running_value = 0
            stocks_owned = set()  # Track unique stocks
            
            for entry in entries:
                # Update running total
                running_value += float(entry['amount'])
                
                # Track unique stocks
                stock = entry['symbol']
                stocks_owned.add(stock)
                
                timeline.append({
                    'date': entry['entry_date'].strftime('%Y-%m-%d'),
                    'portfolio_value': round(running_value, 2),
                    'investment_amount': float(entry['amount']),
                    'stock': stock,
                    'quantity': entry['quantity'],
                    'currency': entry['currency'],
                    'total_stocks': len(stocks_owned)
                })
            
            return timeline
            
        except Exception as e:
            print(traceback.format_exc())
            print(f"Error: {e}")
            return []
        finally:
            cursor.close()
            db.close()


    
    def get_historical_portfolio_timeline(self, user_id, days=365):
        """
        Get portfolio value over time using historical prices
        Only makes 1 API call total for all stocks!
        """
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        
        try:
            # Get user's stocks and their purchase history
            cursor.execute("""
                SELECT symbol, entry_date, quantity, price, amount
                FROM entries 
                WHERE user_id = %s AND entry_type = 'buy'
                ORDER BY entry_date ASC
            """, (user_id,))
            
            entries = cursor.fetchall()
            if not entries:
                return []
            
            # Get unique stocks
            stocks = list(set(entry['symbol'] for entry in entries))
            
            # SINGLE API CALL for all stocks!
            historical_data = self.yf_service.get_batch_historical_data(stocks, days=days)
            
            # Calculate portfolio value for each day
            timeline = []
            current_holdings = {}  # {symbol: total_quantity}
            
            # Get all unique dates from historical data
            all_dates = set()
            for symbol_data in historical_data.values():
                for day in symbol_data:
                    all_dates.add(day['date'])
            
            sorted_dates = sorted(list(all_dates))
            
            for date in sorted_dates:
                daily_value = 0
                daily_holdings = {}
                
                # Update holdings with purchases up to this date
                for entry in entries:
                    entry_date_str = entry['entry_date'].strftime('%Y-%m-%d')
                    if entry_date_str <= date:
                        symbol = entry['symbol']
                        current_holdings[symbol] = current_holdings.get(symbol, 0) + entry['quantity']
                
                # Calculate value for this date
                total_invested_to_date = 0
                for symbol, quantity in current_holdings.items():
                    daily_holdings[symbol] = quantity
                    
                    if symbol in historical_data and historical_data[symbol]:
                        # Find price for this date
                        price_data = next((day for day in historical_data[symbol] if day['date'] == date), None)
                        if price_data:
                            daily_value += quantity * price_data['close']
                
                # Also track total invested up to this date
                for entry in entries:
                    entry_date_str = entry['entry_date'].strftime('%Y-%m-%d')
                    if entry_date_str <= date:
                        total_invested_to_date += float(entry['amount'])
                
                if daily_value > 0:
                    timeline.append({
                        'date': date,
                        'portfolio_value': round(daily_value, 2),
                        'total_invested': round(total_invested_to_date, 2),
                        'holdings': daily_holdings.copy(),
                        'gain_loss': round(daily_value - total_invested_to_date, 2),
                        'gain_loss_percentage': round(((daily_value - total_invested_to_date) / total_invested_to_date) * 100, 2) if total_invested_to_date > 0 else 0
                    })
            
            return timeline
            
        except Exception as e:
            print(f"Error generating historical timeline: {e}")
            return []
        finally:
            cursor.close()
            db.close()

    def get_simple_daily_timeline(self, user_id, days=365):
        """
        Show portfolio VALUE over specified days, including ALL holdings
        """
        print(f"DEBUG: Timeline method called with days={days}")
        
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        
        try:
            # Get ALL buy entries (no date restriction)
            cursor.execute("""
                SELECT symbol, quantity, amount, entry_date
                FROM entries 
                WHERE user_id = %s AND entry_type = 'buy'
                ORDER BY entry_date ASC
            """, (user_id,))
            
            entries = cursor.fetchall()
            if not entries:
                return {'dates': [], 'values': [], 'invested': []}
            
            # Use the provided days parameter
            end_date = datetime.now().date()
            start_date = end_date - timedelta(days=days)
            
            print(f"🔴 DEBUG: Date range: {start_date} to {end_date} ({days} days)")
            
            # Get unique symbols from ALL entries
            symbols = list(set([e['symbol'] for e in entries]))
            
            # Fetch historical prices for the EXACT time range needed
            historical_data = self.yf_service.get_batch_historical_data(symbols, days=days)
            
            # Build daily timeline - ONLY for the requested days
            current_date = start_date
            timeline_dates = []
            timeline_values = []
            timeline_invested = []
            
            # Track cumulative holdings
            holdings = {}
            total_invested = 0
            
            # Pre-load all holdings that existed before our timeline start
            for entry in entries:
                if entry['entry_date'] <= start_date:
                    symbol = entry['symbol']
                    holdings[symbol] = holdings.get(symbol, 0) + entry['quantity']
                    total_invested += float(entry['amount'])
            
            # Generate exactly the requested number of days
            for i in range(days + 1):  # +1 to include both start and end
                if current_date > end_date:
                    break
                    
                date_str = current_date.strftime('%Y-%m-%d')
                
                # Add any NEW entries from this date
                daily_entries = [e for e in entries if e['entry_date'] == current_date]
                for entry in daily_entries:
                    symbol = entry['symbol']
                    holdings[symbol] = holdings.get(symbol, 0) + entry['quantity']
                    total_invested += float(entry['amount'])
                
                # Calculate portfolio value for this date
                portfolio_value = 0
                for symbol, quantity in holdings.items():
                    price = self._get_price_for_date(historical_data.get(symbol, []), date_str)
                    if price:
                        portfolio_value += quantity * price
                
                timeline_dates.append(date_str)
                timeline_values.append(round(portfolio_value, 2))
                timeline_invested.append(round(total_invested, 2))
                
                current_date += timedelta(days=1)
            
            print(f"🔴 DEBUG: Generated {len(timeline_dates)} data points")
            print(f"🔴 DEBUG: First date: {timeline_dates[0]}, Last date: {timeline_dates[-1]}")
            
            return {
                'dates': timeline_dates,
                'values': timeline_values,
                'invested': timeline_invested
            }
            
        except Exception as e:
            print(f"❌ Timeline error: {e}")
            print(traceback.format_exc())
            return {'dates': [], 'values': [], 'invested': []}
        finally:
            cursor.close()
            db.close()


    def _get_price_for_date(self, historical_prices, target_date):
        """
        Get the closing price for a specific date, or the closest previous date.
        """
        if not historical_prices:
            return None
        
        # Find exact match or closest previous date
        for price_data in reversed(historical_prices):
            if price_data['date'] <= target_date:
                return price_data['close']
        
        return None