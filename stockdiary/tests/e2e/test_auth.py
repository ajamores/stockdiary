import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
import time
import os


class TestAuthentication:

    # Configuration - set BASE_URL from environment variable or use default
    BASE_URL = os.environ.get('BASE_URL', 'http://127.0.0.1:5000')
    
    @pytest.fixture(autouse=True)
    def setup_teardown(self):
        self.service = Service(executable_path="chromedriver.exe")
        self.driver = webdriver.Chrome(service=self.service)
        yield
        self.driver.quit()
    
    def test_login_to_dashboard(self):
        """Test that user can login and see welcome message."""
        self.driver.get(self.BASE_URL)
        time.sleep(2)
        
        # Login
        self.driver.find_element(By.LINK_TEXT, 'Login').click()
        time.sleep(1)
        self.driver.find_element(By.ID, 'email').send_keys('aj_amores@hotmail.com')
        self.driver.find_element(By.ID, 'password').send_keys('Password$23')
        self.driver.find_element(By.ID, 'submit-btn').click()
        time.sleep(3)
        
        # Check welcome message
        welcome_element = self.driver.find_element(By.XPATH, "//h1[contains(text(), 'Welcome, ajamores!')]")
        assert "Welcome, ajamores!" in welcome_element.text

    def test_invalid_login_error_message(self):
        """Test invalid login shows error message."""
        self.driver.get(self.BASE_URL)
        time.sleep(2)
        
        # Navigate to login
        self.driver.find_element(By.LINK_TEXT, 'Login').click()
        time.sleep(1)
        
        # Enter invalid credentials
        self.driver.find_element(By.ID, 'email').send_keys('aMamores@hotmail.com')  # Invalid email
        self.driver.find_element(By.ID, 'password').send_keys('ValidPass@12')
        self.driver.find_element(By.ID, 'submit-btn').click()
        time.sleep(2)
        
        # Check for error message
        error_element = self.driver.find_element(By.CSS_SELECTOR, ".alert.alert-danger")
        assert error_element.is_displayed()

        # Get the text 
        error_text = error_element.text
        print(f"Error message found: '{error_text}'")
        
        # Check it contains the expected text
        assert "Invalid email or password" in error_text, f"Expected 'Invalid email or password', got '{error_text}'"

    def test_invalid_password_error_message(self):
        """Test with valid email and invalid password, shows error message."""
        self.driver.get(self.BASE_URL)
        time.sleep(2)
        
        # Navigate to login
        self.driver.find_element(By.LINK_TEXT, 'Login').click()
        time.sleep(1)
        
        # Enter invalid credentials
        self.driver.find_element(By.ID, 'email').send_keys('aj_amores@hotmail.com')  # Invalid email
        self.driver.find_element(By.ID, 'password').send_keys('ValidPass@12')
        self.driver.find_element(By.ID, 'submit-btn').click()
        time.sleep(2)
        
        # Check for error message
        error_element = self.driver.find_element(By.CSS_SELECTOR, ".alert.alert-danger")
        assert error_element.is_displayed()

        # Get the text 
        error_text = error_element.text
        print(f"Error message found: '{error_text}'")
        
        # Check it contains the expected text
        assert "Invalid email or password" in error_text, f"Expected 'Invalid email or password', got '{error_text}'"

    def test_empty_username(self):
        """Test that empty username shows HTML5 required field validation."""
        self.driver.get(self.BASE_URL)
        time.sleep(2)
        
        # Navigate to login
        self.driver.find_element(By.LINK_TEXT, 'Login').click()
        time.sleep(1)
        
        # Leave username empty, fill password
        username_input = self.driver.find_element(By.ID, 'email')
        password_input = self.driver.find_element(By.ID, 'password')
        submit_button = self.driver.find_element(By.ID, 'submit-btn')
        
        
        # Only fill password
        password_input.send_keys('ValidPass123')
        
        # Try to submit - HTML5 validation should prevent it
        submit_button.click()
        time.sleep(1)
        
        
        #  Check if the input has 'required' attribute
        is_required = username_input.get_attribute('required')
        assert is_required is not None, "Email field should have 'required' attribute"
        
        #  Check validation message via JavaScript
        validation_message = self.driver.execute_script("return arguments[0].validationMessage;", username_input)
        print(f"HTML5 validation message: {validation_message}")
        

    def test_empty_password(self):
        """Test that empty password shows HTML5 required field validation."""
        self.driver.get(self.BASE_URL)
        time.sleep(2)

        self.driver.find_element(By.LINK_TEXT, 'Login').click()
        
        
        # Get form elements
        username_input = self.driver.find_element(By.ID, 'email')
        password_input = self.driver.find_element(By.ID, 'password')
        submit_button = self.driver.find_element(By.ID, 'submit-btn')

        # Only fill username
        username_input.send_keys('testuser@example.com')
        
        # Try to submit - HTML5 validation should prevent it
        submit_button.click()
        time.sleep(1)
        
        # Check if we're still on the same page (form didn't submit)
        assert 'login' in self.driver.current_url.lower()
        

        # Check if the input has 'required' attribute
        is_required = password_input.get_attribute('required')
        assert is_required is not None, "Password field should have 'required' attribute"
        
        # Check validation message via JavaScript
        validation_message = self.driver.execute_script("return arguments[0].validationMessage;", password_input)

        
        assert validation_message is not None and len(validation_message) > 0
    
    def test_forgot_password_success(self):
        """Test forgot password flow end-to-end."""
        self.driver.get(self.BASE_URL)
        time.sleep(2)

        self.driver.find_element(By.LINK_TEXT, 'Login').click()
        
        # Click forgot password link
        self.driver.find_element(By.LINK_TEXT, 'Forgot your password?').click()
        time.sleep(1)
        
        # Verify URL
        assert self.driver.current_url.endswith('/forgot-password')
        
        # Submit the form
        self.driver.find_element(By.ID, 'email').send_keys('armand.amores1@gmail.com')
        self.driver.find_element(By.ID, 'submit-btn').click()
        time.sleep(3)
        
        # Verify redirect to login page with success message
        assert 'login' in self.driver.current_url.lower()
        
        # Check success alert
        alert = self.driver.find_element(By.CSS_SELECTOR, ".alert.alert-info")
        assert alert.is_displayed()
        assert "password reset link has been sent" in alert.text
        


    def test_empty_username_forgot_password(self):
        """Test empty username shows browser validation message."""
        self.driver.get(self.BASE_URL)
        time.sleep(1)

        self.driver.find_element(By.LINK_TEXT, 'Login').click()
        
        # Click forgot password link
        self.driver.find_element(By.LINK_TEXT, 'Forgot your password?').click()

        
        # Click submit
        self.driver.find_element(By.ID, 'submit-btn').click()
        time.sleep(1)
        
        # Page should not change 
        assert 'forgot-password' in self.driver.current_url.lower()
    
    def test_register_weak_password(self):

        self.driver.get(self.BASE_URL)
    
        self.driver.find_element(By.LINK_TEXT, 'Sign Up').click()
    
        self.driver.find_element(By.ID, 'email').send_keys('arm@gmail.com')
        self.driver.find_element(By.ID, 'username').send_keys('arm')
        self.driver.find_element(By.ID, 'password').send_keys('12345678')
        self.driver.find_element(By.ID, 'confirm_password').send_keys('12345678')
        self.driver.find_element(By.ID, 'submit-btn').click()

        time.sleep(1)
        error_element = self.driver.find_element(
            By.XPATH, 
            "//li[contains(text(), 'Password must be at least 8 characters long')]"
        )
        error_text = error_element.text  # ← Get the text!
        
        expected_error = "Password must be at least 8 characters long and include at least one uppercase letter, one lowercase letter, one number, and one special character."
        
        # Compare strings
        assert expected_error in error_text, f"Expected '{expected_error}' in error text, got '{error_text}'"
    
    def test_register_strong_password(self):

        self.driver.get(self.BASE_URL)
    
        self.driver.find_element(By.LINK_TEXT, 'Sign Up').click()
    
        self.driver.find_element(By.ID, 'email').send_keys('arm@gmail.com')
        self.driver.find_element(By.ID, 'username').send_keys('arm')
        self.driver.find_element(By.ID, 'password').send_keys('Password$23')
        self.driver.find_element(By.ID, 'confirm_password').send_keys('Password$23')
        self.driver.find_element(By.ID, 'submit-btn').click()

        success_alert = self.driver.find_element(By.CSS_SELECTOR, ".alert.alert-success")
        assert success_alert.is_displayed()

        # Get the text
        success_text = success_alert.text
        print(f"Success message: '{success_text}'")
    

        expected_text = "Account created! Please check your email to verify your account."
        assert expected_text in success_text, f"Expected '{expected_text}', got '{success_text}'"



        time.sleep(1)
    
    def test_admin_login(self):
        self.driver.get(self.BASE_URL)
        time.sleep(1)
        
        self.driver.find_element(By.LINK_TEXT, 'Login').click()
        time.sleep(1)
        
        self.driver.find_element(By.ID, 'email').send_keys('aj_amores@hotmail.com')
        self.driver.find_element(By.ID, 'password').send_keys('Password$23')
        self.driver.find_element(By.ID, 'submit-btn').click()
        time.sleep(1)

        admin_panel = self.driver.find_element(By.LINK_TEXT, 'Admin Panel')

        time.sleep(2)
       
        assert admin_panel.is_displayed()

    def test_admin_login_invalid(self):
        self.driver.get(self.BASE_URL)
        time.sleep(1)
        
        self.driver.find_element(By.LINK_TEXT, 'Login').click()
        time.sleep(1)
        
        self.driver.find_element(By.ID, 'email').send_keys('aj_amores@hotmail.com')
        self.driver.find_element(By.ID, 'password').send_keys('Password$24')
        self.driver.find_element(By.ID, 'submit-btn').click()
        time.sleep(1)

         # Check for error message
        error_element = self.driver.find_element(By.CSS_SELECTOR, ".alert.alert-danger")
        assert error_element.is_displayed()

        # Get the text 
        error_text = error_element.text
        print(f"Error message found: '{error_text}'")
        
        # Check it contains the expected text
        assert "Invalid email or password" in error_text, f"Expected 'Invalid email or password', got '{error_text}'"
    
