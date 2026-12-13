"""UPS OAuth and Track v1. Regular lookups do not request proof files."""
from __future__ import annotations

import base64
import binascii
import time
from datetime import datetime
from typing import Any
from urllib.parse import quote, urlsplit
from uuid import uuid4

import requests
from yaml import YAMLError

from .config import config_path, load_yaml_mapping
from .fedex_tracker import default_ops_meta


class UpsConfigurationError(ValueError):
    """A UPS profile is missing or incomplete."""


class UpsLookupError(RuntimeError):
    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


def _endpoint(value: str) -> str:
    try:
        parsed = urlsplit(value)
        if (parsed.scheme == "https" and parsed.hostname and not parsed.username
                and not parsed.password and not parsed.fragment and not parsed.query):
            return value.rstrip("/")
    except ValueError:
        pass
    raise UpsConfigurationError("UPS endpoints must be absolute HTTPS URLs without credentials or query parameters.")


def _request(method: str, url: str, *, oauth: bool = False, **kwargs) -> tuple[dict, int]:
    try:
        response = requests.request(method, url, allow_redirects=False, timeout=30, **kwargs)
    except requests.Timeout:
        raise UpsLookupError("provider_timeout", "The UPS request timed out.") from None
    except requests.RequestException:
        raise UpsLookupError("provider_unreachable", "The UPS service could not be reached.") from None
    code = response.status_code
    if code == 401 or (oauth and code in (400, 403)):
        raise UpsLookupError("authentication_failed", "UPS rejected the configured credentials.")
    if code == 403:
        raise UpsLookupError("access_denied", "UPS did not authorize this shipment request.")
    if code == 404 and not oauth:
        raise UpsLookupError("not_found", "UPS did not find this shipment.")
    if code == 429:
        raise UpsLookupError("rate_limited", "UPS has limited requests for this application.")
    if not 200 <= code < 300:
        raise UpsLookupError("provider_error", f"UPS returned HTTP {code}.")
    try:
        data = response.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise UpsLookupError("invalid_response", "UPS returned an unreadable response.")
    return data, code


def _matching_package(body: dict, number: str) -> tuple[dict, dict]:
    shipments = (body.get("trackResponse") or {}).get("shipment")
    if not isinstance(shipments, list):
        raise UpsLookupError("invalid_response", "UPS did not return a tracking response.")
    matching = []
    found_package = False
    for shipment in shipments:
        for package in shipment.get("package") or []:
            found_package = True
            numbers = [package.get("trackingNumber")]
            numbers.extend(entry.get("number") for entry in package.get("alternateTrackingNumber") or [])
            if any(isinstance(item, str) and item.upper() == number.upper() for item in numbers):
                matching.append((shipment, package))
    if not found_package:
        raise UpsLookupError("not_found", "UPS returned no package for this number.")
    if len(matching) != 1:
        raise UpsLookupError("identity_conflict", "UPS did not return exactly one package matching this number.")
    return matching[0]


def _day(value: Any) -> str | None:
    if not isinstance(value, str) or len(value) != 8 or not value.isdigit():
        return None
    try:
        return datetime.strptime(value, "%Y%m%d").date().isoformat()
    except ValueError:
        return None


def _clock(value: Any) -> str | None:
    if not isinstance(value, str) or not value.isdigit() or len(value) not in (5, 6):
        return None
    try:
        return datetime.strptime(value.zfill(6), "%H%M%S").time().isoformat()
    except ValueError:
        return None


