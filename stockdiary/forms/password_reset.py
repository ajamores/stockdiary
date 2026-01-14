from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, EmailField
from wtforms.validators import DataRequired, Email, Length, Regexp, EqualTo

class ForgotPasswordForm(FlaskForm):
    """
    Form for forget password page
    """
    email = EmailField("Email Address", validators=[DataRequired(), Email()])
    submit = SubmitField("Send Reset Link")

class ResetPasswordForm(FlaskForm):
    """
    form for resetting password in settings page
    """
    password = PasswordField("New Password", validators=[DataRequired(), Length(min=8, max=64),
                        Regexp( r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?])[A-Za-z\d!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]{8,64}$',
                        message='Password must be at least 8 characters long and include at least one uppercase letter, one lowercase letter, one number, and one special character.')])
    
    confirm_password = PasswordField("Confirm New Password", 
                    validators=[DataRequired(), EqualTo('password', message='Passwords must match')])
    
    submit = SubmitField("Reset Password")