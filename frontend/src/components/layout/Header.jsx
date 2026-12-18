import { CheckCircle2 } from "lucide-react";

export default function Header({ title }) {
  return (
    <header className="top-header">
      <h1>{title}</h1>
      <div className="header-status">
        <span className="system-status">
          <CheckCircle2 size={15} />
          Controller operational
        </span>
      </div>
    </header>
  );
}