def _facts(shipment: dict, package: dict) -> dict:
    current = package.get("currentStatus") or {}
    delivery = package.get("deliveryInformation") or {}
    facts = {
        "status_detail": current,
        "service": package.get("service"),
        "account_relationships": shipment.get("userRelation"),
        "received_by": delivery.get("receivedBy"),
        "delivery_location": delivery.get("location"),
        "reference_numbers": package.get("referenceNumber"),
        "weight": package.get("weight"),
        "dimensions": package.get("dimension"),
        "additional_services": package.get("additionalServices"),
        "package_count": package.get("packageCount"),
        "milestones": package.get("milestones"),
        "delivery_estimates": [],
        "activities": [],
        "date_precision": {},
    }
    delivered_dates = set()
    for entry in package.get("deliveryDate") or []:
        day = _day(entry.get("date"))
        if day and entry.get("type") == "DEL":
            delivered_dates.add(day)
        if day and entry.get("type") in ("SDD", "RDD"):
            facts["delivery_estimates"].append({"type": entry["type"], "date": day})
    if len(delivered_dates) > 1:
        raise UpsLookupError("invalid_response", "UPS returned conflicting actual delivery dates for this package.")
    actual_day = next(iter(delivered_dates), None)
    delivery_time = package.get("deliveryTime") or {}
    if delivery_time.get("type") == "DEL":
        facts["delivery_local_time"] = _clock(delivery_time.get("endTime"))
    elif delivery_time.get("type"):
        facts["delivery_window"] = {
            "type": delivery_time["type"], "start": _clock(delivery_time.get("startTime")),
            "end": _clock(delivery_time.get("endTime")),
        }
    delivery_instants = set()
    for activity in package.get("activity") or []:
        status = activity.get("status") or {}
        day = _day(activity.get("date"))
        local_time = _clock(activity.get("time"))
        utc_day, utc_time = _day(activity.get("gmtDate")), _clock(activity.get("gmtTime"))
        instant = f"{utc_day}T{utc_time}+00:00" if utc_day and utc_time else None
        address = (activity.get("location") or {}).get("address") or {}
        facts["activities"].append({
            "status": status, "date": day, "local_time": local_time, "utc": instant,
            "gmt_offset": activity.get("gmtOffset"),
            "location": {k: address[k] for k in ("city", "stateProvince", "countryCode") if address.get(k)},
        })
        if status.get("type") == "D" and instant and (actual_day is None or day == actual_day):
            delivery_instants.add(instant)
    if len(delivery_instants) == 1:
        facts["carrier_delivery_date"] = delivery_instants.pop()
        facts["date_precision"]["carrier_delivery_date"] = "timestamp"
    elif actual_day:
        facts["carrier_delivery_date"] = actual_day
        facts["date_precision"]["carrier_delivery_date"] = "date"
    status_text = current.get("description") or current.get("simplifiedTextDescription") or package.get("statusDescription")
    if status_text:
        facts["delivery_status"] = status_text
    elif current.get("code") or package.get("statusCode"):
        facts["delivery_status"] = current.get("code") or package["statusCode"]
    else:
        # Some UPS products return scans without a distinct currentStatus.
        # Only attribute a most recent scan when the supplied times establish it.
        scans = [item for item in facts["activities"] if item["status"].get("description")]
        if len(scans) == 1:
            facts["last_scan_status"] = scans[0]["status"]["description"]
        elif scans and all(item["utc"] for item in scans):
            latest = max(item["utc"] for item in scans)
            descriptions = {item["status"]["description"] for item in scans if item["utc"] == latest}
            if len(descriptions) == 1:
                facts["last_scan_status"] = descriptions.pop()
    if not facts.get("delivery_status") and not any(item["status"] for item in facts["activities"]) and not facts.get("carrier_delivery_date"):
        raise UpsLookupError("invalid_response", "UPS returned a package without tracking observations.")
    return {k: v for k, v in facts.items() if v is not None and v != [] and v != {}}


def _without_proof(package: dict) -> dict:
    public = dict(package)
    if isinstance(package.get("deliveryInformation"), dict):
        info = dict(package["deliveryInformation"])
        for key in ("signature", "pod"):
            info.pop(key, None)
        if isinstance(info.get("deliveryPhoto"), dict):
            info["deliveryPhoto"] = {k: v for k, v in info["deliveryPhoto"].items() if k != "photo"}
        public["deliveryInformation"] = info
    return public


