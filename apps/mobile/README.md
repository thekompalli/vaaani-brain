# Vaaani Mobile Capture

The mobile app will be a capture surface for the same Brain API used by the web app.

Primary entry points:

- app `+` capture,
- iOS Share Extension,
- Android Share Sheet target,
- voice note capture,
- pasted text,
- file/image share.

Every mobile action must create a Vaaani Capsule through `POST /capsules` or `POST /capsules/upload` with the same metadata contract as web capture.

Default mobile save:

```text
Saved -> Work / Inbox
```

Optional controls:

- Space,
- Thread,
- Private/restricted,
- Allow in Vaaani,
- Allow in Packs,
- Allow live realtime use.

Recommended implementation when we add the app:

- Expo React Native for the main app,
- native iOS/Android share extension modules when the capture flow needs system-level share-sheet support,
- offline queue for captures created without network.

