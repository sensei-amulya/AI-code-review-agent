import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import Navbar from "./components/Navbar";
import { ErrorBoundary } from "./components/ui/ErrorBoundary";
import { AuthProvider } from "./context/AuthProvider";

const Landing = lazy(() => import("./pages/Landing"));
const UploadRepository = lazy(() => import("./pages/UploadRepository"));
const KnowledgeGraph = lazy(() => import("./pages/KnowledgeGraph"));
const Report = lazy(() => import("./pages/Report"));
const History = lazy(() => import("./pages/History"));
const Pricing = lazy(() => import("./pages/Pricing"));

function PageLoader() {
  return (
    <div className="flex min-h-[calc(100vh-53px)] items-center justify-center bg-[var(--bg-canvas)] text-xs text-[var(--text-muted)]">
      Loading workspace...
    </div>
  );
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)] antialiased">
          <Navbar />
          <main>
            <ErrorBoundary>
              <Suspense fallback={<PageLoader />}>
                <Routes>
                  <Route path="/" element={<Landing />} />
                  <Route path="/upload" element={<UploadRepository />} />
                  <Route path="/report" element={<Report />} />
                  <Route path="/history" element={<History />} />
                  <Route path="/graph" element={<KnowledgeGraph />} />
                  <Route path="/pricing" element={<Pricing />} />
                </Routes>
              </Suspense>
            </ErrorBoundary>
          </main>
        </div>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
