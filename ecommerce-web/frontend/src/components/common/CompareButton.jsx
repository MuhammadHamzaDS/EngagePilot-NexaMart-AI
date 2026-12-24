import React from "react";

import {
  FiColumns,
  FiCheck,
} from "react-icons/fi";

import {
  useLocation,
  useNavigate,
} from "react-router-dom";

import useAuth from "../../hooks/useAuth";

import {
  useComparison,
} from "../../context/ComparisonContext";

import "../../styles/product-comparison.css";

export default function CompareButton({ product }) {

  const comparison = useComparison();
  const navigate = useNavigate();
  const location = useLocation();
  const auth = useAuth();

  if (!comparison || !product?.id) return null;

  if (auth.isAuthenticated && !comparison.enabled) {
    return null;
  }

  const active = comparison.selected(product.id);

  function handleClick(event) {

    event.preventDefault();
    event.stopPropagation();

    if (!comparison.enabled) {

      navigate("/login", {
        state: {
          from: location.pathname + location.search,
        },
      });

      return;
    }

    comparison.toggle(product);
  }

  return (
    <button
      type="button"
      aria-pressed={active}
      aria-label={
        active
          ? `Remove ${product.name} from comparison`
          : `Compare ${product.name}`
      }
      className={
        "ncmp-card-button " +
        (active ? "ncmp-selected" : "")
      }
      onClick={handleClick}
    >

      {active ? <FiCheck /> : <FiColumns />}

      {active ? "Added to Compare" : "Add to Compare"}

    </button>
  );
}
