import { useContext, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AuthContext } from "../../context/AuthContext";
import {
  Outlet,
} from "react-router-dom";

import MaintenanceNotice from "../common/MaintenanceNotice";
import ScrollToTop from "../common/ScrollToTop";

import Footer from "./Footer";
import Navbar from "./Navbar";


function MainLayout() {
  const [receipt, setReceipt] = useState(null);
  const { user } = useContext(AuthContext);
  // A receipt is visible only for the currently signed-in account.
  useEffect(() => { setReceipt(null); }, [user?.id]);
  useEffect(() => {
    const showReceipt = (event) => {
      const number = event.detail?.orderNumber;
      if (typeof number === "string" && /^ORD-[A-Z0-9]+$/.test(number)) setReceipt(number);
    };
    window.addEventListener("engagepilot:order-placed", showReceipt);
    return () => window.removeEventListener("engagepilot:order-placed", showReceipt);
  }, []);
  return (
    <div className="ec-app-shell">
      <ScrollToTop />

      <Navbar />

      <MaintenanceNotice />
      {receipt && <section role="status" style={{ padding: "16px 24px", background: "#e9f7ee", color: "#164d2a", display: "flex", flexWrap: "wrap", alignItems: "center", gap: "12px" }}>
        <strong>Order placed successfully! {receipt}</strong>
        <Link to={`/order-success/${encodeURIComponent(receipt)}`} onClick={() => setReceipt(null)}>View order receipt</Link>
        <button type="button" onClick={() => setReceipt(null)} aria-label="Dismiss order confirmation">Dismiss</button>
      </section>}

      <main className="ec-app-main">
        <Outlet />
      </main>

      <Footer />
    </div>
  );
}


export default MainLayout;