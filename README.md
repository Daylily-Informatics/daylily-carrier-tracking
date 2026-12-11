# Daylily Carrier Tracking

Daylily Carrier Tracking 1.0.0 recognizes shipping labels locally and retrieves live shipment details from FedEx. Its Python API and `tday` CLI use the same recognition and lookup logic. The catalog covers 17 named carriers and the international S10 postal format. Only FedEx has a live adapter.

## Choose the right version

| What you are using | Where to start |
| --- | --- |
| Published Python package or CLI | Install 1.0.0 with Python 3.10 or later. The examples below use this release. [PyPI](https://pypi.org/project/daylily-carrier-tracking/1.0.0/) |
| Source for the published package | Use the immutable [1.0.0 source](https://github.com/Daylily-Informatics/daylily-carrier-tracking/tree/1.0.0). The release was cut from `carrier-tracking-1.0.0`. |
| Editable install or wrapper from the default branch | As of December 11, 2026, the runtime on `main` still uses the 0.5.x API. See the [0.5.x checkout guide](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/0bb2e634ecd32d3bf1a659b4572ac876c2d01e00/README.md) or the [1.0 migration guide](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.0/docs/migration-1.0.md). |

## Recognize a label

```sh
python -m pip install 'daylily-carrier-tracking==1.0.0'
tday recognize 1Z5R89390357567127 --pretty
```

This example from the bundled catalog returns `identified` and the candidate `ups`. Recognition needs no account or network connection. It preserves the original scan and returns the query number for each candidate when it can determine one. A format match alone cannot show whether a package exists or has arrived.

| Release 1.0.0 coverage | Offline recognition | Live tracking |
| --- | --- | --- |
| FedEx | FedEx formats, including full labels with an embedded query number | OAuth and a single selected FedEx endpoint |
| UPS and USPS | UPS and domestic USPS formats | Unsupported. The CLI includes profile templates and local configuration diagnostics. |
| 14 other named carriers | Amazon, Canada Post, Canpar, DHL, DPD, GOFO Express, Landmark Global, LaserShip, Old Dominion Freight Line, OnTrac, Purolator, Spee-Dee Delivery, Yodel and YunExpress | Unsupported |
| International S10 | Can suggest the issuing postal operator. A shared format alone yields `ambiguous`. | Select an actual carrier separately. S10 is a label standard. |

## Request live tracking

```sh
tday configure fedex --env prod
tday track "$TRACKING_NUMBER" --carrier fedex --no-raw --pretty
```

Use a number you intend to look up. The wizard writes the FedEx profile and normally requests an OAuth token. The lookup uses the configured Track endpoint by default. An explicit `--api-preference ship` selects the configured Ship endpoint. A successful lookup returns the queried number, request source and shipment metadata, including delivery status and dates when available.

```mermaid
flowchart TD
    scan["Original scan"] --> recognize["Recognize locally"]
    recognize --> selection["Use a unique match or an operator selection"]
    selection -->|Enabled FedEx| request["Query FedEx"]
    selection -->|Unresolved, unsupported or disabled| skip["not_attempted"]
    request -->|Usable shipment| success["succeeded"]
    request -->|Provider error| fail["failed"]
```

For example, `tday track 1Z5R89390357567127 --carrier ups` returns `not_attempted` with reason `lookup_unsupported` and exits 2 without contacting UPS. The command exits 0 for a successful lookup and 1 for a failed provider lookup. Applications can record a receipt from the original scan independently of a carrier result.

The Python reference lists carrier IDs, selection rules and return fields. The diagnostic guide explains what a successful local profile check establishes. [Python API and carrier IDs](REQUIREMENTS.md) · [CLI diagnostics](docs/doctor-examples.md)
