import { useState } from "react";

const empty = { heart_rate: "", blood_pressure: "", oxygen_saturation: "", temperature: "", recorded_at: "" };

export default function VitalsPanel({ vitals = {}, onSave }) {
  const [form, setForm] = useState(empty);
  const change = ({ target }) => setForm((current) => ({ ...current, [target.name]: target.value }));
  const submit = async (event) => {
    event.preventDefault();
    if (await onSave(form)) setForm(empty);
  };

  return (
    <section className="card">
      <div className="section-heading"><span>❤️</span><div><h2>Signos vitales</h2><p>Último registro: {vitals.recorded_at || "—"}</p></div></div>
      <div className="vitals-grid">
        <div><b>{vitals.heart_rate || "—"}</b><span>Frecuencia</span></div>
        <div><b>{vitals.blood_pressure || "—"}</b><span>Presión</span></div>
        <div><b>{vitals.oxygen_saturation || "—"}</b><span>Oxígeno</span></div>
        <div><b>{vitals.temperature || "—"}</b><span>Temperatura</span></div>
      </div>
      <form className="form-grid" onSubmit={submit}>
        <label>Frecuencia cardíaca<input name="heart_rate" value={form.heart_rate} onChange={change} /></label>
        <label>Presión arterial<input name="blood_pressure" value={form.blood_pressure} onChange={change} placeholder="120/80" /></label>
        <label>Saturación de oxígeno<input name="oxygen_saturation" value={form.oxygen_saturation} onChange={change} /></label>
        <label>Temperatura<input name="temperature" value={form.temperature} onChange={change} /></label>
        <button className="full">Guardar signos vitales</button>
      </form>
    </section>
  );
}
