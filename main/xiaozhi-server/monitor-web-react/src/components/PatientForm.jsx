import { useEffect, useRef, useState } from "react";

const emptyPatient = {
  full_name: "",
  age: "",
  medical_condition: "",
  notes: "",
  address: "",
  caregiver_name: "",
};

export default function PatientForm({ initialData, onSave }) {
  const [form, setForm] = useState(emptyPatient);
  const initialized = useRef(false);

  useEffect(() => {
    if (!initialized.current && initialData) {
      setForm({ ...emptyPatient, ...initialData });
      initialized.current = true;
    }
  }, [initialData]);

  const change = ({ target }) => setForm((current) => ({ ...current, [target.name]: target.value }));
  const submit = async (event) => {
    event.preventDefault();
    const saved = await onSave(form);
    if (saved) setForm({ ...emptyPatient, ...saved });
  };

  return (
    <section className="card" id="perfil">
      <div className="section-heading"><span>🧓</span><div><h2>Perfil del adulto mayor</h2><p>Información usada en alertas y Telegram.</p></div></div>
      <form className="form-grid" onSubmit={submit}>
        <label>Nombre completo<input name="full_name" value={form.full_name} onChange={change} /></label>
        <label>Edad<input type="number" min="0" name="age" value={form.age} onChange={change} /></label>
        <label className="full">Enfermedad o condición médica<input name="medical_condition" value={form.medical_condition} onChange={change} /></label>
        <label className="full">Observaciones<textarea name="notes" value={form.notes} onChange={change} /></label>
        <label className="full">Dirección o ubicación<input name="address" value={form.address} onChange={change} /></label>
        <label className="full">Cuidador responsable<input name="caregiver_name" value={form.caregiver_name} onChange={change} /></label>
        <button className="full">Guardar perfil</button>
      </form>
    </section>
  );
}
