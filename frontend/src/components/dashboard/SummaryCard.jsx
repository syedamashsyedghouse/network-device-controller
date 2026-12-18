export default function SummaryCard({ label, value, icon: Icon, tone }) {
  return (
    <article className="summary-card">
      <div>
        <p>{label}</p>
        <strong>{value ?? 0}</strong>
      </div>
      {Icon && (
        <div className={`summary-icon ${tone || ""}`}>
          <Icon size={20} />
        </div>
      )}
    </article>
  );
}
