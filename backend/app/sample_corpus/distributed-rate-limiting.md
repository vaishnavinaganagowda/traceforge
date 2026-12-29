# Distributed Rate Limiting Architecture

## Core Algorithms
Production API gateways rely on four classic rate-limiting algorithms:
- **Token Bucket**: Tokens refill at a steady rate up to a bucket capacity. Allows controlled traffic bursts while enforcing an average throughput ceiling.
- **Leaky Bucket**: Requests enter a FIFO queue and drain at a fixed constant rate. Produces smooth downstream traffic at the cost of added tail latency during spikes.
- **Fixed Window Counter**: Counts requests per discrete time bucket (e.g., per minute). Simple and memory-efficient, but susceptible to boundary bursts of up to 2x the limit.
- **Sliding Window Counter**: Combines the previous and current window counts weighted by elapsed overlap, eliminating boundary spikes while keeping O(1) memory per key.

## Atomic Redis Execution
In a distributed system with multiple gateway replicas, naive read-modify-write counters suffer from race conditions. Rate limiters execute check-and-increment operations atomically using Redis Lua scripts or Redis pipelined `MULTI/EXEC` blocks. A Lua script runs single-threaded inside Redis, guaranteeing consistency between reading the current counter, checking the threshold, incrementing the key, and applying the TTL.

## Partitioning, Fail-Open vs Fail-Closed
To prevent hot keys from saturating a single Redis shard, high-volume APIs shard counters by tenant ID and region, or maintain a local in-memory L1 bucket that syncs asynchronously with Redis every 100 to 500 milliseconds. This trades slight global accuracy (typically 1-5% overshoot) for sub-millisecond p99 gateway latency.

When the Redis cluster becomes unreachable, teams must explicitly pick a degradation policy: **fail-open** allows traffic through to preserve availability (preferred for read-heavy consumer endpoints), whereas **fail-closed** rejects requests with HTTP 429 or 503 to protect sensitive billing, authentication, or quota-bound downstream services.
