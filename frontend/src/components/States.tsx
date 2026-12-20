export function LoadingState({ label = "Loading data" }: { label?: string }) {
  return (
    <div role="status" className="flex h-40 items-center justify-center text-sm text-ink-2">
      <span className="mr-2 inline-block h-3 w-3 animate-pulse rounded-full bg-ink-3" />
      {label}
    </div>
  );
}

export function ErrorState({ error }: { error: Error }) {
  const status = (error as Error & { status?: number }).status;
  const hint =
    status === 503
      ? "The API is running but has no model artifacts. Run python scripts/run_pipeline.py, then restart the API."
      : status
        ? undefined
        : "The API could not be reached. Start it with uvicorn backend.app.main:app and reload this page.";
  return (
    <div role="alert" className="rounded-md border border-severe/40 bg-severe/5 p-4 text-sm">
      <p className="font-semibold">Could not load this data{status ? ` (HTTP ${status})` : ""}.</p>
      <p className="mt-1 text-ink-2">{error.message}</p>
      {hint && <p className="mt-1 text-ink-2">{hint}</p>}
    </div>
  );
}
