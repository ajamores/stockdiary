from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, DecimalField, DateField, TextAreaField, SelectField
from wtforms.validators import DataRequired, NumberRange, Length
from datetime import datetime

class EntryForm(FlaskForm):
    """
    Entry form for new entries 
    """
    #Extended feature to add sell feature... until then entry type is buy by default entry_type is not shown
    entry_type = SelectField('Transaction Type', 
                           choices=[
                               ('', 'Select Action...'),
                               ('buy', 'Buy Stock'),
                               ('sell', 'Sell Stock'), 
                           ],
                           validators=[DataRequired()], default='buy')

    entry_date = DateField('Date', 
                          default=datetime.now,
                          validators=[DataRequired()])
    
    # Simple symbol field - no real-time validation... that would kill api call limits 
    symbol = StringField('Stock Symbol', 
                        validators=[DataRequired(), Length(min=1, max=10)],
                        render_kw={'placeholder': 'e.g., AAPL, TSLA, MSFT'})
    
    amount = DecimalField('Amount', 
                         places=2,
                         validators=[DataRequired(), NumberRange(min=0.01)], render_kw={'readonly': True})
    
    quantity = IntegerField('Quantity', 
                          validators=[DataRequired(), NumberRange(min=1)])
    
    price = DecimalField('Price per Share', 
                        places=2,
                        validators=[DataRequired(), NumberRange(min=0.01)])
    
    notes = TextAreaField('Notes', 
                         validators=[Length(max=255)])
    
    def validate(self, extra_validators=None):
        # First, run the basic validators
        if not super().validate(extra_validators):
            return False
            
        # Custom validation for stock trades
        if self.entry_type.data in ['buy', 'sell']:
            # For stock trades, quantity and price are required
            if not self.quantity.data:
                self.quantity.errors.append('Quantity is required for stock trades')
                return False
            if not self.price.data:
                self.price.errors.append('Price is required for stock trades')
                return False
                
        return True
    