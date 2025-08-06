# Court-Data Fetcher & Mini-Dashboard

**Simple web app (Flask)** that lets a user search for a case on the Delhi High Court website by selecting a case type, entering a case number and year, then:

* runs a Selenium + Tesseract-based scraper to perform the search on the court website,
* tries to solve the on-page CAPTCHA using OCR,
* if a case PDF link is found, automatically redirects the browser to the PDF,
* logs each query and the scraper response into a local SQLite database,
* provides a small UI to view search history and simple results.

This repo is a minimal, demo-ready prototype intended to meet the functional requirements of the assignment with a small code footprint.

---

## Table of Contents

* [What it does](#what-it-does)
* [Project structure](#project-structure)
* [Quick start (run locally)](#quick-start-run-locally)
* [Environment / config](#environment--config)
* [How the scraper works (detailed)](#how-the-scraper-works-detailed)

  * Overview
  * Code walk-through (sections)
  * CAPTCHA strategy & limitations
* [Technologies used](#technologies-used)
* [Database (logging)](#database-logging)
* [Security & deployment notes](#security--deployment-notes)
* [Troubleshooting & tips](#troubleshooting--tips)
* [License](#license)

---

## What it does

1. Presents a simple HTML form (case type dropdown, case number, filing year).
2. Submits form to a Flask backend.
3. Backend calls `fetch_case_details(case_type, case_number, case_year)` in `scraper.py`.
4. `scraper.py` opens the Delhi High Court search page, fills the form, attempts OCR on the CAPTCHA, submits, and parses results.
5. If a PDF link is found, the Flask app redirects the user to the PDF immediately. Otherwise, it shows parsed details (if any).
6. Every query (and the scraper's returned JSON) is saved to a local SQLite DB (`court_queries.db`) for history/audit.

---

## Project structure

```
court-data-fetcher/
├── app.py                 # Flask app (routes, redirect-to-PDF, history, PDF proxy)
├── scraper.py             # Selenium + pytesseract scraper (you provided)
├── models.py              # SQLite helpers: init_db, log_query, get_all_queries
├── requirements.txt
├── templates/
│   ├── index.html
│   ├── results.html
│   ├── history.html
│   └── error.html
├── static/
│   └── style.css
└── README.md
```

---

## Quick start (run locally)

1. **Install system deps**:

   * **Chrome** browser installed.
   * **ChromeDriver** matching the Chrome version (download and place on disk).
   * **Tesseract OCR** installed (the pip package `pytesseract` is a wrapper — you still need the Tesseract binary).

2. **Python dependencies**:

```bash
python -m venv venv
source venv/bin/activate       # macOS / Linux
venv\Scripts\activate.bat      # Windows

pip install -r requirements.txt
```

`requirements.txt` includes:

```
Flask
selenium
pytesseract
opencv-python
Pillow
requests
```

3. **Configure paths** in `scraper.py` (or use environment variables if you update it to read env vars):

* Chrome binary path (`chrome_path`)
* ChromeDriver path (`chrome_driver_path`)
* Tesseract binary path (`pytesseract.pytesseract.tesseract_cmd = ...`)

4. **Run the app**:

```bash
python app.py
```

Open `http://127.0.0.1:5000/` in your browser.

---

## Environment / config

Currently paths are hard-coded in `scraper.py`. For portability you should replace with environment variables — sample `.env.example` keys you can create:

```ini
CHROME_PATH="C:\Program Files\Google\Chrome\Application\chrome.exe"
CHROMEDRIVER_PATH="C:\WebDrivers\chromedriver-win64\chromedriver.exe"
TESSERACT_CMD="C:\Program Files\Tesseract-OCR\tesseract.exe"
```

If you want, I can update `scraper.py` to read these from `os.environ`.

---

## How the scraper works (detailed)

### Overview

The scraper (`scraper.py`) is implemented with **Selenium WebDriver (Chrome)** for automating the browser, and **Tesseract OCR** (via `pytesseract`) to attempt solving the visual CAPTCHA on the Delhi High Court case search page. It:

1. Opens the court search page.
2. Selects case type from dropdown, inputs case number and year.
3. Locates the CAPTCHA element, saves it as an image, and runs OpenCV preprocessing + Tesseract OCR to read digits.
4. Enters the OCR text into the CAPTCHA field and submits the search.
5. Waits for results; retries CAPTCHA a few times if it fails.
6. If successful, expands the first result row and grabs the PDF link.
7. Returns a dictionary with keys such as `success`, `case_type`, `case_number`, `case_year`, and `pdf_link` (and optionally `raw_html` if you add it).

---

### Scraper code — section-by-section explanation

Below is a conceptual walk-through of the main parts of your `scraper.py`. (I explain what each block does and why.)

> **Header / imports**

```py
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
```

* `selenium` automates Chrome to interact with the Delhi High Court site (fills form, clicks buttons).
* `pytesseract` is a Python wrapper for the Tesseract OCR binary (used to read CAPTCHA).
* `cv2` (OpenCV) is used to pre-process the CAPTCHA image for better OCR (grayscale, threshold).
* `PIL.Image` can be used if screenshots are manipulated via Pillow (your code saves screenshot via Selenium element `.screenshot()` which outputs PNG).
* `WebDriverWait`, `EC` and `Select` are Selenium helpers for stable interactions.

> **Tesseract command path**

```py
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
```

* Sets the path to the system Tesseract binary. Without this, `pytesseract` won't be able to call Tesseract (Windows typically needs explicit path). Update for other OS.

> **Main function signature**

```py
def fetch_case_details(case_types, case_number, case_year, max_attempts=3):
```

* `case_types`, `case_number`, `case_year` are required inputs from the web form.
* `max_attempts` controls how many times the OCR will try to solve the CAPTCHA.

> **Chrome & ChromeDriver paths and options**

```py
chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
chrome_driver_path = r"C:\WebDrivers\chromedriver-win64\chromedriver.exe"

options = Options()
options.binary_location = chrome_path
options.add_argument('--headless')
options.add_argument('--disable-gpu')
options.add_argument('--no-sandbox')
options.add_argument('--window-size=1920,1080')

service = Service(chrome_driver_path)
driver = webdriver.Chrome(service=service, options=options)
```

* Points Selenium to the Chrome binary and the chromedriver executable.
* Runs Chrome in **headless** mode by default (no GUI). If CAPTCHA is more reliably solved with a visible browser, remove `--headless` for debugging.

> **Open the target URL & populate the form**

```py
driver.get("https://delhihighcourt.nic.in/app/get-case-type-status")
dropdown = WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.ID, 'case_type')))
Select(dropdown).select_by_visible_text(case_types)
driver.find_element(By.ID, 'case_number').send_keys(case_number)
driver.find_element(By.ID, 'case_year').send_keys(case_year)
```

* Navigates to the Delhi High Court search page.
* Waits for the `case_type` dropdown, selects the visible label matching `case_types`.
* Fills the two text inputs.

> **CAPTCHA handling loop (attempts)**

```py
for attempt in range(1, max_attempts + 1):
    captcha_element = driver.find_element(By.ID, "captcha-code")
    captcha_element.screenshot("captcha.png")

    img = cv2.imread("captcha.png")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)

    custom_config = r'--psm 8 -c tessedit_char_whitelist=0123456789'
    captcha_text = pytesseract.image_to_string(thresh, config=custom_config).strip()

    driver.find_element(By.ID, "captchaInput").clear()
    driver.find_element(By.ID, "captchaInput").send_keys(captcha_text)
    driver.find_element(By.ID, 'search').click()

    try:
        WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.XPATH, '//*[@id="caseTable"]/tbody/tr[1]/td[2]/a[2]')))
        break
    except:
        continue
```

* For each attempt:

  * Takes a screenshot of the CAPTCHA element and saves `captcha.png`.
  * Loads it with OpenCV and converts to grayscale.
  * Applies a binary threshold to simplify the image to black & white — reduces noise and often helps OCR.
  * Calls Tesseract with `--psm 8` (treat image as a single word) and limits characters to digits only (`tessedit_char_whitelist=0123456789`) because most CAPTCHAs are numeric.
  * Inputs the OCR result into the CAPTCHA field and clicks the search button.
  * Waits briefly for a DOM element that indicates success (presence of a specific result-row link).
  * If the expected element appears, the loop breaks (success); if not, it retries until `max_attempts` exhausted.

> **After successful search — expand and grab PDF link**

```py
driver.find_element(By.XPATH, '//*[@id="caseTable"]/tbody/tr[1]/td[2]/a[2]').click()
WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH, '//*[@id="caseTable"]/tbody/tr[1]/td[2]/a')))
pdf_link = driver.find_element(By.XPATH, '//*[@id="caseTable"]/tbody/tr[1]/td[2]/a').get_attribute('href')
```

* Clicks the UI element that expands/clicks the result to reveal the PDF link.
* Waits for the PDF link element to be present and extracts the `href`.

> **Return value & cleanup**

```py
return {
    "success": True,
    "case_type": case_types,
    "case_number": case_number,
    "case_year": case_year,
    "pdf_link": pdf_link
}
...
finally:
    driver.quit()
```

* Returns a dictionary indicating success and the extracted `pdf_link`.
* Always calls `driver.quit()` to close the browser and free resources.

---

### CAPTCHA strategy & limitations

* **Approach used**: element screenshot → OpenCV preprocessing (grayscale + threshold) → Tesseract OCR with numeric whitelist → attempt submission → retry if necessary.
* **Why it works sometimes**: Many court CAPTCHAs are simple numeric images where aggressive thresholding removes noise and Tesseract reads digits reliably.
* **Why it can fail**:

  * More advanced CAPTCHAs use distortion, background noise, or non-digit characters that break OCR.
  * IP- or behavior-based anti-bot systems (rate limits, JS challenges) may block headless browsers.
  * Headless mode sometimes renders fonts/antialiasing differently → OCR accuracy drops; running with a visible browser often improves results.
* **Alternatives if OCR fails often**:

  * Use a paid CAPTCHA-solving service (2Captcha, Anti-Captcha) — requires integration and cost.
  * Manual human-in-the-loop (display CAPTCHA to the user to type).
  * Use a browser automation approach that replicates real-user interaction (vary user-agent, add delays, mouse movements), but this still may violate the target website’s terms of use.

> **Important note**: automated CAPTCHA circumvention may violate the target site's terms of service. Document this in your README and the project submission.

---

## Technologies used

* **Python 3.x**
* **Flask** — minimal web framework for the UI and routes.
* **Selenium (ChromeDriver)** — browser automation to fill the court search form and navigate results.
* **Tesseract OCR (`pytesseract`)** — OCR to try reading the CAPTCHA.
* **OpenCV (`opencv-python`)** — pre-processing CAPTCHA images for better OCR results.
* **Pillow (PIL)** — image utilities (if needed).
* **SQLite** — local database to log queries (`models.py`).
* **Requests** — used in `app.py` (optional) to proxy/download PDF content.

---

## Database (logging)

The app uses a single SQLite DB file `court_queries.db`, table `queries`:

| column         | type                                   |
| -------------- | -------------------------------------- |
| id             | integer (PK)                           |
| case\_type     | text                                   |
| case\_number   | text                                   |
| case\_year     | text                                   |
| timestamp      | text (UTC ISO)                         |
| response\_json | text (JSON dumped result from scraper) |

`models.py` has helpers to initialize the DB, to insert rows (`log_query`) and to fetch recent queries (`get_all_queries`).

---

## Security & deployment notes

* The `/download_pdf` proxy in `app.py` is **convenience only**. In a production environment:

  * Add host whitelisting (only accept downloads from `delhihighcourt.nic.in` or the court's domains).
  * Add rate-limiting and request-size limits.
  * Run Flask behind a proper WSGI server (Gunicorn/uvicorn) and a reverse proxy (Nginx).
* Keep your ChromeDriver and Chrome versions in sync; mismatches create brittle failures.
* If deploying to a server, install Tesseract there and update paths accordingly.
* Make sure not to commit system paths or secrets into public repos.

---

## Troubleshooting & tips

* **OCR returns empty or wrong characters**:

  * Try **removing `--headless`** in `scraper.py` to see the browser and CAPTCHA rendered.
  * Tweak the OpenCV preprocessing (adaptive threshold, blur) for better OCR.
  * Increase `max_attempts` temporarily.
* **ChromeDriver errors**:

  * Ensure ChromeDriver version matches installed Chrome.
  * Confirm `chrome_path` and `chrome_driver_path` point to actual files.
* **Tesseract not found**:

  * Install Tesseract, set `pytesseract.pytesseract.tesseract_cmd` to the binary path (Windows). On Linux/Mac, ensure `tesseract` is in PATH.
* **Empty results or different selectors**:

  * The Delhi HC site may change DOM structure; update the XPaths/IDs in `scraper.py` accordingly.
* **Site blocks headless or bot traffic**:

  * Try running a non-headless browser for debugging.
  * Add small random delays and realistic user-agent strings to reduce bot-like behavior.

---

## Demo suggestions

* Start the app locally, run with a known case you used during development to show:

  1. Form submission.
  2. OCR attempts logged in console.
  3. Auto-redirect to a PDF when found.
  4. How queries appear in the History page.
* Keep the demo under 5 minutes — highlight the end-to-end flow.

The project has been created using Windsurf and ChatGPT for the structure and coding assistance throughout the project.
---

## License

This project is provided under the **MIT License**. See `LICENSE` for details.

