# Diagnose a carrier profile with tday

`tday doctor --json` emits report version 2 in the `1.0.1` Git release and `1.0.0` PyPI package. The older 0.5.x CLI emitted version 1. [Current CLI](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.1/daylily_carrier_tracking/cli.py) · [0.5.x diagnostic examples](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/0bb2e634ecd32d3bf1a659b4572ac876c2d01e00/docs/doctor-examples.md)

## Identify a label offline

```sh
tday recognize 1Z5R89390357567127 --pretty
tday doctor --tracking-number 1Z5R89390357567127 --no-network --json
```

The first command reports an identified UPS candidate and exits 0. The second selects UPS automatically, reports that the carrier has no live lookup provider and exits 2. Both commands stay offline. For an ambiguous or unknown label, doctor leaves the effective carrier unset.

## Inspect a configured profile

```sh
tday doctor --carrier fedex --env prod --no-network --json
tday doctor --carrier ups --env prod --no-network --json
tday doctor --carrier usps --env prod --no-network --json
```

Explicit UPS and USPS diagnostics inspect local credential fields. They can exit 0 with `network.implemented=false`. The `configure ups` and `configure usps` commands write placeholder profiles and exit 2. Supplying credentials does not enable a live adapter in this release.

`tday doctor --all --no-network --json` summarizes FedEx, UPS and USPS. Read per-carrier codes under `summary.by_carrier`. When a scan is supplied to the aggregate, only its uniquely matched carrier receives it. Use a separate invocation to inspect a single profile with `--config-path`.

## Interpret a live FedEx result

```sh
tday doctor --carrier fedex --env prod --tracking-number "$TRACKING_NUMBER" --json
```

With a number, the FedEx diagnostic performs a lookup and reports the outcome at `network.track.response`. Without a number, a network-enabled FedEx diagnostic requests an OAuth token.

## Read the report

| Key | Meaning |
| --- | --- |
| `doctor_version` | `2`. |
| `recognition` | Full offline result for the supplied scan, or null when there was no scan. |
| `carrier.requested`, `detected`, `effective` | The command's selection, the unique detected carrier if present, and the carrier actually chosen for diagnostics. |
| `config` | Configuration source, path, key presence and validity when examined. |
| `network` | Whether network operations were requested and implemented, and any results of OAuth or tracking. |
| `tracking` | Supplied number and normalized observations when the lookup succeeds. |

| Doctor exit code | Meaning |
| --- | --- |
| 0 | The selected checks completed successfully. |
| 2 | Carrier unresolved, diagnostic unavailable, configuration incomplete or lookup skipped. |
| 3 | FedEx authentication failed. |
| 4 | FedEx tracking failed after selection. |

Aggregate diagnostics return the highest-priority result across the three carriers, in the order 4, 3, 2, 0. The separate `tday track` command exits 0 for a successful lookup, 2 for a skipped one and 1 for a failed one. [CLI reference](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.1/README.md#cli-reference)
