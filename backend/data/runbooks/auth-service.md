# Auth Service Runbook

## Token Validation Errors

A spike in token validation errors usually means the JWT signing key
is being rotated. Steps:

1. Check the `auth-service` logs for `kid` mismatches.
2. Verify the JWKS endpoint is returning the new key.
3. If the JWKS endpoint is down, fall back to the static key file in
   `secrets/auth/jwt-signing-key.pem` and roll the auth service pods.

## High Latency on Login

The login flow hits 3 internal services: rate limiter, credential
store, and session store. To isolate:

1. Check p99 for each downstream from the auth service metrics.
2. The most common culprit is the rate limiter (Redis cluster).
3. If the rate limiter is slow, temporarily raise the rate limit to
   10x the normal value to keep users logging in.

## MFA Failures

If MFA is failing for a large fraction of users, the TOTP secret
distribution is likely failing. Steps:

1. Check the `mfa-issuer` service health.
2. If it's down, disable MFA enforcement temporarily via the
   `MFA_ENFORCED` feature flag.
