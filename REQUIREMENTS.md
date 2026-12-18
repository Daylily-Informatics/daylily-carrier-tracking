# Python API and carrier coverage

Version `1.0.3` exposes offline label recognition and the FedEx and UPS clients through `daylily_carrier_tracking`. Use Python 3.10 or later. The quickstart covers installation from PyPI or the Git tag. [Quickstart](README.md#install) · [Migration from 0.5.1](docs/migration-1.0.md)

## Offline recognition

```python
recognize_tracking_number(scan: str) -> RecognitionResult
```

The function evaluates the complete barcode against a packaged format catalog and applies the check-digit rules defined for matching formats. It takes a string, including a scanned full label or hand-entered tracking number. It makes no network request and needs no configuration. Passing a non-string raises `TypeError`.

| Public type | Fields |
| --- | --- |
| `RecognitionResult` | `scan: str` preserves the original input. `status` is `identified`, `ambiguous` or `unknown`. `candidates` is a tuple of distinct `CarrierCandidate` objects sorted by carrier ID. |
| `CarrierCandidate` | `carrier_id: str` is the machine identifier. `display_name: str` is the operator label. `tracking_number` is the query string for that carrier, or `None` when it cannot be determined. |

Both types are frozen dataclasses. Use `dataclasses.asdict(result)` and `json.dumps(...)` for a JSON representation. A tuple becomes a JSON array. Store the original `scan` when exact preservation matters. Queries for recognized formats can use uppercase characters, omit presentation whitespace and scanner headers, or contain an extracted field from the full label. Treat tracking numbers as strings throughout.

- **Identified** means exactly one carrier has identifying format evidence. A receiving form may preselect it and allow override.
- **Ambiguous** means more than one carrier is plausible, or the evidence comes only from a nonexclusive format. A global postal S10 code can suggest the issuing postal operator. A GS1 SSCC can suggest a container-label format. Neither establishes the delivery carrier. A bare 14-digit DHL format match alone is also ambiguous.
- **Unknown** means there is no supported match. Empty or unrecognized strings return an empty candidate tuple and preserve their original value.

### Catalog and query numbers

The package loads its courier definitions and their MIT license locally. The catalog covers 17 named carriers and international S10 postal labels. A format match identifies a candidate. Confirming shipment status requires an eligible live provider. [Packaged catalog](daylily_carrier_tracking/data/couriers) · [Upstream catalog v2.0.0](https://github.com/jkeen/tracking_number_data/tree/v2.0.0)

| Recognition group | Carrier IDs | Live lookup |
| --- | --- | --- |
| FedEx | `fedex` | Supported when enabled and configured |
| UPS | `ups` | Direct UPS Track API when enabled and configured |
| USPS | `usps` | CLI configuration scaffold only |
| Other named carriers | `amazon`, `canada_post`, `canpar`, `dhl`, `dpd`, `gofo`, `landmark`, `lasership`, `old_dominion`, `ontrac`, `purolator`, `speedee`, `yodel`, `yunexpress` | Unsupported for every ID listed |
| S10 postal issuer hints | `usps` for US, `canada_post` for CA, `postal_<country code>` in lower case for other listed issuers | The country suffix identifies the issuing authority. It cannot select a delivery provider by itself. |

The matcher can extract the FedEx query number from ASTRA and supported long Ground/Express labels, remove supported USPS routing ZIP fields, and extract the parcel number from a DPD 28-character label. For example, FedEx ASTRA label `32971514560102447849175802862014` yields query number `784917580286`. Leading zeros within an identifier remain significant. Matching operates on a working copy, with Code 128/GS1-128 `]C0` and `]C1` scanner prefixes and ASCII presentation spacing recognized. Unknown input remains available verbatim.

For example, the UPS catalog number below has a unique carrier match. The default Python client recognizes it with live tracking disabled.

```python
from daylily_carrier_tracking import UnifiedTracker, recognize_tracking_number

scan = "1Z5R89390357567127"  # UPS example from the bundled catalog
match = recognize_tracking_number(scan)
if match.status == "identified":
    candidate = match.candidates[0]
    print(candidate.carrier_id, candidate.tracking_number)
    outcome = UnifiedTracker().track(scan, carrier=candidate.carrier_id)
    print(outcome["status"], outcome["reason"])  # not_attempted lookup_disabled
```

## Unified lookup

```python
UnifiedTracker(fedex_config_proj_name="fedex", fedex_config_proj_env="prod",
               fedex_config=None, *, fedex_enabled=None,
               ups_config=None, ups_enabled=None, ups_config_proj_env="prod")
tracker.track(scan, carrier="auto", include_raw=True, *, api_preference="track")
tracker.track_ops_meta(scan, carrier="auto", *, api_preference="track")
```

A default instance has live access disabled. Passing a configuration mapping enables FedEx; an explicit `fedex_enabled=False` overrides that choice. To opt into the configured project/environment file, pass `fedex_enabled=True`. The profile is loaded lazily when a FedEx lookup is applicable.

Use `carrier="auto"` for an identified candidate, `carrier="unknown"` to retain an unknown selection, or pass a carrier ID to honor an operator’s choice. For a recognized label the selected carrier's decoded query number is used when available. A manual FedEx choice on an otherwise unknown scan can use the supplied tracking number. Caller input errors such as a non-string scan, invalid carrier argument or unsupported endpoint selection are programming errors.

| Outcome | Contents and interpretation |
| --- | --- |
| `succeeded` | The configured carrier returned a matching package. `carrier`, `tracking_number`, `message` and `reason=None` accompany `ops_meta`, `source` and optionally `raw`. |
| `not_attempted` | The library skipped the lookup. Reasons are `carrier_unknown`, `carrier_ambiguous`, `lookup_unsupported`, `lookup_disabled`, `configuration_error`, `empty_tracking_number` and `query_number_unavailable`. |
| `failed` | A provider operation failed. Reasons are `authentication_failed`, `not_found`, `provider_error`, `provider_timeout`, `provider_unreachable` and `invalid_response`. The message is suitable for an operator-facing note. |

Each outcome carries `status`, `reason`, `message`, `carrier` and `tracking_number`. The carrier can be `None` for unresolved input. A skipped lookup or failure has no shipment observations. `track_ops_meta()` returns the same outcome envelope and omits the raw carrier payload. A consumer that allows receiving to continue after a provider failure can persist its Package independently and record a note from the failed outcome.

### UPS tracking and delivery proof

Pass `ups_config=profile` or opt into the named UPS profile with `ups_enabled=True`. Set `ups_enabled=False` to keep that provider offline. The profile requires `client_id`, `client_secret`, `oauth_url` and `track_url`. Use the complete OAuth token URL and the Track details URL ending in `/track/v1/details`. `UpsTracker(config=profile)` uses those same fields directly.

`track()` returns matched Package `observations`, the existing `ops_meta` summary and `source`. Returned fields can include status, activities and their reported times, service, account relationships, references, the delivery recipient and delivery estimates. A date-only delivery keeps date precision. A local delivery time without a zone stays local. UPS returns additional details according to its rights for the individual shipment. A missing account relationship does not identify who bought the label. The optional `raw` result is scoped to the matched package and omits proof file contents.

When UPS supplies only `currentStatus.statusCode`, both `observations.delivery_status` and `ops_meta.Delivery_Status` preserve that code as text, including leading zeros. A description takes priority when available. The full current status remains in `observations.status_detail`. A status code alone does not establish an actual delivery date.

When UPS supplies activities without a current status, `observations.last_scan_status` reports the description of the first activity in the [newest-first UPS activity list](https://github.com/UPS-API/api-documentation/blob/main/Tracking.yaml#L354-L358). If that scan has no description, the field stays absent. Local scan times do not establish a UTC timestamp. The [UPS Tracking Success example](https://www.postman.com/ups-api/ups-apis/documentation/e3460dm/ups-tracking?entity=request-29542085-f1d43cc0-02ac-4f8e-8de8-ed55c9b014e7) illustrates this distinction for `1Z1442YY7229014688`. The UPS test environment requires OAuth credentials.

For a deliberate staff request, `UpsTracker(config=profile).delivery_proof(number, kind)` returns bytes for `signature`, `photo` or `document` when supplied by UPS. The application determines whether the provider permits storing that file. Direct callers may catch `UpsConfigurationError` or `UpsLookupError`. UPS can return `access_denied`, `rate_limited`, `identity_conflict`, `invalid_tracking_number` or `proof_unavailable` in addition to the common provider errors. [UPS Track API](https://github.com/UPS-API/api-documentation/blob/main/Tracking.yaml)

### Successful FedEx observations

`source` identifies the selected API, URL, HTTP status and elapsed milliseconds. With `include_raw=True`, `raw` contains the original FedEx response, including scan events when supplied. `ops_meta` uses the field names below.

| Group | Keys |
| --- | --- |
| Carrier and status | `Carrier`, `Delivery_Status` |
| Times | `Pickup_dt`, `Delivery_dt`, `Tender_dt`, `Ship_dt`, `Transit_Time_sec`, `Delivery_weekday`, `Ship_weekday` |
| Locations and legacy fields | `Origin_state`, `Origin_city`, `Destination_state`, `Destination_city`, `Origin_state_alt`, `Destination_state_alt` |

Missing legacy metadata fields can contain empty strings, `na` or a numeric sentinel. Determine lookup success from the outcome status.

### Direct FedEx interfaces

- `FedexTracker(config=...)` accepts the explicit configuration used by existing integrations. It also accepts the existing project/environment constructor parameters. Either `oauth_url` or `api_url` names the OAuth endpoint; supplying both with conflicting values is a configuration error. Provide `client_id`, `client_secret` and the tracking endpoint for the chosen route. `api_preference="track"` uses `track_url`; explicit `"ship"` uses `ship_track_url`.
- `auth_token()` obtains a token. `track_raw(number, api_preference="track")` returns the response mapping and request metadata. A successful HTTP response can contain a carrier-level error. `track()` interprets carrier errors and returns FedEx data on success. The direct `track_ops_meta()` returns only normalized metadata on success.
- Direct callers can catch `FedexConfigurationError` or `FedexLookupError`. The latter exposes a stable `reason`. `UnifiedTracker` translates these into the outcomes above.
- `default_ops_meta()` constructs the legacy blank metadata mapping. `normalize_fedex_track_ops_meta(raw)` remains available for callers that already own the FedEx transport. These helpers do not perform a lookup.

For a CLI lookup, exit 0 corresponds to `succeeded`, exit 2 to `not_attempted` and exit 1 to `failed`. [Unified lookup source](daylily_carrier_tracking/unified_tracker.py) · [CLI guide](README.md#cli-reference)
