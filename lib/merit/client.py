"""HTTP calls to Merit, with retries. Public methods return plain dicts/lists or raise MeritAPIError."""

import logging
import time
from pathlib import Path
from typing import Optional, Dict, List, Any

import requests

from .auth import MeritAuth

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_BACKOFF = 2  # seconds, doubled each retry


class MeritAPIError(Exception):
    """A Merit call failed (after retries, where we retry)."""
    def __init__(self, message: str, status_code: int = None,
                 endpoint: str = None):
        self.status_code = status_code
        self.endpoint = endpoint
        super().__init__(message)


class MeritClient:
    """Merit API client. Needs a logged-in MeritAuth."""

    def __init__(self, auth: MeritAuth):
        self.auth = auth
        self.base_url = auth.base_url

    # --- Sites ---

    def get_sites(self) -> List[Dict]:
        """Sites the user can see, as {id, name, account, account_id}."""
        url = f"{self.base_url}/getAccountsWithSites"
        params = {"_": _timestamp()}

        data = self._get(url, params=params)
        if not data:
            return []

        accounts = data.get("data", {}).get("accounts", [])
        sites = []
        for account in accounts:
            for site in account.get("sites", []):
                sites.append({
                    "id": site.get("id"),
                    "name": site.get("name"),
                    "account": account.get("name", ""),
                    "account_id": account.get("id"),
                })

        logger.info("Found %d sites across %d accounts",
                     len(sites), len(accounts))
        return sites

    # --- Risers ---

    def search_risers(self, site_id: str, count: int = 500) -> List[Dict]:
        """All risers at a site, as Merit's riser dicts."""
        url = f"{self.base_url}/searchRisers"
        payload = {
            "data": {
                "term": "",
                "count": count,
                "page": 1,
                "sortDir": "desc",
                "sortCol": "jointnumber",
                "filters": {
                    "status": [],
                    "state": [],
                    "certBefore": None,
                    "inspectionBefore": None,
                    "siteids": [site_id],
                    "assessmentDue": False,
                    "overdue": False,
                    "valid": False,
                    "expired": False,
                    "now": int(time.time()),
                },
            }
        }

        data = self._post(url, json=payload)
        if not data:
            return []

        risers = data.get("data", {}).get("risers", [])
        logger.info("Found %d risers at site %s", len(risers), site_id)
        return risers

    def find_riser(self, site_id: str, serial_number: str) -> Optional[str]:
        """Riser UUID for a serial number at a site, or None."""
        risers = self.search_risers(site_id)
        serial_clean = serial_number.strip()

        for riser in risers:
            if riser.get("serialNumber", "").strip() == serial_clean:
                riser_id = riser["id"]
                logger.info("Riser '%s' → %s", serial_number, riser_id)
                return riser_id

        logger.warning("Riser with serial '%s' not found at site %s",
                       serial_number, site_id)
        return None

    def build_riser_lookup(self, site_id: str) -> Dict[str, str]:
        """{serial: riser UUID} for a site. Build it once per project."""
        risers = self.search_risers(site_id)
        lookup = {}
        for riser in risers:
            serial = riser.get("serialNumber", "").strip()
            if serial:
                lookup[serial] = riser["id"]
        logger.info("Built riser lookup: %d serials → UUIDs", len(lookup))
        return lookup

    # --- Inspections ---

    def create_inspection(self, riser_id: str,
                          inspection_type: str = "standard") -> Dict:
        """Create a blank inspection ("standard" = annual, or "major") and return Merit's response.

        Merit picks the inspection id. We fill the template and send it back with save_inspection().
        """
        url = f"{self.base_url}/getNewInspection"
        params = {
            "riserId": riser_id,
            "type": inspection_type,
            "_": _timestamp(),
        }

        # no retries here, a timed-out call may still have created the inspection
        data = self._get(url, params=params, retry=False)
        if not data or "data" not in data:
            raise MeritAPIError(
                f"Failed to create inspection for riser {riser_id}",
                endpoint="getNewInspection",
            )

        inspection = data["data"].get("inspection")
        if not inspection:
            raise MeritAPIError(
                f"No inspection template returned for riser {riser_id}",
                endpoint="getNewInspection",
            )

        logger.info("Created inspection %s for riser %s (type=%s)",
                     inspection.get("id", "?"), riser_id, inspection_type)
        return data

    def save_inspection(self, payload: Dict) -> bool:
        """Send the payload from build_merit_payload to Merit as-is."""
        inspection_id = (payload.get("data", {})
                                .get("inspection", {})
                                .get("id", "?"))

        url = f"{self.base_url}/saveInspection"
        data = self._post(url, json=payload)

        if data is None:
            raise MeritAPIError(
                f"saveInspection failed for {inspection_id}.",
                endpoint="saveInspection",
            )

        logger.info("Saved inspection %s", inspection_id)
        return True

    def get_inspection(self, inspection_id: str) -> Optional[Dict]:
        """Full inspection by id."""
        url = f"{self.base_url}/getInspection"
        params = {"id": inspection_id, "_": _timestamp()}
        return self._get(url, params=params)

    def search_inspections(self, site_ids: List[str],
                           count: int = 300) -> List[Dict]:
        """Search inspections across one or more sites."""
        url = f"{self.base_url}/searchInspections"
        payload = {
            "data": {
                "term": "",
                "count": count,
                "page": 1,
                "sortDir": "desc",
                "sortCol": "date",
                "filters": {
                    "status": [],
                    "type": [],
                    "submittedAfter": None,
                    "siteids": site_ids,
                },
            }
        }

        data = self._post(url, json=payload)
        if not data:
            return []

        inspections = data.get("data", {}).get("inspections", [])
        logger.info("Found %d inspections", len(inspections))
        return inspections

    # --- HTTP helpers ---

    def _get(self, url: str, retry: bool = True, **kwargs) -> Optional[Dict]:
        """GET, retried unless retry=False. Parsed JSON or None."""
        return self._request("GET", url, retry=retry, **kwargs)

    def _post(self, url: str, **kwargs) -> Optional[Dict]:
        """POST with retries. Parsed JSON or None."""
        return self._request("POST", url, **kwargs)

    def _request(self, method: str, url: str, retry: bool = True, **kwargs) -> Optional[Dict]:
        """Request with backoff. Retries network errors and 5xx, never 4xx (401/403 means log in again)."""
        if not self.auth.is_authenticated:
            raise MeritAPIError("Not authenticated — call auth.login() first")

        kwargs.setdefault("headers", self.auth.headers)
        kwargs.setdefault("cookies", self.auth.cookies)
        kwargs.setdefault("timeout", self.auth.timeout)

        last_error = None
        attempts = MAX_RETRIES if retry else 1
        for attempt in range(1, attempts + 1):
            try:
                resp = self.auth.session.request(method, url, **kwargs)

                if resp.status_code in (401, 403):
                    raise MeritAPIError(
                        f"Authentication rejected (HTTP {resp.status_code}). "
                        f"Re-login required.",
                        status_code=resp.status_code,
                        endpoint=url,
                    )

                # other 4xx: no retry, keep the body for the error
                if 400 <= resp.status_code < 500:
                    try:
                        error_body = resp.text[:500]
                    except Exception:
                        error_body = "(could not read response)"
                    logger.error(
                        "%s %s → HTTP %d: %s",
                        method, url, resp.status_code, error_body,
                    )
                    raise MeritAPIError(
                        f"HTTP {resp.status_code}: {error_body}",
                        status_code=resp.status_code,
                        endpoint=url,
                    )

                if resp.status_code >= 500:
                    logger.warning(
                        "%s %s → HTTP %d (attempt %d/%d)",
                        method, url, resp.status_code, attempt, attempts,
                    )
                    last_error = f"HTTP {resp.status_code}"
                    if attempt < attempts:
                        time.sleep(RETRY_BACKOFF ** attempt)
                    continue

                try:
                    return resp.json()
                except ValueError:
                    # some endpoints return an empty 200
                    return {"success": True}

            except requests.exceptions.Timeout:
                logger.warning("Timeout on %s %s (attempt %d/%d)",
                               method, url, attempt, MAX_RETRIES)
                last_error = "timeout"

            except requests.exceptions.ConnectionError as e:
                logger.warning("Connection error on %s %s: %s (attempt %d/%d)",
                               method, url, e, attempt, MAX_RETRIES)
                last_error = str(e)

            except requests.exceptions.RequestException as e:
                logger.error("Request error on %s %s: %s", method, url, e)
                return None

            if attempt < attempts:
                time.sleep(RETRY_BACKOFF ** attempt)

        logger.error("Failed after %d attempts: %s %s (%s)",
                     attempts, method, url, last_error)
        return None


def _timestamp() -> int:
    """Millisecond timestamp, Merit uses it to bust caches."""
    return int(time.time() * 1000)