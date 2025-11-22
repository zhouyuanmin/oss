from __future__ import annotations

import argparse
import io
import os
from pprint import pprint

import requests
from dotenv import load_dotenv


def build_payload(size: int) -> bytes:
    pattern = b"FastAPI file service test payload.\n"
    repeats = max(1, size // len(pattern))
    return (pattern * repeats)[:size]


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(description="Test the FastAPI file upload endpoint.")
    parser.add_argument(
        "--url",
        default=os.getenv("TEST_UPLOAD_URL", "http://127.0.0.1:8000/upload"),
        help="Upload API endpoint URL.",
    )
    parser.add_argument(
        "--path",
        default=os.getenv("TEST_UPLOAD_PATH", "files"),
        choices=["files", "storage", "default", "tmp"],
        help="Target storage path.",
    )
    parser.add_argument(
        "--filename",
        default="sample.txt",
        help="Original filename to send with the upload.",
    )
    parser.add_argument(
        "--size",
        type=int,
        default=256,
        help="Payload size in bytes for the synthetic test file.",
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Attempt to download the file after upload to verify availability.",
    )

    args = parser.parse_args()

    payload = build_payload(args.size)
    files = {"file": (args.filename, io.BytesIO(payload), "application/octet-stream")}
    data = {"filename": args.filename, "path": args.path}

    response = requests.post(args.url, data=data, files=files, timeout=30)
    print(f"Upload status: {response.status_code}")

    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        print(f"Upload failed: {exc}")
        print("Response body:", response.text)
        return

    body = response.json()
    print("Upload response:")
    pprint(body)

    if args.download:
        download_url = body.get("url")
        if not download_url:
            print("No download URL returned; skipping download check.")
            return

        download_resp = requests.get(download_url, timeout=30)
        print(f"Download status: {download_resp.status_code}")
        if download_resp.ok:
            print(f"Downloaded {len(download_resp.content)} bytes.")
        else:
            print("Download failed:", download_resp.text)


if __name__ == "__main__":
    main()
