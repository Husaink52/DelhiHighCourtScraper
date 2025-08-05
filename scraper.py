import time
import pytesseract
import cv2
from PIL import Image
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

def fetch_case_details(case_types, case_number, case_year, max_attempts=3):
    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    chrome_driver_path = r"C:\WebDrivers\chromedriver-win64\chromedriver.exe"

    options = Options()
    options.binary_location = chrome_path
    options.add_argument('--headless')  # Enable for headless scraping
    options.add_argument('--disable-gpu')
    options.add_argument('--no-sandbox')
    options.add_argument('--window-size=1920,1080')

    service = Service(chrome_driver_path)
    driver = webdriver.Chrome(service=service, options=options)

    try:
        print("🌐 Opening Delhi High Court website...")
        driver.get("https://delhihighcourt.nic.in/app/get-case-type-status")

        print("⏳ Waiting for dropdown...")
        dropdown = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.ID, 'case_type'))
        )
        Select(dropdown).select_by_visible_text(case_types)

        driver.find_element(By.ID, 'case_number').send_keys(case_number)
        driver.find_element(By.ID, 'case_year').send_keys(case_year)

        for attempt in range(1, max_attempts + 1):
            print(f"🔁 Attempt {attempt} to solve CAPTCHA")

            captcha_element = driver.find_element(By.ID, "captcha-code")
            captcha_element.screenshot("captcha.png")

            img = cv2.imread("captcha.png")
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)

            custom_config = r'--psm 8 -c tessedit_char_whitelist=0123456789'
            captcha_text = pytesseract.image_to_string(thresh, config=custom_config).strip()
            print("🧠 Extracted CAPTCHA:", captcha_text)

            driver.find_element(By.ID, "captchaInput").clear()
            driver.find_element(By.ID, "captchaInput").send_keys(captcha_text)

            driver.find_element(By.ID, 'search').click()

            try:
                WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.XPATH, '//*[@id="caseTable"]/tbody/tr[1]/td[2]/a[2]'))
                )
                break  # Successfully passed captcha
            except:
                print("❌ CAPTCHA likely failed, retrying...")
                continue

        else:
            return {"success": False, "error": "Failed to solve CAPTCHA after multiple attempts"}

        # Click to expand
        driver.find_element(By.XPATH, '//*[@id="caseTable"]/tbody/tr[1]/td[2]/a[2]').click()

        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, '//*[@id="caseTable"]/tbody/tr[1]/td[2]/a'))
        )

        pdf_link = driver.find_element(By.XPATH, '//*[@id="caseTable"]/tbody/tr[1]/td[2]/a').get_attribute('href')
        print(f"✅ PDF URL found: {pdf_link}")

        return {
            "success": True,
            "case_type": case_types,
            "case_number": case_number,
            "case_year": case_year,
            "pdf_link": pdf_link
        }

    except Exception as e:
        print(f"❌ Error: {e}")
        return {"success": False, "error": str(e)}

    finally:
        driver.quit()
