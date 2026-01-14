"""
Test password reset forms validation
"""
import pytest
from stockdiary.forms.password_reset import ForgotPasswordForm, ResetPasswordForm

class TestForgotPasswordForm:
    """Test forgot password form validation"""
    
    def test_valid_email(self, app):
        """Test form with valid email"""
        with app.test_request_context():
            form = ForgotPasswordForm(data={
                'email': 'test@example.com'
            })
            
            assert form.validate()
            assert form.email.data == 'test@example.com'
    
    def test_missing_email(self, app):
        """Test form without email"""
        with app.test_request_context():
            form = ForgotPasswordForm(data={
                'email': ''
            })
            
            assert not form.validate()
            assert 'email' in form.errors
    
    def test_invalid_email_format(self, app):
        """Test form with invalid email format"""
        with app.test_request_context():
            form = ForgotPasswordForm(data={
                'email': 'notanemail'
            })
            
            assert not form.validate()
            assert 'email' in form.errors
    
    def test_email_with_plus_address(self, app):
        """Test email with plus addressing (should be valid)"""
        with app.test_request_context():
            form = ForgotPasswordForm(data={
                'email': 'test+passwordreset@example.com'
            })
            
            assert form.validate()
    
    def test_email_with_subdomain(self, app):
        """Test email with subdomain"""
        with app.test_request_context():
            form = ForgotPasswordForm(data={
                'email': 'test@sub.example.com'
            })
            
            assert form.validate()
    
    def test_email_with_dots(self, app):
        """Test email with dots in local part"""
        with app.test_request_context():
            form = ForgotPasswordForm(data={
                'email': 'first.last@example.com'
            })
            
            assert form.validate()
    
    def test_email_with_uppercase(self, app):
        """Test email with uppercase letters"""
        with app.test_request_context():
            form = ForgotPasswordForm(data={
                'email': 'TEST@EXAMPLE.COM'
            })
            
            assert form.validate()

class TestResetPasswordForm:
    """Test reset password form validation"""
    
    def test_valid_password_reset(self, app):
        """Test form with valid password reset data"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'NewPassword123!',
                'confirm_password': 'NewPassword123!'
            })
            
            assert form.validate()
            assert form.password.data == 'NewPassword123!'
            assert form.confirm_password.data == 'NewPassword123!'
    
    def test_passwords_dont_match(self, app):
        """Test mismatched passwords"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'NewPassword123!',
                'confirm_password': 'DifferentPassword123!'
            })
            
            assert not form.validate()
            assert 'confirm_password' in form.errors
    
    def test_password_too_short(self, app):
        """Test password that's too short"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'Short1!',
                'confirm_password': 'Short1!'
            })
            
            assert not form.validate()
            assert 'password' in form.errors
    
    def test_password_no_uppercase(self, app):
        """Test password without uppercase letter"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'password123!',
                'confirm_password': 'password123!'
            })
            
            assert not form.validate()
            assert 'password' in form.errors
    
    def test_password_no_lowercase(self, app):
        """Test password without lowercase letter"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'PASSWORD123!',
                'confirm_password': 'PASSWORD123!'
            })
            
            assert not form.validate()
            assert 'password' in form.errors
    
    def test_password_no_number(self, app):
        """Test password without number"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'Password!!!',
                'confirm_password': 'Password!!!'
            })
            
            assert not form.validate()
            assert 'password' in form.errors
    
    def test_password_no_special_char(self, app):
        """Test password without special character"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'Password123',
                'confirm_password': 'Password123'
            })
            
            assert not form.validate()
            assert 'password' in form.errors
    
    def test_missing_password(self, app):
        """Test form without password"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': '',
                'confirm_password': 'NewPassword123!'
            })
            
            assert not form.validate()
            assert 'password' in form.errors
    
    def test_missing_confirm_password(self, app):
        """Test form without confirm password"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'NewPassword123!',
                'confirm_password': ''
            })
            
            assert not form.validate()
            assert 'confirm_password' in form.errors
    
    def test_strong_password_with_underscore(self, app):
        """Test strong password with underscore special character"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'Password_123',
                'confirm_password': 'Password_123'
            })
            
            assert form.validate()
    
    def test_strong_password_with_dollar(self, app):
        """Test strong password with dollar sign special character"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'Password$123',
                'confirm_password': 'Password$123'
            })
            
            assert form.validate()
    
    def test_strong_password_with_asterisk(self, app):
        """Test strong password with asterisk special character"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'Password*123',
                'confirm_password': 'Password*123'
            })
            
            assert form.validate()
    
    def test_strong_password_with_percentage(self, app):
        """Test strong password with percentage special character"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'Password%123',
                'confirm_password': 'Password%123'
            })
            
            assert form.validate()
    
    def test_very_long_strong_password(self, app):
        """Test very long but valid strong password"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'VeryLongPassword123!WithExtraCharacters',
                'confirm_password': 'VeryLongPassword123!WithExtraCharacters'
            })
            
            assert form.validate()
    
    def test_password_with_all_special_chars(self, app):
        """Test password with multiple special characters"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'Pass@$word123!',
                'confirm_password': 'Pass@$word123!'
            })
            
            assert form.validate()
    
    def test_case_sensitive_password_mismatch(self, app):
        """Test passwords that differ only in case"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': 'Password123!',
                'confirm_password': 'PASSWORD123!'
            })
            
            assert not form.validate()
            assert 'confirm_password' in form.errors
    
    def test_whitespace_in_passwords(self, app):
        """Test passwords with leading/trailing whitespace"""
        with app.test_request_context():
            form = ResetPasswordForm(data={
                'password': ' Password123! ',
                'confirm_password': ' Password123! '
            })
            
            # This might validate depending on how WTForms handles whitespace
            # but the actual values would include spaces
            assert form.password.data == ' Password123! '
            assert form.confirm_password.data == ' Password123! '