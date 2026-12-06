import "@/App.css";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import ClerkAuthProvider from "@/components/auth/ClerkAuthProvider";
import { Toaster } from "@/components/ui/sonner";
import Protected from "@/components/Protected";
import AppShell from "@/components/AppShell";
import AuthPage from "@/pages/AuthPage";
import Home from "@/pages/Home";
import Responder from "@/pages/Responder";
import IncidentPage from "@/pages/IncidentPage";
import History from "@/pages/History";

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <ClerkAuthProvider>
          <Routes>
            <Route path="/sign-in/*" element={<AuthPage mode="in" />} />
            <Route path="/sign-up/*" element={<AuthPage mode="up" />} />
            <Route element={<Protected />}>
              <Route element={<AppShell />}>
                <Route path="/" element={<Home />} />
                <Route path="/responder" element={<Responder />} />
                <Route path="/incident/:id" element={<IncidentPage />} />
                <Route path="/history" element={<History />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </ClerkAuthProvider>
      </BrowserRouter>
      <Toaster theme="dark" position="top-center" richColors />
    </div>
  );
}

export default App;
