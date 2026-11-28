import io
import time
from urllib.parse import urlparse

import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup
from requests.exceptions import RequestException
from playwright.sync_api import sync_playwright


st.set_page_config(page_title="Web Scraper", page_icon="🕸️", layout="wide")
st.title("🕸️ Web Scraper")
st.caption("Collect text from selected webpage sections and export it to Excel.")

with st.sidebar:
    st.header("Scraping settings")
    delay = st.number_input("Delay between links (seconds)", min_value=0.0, max_value=3600.0, value=3.0, step=1.0)
    timeout = st.number_input("Request timeout (seconds)", min_value=5, max_value=180, value=30, step=5)
    retries = st.number_input("Retries per link", min_value=0, max_value=10, value=2, step=1)
    proxy_url = st.text_input("Proxy URL (optional)", placeholder="http://user:password@host:port", type="password")
    verify_tls = st.checkbox("Verify TLS certificates", value=True)
    st.caption("Use proxies only when authorized. This tool does not bypass logins, CAPTCHAs, or access controls.")

left, right = st.columns([1, 1])
with left:
    st.subheader("1. Add links")
    pasted_urls = st.text_area(
        "Paste one URL per line",
        placeholder="https://example.com/article-1\nhttps://example.com/article-2",
        height=170,
    )
    uploaded = st.file_uploader("Or upload a CSV / Excel file with a URL column", type=["csv", "xlsx", "xls"])
with right:
    st.subheader("2. Choose section")
    selector = st.text_input(
        "CSS selector",
        placeholder=".article-body",
        help="Examples: .article-body, #main-content, article. Leave blank to extract visible page text.",
    )
    st.caption("If a selector matches multiple sections, their text is combined. CSS selectors vary by website.")
    st.subheader("3. Run")
    start = st.button("Start scraping", type="primary", use_container_width=True)

def normalize_url(value):
    value = str(value).strip()
    if not value:
        return None
    if not urlparse(value).scheme:
        value = "https://" + value
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return value

def get_urls():
    urls = []
    if pasted_urls.strip():
        urls.extend(pasted_urls.splitlines())
    if uploaded is not None:
        try:
            if uploaded.name.lower().endswith(".csv"):
                df = pd.read_csv(uploaded)
            else:
                df = pd.read_excel(uploaded)
            candidates = [c for c in df.columns if str(c).strip().lower() in ("url", "urls", "link", "links", "website")]
            col = candidates[0] if candidates else df.columns[0]
            urls.extend(df[col].dropna().astype(str).tolist())
        except Exception as exc:
            st.error(f"Could not read the uploaded file: {exc}")
            return []
    normalized = []
    seen = set()
    for item in urls:
        url = normalize_url(item)
        if url and url not in seen:
            normalized.append(url)
            seen.add(url)
    return normalized

def scrape_one(url, selector, timeout, retries,
               proxy_url, verify_tls):

    last_error = ""

    for attempt in range(retries + 1):
        try:
            with sync_playwright() as p:

                launch_options = {
                    "headless": True
                }

                if proxy_url:
                    launch_options["proxy"] = {
                        "server": proxy_url
                    }

                browser = p.chromium.launch(
                    **launch_options
                )

                try:
                    page = browser.new_page()

                    page.set_default_timeout(
                        timeout * 1000
                    )

                    page.goto(
                        url,
                        wait_until="domcontentloaded",
                        timeout=timeout * 1000
                    )

                    if selector.strip():
                        page.locator(selector).first.wait_for(
                            state="attached"
                        )

                        text = page.locator(
                            selector
                        ).all_text_contents()

                        text = "\n\n".join(
                            item.strip()
                            for item in text
                            if item.strip()
                        )

                        if not text:
                            return {
                                "URL": url,
                                "Status": "No text found",
                                "Text": "",
                                "Error": "The selector matched, but no text was found."
                            }

                    else:
                        text = page.locator(
                            "body"
                        ).inner_text()

                    return {
                        "URL": url,
                        "Status": "OK",
                        "Text": text,
                        "Error": ""
                    }

                finally:
                    browser.close()

        except Exception as exc:
            last_error = str(exc)

            if attempt < retries:
                time.sleep(min(2 ** attempt, 10))

    return {
        "URL": url,
        "Status": "Failed",
        "Text": "",
        "Error": last_error
    }

if start:
    urls = get_urls()
    if not urls:
        st.error("Add at least one valid URL or upload a file containing URLs.")
    else:
        results = []
        progress = st.progress(0)
        status = st.empty()
        table = st.empty()
        for index, url in enumerate(urls):
            status.info(f"Processing {index + 1} of {len(urls)}: {url}")
            result = scrape_one(url, selector, int(timeout), int(retries), proxy_url.strip() or None, verify_tls)
            results.append(result)
            table.dataframe(pd.DataFrame(results), use_container_width=True, hide_index=True)
            progress.progress((index + 1) / len(urls))
            if index < len(urls) - 1 and delay:
                time.sleep(delay)

        results_df = pd.DataFrame(results)
        st.session_state["scrape_results"] = results_df
        status.success(f"Finished. {sum(r['Status'] == 'OK' for r in results)} successful, {sum(r['Status'] != 'OK' for r in results)} with issues.")

if "scrape_results" in st.session_state:
    results_df = st.session_state["scrape_results"]
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        results_df.to_excel(writer, index=False, sheet_name="Scraped text")
        pd.DataFrame({
            "Metric": ["Total URLs", "Successful", "With issues"],
            "Count": [len(results_df), int((results_df["Status"] == "OK").sum()), int((results_df["Status"] != "OK").sum())],
        }).to_excel(writer, index=False, sheet_name="Summary")
    st.download_button(
        "Download Excel results",
        data=buffer.getvalue(),
        file_name="scraped_results.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )
    st.subheader("Results")
    st.dataframe(results_df, use_container_width=True, hide_index=True)

st.divider()
st.caption("Use responsibly: respect website terms, robots.txt, rate limits, and applicable law. Some sites require JavaScript or block automated requests; this basic version retrieves server-delivered HTML.")
