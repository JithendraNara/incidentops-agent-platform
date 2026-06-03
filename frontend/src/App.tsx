import { NavLink, Route, Routes } from "react-router-dom";
import { IncidentDashboard } from "./components/IncidentDashboard";
import { ApprovalQueue } from "./components/ApprovalQueue";
import { EvalPage } from "./pages/EvalPage";

export default function App() {
  return (
    <div className="app">
      <aside className="sidebar">
        <h1>⚡ IncidentOps</h1>
        <nav>
          <NavLink to="/" end>
            Incidents
          </NavLink>
          <NavLink to="/approvals">Approval Queue</NavLink>
          <NavLink to="/eval">Evaluation</NavLink>
        </nav>
      </aside>
      <main className="main">
        <Routes>
          <Route path="/" element={<IncidentDashboard />} />
          <Route path="/approvals" element={<ApprovalQueue />} />
          <Route path="/eval" element={<EvalPage />} />
        </Routes>
      </main>
    </div>
  );
}
