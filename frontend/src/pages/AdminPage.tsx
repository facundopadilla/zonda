import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  adminLogin,
  deleteReport,
  exportReportsCsv,
  getReports,
  updateReport,
} from "../api/client";
import type { Report, ReportStatus } from "../api/types";
import { STATUS_LABEL, getCategoryMeta } from "../utils/categoryColors";
import { timeAgo } from "../utils/timeAgo";
import { useCategories } from "../hooks/useReports";
import { useToast } from "../hooks/useToast";

const TOKEN_KEY = "zonda:admin-token";

const STATUS_OPTIONS: ReportStatus[] = [
  "pending",
  "verified",
  "resolved",
  "dismissed",
];

function LoginForm({ onLogin }: { onLogin: (token: string) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () => adminLogin(username, password),
    onSuccess: (data) => {
      sessionStorage.setItem(TOKEN_KEY, data.access_token);
      onLogin(data.access_token);
    },
    onError: () => setError("Usuario o contraseña incorrectos"),
  });

  return (
    <div className="flex min-h-[100dvh] items-center justify-center bg-paper px-4 dark:bg-dusk">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          setError(null);
          mutation.mutate();
        }}
        className="w-full max-w-sm rounded-xl border border-line bg-surface p-6 shadow-panel dark:border-dusk-line dark:bg-dusk-surface dark:shadow-panel-dark"
      >
        <h1 className="font-display text-2xl font-semibold tracking-wide text-ink dark:text-dusk-ink">
          Panel de administración
        </h1>
        <p className="mt-1 text-sm text-ink-muted dark:text-dusk-ink-muted">Zonda — Salta</p>

        <label className="mt-5 block">
          <span className="mb-1 block text-[13px] font-medium text-ink-soft dark:text-dusk-ink-soft">
            Usuario
          </span>
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className="w-full rounded-lg border border-line bg-paper px-3 py-2.5 text-sm text-ink focus:border-ember focus:outline-none dark:border-dusk-line dark:bg-dusk dark:text-dusk-ink"
            autoComplete="username"
            required
          />
        </label>

        <label className="mt-3 block">
          <span className="mb-1 block text-[13px] font-medium text-ink-soft dark:text-dusk-ink-soft">
            Contraseña
          </span>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-lg border border-line bg-paper px-3 py-2.5 text-sm text-ink focus:border-ember focus:outline-none dark:border-dusk-line dark:bg-dusk dark:text-dusk-ink"
            autoComplete="current-password"
            required
          />
        </label>

        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

        <button
          type="submit"
          disabled={mutation.isPending}
          className="mt-5 w-full rounded-lg bg-ember py-2.5 text-sm font-semibold text-ink transition-transform active:scale-[0.98] disabled:opacity-50"
        >
          {mutation.isPending ? "Ingresando…" : "Ingresar"}
        </button>
      </form>
    </div>
  );
}

