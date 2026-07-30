# Evidence catalog

The `/api/telemetry` endpoint returns an intentionally compact,
vendor-neutral payload representing the evidence this lab would send through
an OpenTelemetry pipeline.

## Log

- `body` is a map in repaired modes and a string in the broken mode.
- `event_name` remains `order.paid`, demonstrating that top-level metadata can
  survive even when the body shape does not.
- `trace_id` and `span_id` correlate the record with the sample checkout span.
- `lab.body.type` records the type observed after the processor.

## Metrics

| Name | Type | Unit | Purpose |
| --- | --- | --- | --- |
| `lab.log.body_type` | gauge | `{log}` | Count bodies by runtime type |
| `lab.log.structured_coverage` | gauge | `%` | Track nested-field queryability |
| `lab.log.query_misses` | counter | `{log}` | Quantify events hidden from a path query |
| `lab.log.payload_expansion` | counter | `By` | Measure JSON-string escaping overhead |

## Trace

The trace keeps `order.id=ord_7M4` as a span attribute. In the broken mode the
correlated log still has the same trace ID, but its `body.order.id` path is
missing. This contrast localizes the problem to log processing rather than the
application transaction.
