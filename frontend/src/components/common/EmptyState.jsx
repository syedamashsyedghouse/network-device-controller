import { Inbox } from "lucide-react";

export default function EmptyState({ title, description }) {
  return (
    <div className="empty-state">
      <div className="empty-icon"><Inbox size={24} /></div>
      <h3>{title}</h3>
      {description && <p>{description}</p>}
    </div>
  );
}
