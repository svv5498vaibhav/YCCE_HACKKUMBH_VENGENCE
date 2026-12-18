# Judge Demo handoff · 18 December 2026

Open [the workspace](http://localhost:5173/) and choose **Start Judge Demo**. Save a partial case, create another, switch back and reload. Open **Dashboard** to see saved cases and retry service status. Use separate browser profiles for independent guests.

## Verified on Windows

| Check | Result |
| --- | --- |
| Python suite | 30 passed in 2.06 seconds, including MongoDB integration tests |
| Web build | TypeScript passed. Vite bundled 1,834 modules in 2.99 seconds. |
| Guest separation | Two Chrome contexts received different HttpOnly cookies. The second guest saw an empty list and received 404 for both GET and PATCH of the first guest's case. |
| Persistence | Partial creation, switch, refresh, edit and reopening passed through Vite. |
| Session lifecycle | Logout revoked access. A separate localhost API with a five-second lifetime cleared the UI selection on expiry and rejected cookie replay with 401. |
| Request protection | Invalid CSRF tokens, unexpected origins and owner fields were rejected. |
| Health and version | An interrupted health request recovered on refresh. The proxy returned connected health and version 0.1.0. |
| Layout | Keyboard save, per-tab help, mobile actions and panel scrolling passed in Chrome at 375 px. |

See [repeatable checks](../docs/TESTING.md) and [API details](../docs/API_CONTRACTS.md). The normal session lasts two hours. The case store is `cases`. The existing empty Phase 0 `projects` collection was left untouched.

Analysis tabs and Reports display empty states. No runs, biological measurements or exports were generated. Saved accounts are deferred.