class TestRegister:
        # Configuration - set BASE_URL from environment variable or use default
    BASE_URL = os.environ.get('BASE_URL', 'http://127.0.0.1:5000')
    
    @pytest.fixture(autouse=True)
    def setup_teardown(self):
        self.service = Service(executable_path="chromedriver.exe")
        self.driver = webdriver.Chrome(service=self.service)
        yield
        self.driver.quit()

    def test_weak_password_register(self):
        self.driver.get(self.BASE_URL)

        self.driver.find_element(By.LINK_TEXT, 'Sign Up').click()

        self.driver.find_element(By.ID, 'email').send_keys('nothing@gmail.com')
        self.driver.find_element(By.ID, 'username').send_keys('arms')
        self.driver.find_element(By.ID, 'password').send_keys('password$23')
        self.driver.find_element(By.ID, 'confirm_password').send_keys('password$23')
        self.driver.find_element(By.ID, 'submit-btn').click()

        time.sleep(2)

        error_element = self.driver.find_element(By.CSS_SELECTOR, ".alert.alert-danger")
        error_text = error_element.text

        assert "Password must be at least 8 characters long" in error_text
        assert "include at least one uppercase letter" in error_text
    

    def test_invalid_email(self):
        self.driver.get(self.BASE_URL)

        self.driver.find_element(By.LINK_TEXT, 'Sign Up').click()

        email_input = self.driver.find_element(By.ID, 'email')
        email_input.send_keys('armsmailcom')

        self.driver.find_element(By.ID, 'username').send_keys('arms')
        self.driver.find_element(By.ID, 'password').send_keys('password$23')
        self.driver.find_element(By.ID, 'confirm_password').send_keys('password$23')
        self.driver.find_element(By.ID, 'submit-btn').click()

        time.sleep(2)
            # RE-FIND the element after form submission
        mail_input = self.driver.find_element(By.ID, 'email')

        is_required = email_input.get_attribute('required')
        assert is_required is not None

        elem = self.driver.find_element(By.CSS_SELECTOR, "input:required");
        assert elem is not None
    
    def test_empty_email(self):
        self.driver.get(self.BASE_URL)

        self.driver.find_element(By.LINK_TEXT, 'Sign Up').click()

        email_input = self.driver.find_element(By.ID, 'email')
        email_input.send_keys('')

        self.driver.find_element(By.ID, 'username').send_keys('arms')
        self.driver.find_element(By.ID, 'password').send_keys('password$23')
        self.driver.find_element(By.ID, 'confirm_password').send_keys('password$23')
        self.driver.find_element(By.ID, 'submit-btn').click()

        time.sleep(2)
            
        mail_input = self.driver.find_element(By.ID, 'email')

        is_required = email_input.get_attribute('required')
        assert is_required is not None
    
    def test_taken_username_and_email(self):
        self.driver.get(self.BASE_URL)

        self.driver.find_element(By.LINK_TEXT, 'Sign Up').click()

        self.driver.find_element(By.ID, 'email').send_keys('aj_amores@hotmail.com')
        self.driver.find_element(By.ID, 'username').send_keys('ajamores')
        self.driver.find_element(By.ID, 'password').send_keys('password$23')
        self.driver.find_element(By.ID, 'confirm_password').send_keys('password$23')
        self.driver.find_element(By.ID, 'submit-btn').click()

        time.sleep(2)
            
        # Get ALL error alerts
        error_elements = self.driver.find_elements(By.CSS_SELECTOR, ".alert.alert-danger")
        
        print(f"Found {len(error_elements)} error alert(s)")
        
        # Collect all error texts
        all_error_text = ""
        for i, error in enumerate(error_elements):
            error_text = error.text
            print(f"Error {i+1}: {error_text}")
            all_error_text += error_text + " "
        
        # Check for both errors in the combined text
        assert "Username already registered" in all_error_text or "username" in all_error_text.lower()
        assert "Email already registered" in all_error_text or "email" in all_error_text.lower()

        
        
        
        
        
  
    

    

    




    
        
