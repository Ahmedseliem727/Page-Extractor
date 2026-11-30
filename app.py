import io
import time
import subprocess
import sys
from urllib.parse import urlparse

import pandas as pd
import streamlit as st
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

st.set_page_config(page_title="Web Scraper", page_icon="🕸️", layout="wide")
st.title("Web Scraper")
st.caption("Scrape selected page content from multiple URLs and export it to Excel.")

with st.sidebar:
    st.header("Scraping settings")
    selector = st.text_input("CSS selector", value="body", help="Examples: h1, .product-title, #main, .price")
    delay = st.number_input("Delay between URLs (seconds)", min_value=0.0, max_value=60.0, value=2.0, step=0.5)
    timeout = st.number_input("Page timeout (seconds)", min_value=5, max_value=180, value=45, step=5)
    proxy = st.text_input("Optional proxy server", placeholder="http://user:password@host:port")
    headless = st.checkbox("Run browser headless", value=True)
    st.caption("Use only on sites you are authorized to access. Respect site terms and rate limits.")

st.subheader("URLs")
url_text = st.text_area(
    "Paste one URL per line",
    placeholder="https://example.com/page-1\nhttps://example.com/page-2",
    height=150,
)
uploaded = st.file_uploader("Or upload a TXT/CSV file containing URLs", type=["txt", "csv"])

urls = []
if url_text.strip():
    urls.extend(line.strip() for line in url_text.splitlines() if line.strip())
if uploaded is not None:
    content = uploaded.getvalue().decode("utf-8-sig", errors="replace")
    if uploaded.name.lower().endswith(".csv"):
        try:
            df = pd.read_csv(io.StringIO(content), header=None)
            urls.extend(str(v).strip() for v in df.astype(str).values.flatten() if str(v).strip() and str(v).strip().lower() != "nan")
        except Exception:
            urls.extend(line.strip() for line in content.splitlines() if line.strip())
    else:
        urls.extend(line.strip() for line in content.splitlines() if line.strip())

# Preserve order while removing duplicates
urls = list(dict.fromkeys(urls))
urls = [u for u in urls if urlparse(u).scheme in ("http", "https") and urlparse(u).netloc]

st.write(f"**{len(urls)} valid URL(s) queued**")
if urls:
    st.dataframe(pd.DataFrame({"URL": urls}), use_container_width=True, hide_index=True)

if st.button("Start scraping", type="primary", disabled=not urls or not selector.strip()):
    results = []
    progress = st.progress(0)
    status = st.empty()

    launch_args = {"headless": headless}
    if proxy.strip():
        launch_args["proxy"] = {"server": proxy.strip()}

    try:
        # Ensure Playwright's matching Chromium build exists in the cloud runtime.
        subprocess.run([sys.executable, '-m', 'playwright', 'install', 'chromium'], check=True)
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_args)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                           "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                locale="en-US",
            )
            page = context.new_page()
            page.set_default_timeout(int(timeout * 1000))

            for i, url in enumerate(urls):
                status.info(f"Scraping {i+1}/{len(urls)}: {url}")
                row = {"URL": url, "Title": "", "Extracted text": "", "Status": ""}
                try:
                    response = page.goto(url, wait_until="domcontentloaded", timeout=int(timeout * 1000))
                    row["Title"] = page.title()
                    try:
                        page.locator(selector).first.wait_for(state="attached", timeout=min(int(timeout * 1000), 15000))
                        texts = page.locator(selector).all_inner_texts()
                        row["Extracted text"] = "\n".join(t.strip() for t in texts if t.strip())
                    except PlaywrightTimeoutError:
                        row["Status"] = "Selector not found before timeout"
                    if response is not None:
                        row["Status"] = (row["Status"] + "; " if row["Status"] else "") + f"HTTP {response.status}"
                    if not row["Status"]:
                        row["Status"] = "OK"
                except Exception as e:
                    row["Status"] = f"Error: {type(e).__name__}: {e}"
                results.append(row)
                progress.progress((i + 1) / len(urls))
                if delay and i < len(urls) - 1:
                    time.sleep(delay)

            browser.close()
    except Exception as e:
        st.error(f"Browser startup failed: {type(e).__name__}: {e}")
        st.info("On Streamlit Community Cloud, deploy with the included packages.txt and requirements.txt. They install Chromium and its system dependencies.")
        st.stop()

    result_df = pd.DataFrame(results)
    status.success("Scraping finished.")
    st.dataframe(result_df, use_container_width=True)

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        result_df.to_excel(writer, index=False, sheet_name="Scraped data")
    st.download_button(
        "Download Excel (.xlsx)",
        data=output.getvalue(),
        file_name="scraped_results.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
