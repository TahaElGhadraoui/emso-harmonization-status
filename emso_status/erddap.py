"""ERDDAP access with timeouts, so one slow or broken server cannot stall a run."""
import time

import pandas as pd
import requests
from emso_metadata_harmonizer import ERDDAP
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

TIMEOUT = (10, 60)  # seconds to connect, seconds without receiving any data
MAX_DOWNLOAD_SECONDS = 180
MAX_DOWNLOAD_BYTES = 500 * 1024 * 1024
DAYS_OF_DATA = 7  # same window as the official metadata_report


class Unreachable(Exception):
    """The server did not deliver what was asked for."""


def _get(url: str, **kwargs) -> requests.Response:
    with requests.Session() as session:
        retry = Retry(total=2, backoff_factor=2, status_forcelist=(502, 503, 504),
                      allowed_methods=("GET",), raise_on_status=False)
        session.mount("https://", HTTPAdapter(max_retries=retry))
        session.mount("http://", HTTPAdapter(max_retries=retry))
        return session.get(url, timeout=TIMEOUT, **kwargs)


class Client(ERDDAP):
    """The harmonizer's ERDDAP reader, with our HTTP settings."""

    @staticmethod
    def get(url, headers=None):
        try:
            response = _get(url, headers=headers)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as e:
            raise Unreachable(str(e)) from e

    def download_recent(self, dataset_id: str, time_end: str | None, path) -> None:
        """Save the last days of a dataset as NetCDF."""
        end = pd.to_datetime(time_end, errors="coerce", utc=True)
        if pd.isna(end):
            # ERDDAP fills in the end time when it knows it, so this is a live feed
            since = f"now-{DAYS_OF_DATA}days"
        else:
            since = (end - pd.Timedelta(days=DAYS_OF_DATA)).strftime("%Y-%m-%dT%H:%M:%SZ")
        url = f"{self.url}/tabledap/{dataset_id}.nc?&time%3E={since}"

        started, size = time.monotonic(), 0
        try:
            with _get(url, stream=True) as response:
                if response.status_code != 200:
                    raise Unreachable(_describe_error(response))
                with open(path, "wb") as f:
                    for chunk in response.iter_content(256 * 1024):
                        size += len(chunk)
                        if size > MAX_DOWNLOAD_BYTES:
                            raise Unreachable("download is larger than 500 MB")
                        if time.monotonic() - started > MAX_DOWNLOAD_SECONDS:
                            raise Unreachable(f"download took longer than {MAX_DOWNLOAD_SECONDS} s")
                        f.write(chunk)
        except requests.RequestException as e:
            raise Unreachable(str(e)) from e


def _describe_error(response: requests.Response) -> str:
    """ERDDAP often redirects to a partner server, so say which one failed."""
    host = response.url.split("/")[2]
    detail = " ".join(response.text[:500].split())
    return f"HTTP {response.status_code} from {host}: {detail}"
