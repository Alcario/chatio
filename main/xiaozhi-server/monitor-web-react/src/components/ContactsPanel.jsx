import { useState } from "react";

const empty = { id: "", name: "", relationship: "", phone: "", email: "", telegram_chat_id: "", primary: false };

export default function ContactsPanel({ contacts = [], onSave, onDelete }) {
  const [form, setForm] = useState(empty);
  const change = ({ target }) =>
    setForm((current) => ({ ...current, [target.name]: target.type === "checkbox" ? target.checked : target.value }));
  const submit = async (event) => {
    event.preventDefault();
    if (await onSave(form)) setForm(empty);
  };

  return (
    <section className="card">
      <div className="section-heading"><span>📞</span><div><h2>Contactos de emergencia</h2><p>El contacto principal recibe prioridad en Telegram.</p></div></div>
      <form className="form-grid" onSubmit={submit}>
        <label>Nombre<input required name="name" value={form.name} onChange={change} /></label>
        <label>Parentesco<input name="relationship" value={form.relationship} onChange={change} /></label>
        <label>Teléfono<input name="phone" value={form.phone} onChange={change} /></label>
        <label>Email<input type="email" name="email" value={form.email} onChange={change} /></label>
        <label className="full">Telegram Chat ID<input name="telegram_chat_id" value={form.telegram_chat_id} onChange={change} /></label>
        <label className="checkbox full"><input type="checkbox" name="primary" checked={form.primary} onChange={change} /> Contacto principal</label>
        <button className="full">Guardar contacto</button>
      </form>
      <div className="item-list">
        {contacts.map((contact) => (
          <article className="list-item" key={contact.id}>
            <div><h3>{contact.name} {contact.primary && "⭐"}</h3><p>{[contact.relationship, contact.phone, contact.email].filter(Boolean).join(" · ")}</p></div>
            <div className="button-row compact">
              <button onClick={() => setForm(contact)}>Editar</button>
              <button className="danger-button" onClick={() => onDelete(contact.id)}>Eliminar</button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
