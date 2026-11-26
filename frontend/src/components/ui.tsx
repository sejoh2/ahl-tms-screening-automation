import { useEffect, useRef, type ReactNode } from "react";
import type { Status } from "../lib/api";
import { STATUS_TEXT } from "../lib/format";

export const StatusLabel = ({ status }: { status: Status }) => <span className={`st ${status}`}>{STATUS_TEXT[status] ?? status}</span>;

export const Tick = ({ title }: { title?: string }) => <span className="tick" title={title} aria-label={title ?? "verified"} />;

export function Skeleton({ lines = 3, height = 18 }: { lines?: number; height?: number }) {
  return (
    <div className="skeleton" aria-busy="true" aria-label="Loading">
      {Array.from({ length: lines }, (_, i) => <div key={i} style={{ height, width: `${92 - i * 11}%` }} />)}
    </div>
  );
}

export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  return (
    <div className="note err">
      <strong>Couldn't load this.</strong> {error instanceof Error ? error.message : String(error)}
      {retry && <button className="btn small" onClick={retry}>Try again</button>}
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="empty"><h2>{title}</h2>{children}</div>;
}

export function ConfirmDialog({ open, title, body, confirm, onConfirm, onClose }: {
  open: boolean; title: string; body: ReactNode; confirm: string; onConfirm: () => void; onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} className="dialog" onClose={onClose} onCancel={onClose}>
      <h2>{title}</h2>
      <div className="dialog-body">{body}</div>
      <div className="actions end">
        <button className="btn" onClick={onClose}>Cancel</button>
        <button className="btn go" onClick={() => { onConfirm(); onClose(); }} autoFocus>{confirm}</button>
      </div>
    </dialog>
  );
}

export function useDocumentTitle(title: string) {
  useEffect(() => { document.title = `${title} | Deal screening`; }, [title]);
}
