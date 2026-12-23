"""Download the two public data sources this project uses.

1. FDA medical device recalls (openFDA API): what went wrong, the root cause
   category the FDA assigned, and what the firm did about it.
2. The FDA Quality System Regulation, 21 CFR Part 820 (eCFR API), so answers
   can point to the clause a problem relates to (for example 820.100, CAPA).

Run:  python -m copilot.download

Personal data: openFDA recall records include a contact name, phone number and
street address. We never save those fields (see KEEP_FIELDS).
"""

import json
import time

import requests
from lxml import etree

from copilot.config import DATA_DIR, RECALLS_FILE, REGULATION_FILE

RECALL_API = "https://api.fda.gov/device/recall.json"
PAGE_SIZE = 1000          # openFDA maximum per request
MAX_SKIP = 25000          # openFDA does not allow skipping further than this

# Only the fields we need. Contact names, phone numbers and addresses are left out.
KEEP_FIELDS = [
    "product_res_number",      # recall number, e.g. Z-1234-2024 (our document ID)
    "event_date_initiated",
    "recall_status",
    "recalling_firm",
    "product_description",
    "reason_for_recall",
    "root_cause_description",  # FDA's root cause category, e.g. "Process control"
    "action",
    "product_code",
]

# Recalls from these years, one year per query so each query stays under MAX_SKIP.
YEARS = range(2020, 2027)

# The regulation as it stood before the 2026 QMSR rewrite. Historical recalls
# were assessed against these numbered sections (820.30, 820.100, ...).
REGULATION_URL = (
    "https://www.ecfr.gov/api/versioner/v1/full/2025-01-01/title-21.xml?part=820"
)


def download_recalls():
    """Download recalls year by year and save them as one JSON object per line."""
    count = 0
    with open(RECALLS_FILE, "w") as out:
        for year in YEARS:
            date_filter = f"event_date_initiated:[{year}-01-01 TO {year}-12-31]"
            skip = 0
            while skip <= MAX_SKIP:
                params = {"search": date_filter, "limit": PAGE_SIZE, "skip": skip}
                response = requests.get(RECALL_API, params=params, timeout=60)
                if response.status_code == 404:   # openFDA's way of saying "no more results"
                    break
                response.raise_for_status()
                results = response.json()["results"]
                for record in results:
                    kept = {field: record.get(field, "") for field in KEEP_FIELDS}
                    out.write(json.dumps(kept) + "\n")
                    count += 1
                print(f"  {year}: {skip + len(results)} recalls")
                if len(results) < PAGE_SIZE:
                    break
                skip += PAGE_SIZE
                time.sleep(0.3)  # be polite to the free API
    print(f"Saved {count} recalls to {RECALLS_FILE}")


def download_regulation():
    """Download 21 CFR Part 820 and save each section as {"section", "title", "text"}."""
    headers = {"Accept": "application/xml", "Accept-Encoding": "gzip"}
    response = requests.get(REGULATION_URL, headers=headers, timeout=60)
    response.raise_for_status()
    root = etree.fromstring(response.content)

    sections = []
    for section in root.iter("DIV8"):          # in eCFR XML, DIV8 = one section
        heading = section.findtext("HEAD", default="").strip()   # "§ 820.100 Corrective and ..."
        number = section.get("N", "")                            # "820.100"
        paragraphs = [" ".join(p.itertext()).strip() for p in section.iter("P")]
        title = heading.replace("§", "").replace(number, "").strip(" .")
        sections.append({"section": number, "title": title, "text": "\n".join(paragraphs)})

    with open(REGULATION_FILE, "w") as out:
        json.dump(sections, out, indent=1)
    print(f"Saved {len(sections)} regulation sections to {REGULATION_FILE}")


if __name__ == "__main__":
    DATA_DIR.mkdir(exist_ok=True)
    download_regulation()
    download_recalls()
