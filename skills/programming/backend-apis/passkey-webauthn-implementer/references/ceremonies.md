# Ceremonies

## Registration

Server (SimpleWebAuthn, Node):
```ts
import { generateRegistrationOptions, verifyRegistrationResponse } from "@simplewebauthn/server";

const options = await generateRegistrationOptions({
  rpName: "Acme", rpID: "example.com",
  userID: user.webauthnHandle,                 // random bytes stored on the user, not the email
  userName: user.email, userDisplayName: user.name,
  attestationType: "none",
  excludeCredentials: user.passkeys.map((p) => ({ id: p.credentialId, transports: p.transports })),
  authenticatorSelection: { residentKey: "preferred", userVerification: "preferred" },
});
await challenges.save(user.id, options.challenge, { ttlSeconds: 300 });    // single use

const v = await verifyRegistrationResponse({
  response: body, expectedChallenge: await challenges.take(user.id),
  expectedOrigin: ["https://example.com", "android:apk-key-hash:..."], expectedRPID: "example.com",
  requireUserVerification: true,
});
if (v.verified) await passkeys.insert({ userId: user.id, ...v.registrationInfo.credential,
  deviceType: v.registrationInfo.credentialDeviceType, backedUp: v.registrationInfo.credentialBackedUp });
```
Browser: `startRegistration({ optionsJSON: options })` from `@simplewebauthn/browser`, or
`navigator.credentials.create({ publicKey })` with `PublicKeyCredential.parseCreationOptionsFromJSON`.

## Authentication (discoverable, with autofill)

```ts
const options = await generateAuthenticationOptions({ rpID: "example.com", userVerification: "required", allowCredentials: [] });
await challenges.saveAnonymous(options.challenge, { ttlSeconds: 300 });
// browser: <input autocomplete="username webauthn"> + startAuthentication({ optionsJSON: options, useBrowserAutofill: true })

const cred = await passkeys.findByCredentialId(body.id);            // reject if unknown
const v = await verifyAuthenticationResponse({
  response: body, expectedChallenge: await challenges.takeAnonymous(body.response.clientDataJSON),
  expectedOrigin: ALLOWED_ORIGINS, expectedRPID: "example.com",
  credential: { id: cred.credentialId, publicKey: cred.publicKey, counter: cred.counter, transports: cred.transports },
  requireUserVerification: true,
});
if (v.verified) { await passkeys.updateCounter(cred.id, v.authenticationInfo.newCounter); createSession(cred.userId); }
```
Check that the user handle in the assertion matches the credential's user.

## Data model

| Column | Notes |
|--------|-------|
| `credential_id` | Unique, indexed (base64url) |
| `user_id` | Owner |
| `public_key` | COSE key bytes |
| `counter` | Sign count |
| `transports` | usb, nfc, ble, internal, hybrid |
| `device_type` / `backed_up` | singleDevice vs multiDevice (synced) |
| `aaguid` | Authenticator model (show friendly names via the FIDO MDS / community AAGUID lists) |
| `name`, `created_at`, `last_used_at` | Management UI |

## Libraries

| Language | Library |
|----------|---------|
| Node | @simplewebauthn/server + /browser |
| Python | py_webauthn |
| Java | webauthn4j, Yubico java-webauthn-server |
| Go | go-webauthn/webauthn |
| .NET | Fido2NetLib |
| iOS | AuthenticationServices (`ASAuthorizationPlatformPublicKeyCredentialProvider`) |
| Android | Credential Manager (`androidx.credentials`) |

## Native apps

- iOS: Associated Domains entitlement `webcredentials:example.com` + `/.well-known/apple-app-site-association`.
- Android: `/.well-known/assetlinks.json` with the app's signing certificate fingerprint and
  `delegate_permission/common.get_login_creds`; Android origins look like `android:apk-key-hash:<hash>` and must be allowed
  on the server.
- Related Origin Requests (`/.well-known/webauthn`) let several of your domains share one RP ID.
