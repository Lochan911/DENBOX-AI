# Security

## Reporting a problem

Please report security problems privately. When **Report a vulnerability** appears on this repository's Security
tab, use it. Until then, open an issue titled "Security contact" that contains no details, and you will be given a
private way to send them. Please do not describe a security problem in a public issue. Include the
version (Preferences → About), what you did, and what happened. Please do not include real chats, documents,
tokens or other private data.

## Supported versions

DENBOX AI is in development, and only the newest version on `main` receives fixes. There is no signed public release yet.

## What the app is designed to do

- Language models run on your Mac. Cloud models are off until you choose one and agree to what will be sent.
- Code shipped inside a model folder is never run. Model downloads are checked against their published checksums.
- Tokens are kept in the macOS Keychain. Diagnostic reports remove tokens, keys, e-mail addresses and private paths.
- The app does not turn off Gatekeeper, quarantine or any other macOS protection.

The details are in [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) and [docs/PERMISSIONS.md](docs/PERMISSIONS.md).
