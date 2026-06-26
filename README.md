# Lead Contact Extractor (Python)

A command-line tool that fetches a list of websites concurrently and extracts contact
details (email addresses and phone numbers) into a CSV. Standard library only.

- Concurrent fetching with ThreadPoolExecutor
- Email and phone extraction via regex, with de-duplication and junk filtering
- argparse CLI, charset-aware decoding, per-URL error isolation, CSV output

## Run
python3 extract_contacts.py --urls sites.txt --out contacts.csv
python3 extract_contacts.py https://example.com https://another.com
