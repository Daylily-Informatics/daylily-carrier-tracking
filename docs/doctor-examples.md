# Diagnose a carrier profile with tday

The released 1.0.0 CLI emits doctor report version 2. The earlier default-branch runtime emits version 1. [Release CLI](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.0/daylily_carrier_tracking/cli.py) · [0.5.x diagnostic examples](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/0bb2e634ecd32d3bf1a659b4572ac876c2d01e00/docs/doctor-examples.md)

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

`tday doctor --all --no-network --json` summarizes FedEx, UPS and USPS. The set is fixed at these three. Read the per-carrier codes under `summary.by_carrier`. For a single profile, use `--config-path` when you need to select the file explicitly.

## Interpret a live FedEx result

```sh
tday doctor --carrier fedex --env prod --tracking-number "$TRACKING_NUMBER" --json
```

With a number, the FedEx diagnostic performs a lookup and reports the outcome at `network.track.response`. Without a number, a network-enabled FedEx diagnostic requests an OAuth token. In doctor mode, exit 0 means the selected checks succeeded, 2 means configuration or selection prevented the operation, 3 means authentication failed and 4 means tracking failed. The separate `tday track` command returns 0, 2 or 1 for a successful, skipped or failed lookup respectively. [Release diagnostic reference](https://github.com/Daylily-Informatics/daylily-carrier-tracking/blob/1.0.0/docs/doctor-examples.md)
