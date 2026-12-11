# Daylily Carrier Tracking

Daylily Carrier Tracking recognizes shipping labels locally and retrieves live shipment details from FedEx. Its Python API and `tday` CLI use the same recognition and lookup logic. The catalog covers 17 named carriers and the international S10 postal format. Only FedEx has a live adapter.

## Install

Use Python 3.10 or later. Git tag `1.0.1` brings the released carrier code and updated documentation together on `main`. It has the same runtime code as the `1.0.0` wheel. [Tagged source](https://github.com/Daylily-Informatics/daylily-carrier-tracking/tree/1.0.1) · [Published wheel](https://pypi.org/project/daylily-carrier-tracking/1.0.0/)

To install the exact Git release, run

```sh
python -m pip install 'daylily-carrier-tracking @ git+https://github.com/Daylily-Informatics/daylily-carrier-tracking.git@1.0.1'
```

To install the published package from PyPI, run

```sh
python -m pip install 'daylily-carrier-tracking==1.0.0'
```

The examples below work with either installation. For a source checkout, `dev-setup.sh` installs a local development environment. Users upgrading from 0.5.x can find the recognition and lookup API changes in the migration guide. [Migration from 0.5.1](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.1/docs/migration-1.0.md)

## Recognize a label

```sh
tday recognize 1Z5R89390357567127 --pretty
```

```json
{
  "scan": "1Z5R89390357567127",
  "status": "identified",
  "candidates": [
    {"carrier_id": "ups", "display_name": "UPS", "tracking_number": "1Z5R89390357567127"}
  ]
}
```

The number above comes from the bundled catalog. Recognition needs no account or network connection. It preserves the original scan and returns the query number for each candidate when it can determine one. A format match alone cannot show whether a package exists or has arrived.

| Carrier coverage | Offline recognition | Live tracking |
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

Use a number you intend to look up. The wizard writes the FedEx profile and normally requests an OAuth token. Use `--skip-validate` to write the profile offline. The lookup uses the configured Track endpoint by default. An explicit `--api-preference ship` selects the configured Ship endpoint. A successful lookup returns the queried number, request source and shipment metadata, including delivery status and dates when available.

```mermaid
flowchart TD
    scan["Original scan"] --> recognize["Recognize locally"]
    recognize --> selection["Use a unique match or an operator selection"]
    selection -->|Configured and enabled FedEx| request["Query FedEx"]
    selection -->|Unresolved, unsupported or unavailable| skip["not_attempted"]
    request -->|Usable shipment| success["succeeded"]
    request -->|Provider error| fail["failed"]
```

For example, `tday track 1Z5R89390357567127 --carrier ups` returns `not_attempted` with reason `lookup_unsupported` and exits 2 without contacting UPS. The command exits 0 for a successful lookup and 1 for a failed provider lookup. Applications can record a receipt from the original scan independently of a carrier result.

## CLI reference

| Command | Behavior |
| --- | --- |
| `tday recognize SCAN --pretty` | Print the original scan, recognition status and candidates. Recognition exits 0 for identified, ambiguous and unknown inputs. |
| `tday track SCAN --carrier ID` | Print the lookup outcome. `--no-raw` omits the original carrier response. |
| `tday configure fedex --env prod` | Configure the FedEx profile. `configure ups` and `configure usps` write placeholder profiles and exit 2. |
| `tday doctor --tracking-number SCAN --no-network --json` | Report the carrier selection and applicable local configuration. |
| `tday completion bash` or `tday completion zsh` | Print a shell completion script. |
| `tday test` | Invoke the unit-test runner from a checkout containing the repository tests. |

For Python return types, carrier IDs and profile diagnostics, see the [Python API](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.1/REQUIREMENTS.md) and [diagnostic examples](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.1/docs/doctor-examples.md).
