# Daylily Carrier Tracking

Daylily Carrier Tracking recognizes shipping labels locally and retrieves live shipment details from configured FedEx and UPS accounts. Its Python API and `tday` CLI use the same recognition and lookup logic. The catalog covers 17 named carriers and the international S10 postal format.

For receiving applications, see [From a scanned label to a shipment observation](docs/dayhoff-guide.md). It covers operator choices, query numbers and the different provider settings used by Python and the CLI.

## Install

Use Python 3.10 or later. Version `1.0.2` adds the UPS Track API to the Python library and the `tday` CLI. Live UPS requests require an app with UPS tracking access. [PyPI release](https://pypi.org/project/daylily-carrier-tracking/1.0.2/) · [Tagged source](https://github.com/Daylily-Informatics/daylily-carrier-tracking/tree/1.0.2)

To install from PyPI, run

```sh
python -m pip install 'daylily-carrier-tracking==1.0.2'
```

To install the same version from Git, run

```sh
python -m pip install 'daylily-carrier-tracking @ git+https://github.com/Daylily-Informatics/daylily-carrier-tracking.git@1.0.2'
```

For a source checkout, `dev-setup.sh` installs a local development environment. Users upgrading from 0.5.x can find the recognition and lookup API changes in the migration guide. [Migration from 0.5.1](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.2/docs/migration-1.0.md)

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
| UPS | UPS tracking numbers | OAuth and the UPS Track API. The account and shipment determine the available details. |
| USPS | Domestic USPS formats | Profile template and offline diagnostics only. |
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
    selection -->|Configured and enabled| request["Query the selected FedEx or UPS provider"]
    selection -->|Unresolved, unsupported or unavailable| skip["not_attempted"]
    request -->|Usable shipment| success["succeeded"]
    request -->|Provider error| fail["failed"]
```

For UPS, configure the profile once and supply a number for a shipment your account can track.

```sh
tday configure ups --env prod
tday track "$TRACKING_NUMBER" --carrier ups --env prod --no-raw --pretty
```

The setup command asks for the app credentials and explicit OAuth and Track URLs. An existing YAML profile can be used with `tday track "$TRACKING_NUMBER" --carrier ups --config-path "$UPS_PROFILE"`. UPS may return status for an inbound parcel and more detail for a lab-issued label. A lookup can also return `access_denied` or `not_found`. Regular tracking omits proof file contents. The CLI exits 0 on success, 2 for a skipped lookup and 1 for a failed lookup.

## CLI reference

| Command | Behavior |
| --- | --- |
| `tday recognize SCAN --pretty` | Print the original scan, recognition status and candidates. Recognition exits 0 for identified, ambiguous and unknown inputs. |
| `tday track SCAN --carrier ID` | Print the lookup outcome. `--no-raw` omits the original carrier response. |
| `tday configure fedex --env prod` | Configure the FedEx profile. `configure ups` writes a private UPS profile. `configure usps` writes a template and exits 2. |
| `tday doctor --tracking-number SCAN --no-network --json` | Report the carrier selection and applicable local configuration. |
| `tday completion bash` or `tday completion zsh` | Print a shell completion script. |
| `tday test` | Invoke the unit-test runner from a checkout containing the repository tests. |

The reference covers Python return types and carrier IDs. The diagnostic guide explains profile checks and exit codes. [Python API](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.2/REQUIREMENTS.md) · [Diagnostic examples](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.2/docs/doctor-examples.md)
