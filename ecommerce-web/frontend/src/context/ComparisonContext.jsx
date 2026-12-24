import React, {
  createContext,
  useContext,
  useEffect,
  useState,
} from "react";

import useAuth from "../hooks/useAuth";
import { getProductImage } from "../utils/media";

const ComparisonContext = createContext(null);

const LIMIT = 4;

function readSelection(key) {

  if (!key) return [];

  try {

    const saved = JSON.parse(
      localStorage.getItem(key) || "[]"
    );

    if (!Array.isArray(saved)) return [];

    const unique = new Map();

    for (const item of saved) {

      if (
        Number.isSafeInteger(item?.id) &&
        item.id > 0 &&
        typeof item.name === "string" &&
        typeof item.slug === "string"
      ) {
        unique.set(item.id, {
          id: item.id,
          name: item.name,
          slug: item.slug,
          image: typeof item.image === "string"
            ? item.image
            : "",
        });
      }
    }

    return Array.from(unique.values()).slice(0, LIMIT);

  } catch {
    return [];
  }
}

function SelectionProvider({ storageKey, children }) {

  const [items, setItems] = useState(
    () => readSelection(storageKey)
  );

  const [notice, setNotice] = useState("");

  useEffect(() => {

    if (!storageKey) return;

    try {

      if (items.length) {
        localStorage.setItem(
          storageKey,
          JSON.stringify(items)
        );
      } else {
        localStorage.removeItem(storageKey);
      }

    } catch {
      setNotice("Browser storage is unavailable.");
    }

  }, [items, storageKey]);

  useEffect(() => {

    if (!notice) return;

    const timer = setTimeout(
      () => setNotice(""),
      3000
    );

    return () => clearTimeout(timer);

  }, [notice]);

  function toggle(product) {

    if (!storageKey || !product?.id) return;

    const exists = items.some(
      item => item.id === product.id
    );

    if (exists) {
      remove(product.id);
      return;
    }

    if (items.length >= LIMIT) {
      setNotice("You can compare up to 4 products.");
      return;
    }

    const item = {
      id: product.id,
      name: product.name,
      slug: product.slug,
      image: getProductImage(product),
    };

    setItems(previous => {

      if (
        previous.length >= LIMIT ||
        previous.some(entry => entry.id === item.id)
      ) {
        return previous;
      }

      return [...previous, item];
    });

    setNotice("Added to comparison.");
  }

  function remove(id) {
    setItems(previous =>
      previous.filter(item => item.id !== id)
    );

    setNotice("");
  }

  function clear() {
    setItems([]);
    setNotice("");
  }

  return (
    <ComparisonContext.Provider
      value={{
        items,
        toggle,
        remove,
        clear,
        notice,
        limit: LIMIT,
        enabled: Boolean(storageKey),
        selected: id =>
          items.some(item => item.id === id),
      }}
    >
      {children}
    </ComparisonContext.Provider>
  );
}

export function ComparisonProvider({ children }) {

  const auth = useAuth();

  const user = auth.user ?? auth.currentUser;

  const customer = (
    auth.isAuthenticated &&
    String(user?.role || "").toUpperCase() === "CUSTOMER"
  );

  const storageKey = customer && user?.id
    ? `nexamart_compare_v1_${user.id}`
    : null;

  return (
    <SelectionProvider
      key={storageKey || "guest"}
      storageKey={storageKey}
    >
      {children}
    </SelectionProvider>
  );
}

export function useComparison() {
  return useContext(ComparisonContext);
}
