# Admin web

Vite + React 19 + TypeScript, Redux Toolkit (RTK Query), MUI v7, React Router.

```
npm install
npm run dev        # http://localhost:5173, proxies /api to localhost:8000
npm test -- --run  # vitest
npm run lint && npm run typecheck && npm run build
```

Structure: `src/app` (store, theme, layout, routes), `src/api` (baseApi with
refresh-on-401), `src/features/<name>` (slice, endpoints, pages).
Auth tokens live in `localStorage` (XSS tradeoff, internal tool; httpOnly cookies are the upgrade path).
