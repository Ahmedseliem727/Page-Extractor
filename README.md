# Web Scraper — Streamlit

A small browser-based scraper that accepts URL lists, extracts text from a CSS-selected section (or the whole page), supports a configurable delay/retries/proxy, and exports results to Excel.

## Run locally

1. Install Python 3.10 or newer.
2. Extract this ZIP and open a terminal in the project folder.
3. Create and activate a virtual environment (recommended):
   - Windows: `python -m venv .venv` then `.venv\Scripts\activate`
   - macOS/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
4. Install packages: `pip install -r requirements.txt`
5. Start the app: `streamlit run app.py`
6. Open the local URL Streamlit prints (usually `http://localhost:8501`) in Chrome.

## Deploy with GitHub + Streamlit Community Cloud

1. Create a GitHub repository and upload `app.py`, `requirements.txt`, and this README.
2. In Streamlit Community Cloud, choose **Create app**, connect the repository, and select `app.py` as the entry point.
3. Deploy. The app opens in Chrome at its hosted URL.

Note: on cloud hosting, requests originate from the cloud server, not your computer. Some sites may block cloud IP ranges.

## How to use

- Paste one URL per line, or upload CSV/XLSX. The URL column is preferred; if absent, the first column is used.
- Enter a CSS selector such as `.article-body`, `#content`, or `article`. Leave blank to collect all page text.
- Set delay, timeout, retry count, and an optional proxy URL.
- Click **Start scraping**, review the results, and download the Excel workbook.

## Proxy format

Examples:
- `http://proxy.example:8080`
- `http://username:password@proxy.example:8080`
- `https://proxy.example:8443`

Use a proxy only when you have permission to use it. Avoid committing proxy credentials to GitHub. The proxy field is password-masked in the app.

## Limitations and responsible use

- This starter uses `requests` and BeautifulSoup. It reads HTML returned by the server; it does not execute JavaScript. Sites that render content client-side may need a browser automation implementation.
- It does not bypass login pages, CAPTCHAs, paywalls, or access controls.
- Respect the target site's terms, robots.txt, rate limits, and applicable law. Use reasonable delays.
- The app runs one URL at a time to keep the request rate predictable.
