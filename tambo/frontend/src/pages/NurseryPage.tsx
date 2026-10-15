import { useEffect, useState, type FormEvent } from "react";
import axios from "axios";

import { apiClient } from "../api/client";
import type { EligibleCalf, NurseryRelease } from "../api/types";
import { TIPO_CRIA_LABELS, calfLabel } from "../api/types";

const PESO_MAX = 500;

export function NurseryPage() {
  const [eligible, setEligible] = useState<EligibleCalf[]>([]);
  const [releases, setReleases] = useState<NurseryRelease[]>([]);
  const [calfId, setCalfId] = useState<number | "">("");
  const [peso, setPeso] = useState<number | "">("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function load() {
    const [eligibleRes, releasesRes] = await Promise.all([
      apiClient.get<EligibleCalf[]>("/nursery/eligible-calves"),
      apiClient.get<NurseryRelease[]>("/nursery"),
    ]);
    setEligible(eligibleRes.data);
    setReleases(releasesRes.data);
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (calfId === "" || peso === "") return;

    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await apiClient.post("/nursery", { calf_record_id: calfId, peso_kg: peso });
      setMessage("Cría largada a guardería.");
      setCalfId("");
      setPeso("");
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : undefined;
      setError(typeof detail === "string" ? detail : "No se pudo guardar la largada. Verificá los datos.");
    } finally {
      setSaving(false);
    }
    // Refresca siempre: si otro usuario ya la largó, sale del desplegable.
    await load();
  }

  return (
    <div>
      <h2>Largada de guardería</h2>

      <div className="card">
        <form className="form-grid" onSubmit={handleSubmit}>
          <label>
            Número de cría
            <select
              value={calfId}
              onChange={(e) => setCalfId(e.target.value === "" ? "" : Number(e.target.value))}
              required
            >
              <option value="">Seleccioná una cría</option>
              {eligible.map((calf) => (
                <option key={calf.id} value={calf.id}>
                  {calfLabel(calf.caravana_asignada, calf.tipo_cria)} — nació {calf.fecha_nacimiento}
                </option>
              ))}
            </select>
          </label>
          <label>
            Peso del animal (kg)
            <input
              type="number"
              step="0.1"
              min={0.1}
              max={PESO_MAX}
              value={peso}
              onChange={(e) => setPeso(e.target.value === "" ? "" : Number(e.target.value))}
              required
            />
          </label>

          {eligible.length === 0 && (
            <p className="full-width">No hay crías vivas pendientes de pasar a guardería.</p>
          )}
          {error && <p className="form-error full-width">{error}</p>}
          {message && <p className="full-width">{message}</p>}

          <div className="full-width">
            <button type="submit" className="btn-primary" disabled={saving || calfId === "" || peso === ""}>
              {saving ? "Guardando..." : "Largar a guardería"}
            </button>
          </div>
        </form>
      </div>

      <h3>Largadas registradas</h3>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Cría</th>
              <th>Estado actual</th>
              <th>Peso (kg)</th>
              <th>Fecha de carga</th>
            </tr>
          </thead>
          <tbody>
            {releases.map((r) => (
              <tr key={r.id}>
                <td data-label="Cría">{calfLabel(r.caravana_asignada, r.tipo_cria)}</td>
                <td data-label="Estado actual">{TIPO_CRIA_LABELS[r.tipo_cria]}</td>
                <td data-label="Peso (kg)">{r.peso_kg}</td>
                <td data-label="Fecha de carga">{new Date(r.created_at).toLocaleDateString("es-AR")}</td>
              </tr>
            ))}
            {releases.length === 0 && (
              <tr>
                <td colSpan={4}>Todavía no hay largadas registradas.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
