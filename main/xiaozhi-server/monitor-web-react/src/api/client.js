const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8766").replace(/\/$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });

  let payload = {};
  try {
    payload = await response.json();
  } catch {
    payload = {};
  }

  if (!response.ok) {
    throw new Error(payload.error || `Error HTTP ${response.status}`);
  }
  return payload;
}

export const api = {
  getState: () => request("/api/state", { cache: "no-store" }),
  savePatient: (data) => request("/api/patient", { method: "POST", body: JSON.stringify(data) }),
  addMedication: (data) => request("/api/medications", { method: "POST", body: JSON.stringify(data) }),
  setMedicationStatus: (id, status) =>
    request(`/api/medications/${id}/${status}`, { method: "POST", body: "{}" }),
  saveActivity: (data) => request("/api/activity", { method: "POST", body: JSON.stringify(data) }),
  saveVitals: (data) => request("/api/vitals", { method: "POST", body: JSON.stringify(data) }),
  saveContact: (data) => request("/api/contacts", { method: "POST", body: JSON.stringify(data) }),
  deleteContact: (id) => request(`/api/contacts/${id}`, { method: "DELETE" }),
  attendEmergency: (id) =>
    request(`/api/emergency/${id}/attended`, { method: "POST", body: "{}" }),
  testEmergency: () => request("/api/test-emergency", { method: "POST", body: "{}" }),
};
