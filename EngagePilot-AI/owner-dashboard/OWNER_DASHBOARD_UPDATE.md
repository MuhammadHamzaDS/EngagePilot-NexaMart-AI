# EngagePilot Owner Dashboard Update

## Product model

This frontend now follows the current single-owner EngagePilot product model.

- No Teams page or team-member management UI.
- No separate Approvals page or approval inbox.
- Owner actions are performed from Agent Chat.
- Safe actions may execute directly according to the backend capability policy.
- Sensitive actions use an in-chat Confirm / Cancel step.
- The backend `owner_approval` enum is intentionally preserved for compatibility and is presented as **Owner confirmation** in the UI.

## Navigation

- Dashboard
- Connected Stores
- Agent Chat
- Conversations
- Capabilities
- Knowledge Base
- Settings

## Agent Chat

The Agent Chat page lets the authenticated owner:

1. Select a connected store.
2. Start or reopen an owner agent session.
3. Send natural-language requests to EngagePilot.
4. Confirm or cancel sensitive actions directly in the chat.

## Verification

The updated source passes:

- TypeScript project compilation (`tsc -b`)
- ESLint for `src`

`dist` must be regenerated on the Windows development machine with `npm run build` because the uploaded `node_modules` contains Windows-native Vite/Rolldown bindings and cannot be bundled in the Linux build environment used for this update.
