import csv
import requests
import xml.etree.ElementTree as ET
from typing import List, Dict, Optional
import json
import time

def fetch_loc_mods_xml(isbn: str) -> Optional[ET.Element]:
    """
    Call the LoC SRU URL for a given ISBN and return the XML root.
    If the server closes the connection or any network error happens,
    we log it and return None instead of crashing.
    """
    isbn = isbn.strip()
    if not isbn:
        return None

    url = (
        "http://lx2.loc.gov:210/lcdb"
        "?version=1.1"
        "&operation=searchRetrieve"
        f"&query=bath.isbn={isbn}"
        "&maximumRecords=1"
        "&recordSchema=mods"
    )

    # Simple retry loop in case of transient failures
    for attempt in range(1, 4):  # up to 3 tries
        try:
            response = requests.get(
                url,
                timeout=15,
                headers={"Connection": "close", "User-Agent": "subject-heading-script"},
            )
            # If we got a response, stop retrying
            break
        except requests.exceptions.RequestException as e:
            print(f"[LoC] Network error for ISBN {isbn} (attempt {attempt}): {e}")
            if attempt == 3:
                # Give up on this ISBN
                return None
            # Short pause before retrying
            time.sleep(5 * attempt)

    if response.status_code != 200:
        print(f"[LoC] Non-200 status {response.status_code} for ISBN {isbn}")
        return None

    try:
        root = ET.fromstring(response.text)
    except ET.ParseError as e:
        print(f"[LoC] XML parse error for ISBN {isbn}: {e}")
        return None

    # Be a little nice to the server between calls
    time.sleep(2)
    return root

def extract_subject_headings_from_mods(root: ET.Element) -> List[str]:
    """
    Extract cleaner subject headings from MODS:

    - Only use <mods:topic>, <mods:geographic>, <mods:genre>
    - Ignore <geographicCode> (which produces things like "e-ne---")
    """
    ns = {
        "zs": "http://www.loc.gov/zing/srw/",
        "mods": "http://www.loc.gov/mods/v3",
    }

    subject_headings: List[str] = []

    for mods_record in root.findall(".//mods:mods", ns):
        for subj in mods_record.findall("mods:subject", ns):
            parts: List[str] = []

            # Collect topic / geographic / genre text only
            for tag in ("topic", "geographic", "genre"):
                for child in subj.findall(f"mods:{tag}", ns):
                    text = (child.text or "").strip()
                    if text:
                        parts.append(text)

            if not parts:
                continue

            heading = " -- ".join(parts)
            if heading not in subject_headings:
                subject_headings.append(heading)

    return subject_headings


def get_subject_headings_for_isbn(isbn: str) -> List[str]:
    root = fetch_loc_mods_xml(isbn)
    if root is None:
        return []
    return extract_subject_headings_from_mods(root)



#GOOGLE_BOOKS_BASE_URL = "https://www.googleapis.com/books/v1/volumes"

def search_google_books_isbns_from_isbn(isbn: str) -> List[str]:
    isbn = isbn.strip()
    if not isbn:
        print("[Google] Empty ISBN, skipping")
        return []

    url = f"https://www.googleapis.com/books/v1/volumes?q=isbn:{isbn}"
    # print(f"[Google] Requesting URL for ISBN {isbn}:")
    # print("   ", url)

    response = requests.get(url, timeout=15)
    # print(f"[Google] HTTP status for {isbn}: {response.status_code}")

    if response.status_code != 200:
        return []

    data = response.json()
    # print("[Google] top-level keys:", list(data.keys()))
    # print("[Google] totalItems:", data.get("totalItems"))

    items = data.get("items", [])
    # print("[Google] number of items:", len(items))

    isbns: List[str] = []

    for i, item in enumerate(items, start=1):
        volume_info = item.get("volumeInfo", {})
        # print(f"[Google] Item {i} title:", volume_info.get("title"))
        identifiers = volume_info.get("industryIdentifiers", [])
        # print(f"[Google]   Raw industryIdentifiers:", identifiers)

        for ident in identifiers:
            id_type = ident.get("type")
            value = (ident.get("identifier") or "").strip()
            if id_type in {"ISBN_10", "ISBN_13"} and value and value not in isbns:
                # print(f"[Google]   Found {id_type}: {value}")
                isbns.append(value)

    # print(f"[Google] FINAL ISBN LIST from Google for {isbn}:", isbns)
    return isbns


def process_books_csv(input_csv_path: str, output_csv_path: str, error_csv_path = "unfound.csv") -> None:
    with open(input_csv_path, newline="", encoding="utf-8") as infile:
        reader = csv.DictReader(infile)

        # print("Fieldnames seen by DictReader:")
        # print(reader.fieldnames)

        # Use positions, just like your working age/title example
        # Adjust indices here if your actual file is slightly different.
        isbn_field = reader.fieldnames[1]    # "ISBN"
        title_field = reader.fieldnames[3]   # "title"
        authors_field = reader.fieldnames[4] # "authors"

        # print(f"Using fields -> ISBN: {isbn_field}, title: {title_field}, authors: {authors_field}")

        fieldnames = ["title", "authors", "subject_headings"]
        rows: List[Dict[str, str]] = []
        skipped: List[Dict[str, str]] = []

        for idx, row in enumerate(reader, start=1):
            # print(f"\n=== ROW {idx} (raw) ===")
            # print(row)

            # Now pull values by the dynamic header names
            isbn = (row.get(isbn_field) or "").strip()
            title = (row.get(title_field) or "").strip()
            authors = (row.get(authors_field) or "").strip()
            if authors.startswith("[") and authors.endswith("]"):
                authors = authors[1:-1].strip()

            # print(f"  ISBN: {isbn!r}")
            # print(f"  title: {title!r}")
            # print(f"  authors: {authors!r}")

            headings = get_subject_headings_for_isbn(isbn)

            if not headings and isbn:
                # print("  No headings from LoC, trying Google alt ISBNs...")
                alt_isbns = search_google_books_isbns_from_isbn(isbn)
                # print("  Google alt ISBNs:", alt_isbns)
                for alt in alt_isbns:
                    headings = get_subject_headings_for_isbn(alt)
                    if headings:
                        # print(f"  Got headings after trying alt ISBN {alt}")
                        break

            # print(f"  FINAL headings count: {len(headings)}")

            if not headings:
                skipped.append(
                    {
                        "title": title,
                        "authors": authors,
                        "isbn": isbn
                    }
                )
            else:
                rows.append(
                    {
                        "title": title,
                        "authors": authors,
                        "subject_headings": " | ".join(headings),
                    }
                )

    with open(output_csv_path, "w", newline="", encoding="utf-8") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    with open(error_csv_path, "w", newline="", encoding="utf-8") as outfile:
        writer = csv.DictWriter(outfile, ["title", "authors", "isbn"])
        writer.writeheader()
        writer.writerows(skipped)


# if __name__ == "__main__":
#     process_books_csv("ten_books.csv", "books_subject_headings.csv")

# if __name__ == "__main__":
#     test_isbn = "9780451523389"
#     alt_isbns = search_google_books_isbns_from_isbn(test_isbn)
#     print("ALT ISBNs:", alt_isbns)

if __name__ == "__main__":
    # 1) Path to your original Goodreads-style CSV
    input_path = "400_books.csv"  # or the actual filename you're using

    # 2) Output CSV (debug version)
    output_path = "books_with_subjects.csv"

    print("Starting CSV processing...")
    print(f"  Input:  {input_path}")
    print(f"  Output: {output_path}")

    process_books_csv(input_path, output_path)

    print("Done! Check:", output_path)

    