export default function EmergencyPanel({ emergency, onAttend, onTest, busy }) {
  if (!emergency) {
    return (
      <section className="card emergency-card calm">
        <div>
          <span className="section-icon">✅</span>
          <h2>Sin alertas activas</h2>
          <p>No hay emergencias pendientes.</p>
        </div>
        <button className="danger-button" onClick={onTest} disabled={busy}>
          Probar emergencia
        </button>
      </section>
    );
  }

  return (
    <section className={`card emergency-card active ${emergency.attended ? "attended" : ""}`}>
      <div>
        <span className="section-icon">🚨</span>
        <h2>EMERGENCIA DETECTADA</h2>
        <p className="emergency-message">{emergency.message}</p>
        <div className="detail-grid">
          <span><b>Adulto mayor:</b> {emergency.patient_name || "Sin registrar"}</span>
          <span><b>Fecha/hora:</b> {emergency.timestamp || "—"}</span>
          <span><b>Estado:</b> {emergency.status || "pendiente"}</span>
          <span><b>Telegram:</b> {emergency.telegram_status || "Sin información"}</span>
        </div>
      </div>
      <div className="button-row">
        <button onClick={onAttend} disabled={busy || emergency.attended}>
          {emergency.attended ? "Emergencia atendida" : "Marcar como atendida"}
        </button>
        <button className="danger-button" onClick={onTest} disabled={busy}>
          Probar emergencia
        </button>
      </div>
    </section>
  );
}
