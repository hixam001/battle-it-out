// A list that spans pages offers Previous and Next; one page needs no controls.
export const LIST_PAGE_SIZE = 50;

export function Pager({ label, offset, next, busy, onChange }: {
  label: string; offset: number; next: number | null | undefined; busy?: boolean; onChange: (offset: number) => void;
}) {
  if (offset === 0 && next == null) return null;
  return (
    <nav className="notice-actions notice-pagination" aria-label={label}>
      <button className="text-button" disabled={busy || offset === 0}
        onClick={() => onChange(Math.max(0, offset - LIST_PAGE_SIZE))}>Previous</button>
      <span aria-live="polite">Page {Math.floor(offset / LIST_PAGE_SIZE) + 1}</span>
      <button className="text-button" disabled={busy || next == null}
        onClick={() => { if (next != null) onChange(next); }}>Next</button>
    </nav>
  );
}
