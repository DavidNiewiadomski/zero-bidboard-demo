import type { ReactElement } from "react";

export function EmptyState({
  title,
  description,
}: {
  title: string;
  description?: string;
}): ReactElement {
  return (
    <div className="empty-state" data-testid="empty-state">
      <h2>{title}</h2>
      {description ? <p className="subtitle">{description}</p> : null}
      <p className="subtitle">Content ships in later §20 tickets (BB-019+).</p>
    </div>
  );
}