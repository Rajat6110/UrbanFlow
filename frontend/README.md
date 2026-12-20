# UrbanFlow dashboard

React + TypeScript + Vite + Tailwind front end for the UrbanFlow API. See the repository README for the full setup.

```bash
npm install
npm run dev        # http://localhost:5173, proxies /api to http://localhost:8000
npm test -- --run  # component and route tests (Vitest)
npm run build      # production bundle in dist/
```

`VITE_API_PROXY` changes the dev proxy target; `VITE_API_BASE` changes the API base path in a build.
