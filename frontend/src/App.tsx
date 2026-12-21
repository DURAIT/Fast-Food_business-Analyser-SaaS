import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import Account from "./pages/Account";
import Advisor from "./pages/Advisor";
import Dashboard from "./pages/Dashboard";
import Locality from "./pages/Locality";
import Login from "./pages/Login";
import Materials from "./pages/Materials";
import MenuPage from "./pages/Menu";
import Sales from "./pages/Sales";

function Protected() {
  const { user, ready } = useAuth();
  if (!ready) return <p className="p-10 text-center text-sm text-stone-500">Opening the books…</p>;
  if (!user) return <Navigate to="/login" replace />;
  return <Layout />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Protected />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/sales" element={<Sales />} />
        <Route path="/materials" element={<Materials />} />
        <Route path="/menu" element={<MenuPage />} />
        <Route path="/locality" element={<Locality />} />
        <Route path="/advisor" element={<Advisor />} />
        <Route path="/account" element={<Account />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