class UpsTracker:
    """One explicitly configured UPS application. Credentials are used only for OAuth."""

    def __init__(self, config: dict | None = None, *, config_proj_env: str = "prod"):
        if config is None:
            try:
                config = load_yaml_mapping(config_path("ups", config_proj_env))
            except (OSError, ValueError, YAMLError):
                raise UpsConfigurationError("The UPS profile could not be loaded.") from None
        keys = ("client_id", "client_secret", "oauth_url", "track_url")
        if not isinstance(config, dict) or any(not isinstance(config.get(k), str) or not config[k].strip() for k in keys):
            raise UpsConfigurationError("UPS requires client_id, client_secret, oauth_url and track_url.")
        self.oauth_url = _endpoint(config["oauth_url"])
        self.track_url = _endpoint(config["track_url"])
        self._credentials = (config["client_id"], config["client_secret"])
        self._token = ""
        self._expires_at = 0.0

    def auth_token(self) -> str:
        if self._token and time.monotonic() < self._expires_at:
            return self._token
        started = time.monotonic()
        data, _ = _request("POST", self.oauth_url, oauth=True, auth=self._credentials,
                           data={"grant_type": "client_credentials"})
        token = data.get("access_token")
        if not isinstance(token, str) or not token:
            raise UpsLookupError("authentication_failed", "UPS did not issue an access token.")
        try:
            lifetime = int(data["expires_in"])
        except (KeyError, ValueError, TypeError):
            raise UpsLookupError("invalid_response", "UPS returned an invalid token lifetime.") from None
        self._token, self._expires_at = token, started + lifetime
        return token

    def _details(self, number: str, params: dict) -> tuple[dict, dict, int]:
        if not isinstance(number, str) or not 7 <= len(number) <= 34 or not number.isascii() or not number.isalnum():
            raise UpsLookupError("invalid_tracking_number", "Enter a UPS inquiry number of 7 to 34 letters or digits.")
        headers = {"Authorization": f"Bearer {self.auth_token()}", "transId": uuid4().hex,
                   "transactionSrc": "daylily-carrier-tracking"}
        data, code = _request("GET", self.track_url + "/" + quote(number, safe=""), headers=headers, params=params)
        try:
            shipment, package = _matching_package(data, number)
        except (TypeError, AttributeError):
            raise UpsLookupError("invalid_response", "UPS returned an unreadable package record.") from None
        return shipment, package, code

    def track(self, tracking_number: str, *, include_raw: bool = True) -> dict:
        started = time.monotonic()
        shipment, package, code = self._details(tracking_number, {"returnMilestones": "true"})
        try:
            facts = _facts(shipment, package)
        except (TypeError, AttributeError, KeyError):
            raise UpsLookupError("invalid_response", "UPS returned unreadable tracking fields.") from None
        ops = default_ops_meta()
        ops.update(Carrier="ups", Delivery_dt=facts.get("carrier_delivery_date", ""),
                   Delivery_Status=facts.get("delivery_status", "na"))
        result = {"carrier": "ups", "tracking_number": tracking_number, "observations": facts,
                  "ops_meta": ops, "source": {"api": "ups_track_v1", "url": self.track_url,
                  "http_status": code, "elapsed_ms": int((time.monotonic() - started) * 1000)}}
        if include_raw:
            result["raw"] = {"trackResponse": {"shipment": [{**shipment, "package": [_without_proof(package)]}]}}
        return result

    def delivery_proof(self, tracking_number: str, kind: str) -> bytes:
        """Retrieve one staff-selected file if UPS permits access for this package."""
        fields = {"signature": ("signature", "image"), "document": ("pod", "content"),
                  "photo": ("deliveryPhoto", "photo")}
        if kind not in fields:
            raise ValueError("Choose signature, document or photo.")
        params = {"signature": {"returnSignature": "true"}, "document": {"returnPOD": "true"}, "photo": {}}
        _, package, _ = self._details(tracking_number, params[kind])
        container, key = fields[kind]
        info = package.get("deliveryInformation") or {}
        part = info.get(container) if isinstance(info, dict) else None
        encoded = part.get(key) if isinstance(part, dict) else None
        if not isinstance(encoded, str) or not encoded.strip():
            raise UpsLookupError("proof_unavailable", "UPS did not supply the requested proof for this package.")
        try:
            return base64.b64decode("".join(encoded.split()), validate=True)
        except (binascii.Error, ValueError):
            raise UpsLookupError("invalid_response", "UPS did not return a supported proof file.") from None
