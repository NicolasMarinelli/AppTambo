import { useEffect, useState, type FormEvent } from "react";
import axios from "axios";

import { apiClient } from "../api/client";
import type { CalfDeath, EligibleCalf } from "../api/types";
import { calfLabel } from "../api/types";

const CAUSA_MAX = 255;
const COMENTARIO_MAX = 2000;

export function CalfDeathPage() {
  const [alive, setAlive] = useState<EligibleCalf[]>([]);
  const [deaths, setDeaths] = useState<CalfDeath[]>([]);
  const [calfId, setCalfId] = useState<number | "">("");
  const [causa, setCausa] = useState("");
  const [comentario, setComentario] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function load() {
    const [aliveRes, deathsRes] = await Promise.all([
      apiClient.get<EligibleCalf[]>("/calf-deaths/eligible-calves"),
      apiClient.get<CalfDeath[]>("/calf-deaths"),
    ]);
    setAlive(aliveRes.data);
    setDeaths(deathsRes.data);
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (calfId === "" || !causa.trim()) return;

    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await apiClient.post("/calf-deaths", {
        calf_record_id: calfId,
        causa_muerte: causa,
        comentario: comentario.trim() || null,
      });
      setMessage("Muerte registrada. La cría pasó a estado muerto (conserva su número de cría y SENASA).");
      setCalfId("");
      setCausa("");
      setComentario("");
    } catch (err) {
      const detail = axios.isAxiosError(err) ? err.response?.data?.detail : undefined;
      setError(typeof detail === "string" ? detail : "No se pudo registrar la muerte. Verificá los datos.");
    } finally {
      setSaving(false);
    }
    // Refresca siempre: si otro usuario ya la marcó muerta, sale del desplegable.
    await load();
  }

  return (
    <div>
      <h2>Carga de muertes</h2>

      <div className="card">
        <form className="form-grid" onSubmit={handleSubmit}>
          <label>
            Número de cría
            <select
              value={calfId}
              onChange={(e) => setCalfId(e.target.value === "" ? "" : Number(e.target.value))}
              required
            >
              <option value="">Seleccioná una cría viva</option>
              {alive.map((calf) => (
                <option key={calf.id} value={calf.id}>
                  {calfLabel(calf.caravana_asignada, calf.tipo_cria)} — nació {calf.fecha_nacimiento}
                </option>
              ))}
            </select>
          </label>
          <label>
            Causa de muerte
            <input value={causa} maxLength={CAUSA_MAX} onChange={(e) => setCausa(e.target.value)} required />
          </label>
          <label className="full-width">
            Comentario adicional (opcional)
            <textarea
              rows={3}
              maxLength={COMENTARIO_MAX}
              value={comentario}
              onChange={(e) => setComentario(e.target.value)}
            />
          </label>

          {alive.length === 0 && <p className="full-width">No hay crías vivas para registrar.</p>}
          {error && <p className="form-error full-width">{error}</p>}
          {message && <p className="full-width">{message}</p>}

          <div className="full-width">
            <button type="submit" className="btn-primary" disabled={saving || calfId === "" || !causa.trim()}>
              {saving ? "Guardando..." : "Registrar muerte"}
            </button>
          </div>
        </form>
      </div>

      <h3>Muertes registradas</h3>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Cría</th>
              <th>Causa</th>
              <th>Comentario</th>
              <th>Fecha de carga</th>
            </tr>
          </thead>
          <tbody>
            {deaths.map((d) => (
              <tr key={d.id}>
                <td data-label="Cría">{calfLabel(d.caravana_asignada, d.tipo_cria)}</td>
                <td data-label="Causa">{d.causa_muerte}</td>
                <td data-label="Comentario">{d.comentario ?? "-"}</td>
                <td data-label="Fecha de carga">{new Date(d.created_at).toLocaleDateString("es-AR")}</td>
              </tr>
            ))}
            {deaths.length === 0 && (
              <tr>
                <td colSpan={4}>Todavía no hay muertes registradas.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
