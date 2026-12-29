# OAuth 2.0 and PKCE Security Guide

## Authorization Code Flow with PKCE
Public clients such as single-page web applications (SPAs) and native mobile apps cannot safely store a static `client_secret`. OAuth 2.1 standardizes the Authorization Code Flow with **PKCE (Proof Key for Code Exchange, RFC 7636)** for all clients.

Before redirecting to the authorization server, the client generates a high-entropy `code_verifier` (43 to 128 characters) and derives a `code_challenge = BASE64URL(SHA256(code_verifier))` using the `S256` method. The client sends `code_challenge` on the authorization request and reveals the raw `code_verifier` only during the back-channel token exchange. An attacker who intercepts the authorization code cannot redeem it without the verifier.

## State Parameter and CSRF Protection
Always bind an authorization redirect to a cryptographically random, single-use `state` parameter stored in the initiating browser session. On callback, reject any response whose `state` value does not match strictly. This blocks login CSRF attacks that attempt to force a victim into an attacker's account.

## Token Storage and Lifetimes
Keep access tokens short-lived (5 to 15 minutes) and scope them minimally using least-privilege claims. For web apps, avoid storing refresh tokens in `localStorage`, which is exposed to any XSS payload. Prefer a Backend-for-Frontend (BFF) pattern storing tokens inside `HttpOnly`, `Secure`, `SameSite=Lax` cookies, combined with refresh token rotation and reuse detection to revoke compromised token families immediately.
