from stockdiary.models.db import get_db_connection
from datetime import datetime

class Portfolio():
    """
    Represents a user's portfolio or stock holdings.
    """
    def __init__(self, portfolio_id, user_id, symbol, quantity, avg_price, total_invested, currency = None ,updated_at=datetime.now()):
        self.portfolio_id = portfolio_id
        self.user_id = user_id
        self.symbol = symbol
        self.quantity = quantity
        self.avg_price = avg_price
        self.total_invested = total_invested
        self.currency = currency
        self.updated_at = updated_at
    
    def save(self):
        """
        Save portfolio record for user
        """
        db = get_db_connection()
        cursor = db.cursor()
        try:
            cursor.execute("""
                INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, updated_at, currency)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (self.user_id, self.symbol, self.quantity, self.avg_price, self.total_invested, self.updated_at, self.currency))
            db.commit()

        except Exception as e:
            db.rollback()
            raise e
        
        finally:
            cursor.close()
            db.close()
    
    def update(self):
        """
        Updates existing portfolio record
        """
        db = get_db_connection()
        cursor = db.cursor()
        try:
            cursor.execute("""
                UPDATE portfolio 
                SET quantity = %s, avg_price = %s, total_invested = %s, updated_at = CURRENT_TIMESTAMP, currency = %s
                WHERE portfolio_id = %s
            """, (self.quantity, self.avg_price, self.total_invested, self.currency, self.portfolio_id))
            db.commit()

        except Exception as e:
            db.rollback()
            raise e
        
        finally:
            cursor.close()
            db.close()

    @staticmethod
    def get_by_user_id(user_id):
        """
        Ger user gortfolio data 
        
        """
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        try:
            cursor.execute("""
                SELECT * FROM portfolio WHERE user_id = %s
            """, (user_id,))

            return cursor.fetchall()
        finally:
            cursor.close()
            db.close()
    
    def __str__(self):
        """
        Return a formtted string of portfolio data
        """
        return (f"Portfolio(user_id={self.user_id}, symbol={self.symbol}, quantity={self.quantity}," 
            f"avg_price={self.avg_price}, total_invested={self.total_invested}, updated_at={self.updated_at}")