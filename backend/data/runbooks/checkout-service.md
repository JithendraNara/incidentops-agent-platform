# Checkout Service Runbook

## Upstream Dependency Failures

When the upstream payment provider starts returning 5xx, our checkout
service will surface user-facing errors. Mitigation steps:

1. Trip the upstream circuit breaker for `payments` upstream.
2. Switch the checkout service into degraded mode, serving cached cart
   data with a "we're experiencing issues" banner.
3. Page the on-call engineer if the upstream doesn't recover within 5
   minutes.

The circuit breaker settings that have worked historically are:
- failure threshold: 5
- cooldown: 30 seconds
- half-open requests: 3

## Memory Leaks

The checkout service has a known issue with the cart aggregator holding
references to large objects in the long-lived connection pool. If you
see `OutOfMemoryError` events, the immediate mitigation is to roll the
affected pod. The long-term fix is in JIRA-1234.

## Slow Dependency

If the dependency P99 latency exceeds 2 seconds, drop a load shedding
rule that returns 503 for non-critical write paths (cart save, etc).
Read paths (cart view, inventory check) can stay live.
