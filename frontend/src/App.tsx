import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import { HomePage } from "./pages/HomePage";
import { ToastProvider } from "./hooks/useToast";

const AdminPage = lazy(() => import("./pages/AdminPage"));
const ReportDeepLinkPage = lazy(() =>
  import("./pages/ReportDeepLinkPage").then((m) => ({
    default: m.ReportDeepLinkPage,
  })),
);

function RouteFallback() {
  return (
    <div className="flex h-[100dvh] items-center justify-center bg-paper text-ink-muted dark:bg-dusk dark:text-dusk-ink-muted">
      Cargando…
    </div>
  );
}

export default function App() {
  return (
    <ToastProvider>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route
          path="/report/:id"
          element={
            <Suspense fallback={<RouteFallback />}>
              <ReportDeepLinkPage />
            </Suspense>
          }
        />
        <Route
          path="/admin"
          element={
            <Suspense fallback={<RouteFallback />}>
              <AdminPage />
            </Suspense>
          }
        />
      </Routes>
    </ToastProvider>
  );
}
