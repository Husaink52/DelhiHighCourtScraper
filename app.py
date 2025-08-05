# app.py
import json
import requests
from urllib.parse import urlparse, unquote
from flask import Flask, render_template, request, redirect, Response, url_for
from scraper import fetch_case_details
from models import init_db, log_query, get_all_queries

app = Flask(__name__)
init_db()  # ensure DB/tables exist

# --- Index / Search form with your provided case_type list ---
@app.route('/', methods=['GET'])
def index():
    case_types = [
        'Crl.A.', 'Crl.M.C.', 'Bail Appl.', 'WP(Crl.)', 'Tr.P.(Crl.)',
        'Crl.Rev.P.', 'Crl.Ref.', 'Crl.L.P.', 'Crl.M.A.', 'Crl.AC',
        'Crl.M.B.', 'Crl.Pet.', 'Crl.Misc.', 'Crl.Appeal', 'Crl.Case',
        'Crl.S.A.', 'Crl.C.', 'Crl.W.P.', 'Crl.Revision', 'Crl.Tribunal',
        'Criminal Appeal', 'C.M.P.', 'MACA', 'Crl.O.P.', 'CR',
        'Misc.Crl.', 'WP', 'W.P.(C)'
    ]
    return render_template('index.html', case_types=case_types)


# --- Search handler ---
@app.route('/search', methods=['POST'])
def search():
    case_type = request.form.get('case_type', '').strip()
    case_number = request.form.get('case_number', '').strip()
    case_year = request.form.get('case_year', '').strip()

    if not (case_type and case_number and case_year):
        return render_template('error.html', message="Please fill all fields (Case Type, Number, and Year).")

    # Call your provided scraper (Selenium + Tesseract)
    result = fetch_case_details(case_type, case_number, case_year)

    # Log the query + full returned dict (as JSON). Logging failure shouldn't block UI.
    try:
        log_query(case_type, case_number, case_year, json.dumps(result))
    except Exception as e:
        print("Warning: failed to log query:", e)

    # If scraper says success and returns a pdf_link — redirect directly to it
    if result.get('success') and result.get('pdf_link'):
        return redirect(result['pdf_link'])

    # If success but no pdf_link -> show results page (the template handles optional fields)
    if result.get('success'):
        return render_template('results.html', data=result)

    # Otherwise show an error page
    return render_template('error.html', message=result.get('error', 'Unknown error occurred'))


# --- History page: shows past queries from the DB ---
@app.route('/history', methods=['GET'])
def history():
    try:
        rows = get_all_queries()
    except Exception as e:
        print("Failed to fetch history:", e)
        rows = []

    # `get_all_queries()` should return an iterable of dicts with keys:
    # id, case_type, case_number, case_year, timestamp, response_json, response_parsed
    return render_template('history.html', history=rows)


# --- Optional: proxy/download a PDF via the server
# Example usage from template: /download_pdf?url=<pdf_url>
@app.route('/download_pdf', methods=['GET'])
def download_pdf():
    url = request.args.get('url', '')
    if not url:
        return render_template('error.html', message="No URL provided to download.")

    # Basic safety: only allow http(s) URLs
    parsed = urlparse(url)
    if parsed.scheme not in ('http', 'https'):
        return render_template('error.html', message="Invalid URL scheme.")

    # Optional: prevent very long/complex URLs or rewrite (anti-ssrf)
    # You can add host whitelist logic here if desired.

    try:
        # Stream the remote PDF and forward headers/content
        resp = requests.get(url, stream=True, timeout=20)
        resp.raise_for_status()

        content_type = resp.headers.get('Content-Type', 'application/pdf')
        content_length = resp.headers.get('Content-Length', None)

        def generate():
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    yield chunk

        # Determine a filename if possible
        filename = None
        cd = resp.headers.get('content-disposition')
        if cd and 'filename=' in cd:
            # crude parse
            filename = cd.split('filename=')[-1].strip('"; ')
        else:
            # fallback to last path segment
            filename = unquote(parsed.path.split('/')[-1]) or 'case.pdf'

        headers = {}
        if content_length:
            headers['Content-Length'] = content_length
        headers['Content-Disposition'] = f'inline; filename="{filename}"'

        return Response(generate(), headers=headers, content_type=content_type)
    except Exception as e:
        print("Error proxying PDF:", e)
        return render_template('error.html', message="Failed to download PDF.")


# --- Error handler example ---
@app.errorhandler(500)
def server_error(e):
    return render_template('error.html', message="Internal Server Error"), 500


if __name__ == '__main__':
    # In production, use a WSGI server; debug True is convenient for local dev
    app.run(debug=True, host='0.0.0.0', port=5000)
