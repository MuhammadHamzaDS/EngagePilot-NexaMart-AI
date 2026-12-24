import React from "react";

import {
  FiArrowRight,
  FiColumns,
  FiX,
  FiShoppingBag,
} from "react-icons/fi";

import {
  useLocation,
  useNavigate,
} from "react-router-dom";

import {
  useComparison,
} from "../../context/ComparisonContext";

import "../../styles/product-comparison.css";

export default function ComparisonBar() {

  const comparison = useComparison();

  const navigate = useNavigate();
  const location = useLocation();

  if (!comparison?.enabled) return null;

  const {
    items,
    remove,
    clear,
    notice,
    limit,
  } = comparison;

  if (!items.length) return null;

  if (location.pathname === "/product-comparison") {
    return null;
  }

  return (
    <>
      <div className="ncmp-spacer" />

      <aside
        className="ncmp-bar"
        aria-label="Selected products for comparison"
      >

        <div className="ncmp-bar-heading">

          <div className="ncmp-bar-icon">
            <FiColumns />
          </div>

          <div>
            <strong>Compare products</strong>

            <span aria-live="polite">
              {items.length} of {limit} selected
            </span>
          </div>

        </div>

        <div className="ncmp-thumbnails">

          {items.map(item => (

            <div
              key={item.id}
              className="ncmp-thumbnail"
              title={item.name}
            >

              <FiShoppingBag />

              {item.image && (

                <img
                  src={item.image}
                  alt={item.name}
                  onError={event => {
                    event.currentTarget.style.display = "none";
                  }}
                />

              )}

              <button
                type="button"
                aria-label={`Remove ${item.name}`}
                onClick={() => remove(item.id)}
              >
                <FiX />
              </button>

            </div>

          ))}

          {Array.from(
            { length: limit - items.length },
            (_, index) => (
              <div
                key={`empty-${index}`}
                className="ncmp-empty"
                aria-hidden="true"
              >
                +
              </div>
            )
          )}

        </div>

        <div className="ncmp-bar-actions">

          <button
            type="button"
            className="ncmp-clear"
            onClick={clear}
          >
            Clear All
          </button>

          <button
            type="button"
            className="ncmp-compare"
            disabled={items.length < 2}
            onClick={() => navigate("/product-comparison")}
          >
            Compare Now
            <FiArrowRight />
          </button>

        </div>

        {items.length < 2 && !notice && (
          <div className="ncmp-notice">
            Select one more product to compare.
          </div>
        )}

        {notice && (
          <div className="ncmp-notice" role="status">
            {notice}
          </div>
        )}

      </aside>
    </>
  );
}
