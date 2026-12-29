# From a scanned label to a shipment observation

A receiving application has three different questions. Which carrier might have issued this label? What does that carrier report? Has the receiving team accepted the parcel? The library answers the first two. The receiving application records the last decision.

## Which identifier should the application keep?

Keep the scan as a string, including leading zeros. Local recognition can recover a carrier query number from a longer label. Store the original scan, the operator’s choice and the query number separately so another reader can reconstruct what happened.

| Recognition status | What the user should see | What automatic tracking does |
| --- | --- | --- |
| `identified` | A single suggested carrier and any decoded query number | Selects that carrier, then considers provider support and configuration |
| `ambiguous` | The possible matches, even when only one candidate is shown | Returns `carrier_ambiguous` without a provider request |
| `unknown` | The original text and an unresolved carrier | Returns `carrier_unknown` for nonblank input |

For instance, the [catalog example](migration-1.0.md#replace-the-single-carrier-guess) `32971514560102447849175802862014` yields the FedEx query number `784917580286`. Retaining only the shorter number loses the label as scanned.

## Where does the network request happen?

`recognize_tracking_number(scan)` works offline. The Python and CLI entry points differ when starting a lookup.

| Entry point | Provider selection |
| --- | --- |
| `UnifiedTracker()` | Both providers start disabled. Configure or explicitly enable the desired provider. |
| `UnifiedTracker(ups_config=profile)` | Enables UPS using the supplied mapping. Explicit `ups_enabled=False` takes precedence. FedEx has corresponding settings. |
| `tday track` | Enables lookup for FedEx and UPS and resolves the selected profile. A profile path override requires an explicit `--carrier fedex` or `--carrier ups`. |

An operator may select a carrier explicitly. The library uses a matching candidate’s decoded query number when available. Otherwise it passes the supplied scan to the chosen provider. A manual selection therefore matters even for unrecognized labels. UPS supports the Track endpoint only.

## What should the application record?

Read the outcome from `track()` or `track_ops_meta()`. The latter omits the raw response. The CLI’s `--no-raw` option has the same purpose.

| Lookup outcome | Track exit | Evidence and next action |
| --- | --- | --- |
| `succeeded` | 0 | Keep the carrier, queried number, source and returned observations. Read the delivery state from the metadata. A successful lookup can describe a parcel in transit. |
| `not_attempted` | 2 | Read `reason`. Resolve ambiguity, missing configuration or disabled lookup in the appropriate place. Unsupported carriers have no live result. |
| `failed` | 1 | Retain the provider reason and message. A timeout or access error leaves the shipment state unknown. |

These exit codes describe lookup outcomes. A CLI usage error can also exit 2 before a lookup. In contrast, `tday recognize` exits 0 for all three recognition statuses. A receiving application that accepts a parcel while tracking is unavailable should record the local receipt independently.

See the [Python contract](../REQUIREMENTS.md), [diagnostic guide](doctor-examples.md) and [selection implementation](../daylily_carrier_tracking/unified_tracker.py).
