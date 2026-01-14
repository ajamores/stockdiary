import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
import time
import os


class TestEntries:

    # Configuration - set BASE_URL from environment variable or use default
    BASE_URL = os.environ.get('BASE_URL', 'http://127.0.0.1:5000')

    @pytest.fixture(autouse=True)
    def setup_teardown(self):
        self.service = Service(executable_path="chromedriver.exe")
        self.driver = webdriver.Chrome(service=self.service)
        yield
        self.driver.quit()

    
    def test_valid_entry(self):
        self.driver.get(self.BASE_URL)
        time.sleep(1)

        self.driver.find_element(By.LINK_TEXT, 'Login').click()

        self.driver.find_element(By.ID, 'email').send_keys('aj_amores@hotmail.com')
        self.driver.find_element(By.ID, 'password').send_keys('Password$23')
        self.driver.find_element(By.ID, 'submit-btn').click()
        time.sleep(1)

        self.driver.find_element(By.LINK_TEXT, 'Entries').click()
        time.sleep(1)

        self.driver.find_element(By.LINK_TEXT, 'Create Entry').click()
        time.sleep(1)

        self.driver.find_element(By.ID, 'symbol').send_keys('BMO.TO')
        self.driver.find_element(By.ID, 'quantity').send_keys('10')
        self.driver.find_element(By.ID, 'price').send_keys('150.00')
        self.driver.find_element(By.ID, 'addEntryButton').click()
        time.sleep(1)

        success_alert = self.driver.find_element(By.CSS_SELECTOR, ".alert.alert-success")
        assert success_alert.is_displayed()

        success_text = success_alert.text
        print(f"Success message: '{success_text}'")

        expected_text = "Entry added successfully!"
        assert expected_text in success_text, f"Expected '{expected_text}', got '{success_text}'"
    
    def test_form(self):

        self.driver.get(self.BASE_URL)
        time.sleep(1)

        self.driver.find_element(By.LINK_TEXT, 'Login').click()

        self.driver.find_element(By.ID, 'email').send_keys('aj_amores@hotmail.com')
        self.driver.find_element(By.ID, 'password').send_keys('Password$23')
        self.driver.find_element(By.ID, 'submit-btn').click()
        time.sleep(1)

        self.driver.find_element(By.LINK_TEXT, 'Entries').click()
        time.sleep(1)

        self.driver.find_element(By.LINK_TEXT, 'Create Entry').click()
        time.sleep(1)


        symbol = self.driver.find_element(By.ID, 'symbol')
        self.driver.find_element(By.ID, 'addEntryButton').click()
        time.sleep(1)

        #check symbol
        is_required = symbol.get_attribute('required')
        print(is_required)
        assert is_required is not None, "Please fill out this field."

        self.driver.find_element(By.ID, 'symbol').send_keys('BMO.TO')
        self.driver.find_element(By.ID, 'addEntryButton').click()
        time.sleep(1)

        quantity = self.driver.find_element(By.ID, 'symbol')
        is_required = quantity.get_attribute('required')

        assert is_required is not None, "Please fill out this field."

        self.driver.find_element(By.ID, 'quantity').send_keys('10')
        self.driver.find_element(By.ID, 'addEntryButton').click()
        time.sleep(1)

        price = self.driver.find_element(By.ID, 'symbol')
        is_required = price.get_attribute('required')

        assert is_required is not None, "Please fill out this field."

        self.driver.find_element(By.ID, 'price').send_keys('150.00')
        self.driver.find_element(By.ID, 'addEntryButton').click()
        time.sleep(1)

        success_alert = self.driver.find_element(By.CSS_SELECTOR, ".alert.alert-success")
        assert success_alert.is_displayed()

        success_text = success_alert.text
        print(f"Success message: '{success_text}'")

        expected_text = "Entry added successfully!"
        assert expected_text in success_text, f"Expected '{expected_text}', got '{success_text}'"




        