function Dashboard({ token, onLogout }: { token: string; onLogout: () => void }) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<ReportStatus | "">("");
  const [deleteTarget, setDeleteTarget] = useState<Report | null>(null);
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const { data: categories } = useCategories();

  const { data: reports = [], isLoading } = useQuery({
    queryKey: ["admin-reports", statusFilter],
    queryFn: () => getReports({ status: statusFilter || undefined, limit: 500 }),
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return reports;
    return reports.filter(
      (r) =>
        r.category.toLowerCase().includes(q) ||
        (r.description ?? "").toLowerCase().includes(q) ||
        (r.address ?? "").toLowerCase().includes(q),
    );
  }, [reports, search]);

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: ReportStatus }) =>
      updateReport(id, { status }, token),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-reports"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteReport(id, token),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-reports"] });
      setDeleteTarget(null);
      showToast("Reporte eliminado", "success");
    },
  });

  const handleExport = async () => {
    try {
      const blob = await exportReportsCsv(token);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `zonda-reportes-${new Date().toISOString().slice(0, 10)}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      showToast("No se pudo exportar el CSV", "error");
    }
  };

  return (
    <div className="min-h-[100dvh] bg-paper dark:bg-dusk">
      <header className="flex items-center justify-between border-b border-line bg-surface px-5 py-4 dark:border-dusk-line dark:bg-dusk-surface">
        <div>
          <h1 className="font-display text-xl font-semibold tracking-wide text-ink dark:text-dusk-ink">
            Panel de administración
          </h1>
          <p className="text-[13px] text-ink-muted dark:text-dusk-ink-muted">
            {filtered.length} reporte{filtered.length !== 1 ? "s" : ""}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleExport}
            className="rounded-lg border border-line px-3 py-2 text-sm font-medium text-ink-soft dark:border-dusk-line dark:text-dusk-ink-soft"
          >
            Exportar CSV
          </button>
          <button
            type="button"
            onClick={onLogout}
            className="rounded-lg px-3 py-2 text-sm font-medium text-ink-soft dark:text-dusk-ink-soft"
          >
            Salir
          </button>
        </div>
      </header>

      <div className="flex flex-wrap items-center gap-2 px-5 py-4">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Buscar por categoría, descripción o dirección"
          className="min-w-[240px] flex-1 rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink focus:border-ember focus:outline-none dark:border-dusk-line dark:bg-dusk-surface dark:text-dusk-ink"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as ReportStatus | "")}
          className="rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink dark:border-dusk-line dark:bg-dusk-surface dark:text-dusk-ink"
        >
          <option value="">Todos los estados</option>
          {STATUS_OPTIONS.map((s) => (
            <option key={s} value={s}>
              {STATUS_LABEL[s]}
            </option>
          ))}
        </select>
      </div>

      <div className="overflow-x-auto px-5 pb-8">
        <table className="w-full min-w-[760px] border-collapse text-sm">
          <thead>
            <tr className="border-b border-line text-left text-[12.5px] font-medium uppercase tracking-wide text-ink-muted dark:border-dusk-line dark:text-dusk-ink-muted">
              <th className="py-2 pr-3 font-medium">Categoría</th>
              <th className="py-2 pr-3 font-medium">Gravedad</th>
              <th className="py-2 pr-3 font-medium">Dirección</th>
              <th className="py-2 pr-3 font-medium">Creado</th>
              <th className="py-2 pr-3 font-medium">Estado</th>
              <th className="py-2 pr-3 font-medium" />
            </tr>
          </thead>
          <tbody>
            {isLoading && (
              <tr>
                <td colSpan={6} className="py-6 text-center text-ink-muted dark:text-dusk-ink-muted">
                  Cargando…
                </td>
              </tr>
            )}
            {!isLoading && filtered.length === 0 && (
              <tr>
                <td colSpan={6} className="py-6 text-center text-ink-muted dark:text-dusk-ink-muted">
                  Sin reportes
                </td>
              </tr>
            )}
            {filtered.map((r) => {
              const meta = getCategoryMeta(r.category, categories);
              return (
                <tr
                  key={r.id}
                  className="border-b border-line/60 text-ink dark:border-dusk-line/60 dark:text-dusk-ink"
                >
                  <td className="py-2.5 pr-3">
                    <span className="mr-1.5">{meta.icon}</span>
                    {meta.name}
                  </td>
                  <td className="py-2.5 pr-3 capitalize">{r.severity}</td>
                  <td className="max-w-[220px] truncate py-2.5 pr-3 text-ink-soft dark:text-dusk-ink-soft">
                    {r.address ?? "—"}
                  </td>
                  <td className="py-2.5 pr-3 text-ink-soft dark:text-dusk-ink-soft">
                    {timeAgo(r.created_at)}
                  </td>
                  <td className="py-2.5 pr-3">
                    <select
                      value={r.status}
                      onChange={(e) =>
                        statusMutation.mutate({
                          id: r.id,
                          status: e.target.value as ReportStatus,
                        })
                      }
                      className="rounded-md border border-line bg-surface px-2 py-1 text-[13px] dark:border-dusk-line dark:bg-dusk-surface"
                    >
                      {STATUS_OPTIONS.map((s) => (
                        <option key={s} value={s}>
                          {STATUS_LABEL[s]}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="py-2.5 pr-3 text-right">
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(r)}
                      className="text-[13px] font-medium text-red-600 hover:underline"
                    >
                      Eliminar
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
          <div className="w-full max-w-sm rounded-xl bg-surface p-5 shadow-panel dark:bg-dusk-surface dark:shadow-panel-dark">
            <p className="text-sm text-ink dark:text-dusk-ink">
              ¿Eliminar este reporte de forma permanente?
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="rounded-lg px-3 py-2 text-sm font-medium text-ink-soft dark:text-dusk-ink-soft"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={() => deleteMutation.mutate(deleteTarget.id)}
                disabled={deleteMutation.isPending}
                className="rounded-lg bg-red-600 px-3 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                Eliminar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function AdminPage() {
  const [token, setToken] = useState<string | null>(() =>
    sessionStorage.getItem(TOKEN_KEY),
  );

  if (!token) {
    return <LoginForm onLogin={setToken} />;
  }

  return (
    <Dashboard
      token={token}
      onLogout={() => {
        sessionStorage.removeItem(TOKEN_KEY);
        setToken(null);
      }}
    />
  );
}
