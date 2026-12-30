import {
  StrictMode, useEffect as useZpEffect,
} from "react";

import {
  createRoot,
} from "react-dom/client";

import {
  BrowserRouter, useNavigate as useZpNavigate,
} from "react-router-dom";

import App from "./App";

import {
  AuthProvider,
} from "./context/AuthContext";

import AppDataProviders from
  "./context/AppDataProviders";

import {
  StoreSettingsProvider,
} from "./context/StoreSettingsContext";

import "./styles/global.css";
import "./styles/layout.css";
import "./styles/coupons.css";
import "./styles/banners.css";
import "./styles/shop-products.css";

import "./styles/admin.css";
import "./styles/admin-products.css";
import "./styles/admin-inventory.css";
import "./styles/admin-orders.css";
import "./styles/admin-returns.css";
import "./styles/admin-tickets.css";
import "./styles/admin-shipments.css";
import "./styles/admin-coupons.css";
import "./styles/admin-reviews.css";
import "./styles/admin-banners.css";
import "./styles/admin-shipping-rates.css";
import "./styles/admin-store-settings.css";


function ZarposhChatRoutes() {
  const navigate = useZpNavigate();
  useZpEffect(() => {
    const pages = new Set(["/", "/products", "/products?gender=MEN", "/products?gender=WOMEN",
      "/products?gender=KIDS", "/fashion-studio", "/virtual-try-on", "/account",
      "/wishlist", "/cart", "/checkout", "/orders", "/returns", "/tickets", "/tickets/create",
      "/coupons", "/shipments", "/size-finder", "/notifications", "/recently-viewed",
      "/complete-my-look", "/digital-wardrobe", "/product-comparison", "/fabric-intelligence",
      "/try-on-history", "/fashion-profile", "/color-advisor", "/reviews", "/security",
      "/email-preferences", "/store-information"]);
    function openPage(event) {
      if (!pages.has(event.detail)) return;
      event.preventDefault();
      navigate(event.detail);
      window.scrollTo(0, 0);
    }
    window.addEventListener("zarposh:open-page", openPage);
    return () => window.removeEventListener("zarposh:open-page", openPage);
  }, [navigate]);
  return null;
}

createRoot(
  document.getElementById("root"),
).render(
  <StrictMode>
    <BrowserRouter>
      <ZarposhChatRoutes />
      <StoreSettingsProvider>
        <AuthProvider>
          <AppDataProviders>
            <App />
          </AppDataProviders>
        </AuthProvider>
      </StoreSettingsProvider>
    </BrowserRouter>
  </StrictMode>,
);

import "./zarposh-royal.css";

import "./zarposhRoyal/House.css";

import "./zarposhArch/Arch.js";

import "./zarposhStudio/studio.js";

import "./zpProductMotion.js";
