import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { Category, Report } from "../api/types";
import { confirmReport, resolveReport, uploadUrl } from "../api/client";
import { getCategoryMeta, SEVERITY_COLOR, SEVERITY_LABEL } from "../utils/categoryColors";
import { timeAgo } from "../utils/timeAgo";
import { useToast } from "../hooks/useToast";

interface ReportCardProps {
  report: Report;
  categories?: Category[];
  onClose?: () => void;
  variant?: "sheet" | "page";
}

export function ReportCard({
  report,
  categories,
  onClose,
  variant = "sheet",
}: ReportCardProps) {
  const meta = getCategoryMeta(report.category, categories);
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [confirmations, setConfirmations] = useState(report.confirmations);
  const [resolvedVotes, setResolvedVotes] = useState(report.resolved_votes);
  const [hasConfirmed, setHasConfirmed] = useState(false);
  const [hasResolved, setHasResolved] = useState(false);

  const confirmMutation = useMutation({
    mutationFn: () => confirmReport(report.id),
    onSuccess: (data) => {
      setConfirmations(data.confirmations);
      setHasConfirmed(true);
      queryClient.invalidateQueries({ queryKey: ["reports"] });
    },
    onError: () =>
      showToast("No se pudo registrar tu voto. Probá de nuevo.", "error"),
  });

  const resolveMutation = useMutation({
    mutationFn: () => resolveReport(report.id),
    onSuccess: (data) => {
      setResolvedVotes(data.resolved_votes);
      setHasResolved(true);
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      if (data.status === "resolved") {
        showToast("Este reporte fue marcado como resuelto.", "success");
      }
    },
    onError: () =>
      showToast("No se pudo registrar tu voto. Probá de nuevo.", "error"),
  });

  const shareUrl = `${window.location.origin}/report/${report.id}`;

  const handleShare = async () => {
    if (navigator.share) {
      try {
        await navigator.share({
          title: `Zonda — ${meta.name}`,
          text: `${meta.name} reportado en Salta`,
          url: shareUrl,
        });
      } catch {
        // user cancelled share, ignore
      }
    } else {
      await navigator.clipboard.writeText(shareUrl);
      showToast("Enlace copiado al portapapeles", "success");
    }
  };

  return (
    <div className={variant === "sheet" ? "" : "mx-auto w-full max-w-lg"}>
      {variant === "sheet" && onClose && (
        <div className="flex justify-center pb-1 pt-2.5">
          <div className="h-1 w-9 rounded-full bg-black/15 dark:bg-white/20" />
        </div>
      )}

      <div
        className={
          variant === "sheet"
            ? "px-5 pb-[calc(1.25rem+env(safe-area-inset-bottom))]"
            : "p-4"
        }
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div
              className="flex h-11 w-11 items-center justify-center rounded-full text-xl"
              style={{ background: meta.color }}
            >
              {meta.icon}
            </div>
            <div>
              <h2
                id="report-card-title"
                className="font-display text-xl font-semibold leading-tight tracking-wide text-ink dark:text-dusk-ink"
              >
                {meta.name}
              </h2>
              <p className="text-[13px] text-ink-muted dark:text-dusk-ink-muted">
                {timeAgo(report.created_at)}
              </p>
            </div>
          </div>
          <span
            className={`shrink-0 rounded-md px-2 py-1 text-[11px] font-semibold uppercase tracking-wide ${
              report.severity === "critical" ? "text-white" : "text-ink"
            }`}
            style={{ background: SEVERITY_COLOR[report.severity] }}
          >
            {SEVERITY_LABEL[report.severity]}
          </span>
        </div>

        {report.address && (
          <p className="mt-3 text-sm text-ink-soft dark:text-dusk-ink-soft">
            📍 {report.address}
          </p>
        )}

        {report.photo_url && (
          <img
            src={uploadUrl(report.photo_url.split("/").pop() ?? "")}
            alt="Foto del reporte"
            loading="lazy"
            className="mt-3 h-48 w-full rounded-lg object-cover outline outline-1 outline-black/10 dark:outline-white/10"
          />
        )}

        {report.description && (
          <p className="mt-3 text-[15px] leading-relaxed text-ink dark:text-dusk-ink">
            {report.description}
          </p>
        )}

        <div className="mt-4 flex items-center gap-2">
          <button
            type="button"
            onClick={() => confirmMutation.mutate()}
            disabled={hasConfirmed || confirmMutation.isPending}
            className={`flex min-h-[44px] flex-1 items-center justify-center gap-1.5 rounded-lg border px-3 py-2.5 text-[13px] font-medium transition-colors ${
              hasConfirmed
                ? "border-ember bg-ember/10 text-ember"
                : "border-line text-ink-soft dark:border-dusk-line dark:text-dusk-ink-soft"
            }`}
          >
            👀 Yo también lo veo
            <span className="tabular font-semibold">{confirmations}</span>
          </button>
          <button
            type="button"
            onClick={() => resolveMutation.mutate()}
            disabled={hasResolved || resolveMutation.isPending}
            className={`flex min-h-[44px] flex-1 items-center justify-center gap-1.5 rounded-lg border px-3 py-2.5 text-[13px] font-medium transition-colors ${
              hasResolved
                ? "border-sev-low bg-sev-low/10 text-sev-low"
                : "border-line text-ink-soft dark:border-dusk-line dark:text-dusk-ink-soft"
            }`}
          >
            ✅ Ya fue resuelto
            <span className="tabular font-semibold">{resolvedVotes}</span>
          </button>
          <button
            type="button"
            onClick={handleShare}
            aria-label="Compartir reporte"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-line text-ink-soft dark:border-dusk-line dark:text-dusk-ink-soft"
          >
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" aria-hidden>
              <circle cx="18" cy="5" r="2.4" stroke="currentColor" strokeWidth="1.6" />
              <circle cx="6" cy="12" r="2.4" stroke="currentColor" strokeWidth="1.6" />
              <circle cx="18" cy="19" r="2.4" stroke="currentColor" strokeWidth="1.6" />
              <path d="M8.2 10.8 15.8 6.2M8.2 13.2l7.6 4.6" stroke="currentColor" strokeWidth="1.6" />
            </svg>
          </button>
        </div>
      </div>
    </div>
  );
}
