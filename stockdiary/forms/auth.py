from stockdiary.models.db import get_db_connection
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, EmailField
from wtforms.validators import DataRequired, Email, Length, Regexp, EqualTo
from wtforms import ValidationError



class RegisterForm(FlaskForm):
    """
    Form for user registration
    """
    #TODO add messages for errors and remove the validation errors
    username = StringField("Name", validators=[DataRequired(), Length(min=3, max=20)])
    email = EmailField("Email", validators=[DataRequired(), Email()])
    
    #follows an OWASP-compliant password complexity policy
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=64),
                                                     Regexp(
                   r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?])[A-Za-z\d!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]{8,64}$',
                   message='Password must be at least 8 characters long and include at least one uppercase letter, one lowercase letter, one number, and one special character.')])
    confirm_password = PasswordField("Confirm Password", 
                                   validators=[DataRequired(), EqualTo('password', message='Passwords must match')])
    submit = SubmitField("Register")

    def validate_email(self, email):
        """
        Check if email is already registered
        """
        db = get_db_connection()
        cursor = db.cursor();
        cursor.execute("SELECT * FROM users WHERE email = %s", (email.data,))
        user = cursor.fetchone()
        cursor.close()

        if user:
            print("Error: From forms/auth.py - Email already registered. Please use a different email.")
            raise ValidationError('Email already registered. Please use a different email.')
    def validate_username(self, username):
        """
        Check if username is already registered"""
        db = get_db_connection()
        cursor = db.cursor();
        cursor.execute("SELECT * FROM users WHERE username = %s", (username.data,))
        user = cursor.fetchone()
        cursor.close()
        print(f"User check result: {user} - has been checked")

        if user:
            print("Error: From forms/auth.py - Username already registered. Please use a different username.")
            raise ValidationError('Username already registered. Please use a different username.')
        
        else:
            print("Success: From forms/auth.py - Account has been created successfully!")

class LoginForm(FlaskForm):
    """
    Form for user login
    """
    email = EmailField("Email Address", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=64)])
    submit = SubmitField("Login")
