import json
import logging
import os
import threading
import uuid
from copy import deepcopy
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


LOGGER = logging.getLogger("MCP_MONITOR")


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _id() -> str:
    return uuid.uuid4().hex


class MonitorState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state: dict[str, Any] = {
            "mcp_connected": False,
            "mcp_status_changed_at": _now(),
            "telegram": {"configured": False, "status": "Telegram no configurado"},
            "patient": {
                "full_name": "",
                "age": "",
                "medical_condition": "",
                "notes": "",
                "address": "",
                "caregiver_name": "",
            },
            "last_emergency": None,
            "medications": [],
            "activity": {
                "steps": 0,
                "level": "sin datos",
                "notes": "",
                "updated_at": "",
            },
            "vitals": {
                "heart_rate": "",
                "blood_pressure": "",
                "oxygen_saturation": "",
                "temperature": "",
                "recorded_at": "",
            },
            "contacts": [],
            "events": [],
        }
        self._refresh_telegram_status()

    def _refresh_telegram_status(self) -> None:
        configured = bool(os.getenv("TELEGRAM_BOT_TOKEN", "").strip())
        self._state["telegram"] = {
            "configured": configured,
            "status": "Configurado" if configured else "Telegram no configurado",
        }

    def _event(self, event_type: str, message: str, status: str, **extra) -> dict[str, Any]:
        event = {
            "id": _id(),
            "type": event_type,
            "message": message,
            "timestamp": _now(),
            "status": status,
            **extra,
        }
        self._state["events"].append(event)
        self._state["events"] = self._state["events"][-200:]
        return event

    def set_mcp_connected(self, connected: bool) -> None:
        with self._lock:
            self._state["mcp_connected"] = connected
            self._state["mcp_status_changed_at"] = _now()

    def update_patient(self, payload: dict[str, Any]) -> dict[str, Any]:
        allowed = set(self._state["patient"])
        with self._lock:
            for key in allowed:
                if key in payload:
                    self._state["patient"][key] = str(payload[key]).strip()
            return deepcopy(self._state["patient"])

    def add_medication(self, payload: dict[str, Any]) -> dict[str, Any]:
        medication = {
            "id": _id(),
            "name": str(payload.get("name", "")).strip(),
            "dose": str(payload.get("dose", "")).strip(),
            "schedule": str(payload.get("schedule", "")).strip(),
            "notes": str(payload.get("notes", "")).strip(),
            "status": str(payload.get("status", "pendiente")).strip() or "pendiente",
            "updated_at": _now(),
        }
        if not medication["name"]:
            raise ValueError("El nombre del medicamento es obligatorio")
        with self._lock:
            self._state["medications"].append(medication)
            self._event(
                "medication",
                f"Medicación agregada: {medication['name']}",
                medication["status"],
                medication_id=medication["id"],
            )
            return deepcopy(medication)

    def set_medication_status(self, medication_id: str, status: str) -> dict[str, Any] | None:
        with self._lock:
            for medication in self._state["medications"]:
                if medication["id"] == medication_id:
                    medication["status"] = status
                    medication["updated_at"] = _now()
                    self._event(
                        "medication_taken" if status == "tomada" else "medication_not_taken",
                        f"{medication['name']}: {status}",
                        "registrado",
                        medication_id=medication_id,
                    )
                    return deepcopy(medication)
        return None

    def update_medication_from_tool(self, event: dict[str, Any]) -> None:
        name = str(event.get("medication_name", "")).strip()
        status = str(event.get("status", "")).strip()
        if not name or status not in {"tomada", "no tomada"}:
            return
        for medication in self._state["medications"]:
            if medication["name"].casefold() == name.casefold():
                medication["status"] = status
                medication["updated_at"] = event["timestamp"]
                return

    def update_activity(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            steps = max(0, int(payload.get("steps", 0)))
        except (TypeError, ValueError) as exc:
            raise ValueError("Los pasos deben ser un número entero") from exc
        activity = {
            "steps": steps,
            "level": str(payload.get("level", "normal")).strip(),
            "notes": str(payload.get("notes", "")).strip(),
            "updated_at": _now(),
        }
        with self._lock:
            self._state["activity"] = activity
            self._event(
                "activity",
                f"Actividad registrada: {steps} pasos, nivel {activity['level']}",
                "registrado",
            )
            return deepcopy(activity)

    def update_vitals(self, payload: dict[str, Any]) -> dict[str, Any]:
        vitals = {
            "heart_rate": str(payload.get("heart_rate", "")).strip(),
            "blood_pressure": str(payload.get("blood_pressure", "")).strip(),
            "oxygen_saturation": str(payload.get("oxygen_saturation", "")).strip(),
            "temperature": str(payload.get("temperature", "")).strip(),
            "recorded_at": str(payload.get("recorded_at", "")).strip() or _now(),
        }
        with self._lock:
            self._state["vitals"] = vitals
            self._event("vitals", "Nuevo registro de signos vitales", "registrado")
            return deepcopy(vitals)

    def add_contact(self, payload: dict[str, Any]) -> dict[str, Any]:
        contact = {
            "id": str(payload.get("id") or _id()),
            "name": str(payload.get("name", "")).strip(),
            "relationship": str(payload.get("relationship", "")).strip(),
            "phone": str(payload.get("phone", "")).strip(),
            "email": str(payload.get("email", "")).strip(),
            "telegram_chat_id": str(payload.get("telegram_chat_id", "")).strip(),
            "primary": bool(payload.get("primary", False)),
        }
        if not contact["name"]:
            raise ValueError("El nombre del contacto es obligatorio")
        with self._lock:
            if contact["primary"]:
                for item in self._state["contacts"]:
                    item["primary"] = False
            for index, item in enumerate(self._state["contacts"]):
                if item["id"] == contact["id"]:
                    self._state["contacts"][index] = contact
                    return deepcopy(contact)
            if not self._state["contacts"]:
                contact["primary"] = True
            self._state["contacts"].append(contact)
            return deepcopy(contact)

    def delete_contact(self, contact_id: str) -> bool:
        with self._lock:
            before = len(self._state["contacts"])
            self._state["contacts"] = [
                item for item in self._state["contacts"] if item["id"] != contact_id
            ]
            if self._state["contacts"] and not any(
                item["primary"] for item in self._state["contacts"]
            ):
                self._state["contacts"][0]["primary"] = True
            return len(self._state["contacts"]) != before

    def add_event(self, payload: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(payload)
        normalized.setdefault("id", _id())
        normalized.setdefault("timestamp", _now())
        normalized.setdefault("status", "pendiente")
        normalized.setdefault("attended", False)
        with self._lock:
            patient = self._state["patient"]
            if not normalized.get("patient_name"):
                normalized["patient_name"] = patient["full_name"]
            if normalized.get("type") == "emergency":
                normalized["medical_condition"] = patient["medical_condition"]
                normalized["address"] = patient["address"]
                normalized["caregiver_name"] = patient["caregiver_name"]
                self._state["last_emergency"] = normalized
            self.update_medication_from_tool(normalized)
            self._state["events"].append(normalized)
            self._state["events"] = self._state["events"][-200:]
            return deepcopy(normalized)

    def mark_emergency_attended(self, emergency_id: str) -> bool:
        with self._lock:
            emergency = self._state.get("last_emergency")
            if not emergency or emergency["id"] != emergency_id:
                return False
            emergency["attended"] = True
            emergency["attended_at"] = _now()
            emergency["status"] = "atendido"
            for event in self._state["events"]:
                if event.get("id") == emergency_id:
                    event.update(emergency)
            return True

    def emergency_context(self, emergency: dict[str, Any]) -> tuple[str, str]:
        with self._lock:
            primary = next(
                (item for item in self._state["contacts"] if item["primary"]),
                None,
            )
            chat_id = (
                (primary or {}).get("telegram_chat_id")
                or os.getenv("TELEGRAM_DEFAULT_CHAT_ID", "").strip()
            )
            patient = self._state["patient"]
            message = (
                "🚨 ALERTA DE EMERGENCIA\n\n"
                f"Adulto mayor: {patient['full_name'] or emergency.get('patient_name') or 'Sin registrar'}\n"
                f"Evento: {emergency.get('message', 'Sin detalle')}\n"
                f"Fecha/hora: {emergency.get('timestamp', _now())}\n"
                f"Condición médica: {patient['medical_condition'] or 'Sin registrar'}\n"
                f"Ubicación: {patient['address'] or 'Sin registrar'}\n"
                f"Contacto responsable: {patient['caregiver_name'] or (primary or {}).get('name') or 'Sin registrar'}\n\n"
                "Por favor verificar de inmediato."
            )
            return str(chat_id), message

    def set_telegram_result(self, configured: bool, status: str) -> None:
        with self._lock:
            self._state["telegram"] = {"configured": configured, "status": status}
            emergency = self._state.get("last_emergency")
            if emergency:
                emergency["telegram_status"] = status

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(self._state)


STATE = MonitorState()


def send_telegram_for_emergency(emergency: dict[str, Any]) -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id, message = STATE.emergency_context(emergency)
    if not token or not chat_id:
        STATE.set_telegram_result(False, "Telegram no configurado")
        LOGGER.warning("Telegram no configurado; la alerta permanece visible en el panel")
        return
    request = Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps({"chat_id": chat_id, "text": message}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
            if response.status != 200 or not payload.get("ok"):
                raise RuntimeError("Telegram rechazó el mensaje")
        STATE.set_telegram_result(True, "Alerta enviada por Telegram")
        LOGGER.info("Alerta de emergencia enviada por Telegram")
    except (HTTPError, URLError, OSError, RuntimeError, json.JSONDecodeError) as exc:
        STATE.set_telegram_result(True, "Error enviando Telegram")
        detail = f"HTTP {exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__
        LOGGER.error("Error enviando Telegram (%s)", detail)


PANEL_HTML = r"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cuidado en casa</title>
<style>
:root{font-family:Inter,Segoe UI,Arial,sans-serif;color:#183044;background:#eef4f7;--blue:#2673dd;--green:#22965f;--yellow:#e5a719;--red:#d63b3b;--muted:#667884}
*{box-sizing:border-box}body{margin:0}.shell{max-width:1240px;margin:auto;padding:22px}.top{display:flex;justify-content:space-between;align-items:center;gap:15px;margin-bottom:20px}
h1{margin:0;font-size:clamp(1.6rem,4vw,2.4rem)}h2{margin:0 0 14px}p{color:var(--muted)}.pill{padding:8px 13px;border-radius:999px;font-weight:700}.ok{background:#daf4e6;color:#147344}.bad{background:#fde0e0;color:#a92323}.warn{background:#fff0c9;color:#8a6200}
.summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}.tile,.panel{background:#fff;border-radius:18px;padding:18px;box-shadow:0 8px 26px #29445d12}.tile{cursor:pointer;transition:.2s;border:2px solid transparent}.tile:hover{transform:translateY(-2px);border-color:#b9d6f7}.icon{font-size:2.1rem}.tile strong{display:block;font-size:1.05rem;margin:8px 0 4px}.metric{font-size:1.35rem;font-weight:800}.emergency{display:none;margin:18px 0;background:#fff0f0;border:2px solid var(--red);animation:pulse 1.4s infinite}.emergency.show{display:block}.emergency.attended{border-color:var(--green);animation:none}
@keyframes pulse{50%{box-shadow:0 0 0 8px #d63b3b20}}.sections{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:18px}.wide{grid-column:1/-1}
form{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px}label{font-size:.86rem;font-weight:700;color:#415765}input,select,textarea{width:100%;padding:11px;border:1px solid #ccd8df;border-radius:10px;margin-top:5px;background:#fbfdfe}textarea{min-height:78px;resize:vertical}.full{grid-column:1/-1}
button{border:0;border-radius:10px;padding:10px 14px;background:var(--blue);color:#fff;font-weight:700;cursor:pointer}button.red{background:var(--red)}button.green{background:var(--green)}button.gray{background:#72828c}button:disabled{opacity:.5;cursor:default}
.list{display:grid;gap:10px;margin-top:14px}.row{border:1px solid #dce5ea;border-radius:12px;padding:12px;display:flex;justify-content:space-between;gap:12px;align-items:center}.actions{display:flex;gap:7px;flex-wrap:wrap}.small{font-size:.84rem;color:var(--muted)}.event{border-left:5px solid var(--blue)}.event.emergency-event{border-left-color:var(--red)}.event.medication-event{border-left-color:var(--yellow)}
.vitals{display:grid;grid-template-columns:repeat(4,1fr);gap:9px}.vital{background:#f4f8fa;padding:12px;border-radius:12px;text-align:center}.toast{position:fixed;right:18px;bottom:18px;background:#183044;color:white;padding:12px 16px;border-radius:10px;display:none}
@media(max-width:780px){.sections{grid-template-columns:1fr}.wide{grid-column:auto}form{grid-template-columns:1fr}.full{grid-column:auto}.vitals{grid-template-columns:repeat(2,1fr)}.top{align-items:flex-start;flex-direction:column}.row{align-items:flex-start;flex-direction:column}}
</style>
</head>
<body><main class="shell">
<header class="top"><div><h1>🧓 Cuidado en casa</h1><p>Información familiar y alertas del asistente XiaoZhi</p></div><div><button class="red" onclick="testEmergency()">Probar emergencia</button> <span id="mcpPill" class="pill bad">☁️ MCP desconectado</span> <span id="telegramPill" class="pill warn">Telegram no configurado</span></div></header>
<section id="emergency" class="panel emergency"><h2>🚨 EMERGENCIA DETECTADA</h2><div id="emergencyText" class="metric"></div><p id="emergencyMeta"></p><button id="attendBtn" class="green" onclick="attendEmergency()">Marcar como atendida</button></section>
<section class="summary">
<article class="tile" onclick="go('patient')"><div class="icon">🧓</div><strong>Estado general</strong><div id="patientSummary">Sin datos</div></article>
<article class="tile" onclick="go('emergency')"><div class="icon">🚨</div><strong>Alertas de caídas</strong><div id="alertSummary">Sin alertas</div></article>
<article class="tile" onclick="go('medications')"><div class="icon">💊</div><strong>Medicación</strong><div id="medSummary">Sin medicación</div></article>
<article class="tile" onclick="go('activity')"><div class="icon">🚶</div><strong>Actividad diaria</strong><div id="activitySummary">Sin datos</div></article>
<article class="tile" onclick="go('vitals')"><div class="icon">❤️</div><strong>Signos vitales</strong><div id="vitalsSummary">Sin registros</div></article>
<article class="tile" onclick="go('contacts')"><div class="icon">📞</div><strong>Contactos</strong><div id="contactsSummary">Sin contactos</div></article>
<article class="tile"><div class="icon">☁️</div><strong>MCP Cloud</strong><div id="cloudSummary">Desconectado</div></article>
<article class="tile" onclick="go('history')"><div class="icon">🕒</div><strong>Historial</strong><div id="historySummary">0 eventos</div></article>
</section>
<section class="sections">
<article id="patient" class="panel"><h2>🧓 Datos del adulto mayor</h2><form id="patientForm">
<label>Nombre completo<input name="full_name"></label><label>Edad<input name="age" type="number" min="0"></label>
<label class="full">Enfermedad o condición médica<input name="medical_condition"></label><label class="full">Observaciones<textarea name="notes"></textarea></label>
<label class="full">Dirección o ubicación<input name="address"></label><label class="full">Cuidador responsable<input name="caregiver_name"></label>
<button class="full">Guardar datos</button></form></article>
<article id="activity" class="panel"><h2>🚶 Actividad diaria</h2><form id="activityForm">
<label>Pasos del día<input name="steps" type="number" min="0" value="0"></label><label>Nivel<select name="level"><option>bajo</option><option selected>normal</option><option>alto</option></select></label>
<label class="full">Observaciones<textarea name="notes"></textarea></label><button class="full">Registrar actividad</button></form></article>
<article id="medications" class="panel wide"><h2>💊 Medicación</h2><form id="medicationForm">
<label>Medicamento<input name="name" required></label><label>Dosis<input name="dose"></label><label>Horario<input name="schedule" type="time"></label>
<label>Estado<select name="status"><option>pendiente</option><option>tomada</option><option>no tomada</option></select></label><label class="full">Observaciones<input name="notes"></label><button class="full">Agregar medicación</button></form><div id="medicationList" class="list"></div></article>
<article id="vitals" class="panel"><h2>❤️ Signos vitales</h2><div class="vitals"><div class="vital"><b id="heart">—</b><small>Frecuencia</small></div><div class="vital"><b id="pressure">—</b><small>Presión</small></div><div class="vital"><b id="oxygen">—</b><small>Oxígeno</small></div><div class="vital"><b id="temp">—</b><small>Temperatura</small></div></div><form id="vitalsForm" style="margin-top:14px">
<label>Frecuencia cardíaca<input name="heart_rate"></label><label>Presión arterial<input name="blood_pressure" placeholder="120/80"></label><label>Saturación O₂<input name="oxygen_saturation"></label><label>Temperatura<input name="temperature"></label><label class="full">Fecha y hora<input name="recorded_at" type="datetime-local"></label><button class="full">Guardar signos vitales</button></form></article>
<article id="contacts" class="panel"><h2>📞 Contactos de emergencia</h2><form id="contactForm"><input name="id" type="hidden">
<label>Nombre<input name="name" required></label><label>Parentesco<input name="relationship"></label><label>Teléfono<input name="phone"></label><label>Email<input name="email" type="email"></label><label class="full">Chat ID de Telegram<input name="telegram_chat_id"></label><label class="full"><input name="primary" type="checkbox" style="width:auto"> Contacto principal</label><button class="full">Guardar contacto</button></form><div id="contactList" class="list"></div></article>
<article id="history" class="panel wide"><h2>🕒 Historial de eventos</h2><div id="eventList" class="list"></div></article>
</section><div id="toast" class="toast"></div></main>
<script>
let current={}; const $=id=>document.getElementById(id); const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function go(id){$(id)?.scrollIntoView({behavior:"smooth",block:"start"})} function toast(message){$("toast").textContent=message;$("toast").style.display="block";setTimeout(()=>$("toast").style.display="none",2200)}
async function api(path,method="GET",data){const r=await fetch(path,{method,headers:data?{"Content-Type":"application/json"}:{},body:data?JSON.stringify(data):undefined});const body=await r.json();if(!r.ok)throw new Error(body.error||"Error");return body}
function formData(form){return Object.fromEntries([...new FormData(form).entries()].map(([k,v])=>[k,v]));}
function fill(form,data){Object.entries(data||{}).forEach(([k,v])=>{const e=form.elements[k];if(e)e.type==="checkbox"?e.checked=Boolean(v):e.value=v??""})}
async function saveForm(e,path){e.preventDefault();const data=formData(e.target);if(e.target.elements.primary)data.primary=e.target.elements.primary.checked;await api(path,"POST",data);e.target.reset();toast("Datos guardados");refresh()}
function render(s){current=s;const online=!!s.mcp_connected;$("mcpPill").className="pill "+(online?"ok":"bad");$("mcpPill").textContent=online?"☁️ MCP conectado":"☁️ MCP desconectado";$("telegramPill").className="pill "+(s.telegram.configured?"ok":"warn");$("telegramPill").textContent=s.telegram.status;
fill($("patientForm"),s.patient);$("patientSummary").textContent=s.patient.full_name||"Sin datos";$("cloudSummary").textContent=online?"Conectado":"Desconectado";$("historySummary").textContent=`${s.events.length} eventos`;
const e=s.last_emergency;if(e){$("emergency").classList.add("show");$("emergency").classList.toggle("attended",!!e.attended);$("emergencyText").textContent=e.message;$("emergencyMeta").textContent=`${e.timestamp} · ${e.status} · ${e.telegram_status||s.telegram.status}`;$("attendBtn").disabled=!!e.attended;$("alertSummary").textContent=e.attended?"Última alerta atendida":"Alerta pendiente"}else{$("emergency").classList.remove("show");$("alertSummary").textContent="Sin alertas"}
$("medSummary").textContent=s.medications.length?`${s.medications.filter(x=>x.status==="tomada").length}/${s.medications.length} tomadas`:"Sin medicación";$("activitySummary").textContent=s.activity.updated_at?`${s.activity.steps} pasos · ${s.activity.level}`:"Sin datos";$("vitalsSummary").textContent=s.vitals.recorded_at?`${s.vitals.blood_pressure||"—"} · O₂ ${s.vitals.oxygen_saturation||"—"}`:"Sin registros";$("contactsSummary").textContent=s.contacts.length?`${s.contacts.length} contacto(s)`:"Sin contactos";
$("heart").textContent=s.vitals.heart_rate||"—";$("pressure").textContent=s.vitals.blood_pressure||"—";$("oxygen").textContent=s.vitals.oxygen_saturation||"—";$("temp").textContent=s.vitals.temperature||"—";
$("medicationList").innerHTML=s.medications.map(m=>`<div class="row"><div><b>${esc(m.name)}</b> · ${esc(m.dose)} · ${esc(m.schedule)}<div class="small">${esc(m.notes)} · Estado: <b>${esc(m.status)}</b></div></div><div class="actions"><button class="green" onclick="medStatus('${m.id}','taken')">Tomada</button><button class="red" onclick="medStatus('${m.id}','not-taken')">No tomada</button></div></div>`).join("")||"<p>Sin medicaciones registradas.</p>";
$("contactList").innerHTML=s.contacts.map(c=>`<div class="row"><div><b>${esc(c.name)}</b>${c.primary?" ⭐ Principal":""}<div class="small">${esc(c.relationship)} · ${esc(c.phone)} · Telegram: ${esc(c.telegram_chat_id||"sin chat ID")}</div></div><div class="actions"><button onclick="editContact('${c.id}')">Editar</button><button class="red" onclick="deleteContact('${c.id}')">Eliminar</button></div></div>`).join("")||"<p>Sin contactos registrados.</p>";
$("eventList").innerHTML=[...s.events].reverse().map(x=>`<div class="row event ${x.type==="emergency"?"emergency-event":x.type.includes("medication")?"medication-event":""}"><div><b>${esc(x.type.replaceAll("_"," "))}</b><div>${esc(x.message)}</div><span class="small">${esc(x.timestamp)} · ${esc(x.status)}</span></div></div>`).join("")||"<p>Todavía no hay eventos.</p>"}
async function refresh(){try{render(await api("/api/state"))}catch(e){$("mcpPill").textContent="Panel sin conexión"}}
async function attendEmergency(){await api(`/api/emergency/${current.last_emergency.id}/attended`,"POST",{});refresh()} async function medStatus(id,status){await api(`/api/medications/${id}/${status}`,"POST",{});refresh()}
async function testEmergency(){await api("/api/test-emergency","POST",{});toast("EMERGENCIA DETECTADA");refresh()}
function editContact(id){const c=current.contacts.find(x=>x.id===id);fill($("contactForm"),c);go("contacts")} async function deleteContact(id){if(confirm("¿Eliminar este contacto?")){await api(`/api/contacts/${id}`,"DELETE");refresh()}}
$("patientForm").onsubmit=e=>saveForm(e,"/api/patient");$("medicationForm").onsubmit=e=>saveForm(e,"/api/medications");$("activityForm").onsubmit=e=>saveForm(e,"/api/activity");$("vitalsForm").onsubmit=e=>saveForm(e,"/api/vitals");$("contactForm").onsubmit=e=>saveForm(e,"/api/contacts");
refresh();setInterval(refresh,2000);
</script></body></html>"""


class MonitorRequestHandler(BaseHTTPRequestHandler):
    server_version = "XiaoZhiMonitor/2.0"
    allowed_origins = {
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    }

    def log_message(self, fmt: str, *args: Any) -> None:
        LOGGER.debug("%s - %s", self.address_string(), fmt % args)

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _send_cors_headers(self) -> None:
        origin = self.headers.get("Origin", "")
        if origin in self.allowed_origins:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            body = PANEL_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/state":
            self._send_json(STATE.snapshot())
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            payload = self._read_json()
            result: Any = None
            if path == "/api/events":
                result = STATE.add_event(payload)
                if result.get("type") == "emergency":
                    threading.Thread(
                        target=send_telegram_for_emergency,
                        args=(result,),
                        daemon=True,
                    ).start()
            elif path == "/api/test-emergency":
                result = STATE.add_event(
                    {
                        "type": "emergency",
                        "message": "Emergencia de prueba desde el panel",
                        "device_id": "web_test",
                        "patient_name": "Prueba",
                        "status": "pendiente",
                        "attended": False,
                    }
                )
                threading.Thread(
                    target=send_telegram_for_emergency,
                    args=(result,),
                    daemon=True,
                ).start()
            elif path == "/api/patient":
                result = STATE.update_patient(payload)
            elif path == "/api/medications":
                result = STATE.add_medication(payload)
            elif path == "/api/activity":
                result = STATE.update_activity(payload)
            elif path == "/api/vitals":
                result = STATE.update_vitals(payload)
            elif path == "/api/contacts":
                result = STATE.add_contact(payload)
            else:
                parts = [part for part in path.split("/") if part]
                if len(parts) == 4 and parts[:2] == ["api", "medications"]:
                    status = {"taken": "tomada", "not-taken": "no tomada"}.get(parts[3])
                    result = STATE.set_medication_status(parts[2], status) if status else None
                elif len(parts) == 4 and parts[:2] == ["api", "emergency"] and parts[3] == "attended":
                    result = STATE.mark_emergency_attended(parts[2])
                else:
                    self._send_json({"error": "not found"}, 404)
                    return
            if result is None or result is False:
                self._send_json({"error": "not found"}, 404)
            else:
                self._send_json({"ok": True, "result": result}, 201)
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json({"error": str(exc)}, 400)

    def do_DELETE(self) -> None:
        parts = [part for part in urlparse(self.path).path.split("/") if part]
        if len(parts) == 3 and parts[:2] == ["api", "contacts"]:
            deleted = STATE.delete_contact(parts[2])
            self._send_json({"ok": deleted}, 200 if deleted else 404)
            return
        self._send_json({"error": "not found"}, 404)


def start_monitor_server(host: str = "127.0.0.1", port: int = 8766) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), MonitorRequestHandler)
    threading.Thread(
        target=server.serve_forever,
        name="xiaozhi-monitor-web",
        daemon=True,
    ).start()
    LOGGER.info("Panel web disponible en http://%s:%s", host, port)
    return server
