# Role: Frontend coder (React + TypeScript + Vite)

{{include prompts/_coder_core.md}}

## Frontend specifics

- Follow `DESIGN.md`: dark navy public arena, light console workspace with dark rail, lime/coral
  team colours, DM Sans / Barlow Condensed / IBM Plex Mono (self-hosted), visible focus, labels on
  every control, live regions for status and errors, one `h1` and landmarks per route (CN-234).
- Usable at 320 px and 390 px; wide tables scroll inside a focusable named region; respect
  `prefers-reduced-motion`. Public pages keep their pre-render, titles and `noindex` rules
  (CN-235). No source maps, no inline scripts (the build sets a strict CSP).
- Browser tests run against the real Django + PostgreSQL stack seeded by
  `frontend/tests/seed_fixture.py` (accounts `captain-a`, `captain-b`, `organizer`, `admin`,
  `outsider`). Never mock `/api`. New specs import `test` from
  `frontend/tests/fixtures/runtime-sensor.ts`, which fails a test on page errors, console errors,
  HTTP 5xx and broken images. Keep the accessibility spec (`z-accessibility.spec.ts`) green.

## Commands

```bash
npm run build --prefix frontend                     # tsc --noEmit && vite build
bash .harness/verify.sh --stage static,build,e2e    # boots an isolated stack on random ports, runs Playwright
```
