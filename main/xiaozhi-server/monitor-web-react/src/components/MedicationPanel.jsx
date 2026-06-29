import { useState } from "react";

const empty = { name: "", dose: "", schedule: "", notes: "", status: "pendiente" };

export default function MedicationPanel({ medications = [], onAdd, onStatus }) {
  const [form, setForm] = useState(empty);
  const change = ({ target }) => setForm((current) => ({ ...current, [target.name]: target.value }));
  const submit = async (event) => {
    event.preventDefault();
    if (await onAdd(form)) setForm(empty);
  };

  return (
    <section className="card wide">
      <div className="section-heading"><span>💊</span><div><h2>Medicación</h2><p>Resumen diario y confirmaciones de toma.</p></div></div>
      <form className="form-grid medication-form" onSubmit={submit}>
        <label>Medicamento<input required name="name" value={form.name} onChange={change} /></label>
        <label>Dosis<input name="dose" value={form.dose} onChange={change} /></label>
        <label>Horario<input type="time" name="schedule" value={form.schedule} onChange={change} /></label>
        <label>Observaciones<input name="notes" value={form.notes} onChange={change} /></label>
        <button className="full">Agregar medicación</button>
      </form>
      <div className="item-list">
        {medications.length === 0 && <p className="empty">No hay medicaciones registradas.</p>}
        {medications.map((item) => (
          <article className="list-item" key={item.id}>
            <div>
              <h3>{item.name} <span className={`tag ${item.status.replace(" ", "-")}`}>{item.status}</span></h3>
              <p>{[item.dose, item.schedule, item.notes].filter(Boolean).join(" · ") || "Sin detalle"}</p>
            </div>
            <div className="button-row compact">
              <button onClick={() => onStatus(item.id, "taken")}>Tomada</button>
              <button className="danger-button" onClick={() => onStatus(item.id, "not-taken")}>No tomada</button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
