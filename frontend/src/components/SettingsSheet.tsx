import { useEffect, useState } from "react";
import { BottomSheet } from "./BottomSheet";
import type { Category } from "../api/types";
import { getPushPublicKey, subscribePush } from "../api/client";
import { useToast } from "../hooks/useToast";
import { getCurrentPosition } from "../hooks/useGeolocation";
import { FALLBACK_CATEGORIES } from "../utils/categoryColors";

interface SettingsSheetProps {
  open: boolean;
  onClose: () => void;
  categories: Category[] | undefined;
}

const RADIUS_OPTIONS = [1, 5, 10, 25];

function urlBase64ToUint8Array(base64String: string): Uint8Array<ArrayBuffer> {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const rawData = window.atob(base64);
  const output = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; i++) {
    output[i] = rawData.charCodeAt(i);
  }
  return output;
}

export function SettingsSheet({ open, onClose, categories }: SettingsSheetProps) {
  const list = categories ?? FALLBACK_CATEGORIES;
  const { showToast } = useToast();

  const [publicKey, setPublicKey] = useState<string | null | undefined>(undefined);
  const [supported, setSupported] = useState(true);
  const [radius, setRadius] = useState(10);
  const [selectedCategories, setSelectedCategories] = useState<string[]>([]);
  const [subscribing, setSubscribing] = useState(false);
  const [subscribed, setSubscribed] = useState(false);

  useEffect(() => {
    if (!open) return;
    setSupported("PushManager" in window && "serviceWorker" in navigator);
    getPushPublicKey()
      .then((res) => setPublicKey(res.key))
      .catch(() => setPublicKey(null));
  }, [open]);

  const toggleCategory = (slug: string) => {
    setSelectedCategories((prev) =>
      prev.includes(slug) ? prev.filter((s) => s !== slug) : [...prev, slug],
    );
  };

  const handleSubscribe = async () => {
    if (!publicKey) return;
    setSubscribing(true);
    try {
      const pos = await getCurrentPosition();
      const registration = await navigator.serviceWorker.ready;
      const sub = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(publicKey),
      });
      const json = sub.toJSON();
      await subscribePush({
        subscription: {
          endpoint: sub.endpoint,
          keys: {
            p256dh: json.keys?.p256dh ?? "",
            auth: json.keys?.auth ?? "",
          },
        },
        lat: pos.coords.latitude,
        lon: pos.coords.longitude,
        radius_km: radius,
        categories: selectedCategories,
      });
      setSubscribed(true);
      showToast("Notificaciones activadas", "success");
    } catch {
      showToast("No se pudieron activar las notificaciones", "error");
    } finally {
      setSubscribing(false);
    }
  };

  return (
    <BottomSheet open={open} onClose={onClose} labelledBy="settings-sheet-title">
      <h2
        id="settings-sheet-title"
        className="font-display text-2xl font-semibold tracking-wide text-ink dark:text-dusk-ink"
      >
        Notificaciones
      </h2>

      {publicKey === undefined && (
        <p className="mt-3 text-sm text-ink-muted dark:text-dusk-ink-muted">Cargando…</p>
      )}

      {(publicKey === null || !supported) && (
        <p className="mt-3 text-sm text-ink-muted dark:text-dusk-ink-muted">
          Disponible próximamente. En iOS necesitás instalar Zonda como app (agregar a
          inicio) para recibir notificaciones.
        </p>
      )}

      {publicKey && supported && (
        <>
          <p className="mt-2 text-sm text-ink-soft dark:text-dusk-ink-soft">
            Recibí un aviso cuando se reporte algo cerca tuyo.
          </p>

          <div className="mt-4">
            <span className="mb-2 block text-[13px] font-medium text-ink-soft dark:text-dusk-ink-soft">
              Radio de aviso
            </span>
            <div className="flex gap-2">
              {RADIUS_OPTIONS.map((km) => (
                <button
                  key={km}
                  type="button"
                  onClick={() => setRadius(km)}
                  className={`min-h-[44px] flex-1 rounded-lg border py-2.5 text-sm font-medium transition-colors ${
                    radius === km
                      ? "border-ember bg-ember/10 text-ember"
                      : "border-line text-ink-soft dark:border-dusk-line dark:text-dusk-ink-soft"
                  }`}
                >
                  {km} km
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4">
            <span className="mb-2 block text-[13px] font-medium text-ink-soft dark:text-dusk-ink-soft">
              Categorías (dejá vacío para todas)
            </span>
            <div className="flex flex-wrap gap-1.5">
              {list.map((cat) => (
                <button
                  key={cat.slug}
                  type="button"
                  onClick={() => toggleCategory(cat.slug)}
                  className={`min-h-[44px] rounded-lg border px-2.5 py-2 text-[12.5px] font-medium transition-colors ${
                    selectedCategories.includes(cat.slug)
                      ? "border-ember bg-ember/10 text-ember"
                      : "border-line text-ink-soft dark:border-dusk-line dark:text-dusk-ink-soft"
                  }`}
                >
                  <span className="mr-1">{cat.icon}</span>
                  {cat.name}
                </button>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={handleSubscribe}
            disabled={subscribing || subscribed}
            className="mt-5 flex w-full items-center justify-center rounded-xl bg-ember py-3 font-display text-lg font-semibold tracking-wide text-ink transition-transform active:scale-[0.98] disabled:opacity-50"
          >
            {subscribed ? "Activado ✓" : subscribing ? "Activando…" : "Activar notificaciones"}
          </button>
        </>
      )}
    </BottomSheet>
  );
}
