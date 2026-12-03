import { BrowserRouter, Routes, Route } from "react-router-dom";
import Navbar from "./components/Navbar";
import Landing from "./pages/Landing";
import UploadRepository from "./pages/UploadRepository";
import KnowledgeGraph from "./pages/KnowledgeGraph";
import Report from "./pages/Report";
import History from "./pages/History";

function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        <Navbar />
        <main>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/upload" element={<UploadRepository />} />
            <Route path="/report" element={<Report />} />
            <Route path="/history" element={<History />} />
            <Route path="/graph" element={<KnowledgeGraph />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
