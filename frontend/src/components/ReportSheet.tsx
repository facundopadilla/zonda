import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BottomSheet } from "./BottomSheet";
import type { Category, Severity } from "../api/types";
import { createReport, geocodeReverse } from "../api/client";
import { resizeImage } from "../utils/photoResize";
import { enqueueReport } from "../utils/offlineQueue";
import { useToast } from "../hooks/useToast";
import { getCurrentPosition } from "../hooks/useGeolocation";
import { FALLBACK_CATEGORIES } from "../utils/categoryColors";

interface ReportSheetProps {
  open: boolean;
  onClose: () => void;
  categories: Category[] | undefined;
  presetLocation: { lat: number; lon: number; category?: string } | null;
  onConsumePreset: () => void;
}

const SEVERITY_OPTIONS: { value: Severity; label: string }[] = [
  { value: "low", label: "Bajo" },
  { value: "medium", label: "Medio" },
  { value: "high", label: "Alto" },
  { value: "critical", label: "Crítico" },
];

const MAX_DESCRIPTION = 500;

export function ReportSheet({
  open,
  onClose,
  categories,
  presetLocation,
  onConsumePreset,
}: ReportSheetProps) {
  const list = categories ?? FALLBACK_CATEGORIES;
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [category, setCategory] = useState<string | null>(null);
  const [severity, setSeverity] = useState<Severity>("medium");
  const [description, setDescription] = useState("");
  const [address, setAddress] = useState("");
  const [addressLoading, setAddressLoading] = useState(false);
  const [photo, setPhoto] = useState<Blob | null>(null);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const [location, setLocation] = useState<{ lat: number; lon: number } | null>(
    null,
  );
  const [locating, setLocating] = useState(false);

  const resetForm = () => {
    setCategory(null);
    setSeverity("medium");
    setDescription("");
    setAddress("");
    setPhoto(null);
    if (photoPreview) URL.revokeObjectURL(photoPreview);
    setPhotoPreview(null);
    setLocation(null);
  };

  useEffect(() => {
    if (!open) return;
    if (presetLocation) {
      setLocation({ lat: presetLocation.lat, lon: presetLocation.lon });
      if (presetLocation.category) setCategory(presetLocation.category);
      onConsumePreset();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, presetLocation]);

  // Auto-fill address non-blockingly whenever we have a location.
  useEffect(() => {
    if (!location) return;
    let cancelled = false;
    setAddressLoading(true);
    geocodeReverse(location.lat, location.lon)
      .then((res) => {
        if (!cancelled && res.address) setAddress(res.address);
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setAddressLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [location]);

  const mutation = useMutation({
    mutationFn: async () => {
      if (!category) throw new Error("Elegí una categoría");
      let lat = location?.lat;
      let lon = location?.lon;
      if (lat === undefined || lon === undefined) {
        try {
          const pos = await getCurrentPosition();
          lat = pos.coords.latitude;
          lon = pos.coords.longitude;
        } catch (err) {
          if (err && typeof err === "object" && "code" in err) {
            throw new Error(
              "Activá la ubicación o mantené presionado el mapa donde está la emergencia.",
            );
          }
          throw err;
        }
      }
      return createReport({
        category,
        latitude: lat,
        longitude: lon,
        severity,
        description: description.trim() || undefined,
        address: address.trim() || undefined,
        photo,
      });
    },
    onSuccess: () => {
      showToast("¡Reporte enviado! Gracias por avisar.", "success");
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
      resetForm();
      onClose();
    },
    onError: async (err) => {
      // Network failure (offline) → queue for retry. API validation errors
      // (4xx) should surface to the user instead of silently queuing.
      const isNetworkFailure =
        err instanceof TypeError || !navigator.onLine;

      if (isNetworkFailure && category) {
        let lat = location?.lat;
        let lon = location?.lon;
        try {
          if (lat === undefined || lon === undefined) {
            const pos = await getCurrentPosition();
            lat = pos.coords.latitude;
            lon = pos.coords.longitude;
          }
          await enqueueReport({
            category,
            latitude: lat,
            longitude: lon,
            severity,
            description: description.trim() || undefined,
            address: address.trim() || undefined,
            photo,
          });
          showToast(
            "Sin conexión. Tu reporte se enviará automáticamente.",
            "default",
          );
          resetForm();
          onClose();
          return;
        } catch {
          // fall through to generic error
        }
      }

      const message =
        err instanceof Error ? err.message : "No se pudo enviar el reporte";
      showToast(message, "error");
    },
  });

  const handlePhotoChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const resized = await resizeImage(file);
      setPhoto(resized);
      setPhotoPreview((prev) => {
        if (prev) URL.revokeObjectURL(prev);
        return URL.createObjectURL(resized);
      });
    } catch {
      showToast("No se pudo procesar la foto", "error");
    }
  };

  const useMyLocation = async () => {
    setLocating(true);
    try {
      const pos = await getCurrentPosition();
      setLocation({ lat: pos.coords.latitude, lon: pos.coords.longitude });
    } catch {
      showToast("No pudimos obtener tu ubicación", "error");
    } finally {
      setLocating(false);
    }
  };

  const canSubmit = category !== null && !mutation.isPending;

  return (
    <BottomSheet open={open} onClose={onClose} labelledBy="report-sheet-title">
      <h2
        id="report-sheet-title"
        className="font-display text-2xl font-semibold tracking-wide text-ink dark:text-dusk-ink"
      >
        ¿Qué está pasando?
      </h2>

      <div className="mt-3 grid grid-cols-4 gap-2">
        {list.map((cat) => (
          <button
            key={cat.slug}
            type="button"
            onClick={() => setCategory(cat.slug)}
            className={`flex flex-col items-center gap-1 rounded-xl border px-1 py-2.5 transition-colors ${
              category === cat.slug
                ? "border-ember bg-ember/10"
                : "border-line bg-transparent dark:border-dusk-line"
            }`}
          >
            <span className="text-2xl leading-none">{cat.icon}</span>
            <span className="text-center text-[11px] font-medium leading-tight text-ink-soft dark:text-dusk-ink-soft">
              {cat.name}
            </span>
          </button>
        ))}
      </div>

      <div className="mt-5">
        <span className="mb-2 block text-[13px] font-medium text-ink-soft dark:text-dusk-ink-soft">
          Gravedad
        </span>
        <div className="flex rounded-lg border border-line bg-paper p-0.5 dark:border-dusk-line dark:bg-dusk">
          {SEVERITY_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => setSeverity(opt.value)}
              className={`flex-1 rounded-md py-2.5 text-[13px] font-medium transition-colors min-h-[44px] ${
                severity === opt.value
                  ? "bg-ember text-ink"
                  : "text-ink-soft dark:text-dusk-ink-soft"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-4">
        <button
          type="button"
          onClick={useMyLocation}
          className="flex w-full items-center justify-between rounded-lg border border-line px-3 py-2.5 text-left text-sm dark:border-dusk-line"
        >
          <span className="flex items-center gap-2 text-ink-soft dark:text-dusk-ink-soft">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden>
              <path d="M12 21s7-6.5 7-11.5A7 7 0 0 0 5 9.5C5 14.5 12 21 12 21Z" stroke="currentColor" strokeWidth="1.6" />
              <circle cx="12" cy="9.5" r="2.3" stroke="currentColor" strokeWidth="1.6" />
            </svg>
            {location
              ? `Ubicación: ${location.lat.toFixed(4)}, ${location.lon.toFixed(4)}`
              : "Usar mi ubicación (o mantené presionado el mapa)"}
          </span>
          {locating && <span className="text-xs text-ink-muted">…</span>}
        </button>
        {(addressLoading || address) && (
          <p className="mt-1.5 px-1 text-xs text-ink-muted dark:text-dusk-ink-muted">
            {addressLoading ? "Buscando dirección…" : address}
          </p>
        )}
      </div>

      <label className="mt-4 block">
        <span className="mb-1.5 flex items-center justify-between text-[13px] font-medium text-ink-soft dark:text-dusk-ink-soft">
          Descripción (opcional)
          <span className="tabular text-xs text-ink-muted dark:text-dusk-ink-muted">
            {description.length}/{MAX_DESCRIPTION}
          </span>
        </span>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value.slice(0, MAX_DESCRIPTION))}
          rows={2}
          placeholder="Contanos más detalles si podés"
          className="w-full resize-none rounded-lg border border-line bg-paper px-3 py-2.5 text-sm text-ink placeholder:text-ink-muted focus:border-ember focus:outline-none dark:border-dusk-line dark:bg-dusk dark:text-dusk-ink dark:placeholder:text-dusk-ink-muted"
        />
      </label>

      <div className="mt-3">
        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          capture="environment"
          onChange={handlePhotoChange}
          className="hidden"
        />
        {photoPreview ? (
          <div className="relative inline-block">
            <img
              src={photoPreview}
              alt="Foto del reporte"
              className="h-20 w-20 rounded-lg object-cover outline outline-1 outline-black/10 dark:outline-white/10"
            />
            <button
              type="button"
              onClick={() => {
                setPhoto(null);
                if (photoPreview) URL.revokeObjectURL(photoPreview);
                setPhotoPreview(null);
              }}
              aria-label="Quitar foto"
              className="absolute -right-2 -top-2 flex h-6 w-6 items-center justify-center rounded-full bg-ink text-paper dark:bg-dusk-ink dark:text-dusk"
            >
              ✕
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="flex items-center gap-2 rounded-lg border border-dashed border-line px-3 py-2 text-sm text-ink-soft dark:border-dusk-line dark:text-dusk-ink-soft"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden>
              <rect x="3" y="6" width="18" height="14" rx="2" stroke="currentColor" strokeWidth="1.6" />
              <circle cx="12" cy="13" r="3.2" stroke="currentColor" strokeWidth="1.6" />
              <path d="M8 6l1.2-2h5.6L16 6" stroke="currentColor" strokeWidth="1.6" />
            </svg>
            Agregar foto (opcional)
          </button>
        )}
      </div>

      <button
        type="button"
        disabled={!canSubmit}
        onClick={() => mutation.mutate()}
        className="mt-5 flex w-full items-center justify-center rounded-xl bg-ember py-3.5 font-display text-lg font-semibold tracking-wide text-ink shadow-fab transition-transform active:scale-[0.98] disabled:opacity-40 disabled:active:scale-100"
      >
        {mutation.isPending ? "Enviando…" : "Enviar reporte"}
      </button>
    </BottomSheet>
  );
}
