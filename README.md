# Log Body Coercion Lab

The payload arrived. The shape did not.

This interactive lab models a structured OpenTelemetry log body that is
serialized into an escaped JSON string by a processor. The bytes still reach
the backend, volume and delivery dashboards remain healthy, but paths such as
`body.order.id` no longer exist.

The default scenario emits 20,000 logs per minute. A broken processor is rolled
out to 65% of the fleet, and each structured event contains 12 fields:

| Signal | Stringified rollout | Preserve the map |
| --- | ---: | ---: |
| Structured body coverage | 35% | 100% |
| Nested-query misses / minute | 13,000 | 0 |
| Escaping overhead / minute | 806,000 bytes | 0 bytes |
| Estimated reparse CPU / minute | 546 ms | 0 ms |

Every result is computed by the Nushell model in
[`model/coercion.nu`](model/coercion.nu). The browser contains no duplicate
simulation formula.

## Why this happens

The OpenTelemetry Logs Data Model defines `Body` as `AnyValue`. That value may
be a human-readable string or structured data composed of arrays and maps.
The model explicitly requires support for `AnyValue` so the semantics of
structured application logs can be preserved.

Those two bodies are not equivalent:

```text
map
{order: {id: "ord_7M4"}}
  └── body.order.id is an addressable path

string
"{\"order\":{\"id\":\"ord_7M4\"}}"
  └── body.order.id is absent; the whole body is one scalar
```

A generic JSON serializer can therefore be perfectly lossless at the byte
level and still be destructive at the telemetry-model level.

Primary references:

- [OpenTelemetry Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
- [Nushell scripting guide](https://www.nushell.sh/book/scripts.html)

## The repairs

The controls demonstrate two safe contracts:

1. **Preserve** — carry the original map as an `AnyValue` through every
   processor and exporter.
2. **Parse** — when an upstream boundary can only produce JSON text, parse the
   text into a map before constructing the OpenTelemetry log record.

Both restore `body.order.id` as a real path. Preserving the original type is
preferable because parsing adds work and another failure mode.

## What telemetry.sh reveals

Delivery counts alone cannot detect this failure. The lab emits correlated
logs, metrics, and a trace that expose the shape transition:

- `lab.log.body_type{body_type="map|string"}` inventories runtime body types.
- `lab.log.structured_coverage` tracks the fraction of queryable bodies.
- `lab.log.query_misses{field="body.order.id"}` quantifies hidden events.
- `lab.log.payload_expansion{cause="json_string_escape"}` measures wire bloat.
- a trace-linked sample log lets you compare `body.order.id` with the
  still-present `order.id` span attribute.

Try the investigation queries in the UI:

```text
logs | summarize count() by typeof(body)
logs | where event.name == "order.paid" and body.order.id is null
logs | summarize coverage=count_if(body.order.id != null) / count() by service.version
```

This is the useful contrast: an ingest chart stays flat while a type-aware
query shows exactly which rollout stopped being explorable.

## Run locally

Install [Nushell 0.114.1](https://github.com/nushell/nushell/releases/tag/0.114.1)
or a compatible release, then:

```bash
make check
make run
```

Open <http://localhost:8080>.

The live endpoints are:

```text
GET /healthz
GET /api/simulate
GET /api/telemetry
```

Example repairs:

```bash
curl 'http://localhost:8080/api/simulate?mode=preserve'
curl 'http://localhost:8080/api/simulate?mode=parse'
```

If `nu` is outside your `PATH`, provide it explicitly:

```bash
NU_BIN=/path/to/nu make check
NU_BIN=/path/to/nu make run
```

## Run with Docker

```bash
docker compose up --build
```

The image downloads the pinned Nushell release and verifies its upstream
checksum, runs the model and service tests during the build, then serves the
lab as an unprivileged user.

## Repository layout

```text
.
├── model/coercion.nu       # deterministic body-shape model
├── service/server.py       # static site, model API, OTLP-shaped evidence
├── tests/                  # model, service, and frontend contracts
├── public/                 # dependency-free interactive shape scanner
├── telemetry/signals.md    # emitted evidence catalog
├── Dockerfile
└── compose.yaml
```

## License

MIT
