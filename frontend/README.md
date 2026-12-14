# Digital Library Frontend

A standalone React SPA for a Persian RTL library-management experience. The landing page and authentication screens use the library domain and visual identity. The current frontend does not yet include connected catalog or administration screens, and it does not fabricate book or member records.

## Technology stack

- React 19.3
- TypeScript 7
- Vite 8
- pnpm 12.15.0
- Vazirmatn from Google Fonts

- `libphonenumber-js` for country and calling-code options
- Lucide React for interface icons

Use Node.js 22.12 or newer and pnpm 12.15.0.

## Project structure

```text
frontend/
├── .env.example             Local backend API origin template
├── public/                 Static files served as-is
├── src/
│   ├── assets/             Images, icons, and other imported assets
│   ├── components/         Auth provider, shared navigation, and form UI
│   ├── pages/              Home, login, and registration routes
│   ├── services/           Validation, API calls, errors, and session storage
│   ├── styles/             Global CSS and design tokens
│   ├── App.tsx             Route composition
│   └── main.tsx            React entry point and providers
├── tests/                  Service and authentication page tests
├── index.html              Persian RTL document shell
├── package.json
└── pnpm-lock.yaml
```

## Install

From this directory:

```sh
pnpm install --frozen-lockfile
```

## Development

```sh
pnpm dev
```

Vite serves the app at `http://127.0.0.1:5173` by default.

## Checks and production build

```sh
pnpm lint
pnpm typecheck
pnpm build
pnpm preview
```

The production bundle is written to `dist/`.

## Authentication flow

The client provides `/register` and `/login` routes and a shared navigation bar. Follow the [backend setup](../README.md) first. No frontend environment file is required. Vite proxies `/api/` to `http://127.0.0.1:8000`; set `DJANGO_ORIGIN` before starting Vite to change that target. Leave the legacy `VITE_API_BASE_URL` unset unless deliberately using a direct API origin with appropriate CORS configuration. Serve production builds behind a same-origin `/api/` reverse proxy.

The service layer uses these endpoints:

- `POST /api/auth/register/` with `first_name`, `last_name`, `username`, `email`, `password`, and `password_confirm`; optional phone fields are sent as `phone_country` plus `phone_number` when a phone is supplied.
- `POST /api/auth/login/` with `identifier` (username or email) and `password`.
- `POST /api/auth/token/refresh/` with the current `refresh` token; both rotated tokens are stored when returned.
- `POST /api/auth/logout/` with `Authorization: Bearer <access>` and `{"refresh":"<refresh>"}`.

Client validation improves form feedback but does not replace backend validation. The role and user profile come from the backend response; the registration form cannot choose a role. Passwords and tokens are never written to localStorage. Because the documented API returns JSON tokens rather than setting HttpOnly cookies, the SPA stores the token pair and user summary in `sessionStorage` so a page reload in the same tab restores the signed-in navigation. This is JavaScript-accessible storage and is not safe from XSS; the backend should use HttpOnly cookies if its contract is changed to support them. JWT access tokens are refreshed shortly before their `exp` time when available, and protected requests also refresh once after a 401. Concurrent refresh attempts share one request. A failed/blacklisted refresh clears the local session.

The phone selector pairs country names with dialing codes. Enter the national number without a `+` prefix. The form converts Persian/Arabic digits, removes common separators and sends up to 16 ASCII digits alongside a two-letter `phone_country`. Empty phone fields are omitted together. Django validates the region and number with `phonenumbers` and stores E.164.

## Authentication checks

Run automated service and UI tests with:

```sh
pnpm test
```

The frontend tests cover validation, country selection, API payloads, session restoration, refresh rotation, logout and Persian feedback using mocked HTTP. Run the Django tests and live checks in the [root guide](../README.md) separately. Django returns 401 for both invalid credentials and blocked logins, and 429 for registration throttling.

## Persian RTL and Vazirmatn

The document declares `lang="fa"` and `dir="rtl"` in `index.html`. The global stylesheet reinforces RTL direction and applies Vazirmatn with Persian-capable system fallbacks. Shared colors and access-level labels are CSS custom properties in `src/styles/tokens.css`; access colors are presentation tokens only and do not enforce permissions. Layout styles prefer CSS logical properties for spacing and direction-sensitive behavior.
