# stockdiary/tests/e2e/conftest.py
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import time
import threading
from stockdiary import create_app
from stockdiary.config import config


@pytest.fixture(scope='session')
def test_app():
    """Create Flask app for E2E testing."""
    app = create_app('testing')
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    return app


@pytest.fixture(scope='session')
def live_server(test_app):
    """Start Flask app on a test server."""
    # Run Flask in a separate thread
    port = 5001  # Use different port than dev server
    
    def run_app():
        test_app.run(port=port, debug=False, use_reloader=False)
    
    thread = threading.Thread(target=run_app, daemon=True)
    thread.start()
    
    # Give server time to start
    time.sleep(2)
    
    # Provide the base URL to tests
    yield f'http://localhost:{port}'
    
    # Server will shut down when test session ends


@pytest.fixture(scope='function')
def browser():
    """Setup Chrome browser for testing - VISIBLE MODE."""
    # Configure Chrome options
    chrome_options = Options()
    # chrome_options.add_argument('--headless')  # COMMENTED OUT - browser will be visible!
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('--start-maximized')  # Start with maximized window
    
    # Initialize Chrome driver
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    
    # Set implicit wait
    driver.implicitly_wait(10)
    
    yield driver
    
    # Add a pause before closing so you can see the result
    time.sleep(2)  # Browser stays open for 2 seconds after test
    
    # Cleanup: close browser after test
    driver.quit()


@pytest.fixture(scope='function')
def authenticated_browser(browser, live_server, db_connection):
    """Browser with user already logged in."""
    import bcrypt
    
    # Create test user in database
    cursor = db_connection.cursor(dictionary=True)
    hashed_password = bcrypt.hashpw('ValidPass@12'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    cursor.execute(
        "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
        ('ajamores', 'ajamores@example.com', hashed_password, 1)
    )
    db_connection.commit()
    cursor.close()
    
    # Log in
    browser.get(f'{live_server}/login')
    browser.find_element('id', 'email').send_keys('ajamores@example.com')
    browser.find_element('id', 'password').send_keys('ValidPass@12')
    browser.find_element('id', 'submit').click()
    
    # Wait for redirect
    time.sleep(1)
    
    yield browser