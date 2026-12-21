export default function SummaryCard({ label, value, icon: Icon, tone }) {
  return (
    <article className={`summary-card tone-${tone || "violet"}`}>
      <div>
        <p className="summary-label">{label}</p>
        <strong>{value ?? 0}</strong>
      </div>
      {Icon && (
        <div className="summary-icon">
          <Icon size={20} />
        </div>
      )}
    </article>
  );
}
