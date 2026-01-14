from stockdiary.models.db import get_db_connection
from datetime import datetime
from stockdiary.models.portfolio import Portfolio

class Entry:
    """Represents an entry in the database."""
    def __init__(self, user_id, entry_type, amount, entry_date, symbol, created_at = datetime.now(), 
                 quantity=None, price=None, currency=None, notes=None, entry_id=None):
        # Required for all entries
        self.entry_id = entry_id  # None for new entries
        self.user_id = user_id
        self.entry_type = entry_type  # 'buy', 'sell'
        self.entry_date = entry_date
        self.amount = amount
        self.created_at = created_at
        self.notes = notes
        
        # Stock-specific fields (only for buy/sell)
        self.symbol = symbol
        self.quantity = quantity
        self.price = price
        self.currency = currency
    
    def save(self):
        """
        Save the entry to the database, update user portfolio
        @param self : the entry
        @return: the entry_id
        """
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute("""
                INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date, created_at, notes, currency)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (self.user_id, self.entry_type, self.symbol, self.quantity, 
                  self.price, self.amount, self.entry_date, self.created_at, self.notes, self.currency))
            
            self.entry_id = cursor.lastrowid  # Gets the new entry_id that was auto-generated

            self._update_portfolio(cursor) 

            db.commit()
            return self.entry_id
        except Exception as e:
            db.rollback()
            raise e
        finally:
            cursor.close()
            db.close()

    def update(self):
        """
        Update an existing entry in the database.
        """
        if self.entry_id is None:
            raise ValueError("Cannot update an unsaved entry")
        
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        try:
            # Get the original entry data BEFORE any updates
            original_entry = Entry.get_entry(self.entry_id, self.user_id)
            if not original_entry:
                raise ValueError("Entry not found or no permission to edit")
            
            # Save original values
            original_symbol = original_entry['symbol']
            original_quantity = float(original_entry['quantity'])  # Convert to float
            original_amount = float(original_entry['amount'])  # Convert to float
            
            # Update the entry in the database
            cursor.execute("""
                UPDATE entries 
                SET entry_type = %s, symbol = %s, quantity = %s, price = %s,
                    amount = %s, entry_date = %s, notes = %s, currency = %s
                WHERE entry_id = %s AND user_id = %s
            """, (
                self.entry_type, self.symbol, self.quantity, self.price,
                self.amount, self.entry_date, self.notes, self.currency,
                self.entry_id, self.user_id
            ))
            
            symbol_changed = (original_symbol != self.symbol)
            
            # Handle portfolio updates based on symbol change
            if symbol_changed:
                # Symbol changed: reverse old, add new
                Entry._reverse_portfolio_impact(cursor, self.user_id, original_entry)
                if self.entry_type == 'buy' and self.quantity > 0:
                    self._update_portfolio(cursor)
            else:
                # Same symbol: manual adjustment
                if self.entry_type == 'buy' and original_entry['entry_type'] == 'buy':
                    # Both are buys: adjust quantity difference
                    # Convert all to float for consistent math
                    new_quantity = float(self.quantity)
                    new_amount = float(self.amount)
                    
                    quantity_diff = new_quantity - original_quantity
                    amount_diff = new_amount - original_amount
                    
                    if quantity_diff != 0:
                        # Get current portfolio
                        cursor.execute("""
                            SELECT * FROM portfolio
                            WHERE user_id = %s AND symbol = %s
                        """, (self.user_id, self.symbol))
                        
                        portfolio = cursor.fetchone()
                        
                        if portfolio:
                            # Update existing portfolio - convert all to float
                            current_qty = float(portfolio['quantity'])
                            current_avg = float(portfolio['avg_price'])
                            current_total = float(portfolio['total_invested'])
                            
                            new_qty = current_qty + quantity_diff
                            
                            if new_qty > 0:
                                # Calculate new average price
                                new_total = current_total + amount_diff
                                new_avg = new_total / new_qty
                                
                                cursor.execute("""
                                    UPDATE portfolio 
                                    SET quantity = %s, avg_price = %s, total_invested = %s,
                                        updated_at = CURRENT_TIMESTAMP
                                    WHERE user_id = %s AND symbol = %s
                                """, (new_qty, round(new_avg, 2), round(new_total, 2), 
                                    self.user_id, self.symbol))
                            else:
                                # Delete if no shares left
                                cursor.execute("""
                                    DELETE FROM portfolio 
                                    WHERE user_id = %s AND symbol = %s
                                """, (self.user_id, self.symbol))
                        elif new_quantity > 0:
                            # Create new portfolio entry
                            self._update_portfolio(cursor)
            
            db.commit()
            print(f"UPDATED entry #{self.entry_id}")
            return True
            
        except Exception as e:
            db.rollback()
            raise e
        finally:
            cursor.close()
            db.close()
    
    @staticmethod
    def _reverse_portfolio_impact(cursor, user_id, entry_data):
        """
        Reverse the portfolio impact of a deleted entry.
        Recalculates average price from remaining entries.
        """
        entry_type = entry_data['entry_type']
        symbol = entry_data['symbol']
        quantity = entry_data['quantity']
        
        # Only reverse portfolio for buy transactions with symbol
        if entry_type == 'buy' and symbol:
            # Get current portfolio holding
            cursor.execute("""
                SELECT * FROM portfolio
                WHERE user_id = %s AND symbol = %s
            """, (user_id, symbol))
            
            existing = cursor.fetchone()
            if not existing:
                return  # No portfolio entry to reverse
                
            current_quantity = float(existing['quantity'])
            print(f"Current quantity for {symbol}: {current_quantity}")
            new_quantity = current_quantity - float(quantity)
            print(f"New quantity for {symbol}: {new_quantity}")
            
            if new_quantity <= 0:
                # Remove from portfolio if no shares left
                cursor.execute("""
                    DELETE FROM portfolio 
                    WHERE user_id = %s AND symbol = %s
                """, (user_id, symbol))
                print(f"DELETED portfolio entry for {symbol} (no shares remaining)")
            
            else:
                # Recalculate average price and total invested from ALL remaining entries
                cursor.execute("""
                    SELECT SUM(amount) as total_amount, SUM(quantity) as total_quantity
                    FROM entries 
                    WHERE user_id = %s AND symbol = %s AND entry_type = 'buy'
                """, (user_id, symbol))
                
                result = cursor.fetchone()
                print(f"Result for {symbol}: {result}")
                
                if result and result['total_amount'] is not None and result['total_quantity'] is not None:
                    # Calculate true average price from remaining entries
                    total_amount = float(result['total_amount'])
                    total_quantity = float(result['total_quantity'])
                    
                    # Only update if we have positive quantity
                    if total_quantity > 0:
                        new_avg_price = round(total_amount / total_quantity, 2)
                        new_total_invested = round(total_amount, 2)
                        
                        cursor.execute("""
                            UPDATE portfolio 
                            SET quantity = %s, 
                                avg_price = %s,
                                total_invested = %s,
                                updated_at = CURRENT_TIMESTAMP
                            WHERE user_id = %s AND symbol = %s
                        """, (total_quantity, new_avg_price, new_total_invested, user_id, symbol))
                        print(f"RECALCULATED portfolio for {symbol}: quantity = {total_quantity}, avg_price = {new_avg_price}, total_invested = {new_total_invested}")
                    else:
                        # If no quantity left, delete portfolio entry
                        cursor.execute("""
                            DELETE FROM portfolio 
                            WHERE user_id = %s AND symbol = %s
                        """, (user_id, symbol))
                        print(f"DELETED portfolio entry for {symbol} (zero quantity)")
                else:
                    # If no entries remain, delete portfolio entry
                    cursor.execute("""
                        DELETE FROM portfolio 
                        WHERE user_id = %s AND symbol = %s
                    """, (user_id, symbol))
                    print(f"DELETED portfolio entry for {symbol} (no entries found)")
        
    @staticmethod
    def get_by_user_id(user_id):
        """
        Get all entries for a given user_id.
        Sorts by showing most recent entry first, then if 2 trades on same day show 
        the most recently recorded one.
        @param user_id: the user's id

        """
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute("""
                SELECT * FROM entries WHERE user_id = %s ORDER BY entry_date DESC, created_at DESC""", (user_id,))
            return cursor.fetchall()
        except Exception as e:
            raise e
        finally:
            cursor.close()
            db.close()

    @staticmethod
    def get_entry(entry_id, user_id):
        """
        Get all entries for a given user_id.
        Sorts by showing most recent entry first, then if 2 trades on same day show 
        the most recently recorded one.
        @param user_id: the user's id

        """
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        try: 
            cursor.execute("""
                SELECT * FROM entries WHERE entry_id = %s AND user_id = %s""", (entry_id, user_id))
            return cursor.fetchone()
        except Exception as e:
            print (e)
            db.rollback()
            raise e
        finally:
            cursor.close()
            db.close()

    
    def _update_portfolio(self, cursor):
        """Update portfolio based on this entry"""

        #if recording purchase of stock
        if self.entry_type == 'buy':

            # Check if user already owns this stock, grab existing quantity and average price
            cursor.execute("""
                SELECT quantity, avg_price, total_invested FROM portfolio  
                WHERE user_id = %s AND symbol = %s
            """, (self.user_id, self.symbol))
            
            existing = cursor.fetchone() #grab most recent
            
            # If user already owns this stock, update existing holding 
            if existing:
                # Update existing holding - calculate new average price
                #Reference: https://www.trading212.com/learn/investing-101/how-to-calculate-average-stock-price

                # CONVERT EVERYTHING TO FLOAT FOR CONSISTENT MATH
                old_quantity = float(existing['quantity'])  
                old_avg_price = float(existing['avg_price'])  
                old_total_invested = float(existing['total_invested'])  
                new_quantity = old_quantity + float(self.quantity)  

                # Now all values are float
                new_amount = float(self.quantity) * float(self.price)
                new_total_invested = old_total_invested + new_amount
                new_avg_price = new_total_invested / new_quantity

                # Round at the end for database consistency
                new_avg_price = round(new_avg_price, 2)
                new_total_invested = round(new_total_invested, 2)
                
                cursor.execute("""
                    UPDATE portfolio 
                    SET quantity = %s, avg_price = %s, total_invested = %s, currency = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = %s AND symbol = %s
                """, (new_quantity, new_avg_price, new_total_invested, self.currency, self.user_id, self.symbol))

                print(f"UPDATED holding for {self.symbol} - quantity: {new_quantity}, average price: {new_avg_price}, total invested: {new_total_invested} , currency: {self.currency}") 
            else:
                # Create new holding
                cursor.execute("""
                    INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (self.user_id, self.symbol, self.quantity, self.price, self.amount, self.currency))

                print(f"CREATED new holding for {self.symbol} - quantity: {self.quantity}, average price: {self.price}, total invested: {self.amount}, currency: {self.currency}")
        


    @staticmethod
    def delete(entry_id, user_id):
        """
        Delete an entry from the database and reverse its portfolio impact.
        @param entry_id: The ID of the entry to delete
        @param user_id: The ID of the user who owns the entry
        @return: True if successful
        @raises: ValueError if entry_id is None or entry not found
        """
        if entry_id is None:
            raise ValueError("Cannot delete an entry that hasn't been saved yet")
        
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        try:
            # Get the entry data before deleting (include user_id for security)
            cursor.execute("""
                SELECT entry_type, symbol, quantity, price, amount 
                FROM entries WHERE entry_id = %s AND user_id = %s
            """, (entry_id, user_id))
            entry_data = cursor.fetchone()
            
            if not entry_data:
                raise ValueError(f"Entry with id {entry_id} not found or you don't have permission")
            
            # Delete the entry (include user_id for security)
            cursor.execute("""
                DELETE FROM entries 
                WHERE entry_id = %s AND user_id = %s
            """, (entry_id, user_id))
            
            
            # Reverse the portfolio impact
            Entry._reverse_portfolio_impact(cursor, user_id, entry_data)
            
            db.commit()
            print(f"DELETED entry #{entry_id}")
            return True
            
        except Exception as e:
            db.rollback()
            raise e
        finally:
            cursor.close()
            db.close()


    def __str__(self):
        """ Return a properly formatted string representation of the entry """
        # if entry_id is None, then it's a new entr
        entry_id_display = self.entry_id if self.entry_id else "NEW"
        return (f"Entry #{entry_id_display}: {self.entry_type.upper()} {self.quantity} shares of {self.symbol} "
                f"@ ${self.price} = ${self.amount} on {self.entry_date}")