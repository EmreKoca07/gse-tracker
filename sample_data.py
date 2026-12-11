"""
sample_data.py
--------------
Fills an empty database with EXAMPLE data for the demonstration.
All equipment, findings, names and report references are invented: NOT real TNO data.
"""

from datetime import date, timedelta
import database as db


def d(days):
    """A date 'days' from today, as YYYY-MM-DD (negative = in the past)."""
    return (date.today() + timedelta(days=days)).isoformat()


EQUIPMENT = [
    # eq_id,     name,                        type,                site,                       responsible
    ("MGSE-01", "Instrument lifting frame",  "MGSE (mechanical)", "Delft – Integration hall", "A. de Vries"),
    ("MGSE-02", "Transport container",       "MGSE (mechanical)", "Noordwijk – Test centre",  "A. de Vries"),
    ("MGSE-03", "Handling trolley",          "MGSE (mechanical)", "Delft – Integration hall", "P. Smit"),
    ("EGSE-01", "Instrument test rack",      "EGSE (electrical)", "Delft – Test lab",         "M. Bakker"),
    ("EGSE-02", "Power supply unit",         "EGSE (electrical)", "Noordwijk – Test centre",  "M. Bakker"),
    ("OGSE-01", "Optical alignment bench",   "OGSE (optical)",    "Delft – Optics lab",       "L. Jansen"),
    ("OGSE-02", "Calibration light source",  "OGSE (optical)",    "External supplier",        "L. Jansen"),
    ("OTH-01",  "Nitrogen purge unit",       "Other",             "Delft – Integration hall", "P. Smit"),
]

# Earlier movements, so the location history is not empty.
MOVEMENTS = [
    ("MGSE-02", "Noordwijk – Test centre", "A. de Vries", "For thermal vacuum test"),
    ("EGSE-02", "Noordwijk – Test centre", "M. Bakker",   "Supports test campaign"),
    ("OGSE-02", "External supplier",       "L. Jansen",   "Sent for repair"),
]

FINDINGS = [
    # eq_id,    description,                                       category,        priority, status,        owner,         due,    ref
    ("MGSE-01", "No recorded date of the last load test",          "Safety",        "High",   "Open",        "A. de Vries", d(-5),  "Sec. 3.1"),
    ("MGSE-01", "Lifting procedure not in English",                "Documentation", "Medium", "In progress", "E. Koca (intern)", d(20),  "Sec. 3.1"),
    ("MGSE-02", "Shock sensor in container not calibrated",        "Calibration",   "High",   "In progress", "",            d(10),  "Sec. 3.2"),
    ("MGSE-02", "Packing instruction missing",                     "Documentation", "Low",    "Open",        "P. Smit",     "",     "Sec. 3.2"),
    ("MGSE-03", "Wheel brakes show wear",                          "Maintenance",   "Medium", "Done",        "P. Smit",     d(-30), "Sec. 3.3"),
    ("EGSE-01", "Wiring diagram does not match the current rack",  "Documentation", "High",   "Open",        "E. Koca (intern)", d(15),  "Sec. 4.1"),
    ("EGSE-01", "No over-voltage protection on test outputs",      "Design",        "High",   "Open",        "M. Bakker",   "",     "Sec. 4.1"),
    ("EGSE-02", "Calibration certificate expired",                 "Calibration",   "Medium", "Done",        "M. Bakker",   d(-12), "Sec. 4.2"),
    ("OGSE-01", "Alignment procedure has no tolerance values",     "Procedure",     "Medium", "Open",        "E. Koca (intern)", d(30),  ""),
    ("OGSE-01", "Bench cover not cleanroom compatible",            "Design",        "Low",    "Open",        "L. Jansen",   d(60),  "Sec. 5.1"),
    ("OGSE-02", "Lamp hours not logged",                           "Maintenance",   "Low",    "In progress", "L. Jansen",   d(25),  "Sec. 5.2"),
    ("OTH-01",  "Gas flow alarm not tested regularly",             "Safety",        "High",   "Open",        "P. Smit",     d(-2),  "Sec. 6.1"),
]

# Findings reported by people on site (through the phone form), waiting for review.
REPORTS = [
    ("MGSE-02", "Strap on the container lid is torn",  "Safety",      "Noordwijk – Test centre", "J. Visser"),
    ("OTH-01",  "Pressure gauge glass is cracked",     "Maintenance", "Delft – Integration hall", "S. Mulder"),
]


def load_sample_data(conn):
    """Only fill the database if it is still empty."""
    if db.list_equipment(conn):
        return
    for eq_id, name, gse_type, site, resp in EQUIPMENT:
        db.add_equipment(conn, eq_id, name, gse_type, "Delft – Integration hall", resp)
        if site != "Delft – Integration hall":
            note = next((n for e, s, u, n in MOVEMENTS if e == eq_id), "")
            db.move_equipment(conn, eq_id, site, resp, note)
    for eq_id, desc, cat, prio, status, owner, due, ref in FINDINGS:
        db.add_finding(conn, {"eq_id": eq_id, "description": desc, "category": cat, "priority": prio,
                              "status": status, "owner": owner, "due_date": due, "report_ref": ref,
                              "source": "Audit report"}, user="Example data")
    for eq_id, desc, cat, site, person in REPORTS:
        db.add_finding(conn, {"eq_id": eq_id, "description": desc, "category": cat, "status": "Submitted",
                              "source": "Reported by user", "reported_by": person, "site": site}, user=person)
