import { useEffect, useState, type FormEvent } from "react";
import axios from "axios";

import { apiClient } from "../api/client";
import type { EligibleCalf, SerumAnalysis } from "../api/types";
import { TIPO_CRIA_LABELS, calfLabel } from "../api/types";

const RESULTADO_MAX = 9999;

export function SerumAnalysisPage() {
  const [eligible, setEligible] = useState<EligibleCalf[]>([]);
  const [analyses, setAnalyses] = useState<SerumAnalysis[]>([]);
  const [calfId, setCalfId] = useState<number | "">("");
  const [resultado, setResultado] = useState<number | "">("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function load() {
    const [eligibleRes, analysesRes] = await Promise.all([
      apiClient.get<EligibleCalf[]>("/serum-analyses/eligible-calves"),
      apiClient.get<SerumAnalysis[]>("/serum-analyses"),
    ]);
    setEligible(eligibleRes.data);
    setAnalyses(analysesRes.data);
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (calfId === "" || resultado === "") return;

    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await apiClient.post("/serum-analyses", { calf_record_id: calfId, resultado });
      setMessage("Análisis de suero guardado.");
      setCalfId("");
      setResultado("");
      await load();
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : undefined;
      setError(typeof detail === "string" ? detail : "No se pudo guardar el análisis. Verificá los datos.");
      // Si otro usuario ya cargó el análisis, refresca el desplegable.
      await load();
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <h2>Análisis de suero</h2>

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
            Resultado
            <input
              type="number"
              step="0.01"
              min={0}
              max={RESULTADO_MAX}
              value={resultado}
              onChange={(e) => setResultado(e.target.value === "" ? "" : Number(e.target.value))}
              required
            />
          </label>

          {eligible.length === 0 && (
            <p className="full-width">
              No hay crías pendientes de análisis (solo aparecen las vivas, con calostro natural y sin análisis).
            </p>
          )}
          {error && <p className="form-error full-width">{error}</p>}
          {message && <p className="full-width">{message}</p>}

          <div className="full-width">
            <button type="submit" className="btn-primary" disabled={saving || calfId === "" || resultado === ""}>
              {saving ? "Guardando..." : "Guardar análisis"}
            </button>
          </div>
        </form>
      </div>

      <h3>Análisis cargados</h3>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Cría</th>
              <th>Estado actual</th>
              <th>Resultado</th>
              <th>Fecha de carga</th>
            </tr>
          </thead>
          <tbody>
            {analyses.map((a) => (
              <tr key={a.id}>
                <td data-label="Cría">{calfLabel(a.caravana_asignada, a.tipo_cria)}</td>
                <td data-label="Estado actual">{TIPO_CRIA_LABELS[a.tipo_cria]}</td>
                <td data-label="Resultado">{a.resultado}</td>
                <td data-label="Fecha de carga">{new Date(a.created_at).toLocaleDateString("es-AR")}</td>
              </tr>
            ))}
            {analyses.length === 0 && (
              <tr>
                <td colSpan={4}>Todavía no hay análisis cargados.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
