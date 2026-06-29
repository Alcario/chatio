import { useCallback, useState } from "react";
import { api } from "./api/client";
import { usePolling } from "./hooks/usePolling";
import Header from "./components/Header";
import EmergencyPanel from "./components/EmergencyPanel";
import PatientForm from "./components/PatientForm";
import MedicationPanel from "./components/MedicationPanel";
import ActivityPanel from "./components/ActivityPanel";
import VitalsPanel from "./components/VitalsPanel";
import ContactsPanel from "./components/ContactsPanel";
import HistoryPanel from "./components/HistoryPanel";

const emptyState = {
  patient: {},
  medications: [],
  contacts: [],
  activity: {},
  vitals: {},
  events: [],
  telegram: {},
  last_emergency: null,
};

export default function App() {
  const [remoteState, setRemoteState] = useState(emptyState);
  const [initialPatient, setInitialPatient] = useState(null);
  const [updatedAt, setUpdatedAt] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const state = await api.getState();
      setRemoteState(state);
      setInitialPatient((current) => current ?? state.patient);
      setUpdatedAt(new Date().toLocaleTimeString("es-AR"));
      setError("");
    } catch (requestError) {
      setError(requestError.message);
    }
  }, []);

  usePolling(refresh, 2000);

  const action = async (callback) => {
    setBusy(true);
    try {
      const result = await callback();
      await refresh();
      setError("");
      return result?.result ?? true;
    } catch (requestError) {
      setError(requestError.message);
      return null;
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="app-shell">
      <Header state={remoteState} updatedAt={updatedAt} />
      {error && <div className="error-banner">No se pudo actualizar el panel: {error}</div>}
      <EmergencyPanel
        emergency={remoteState.last_emergency}
        busy={busy}
        onAttend={() => action(() => api.attendEmergency(remoteState.last_emergency.id))}
        onTest={() => action(api.testEmergency)}
      />
      <div className="dashboard-grid">
        <PatientForm
          initialData={initialPatient}
          onSave={(data) => action(() => api.savePatient(data))}
        />
        <ActivityPanel
          activity={remoteState.activity}
          onSave={(data) => action(() => api.saveActivity(data))}
        />
        <MedicationPanel
          medications={remoteState.medications}
          onAdd={(data) => action(() => api.addMedication(data))}
          onStatus={(id, status) => action(() => api.setMedicationStatus(id, status))}
        />
        <VitalsPanel
          vitals={remoteState.vitals}
          onSave={(data) => action(() => api.saveVitals(data))}
        />
        <ContactsPanel
          contacts={remoteState.contacts}
          onSave={(data) => action(() => api.saveContact(data))}
          onDelete={(id) => action(() => api.deleteContact(id))}
        />
        <HistoryPanel events={remoteState.events} />
      </div>
    </main>
  );
}
