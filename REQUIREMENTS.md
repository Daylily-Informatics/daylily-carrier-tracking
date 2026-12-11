# Python API and carrier coverage

This reference describes the published `daylily-carrier-tracking==1.0.0` package. The 0.5.x default-branch implementation has a different API and error model. [Release source](https://github.com/Daylily-Informatics/daylily-carrier-tracking/tree/1.0.0) · [0.5.x reference](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/0bb2e634ecd32d3bf1a659b4572ac876c2d01e00/REQUIREMENTS.md) · [Migration guide](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.0/docs/migration-1.0.md)

## From scan to carrier

```python
from daylily_carrier_tracking import UnifiedTracker, recognize_tracking_number

scan = "1Z5R89390357567127"  # UPS example from the bundled catalog
match = recognize_tracking_number(scan)
if match.status == "identified":
    candidate = match.candidates[0]
    print(candidate.carrier_id, candidate.tracking_number)
    outcome = UnifiedTracker().track(scan, carrier=candidate.carrier_id)
    print(outcome["status"], outcome["reason"])  # not_attempted lookup_unsupported
```

`RecognitionResult.scan` retains the exact input. Each candidate has a stable `carrier_id`, a `display_name` and a `tracking_number` that can be `None`. Use `status` to decide whether to preselect a carrier. An `ambiguous` result can have a single candidate when the format is shared. An `unknown` result has no candidates. Keep the scan and the eventual carrier selection when a user overrides the suggestion.

| Recognition group | Carrier IDs in 1.0.0 | Lookup in 1.0.0 |
| --- | --- | --- |
| FedEx | `fedex` | Supported when enabled and configured |
| UPS and USPS | `ups`, `usps` | Unsupported. Each has CLI configuration scaffolding. |
| Other named carriers | `amazon`, `canada_post`, `canpar`, `dhl`, `dpd`, `gofo`, `landmark`, `lasership`, `old_dominion`, `ontrac`, `purolator`, `speedee`, `yodel`, `yunexpress` | Unsupported for every ID listed |
| S10 postal issuer hints | `usps` for US, `canada_post` for CA, `postal_<country code>` in lower case for other listed issuers | The country suffix identifies the issuing authority. It cannot select a delivery provider by itself. |

Long labels may carry a shorter provider query number. The decoder extracts it from supported FedEx and DPD labels and removes routing ZIP fields from applicable USPS labels. Preserve leading zeros. When multiple interpretations give different query numbers for the same carrier, the candidate's query number is `None`. [Packaged format catalog](https://github.com/Daylily-Informatics/daylily-carrier-tracking/tree/1.0.0/daylily_carrier_tracking/data/couriers) · [Recognition implementation](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.0/daylily_carrier_tracking/recognition.py)

## From carrier selection to shipment details

`UnifiedTracker().track(scan, carrier="auto")` requires a unique identified match to select a carrier automatically. Pass the operator's carrier ID for explicit selection. The tracker uses a matching candidate's decoded number when available. A default Python tracker leaves FedEx disabled. Supply `UnifiedTracker(fedex_config=settings)` with an explicit mapping, or pass `fedex_enabled=True` to load the configured profile when needed. The CLI's `track` command enables the configured FedEx path.

For the Track route, supply `oauth_url` (or `api_url`), `client_id`, `client_secret` and `track_url`. For the explicitly selected Ship route, supply `ship_track_url`. A lookup uses one route. `track_ops_meta()` on the unified tracker returns the same outcome envelope as `track(..., include_raw=False)`.

| Outcome | CLI exit | What the caller receives |
| --- | --- | --- |
| `succeeded` | 0 | Normalized `ops_meta`, request provenance in `source` and the raw response if requested. |
| `not_attempted` | 2 | A reason, such as `carrier_ambiguous`, `lookup_unsupported`, `lookup_disabled` or `configuration_error`. No shipment observations. |
| `failed` | 1 | A provider or response failure, such as `authentication_failed`, `not_found`, `provider_timeout` or `invalid_response`, plus a message. |

Every outcome carries `status`, `reason`, `message`, `carrier` and `tracking_number`. For consumers that own their FedEx network transport, `normalize_fedex_track_ops_meta(raw)` maps an existing response to the library's operational metadata. The calling application owns persistence, timestamps for its observations and any receiving workflow. [Full release API and metadata fields](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.0/REQUIREMENTS.md) · [Unified lookup implementation](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.0/daylily_carrier_tracking/unified_tracker.py)
