# GSE Improvement Tracker (prototype)

An online tool to collect, track and check GSE findings and the location of GSE items,
for people on different sites. Made by Emre Koca with the help of AI tools.
**All data in this prototype is fictional example data.**

## How data is collected
1. **Audit report** findings are imported once (Excel import).
2. **People on site** scan the **QR code** on an item and report a problem on their phone.
3. A **reviewer** accepts each report and gives it a priority, owner and due date.
4. **Moves** of items between sites are registered, so the location is always known.
5. The **data check** and **history** keep the data correct and traceable.

## Pages
Dashboard (live, refreshes every 5 s) · Report a problem (phone form) · Review inbox ·
Findings · Equipment & locations · QR codes · Data check · History · Import / Export · How it works online

## How to run it (Windows)
1. Install Python from https://www.python.org/downloads/ (tick **"Add Python to PATH"**).
2. Unzip this folder, open it, click the address bar, type `cmd` and press Enter.
3. First time only:  `python -m pip install -r requirements.txt`
4. Start:  `python -m streamlit run app.py`  (opens in the browser; stop with Ctrl + C)

Tip for the demo: open the app in two browser windows. Report a problem in one window,
and watch it appear on the dashboard in the other window.
To start again with fresh example data, delete `gse_tracker.db`.

## From prototype to real system
Central server on the company network · central database (e.g. PostgreSQL) or SharePoint lists ·
company login (single sign-on) with roles · e-mail notifications.

## Files
`app.py` (screens) · `database.py` (database + data check) · `sample_data.py` (example data) ·
`sample_import.xlsx` (test file for the import)
