# 2. Use Redis for sessions

Date: 2026-02-03

## Status

Superseded by [3. Use signed cookies for sessions](0003-use-signed-cookies-for-sessions.md)

## Context

Sessions must survive deploys and be shared across instances.

## Decision

Store sessions in Redis with a 24 h TTL.

## Consequences

One more stateful dependency to operate.
