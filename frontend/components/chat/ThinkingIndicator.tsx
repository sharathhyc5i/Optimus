export function ThinkingIndicator() {
  return (
    <div role="status" aria-label="Optimus is thinking" className="flex items-center gap-3 py-2">
      <span className="shimmer h-3.5 w-40 rounded-full" aria-hidden="true" />
    </div>
  );
}
