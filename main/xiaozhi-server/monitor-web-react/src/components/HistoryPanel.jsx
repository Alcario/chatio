const labels = {
  emergency: "🚨 Emergencia",
  medication: "💊 Medicación",
  medication_taken: "✅ Medicación tomada",
  medication_not_taken: "⚠️ Medicación no tomada",
  medication_reminder: "🔔 Recordatorio",
  activity: "🚶 Actividad",
  vitals: "❤️ Signos vitales",
};

export default function HistoryPanel({ events = [] }) {
  return (
    <section className="card wide">
      <div className="section-heading"><span>🕒</span><div><h2>Historial</h2><p>Últimos eventos registrados por el sistema.</p></div></div>
      <div className="history-list">
        {events.length === 0 && <p className="empty">Todavía no hay eventos.</p>}
        {[...events].reverse().map((event) => (
          <article key={event.id} className={`history-item ${event.type}`}>
            <div><b>{labels[event.type] || event.type.replaceAll("_", " ")}</b><p>{event.message}</p></div>
            <div className="history-meta"><span>{event.status}</span><small>{event.timestamp}</small></div>
          </article>
        ))}
      </div>
    </section>
  );
}
