export default function Header({ state, updatedAt }) {
  const connected = Boolean(state?.mcp_connected);
  const telegram = state?.telegram || {};

  return (
    <header className="app-header">
      <div>
        <p className="eyebrow">Panel familiar de cuidado</p>
        <h1>🧓 Asistente Mayor</h1>
        <p>Monitoreo y administración del adulto mayor.</p>
      </div>
      <div className="status-group">
        <span className={`status-pill ${connected ? "success" : "danger"}`}>
          ☁️ MCP {connected ? "Conectado" : "Desconectado"}
        </span>
        <span className={`status-pill ${telegram.configured ? "success" : "warning"}`}>
          ✈️ {telegram.status || "Telegram no configurado"}
        </span>
        <small>Actualizado: {updatedAt || "—"}</small>
      </div>
    </header>
  );
}
