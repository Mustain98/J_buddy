import requests
from app.core.config import settings
from itertools import cycle
from urllib.parse import urlparse

from app.jobs.schemas.job_schema import JobSearchQuery

key_pool = cycle(settings.JSEARCH_API_KEYS)
JSEARCH_URL = settings.jsearch_URL
JSEARCH_HOST = urlparse(JSEARCH_URL).netloc


def get_jobs_with_query(params: JobSearchQuery):
    last_retry_response = None

    # Only include keys the caller actually set — same behavior as before,
    # just driven off the schema instead of a long argument list.
    request_params = {
        key: value
        for key, value in params.model_dump().items()
        if value is not None
    }

    for _ in settings.JSEARCH_API_KEYS:
        key = next(key_pool)
        response = requests.get(
            JSEARCH_URL,
            headers={
                "X-RapidAPI-Key": key,
                "X-RapidAPI-Host": JSEARCH_HOST,
            },
            params=request_params,
            timeout=20,
        )

        if response.status_code in (401, 403, 429):
            print("JSearch retry status:", response.status_code)
            last_retry_response = response
            continue

        response.raise_for_status()
        response_body = response.json()
        jobs = response_body.get("data", [])
        print("JSearch jobs:", jobs)
        return jobs

    if last_retry_response is not None and last_retry_response.status_code != 429:
        last_retry_response.raise_for_status()

    print("JSearch jobs: []", "status:", last_retry_response.status_code if last_retry_response else None)
    return []