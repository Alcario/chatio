import { useState } from "react";

export default function ActivityPanel({ activity, onSave }) {
  const [form, setForm] = useState({ steps: "", level: "normal", notes: "" });
  const change = ({ target }) => setForm((current) => ({ ...current, [target.name]: target.value }));
  const submit = async (event) => {
    event.preventDefault();
    if (await onSave(form)) setForm({ steps: "", level: "normal", notes: "" });
  };

  return (
    <section className="card">
      <div className="section-heading"><span>🚶</span><div><h2>Actividad diaria</h2><p>{activity?.updated_at ? `${activity.steps} pasos · ${activity.level}` : "Sin registro de hoy"}</p></div></div>
      <form className="form-grid" onSubmit={submit}>
        <label>Pasos del día<input type="number" min="0" name="steps" value={form.steps} onChange={change} /></label>
        <label>Nivel<select name="level" value={form.level} onChange={change}><option>bajo</option><option>normal</option><option>alto</option></select></label>
        <label className="full">Observaciones<textarea name="notes" value={form.notes} onChange={change} /></label>
        <button className="full">Registrar actividad</button>
      </form>
    </section>
  );
}
