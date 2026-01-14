import time
from datetime import datetime, timedelta
import logging
from dotenv import load_dotenv
import yfinance as yf
from stockdiary.models.db import get_db_connection
from dataclasses import dataclass
import traceback
from markupsafe import escape

from stockdiary import cache 

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
load_dotenv()



@dataclass
class StockValidationResult:
    success: bool
    symbol: str = None
    currency: str = None
    name: str = None
    error_message: str = None


class YahooFinanceAPI:
    """
    Simplified business logic using yfinance.
    Fetches current prices and financial data,
    and calculates portfolio performance.
    """

    def __init__(self):
        self.rate_limit_delay = 0.5  # seconds between requests


    def _rate_limit(self):
        """Respect API rate limits"""
        time.sleep(self.rate_limit_delay)
    
    def validate_symbol(self, symbol: str) -> StockValidationResult:
            """
            Validate stock symbol and auto-detect currency.
            This is where the business logic lives.
            """
        # 1. Clean and escape input
            original_symbol = symbol.strip()
            clean_symbol = escape(original_symbol).upper().strip()
            
            print(f"Validating symbol: '{original_symbol}' -> '{clean_symbol}'")
            
            # 2. Check if escaping changed anything (means HTML tags were present)
            if original_symbol.upper() != clean_symbol:
                print(f"XSS detected: '{original_symbol}' contains HTML tags")
                return StockValidationResult(
                    success=False, 
                    error_message="Invalid characters in stock symbol"
                )
            
            # 3. Basic validation
            if not clean_symbol:
                return StockValidationResult(
                    success=False,
                    error_message="Stock symbol is required"
                )
            
            # 4. Check length
            if len(clean_symbol) > 10:
                return StockValidationResult(
                    success=False,
                    error_message="Stock symbol too long (max 10 characters)"
                )
            
            # 5. FIXED: Allow letters, numbers, and dots
            # Pattern explanation:
            # ^[A-Z0-9]{1,5}    - 1-5 letters/numbers at start (e.g., BMO, AMZN, BB, ENB)
            # (\.[A-Z]{1,4})?$  - Optional dot followed by 1-4 letters (e.g., .TO, .NE, .V, .AX)
            import re
            pattern = r'^[A-Z0-9]{1,5}(\.[A-Z]{1,4})?$'
            
            if not re.match(pattern, clean_symbol):
                return StockValidationResult(
                    success=False,
                    error_message="Invalid stock symbol format. Examples: AAPL, BMO.TO, AMZN.NE, ENB.TO"
                )
            
            # Check cache first
            cache_key = f"yf_validate_{clean_symbol}"
            cached_result = cache.get(cache_key)
        
            if cached_result:
                print(f"symbol_validation() - Using cached validation for {clean_symbol}")
                return cached_result
            else:
                print(f"symbol_validation() - Cache miss for {clean_symbol}")
            
            try:
                self._rate_limit()
                ticker = yf.Ticker(clean_symbol)
                info = ticker.info
                
            # Simple validation: does it have the key fields?
                if not info.get('symbol') or not info.get('currency'):
                    return StockValidationResult(
                        success=False,
                        error_message=f"Invalid stock symbol: {clean_symbol}"
                    )
                
                result = StockValidationResult(
                    success=True,
                    symbol=info['symbol'],
                    currency=info['currency'],
                    name=info.get('longName') or info.get('shortName') or clean_symbol
                )
                

                # Cache the result
                cache.set(cache_key, result, timeout=86400)
                print(f"validate_symbol() - Set Cached validation result for {clean_symbol}")
                
                return result
                
            except Exception as e:
                error_line = traceback.format_exc()
                print(error_line)
                logger.error(f"Error validating symbol {clean_symbol}: {e}")
                return StockValidationResult(
                    success=False,
                    error_message=f"Error validating stock symbol: {str(e)}"
                )

    #TODO: add support for multiple symbols in one API call
    def get_latest_closing_price(self, symbol):
            """
            Gets the current (latest close) price of the stock.
            Caches results for 5 minutes to avoid rate limits.
            """

            symbol = symbol.upper().strip()
            cache_key = f"yf_price_{symbol}"
            
            # ✅ Check Flask cache first
            cached_price = cache.get(cache_key)
            if cached_price is not None:
                print(f"get_latest_closing_price() - Using cached price for {symbol}: ${cached_price}")
                return cached_price
            else:
                print(f"get_latest_closing_price() - Cache miss for price: {symbol}")


            try:
                self._rate_limit()  
                ticker = yf.Ticker(symbol)
                
                #check the last trading day closing price with period 1d
                data = ticker.history(period="1d")
                logger.info(f"Data for {symbol}: {data}")
                print(f"Data for {symbol}: {data}")
                if data.empty:
                    logger.error(f"No data for {symbol}")
                    return None
                # Get the latest closing price, round to 2 decimal places, 
                price = round(data["Close"].iloc[-1], 2)

                # ✅ Cache with Flask-Caching (30 minutes)
                cache.set(cache_key, price, timeout=1800)
                print(f"get_latest_closing_price() - Cached price for {symbol}: ${price}")

                return price

            except Exception as e:
                print(f"Error fetching price for {symbol}: {e}")
                logger.error(f"Error fetching price for {symbol}: {e}")
                return None


    def get_batch_historical_data(self, symbols, days=90):
        """
        Get historical data for multiple symbols in ONE API call
        """
        symbols = [s.upper().strip() for s in symbols]
        cache_key = f"yf_batch_hist_{'_'.join(sorted(symbols))}_{days}"
        
        # ✅ Check Flask cache first
        cached_data = cache.get(cache_key)
        if cached_data:
            print(f"get_batch_historical_data() -  Using cached batch data for {len(symbols)} symbols")
            return cached_data
        else:
            print(f"get_batch_historical_data() - Cache miss for batch data: {cache_key}")
        
        
        try:
            self._rate_limit()  # Only ONE rate limit for all symbols!
            
            # Single API call for all symbols
            tickers = yf.Tickers(" ".join(symbols))
            
            historical_data = {}
            for symbol in symbols:
                try:
                    data = tickers.tickers[symbol].history(period=f"{days}d")
                    
                    if data.empty:
                        historical_data[symbol] = []
                        continue
                    
                    # Convert to list of dicts
                    historical = []
                    for date, row in data.iterrows():
                        historical.append({
                            'date': date.strftime('%Y-%m-%d'),
                            'close': round(row['Close'], 2),
                            'open': round(row['Open'], 2),
                            'high': round(row['High'], 2),
                            'low': round(row['Low'], 2),
                            'volume': int(row['Volume'])
                        })
                    
                    historical_data[symbol] = historical
                    
                except Exception as e:
                    logger.error(f"Error processing {symbol}: {e}")
                    historical_data[symbol] = []
            
            # ✅ Cache with Flask-Caching (24 hours)
            cache.set(cache_key, historical_data, timeout=86400)
            print(f"get_batch_historical_data() - Cached batch data for {len(symbols)} symbols")
            
            return historical_data
            
        except Exception as e:
            logger.error(f"Error fetching batch historical data: {e}")
            return {symbol: [] for symbol in symbols}


    def get_exchange_rate(self, from_curr, to_curr):
            """
            Get exchange rate using Yahoo Finance
            Returns how much 1 'from_curr' is worth in 'to_curr'
            """
            if from_curr == to_curr:
                return 1.0
            
            # Yahoo Finance format: "CAD=X" means USD/CAD (1 USD = X CAD)
            if from_curr == 'USD' and to_curr == 'CAD':
                ticker = "CAD=X"
                invert_rate = False
            elif from_curr == 'CAD' and to_curr == 'USD':
                ticker = "CAD=X"  
                invert_rate = True
            else:
                print(f"Unsupported currency pair: {from_curr}/{to_curr}")
                return 1.0
            
            #check cache first
            cache_key = f"yf_fx_{from_curr}_{to_curr}"
            cached_rate = cache.get(cache_key)
            
            if cached_rate:
                return cached_rate
            
            try:
                self._rate_limit()
                fx_ticker = yf.Ticker(ticker)
                data = fx_ticker.history(period="1d")
                rate = round(data["Close"].iloc[-1], 4)
                
                # If we want CAD to USD, invert the rate
                if invert_rate:
                    rate = round(1 / rate, 4)
                
                cache.set(cache_key, rate, timeout=86400)  # Cache 24 hours
                print(f"✅ Fetched {from_curr}/{to_curr} rate: {rate}")
                return rate
                
            except Exception as e:
                print(f"❌ Error fetching {from_curr}/{to_curr} rate: {e}")
                # Fallback rates
                if from_curr == 'CAD' and to_curr == 'USD':
                    return 0.74  # Approximate 1 CAD = 0.74 USD
                elif from_curr == 'USD' and to_curr == 'CAD':
                    return 1.35  # Approximate 1 USD = 1.35 CAD
                return 1.0