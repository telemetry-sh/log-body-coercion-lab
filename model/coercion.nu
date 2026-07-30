#!/usr/bin/env nu

# A deterministic OpenTelemetry structured-log body model.
# The browser and API call this script, so every displayed number comes from
# the Nushell implementation rather than a duplicated JavaScript formula.

def clamp [value: int, minimum: int, maximum: int] {
    if $value < $minimum {
        $minimum
    } else if $value > $maximum {
        $maximum
    } else {
        $value
    }
}

def pct [part: int, whole: int] {
    if $whole == 0 {
        0
    } else {
        (($part * 10000 / $whole | math round) / 100)
    }
}

def main [
    --logs-per-minute: int = 20000
    --structured-percent: int = 65
    --fields-per-event: int = 12
    --mode: string = "stringify"
] {
    let volume = clamp $logs_per_minute 100 1000000
    let rollout = clamp $structured_percent 0 100
    let fields = clamp $fields_per_event 1 100
    let selected_mode = if $mode in ["stringify", "preserve", "parse"] {
        $mode
    } else {
        "stringify"
    }

    let affected = ($volume * $rollout / 100 | math round)
    let unaffected = $volume - $affected
    let is_broken = $selected_mode == "stringify"
    let string_bodies = if $is_broken { $affected } else { 0 }
    let map_bodies = $volume - $string_bodies
    let query_misses = $string_bodies
    let coverage = pct $map_bodies $volume

    # Escaped JSON repeats quotes and separators, while reparsing it at query
    # time consumes CPU. These estimates are deliberately simple and visible.
    let structured_bytes = 96 + ($fields * 24)
    let string_bytes = $structured_bytes + 2 + ($fields * 5)
    let payload_growth = $string_bodies * ($string_bytes - $structured_bytes)
    let reparse_cpu_ms = ($string_bodies * (0.018 + ($fields * 0.002)) | math round)

    let structured_body = {
        event: "order.paid"
        order: {
            id: "ord_7M4"
            total: 149.95
            currency: "USD"
        }
        customer: {
            tier: "gold"
        }
        outcome: "accepted"
    }
    let encoded_body = ($structured_body | to json --raw)

    let verdict = if $is_broken {
        "payload present, structure lost"
    } else if $selected_mode == "parse" {
        "string parsed back into AnyValue map"
    } else {
        "AnyValue map preserved end to end"
    }

    let collector_body_type = if $is_broken { "string" } else { "map" }
    let processor = if $selected_mode == "parse" {
        "parse_json(body)"
    } else if $selected_mode == "preserve" {
        "identity"
    } else {
        "to_json_string(body)"
    }

    {
        schema_version: "1.0"
        scenario: {
            logs_per_minute: $volume
            structured_percent: $rollout
            fields_per_event: $fields
            mode: $selected_mode
            affected_logs_per_minute: $affected
            unaffected_logs_per_minute: $unaffected
        }
        summary: {
            verdict: $verdict
            body_type_after_pipeline: $collector_body_type
            structured_coverage_percent: $coverage
            query_misses_per_minute: $query_misses
            payload_growth_bytes_per_minute: $payload_growth
            estimated_reparse_cpu_ms_per_minute: $reparse_cpu_ms
            map_bodies_per_minute: $map_bodies
            string_bodies_per_minute: $string_bodies
        }
        flow: [
            {
                stage: "application"
                body_type: "map"
                nested_queryable: true
                note: "structured event emitted"
            }
            {
                stage: "processor"
                body_type: $collector_body_type
                nested_queryable: (not $is_broken)
                note: $processor
            }
            {
                stage: "backend"
                body_type: $collector_body_type
                nested_queryable: (not $is_broken)
                note: (if $is_broken {
                    "order.id is hidden inside a string"
                } else {
                    "order.id remains an indexed path"
                })
            }
        ]
        comparison: [
            {
                pipeline: "structured baseline"
                body_type: "map"
                structured_coverage_percent: 100
                query_misses_per_minute: 0
                bytes_per_log: $structured_bytes
            }
            {
                pipeline: $selected_mode
                body_type: $collector_body_type
                structured_coverage_percent: $coverage
                query_misses_per_minute: $query_misses
                bytes_per_log: (if $is_broken { $string_bytes } else { $structured_bytes })
            }
        ]
        signals: [
            {
                name: "lab.log.body_type"
                type: "gauge"
                unit: "{log}"
                labels: {body_type: "map"}
                value: $map_bodies
            }
            {
                name: "lab.log.body_type"
                type: "gauge"
                unit: "{log}"
                labels: {body_type: "string"}
                value: $string_bodies
            }
            {
                name: "lab.log.structured_coverage"
                type: "gauge"
                unit: "%"
                labels: {}
                value: $coverage
            }
            {
                name: "lab.log.query_misses"
                type: "counter"
                unit: "{log}"
                labels: {field: "body.order.id"}
                value: $query_misses
            }
            {
                name: "lab.log.payload_expansion"
                type: "counter"
                unit: "By"
                labels: {cause: "json_string_escape"}
                value: $payload_growth
            }
        ]
        queries: [
            {
                title: "Inventory the runtime body types"
                query: "logs | summarize count() by typeof(body)"
            }
            {
                title: "Find events whose nested order ID disappeared"
                query: "logs | where event.name == \"order.paid\" and body.order.id is null"
            }
            {
                title: "Compare rollout cohorts"
                query: "logs | summarize coverage=count_if(body.order.id != null) / count() by service.version"
            }
        ]
        specimen: {
            structured: $structured_body
            stringified: $encoded_body
            nested_path: "body.order.id"
            expected_value: "ord_7M4"
        }
    } | to json
}
