import {
  ComparisonInsights,
  ComparisonPreferences,
  MatchScore,
  ColorSwatches,
} from "../components/common/ComparisonInsights";

import React, { useEffect, useState } from "react";

import { Link } from "react-router-dom";

import {
  FiArrowRight,
  FiColumns,
  FiX,
  FiShoppingBag,
  FiRefreshCw,
} from "react-icons/fi";

import apiClient from "../api/client";

import {
  useComparison,
} from "../context/ComparisonContext";

import "../styles/product-comparison.css";

export default function ProductComparisonPage() {

  const comparison = useComparison();

  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [retry, setRetry] = useState(0);

  const [preferences, setPreferences] = useState({
    use_profile: false,
  });

  const items = comparison?.items || [];

  const ids = items.map(item => item.id).join(",");

  useEffect(() => {

    let active = true;
    const controller = new AbortController();

    setResult(null);
    setError("");

    const productIds = ids
      ? ids.split(",").map(Number)
      : [];

    if (productIds.length < 2) {
      setLoading(false);
      return;
    }

    setLoading(true);

    apiClient.post(
      "/product-comparison/compare/",
      {
        product_ids: productIds,
        ...preferences,
      },
      { timeout: 30000, signal: controller.signal }
    ).then(response => {

      const data = response.data?.data ?? response.data;

      if (!Array.isArray(data?.products)) {
        throw new Error("Invalid comparison response.");
      }

      if (active) setResult(data);

    }).catch(err => {

      if (active) {
        setError(
          err.response?.data?.error?.message ||
          "Unable to compare these products. Remove unavailable items or try again."
        );
      }

    }).finally(() => {
      if (active) setLoading(false);
    });

    return () => {
      active = false;
      controller.abort();
    };

  }, [ids, retry, preferences]);

  return (
    <main className="ncmp-page">

      <div className="ncmp-container">

        <div className="ncmp-breadcrumb">
          <Link to="/fashion-studio">Fashion Studio</Link>
          <span>/</span>
          Compare Products
        </div>

        <header className="ncmp-hero">

          <span>NEXAMART / SMART COMPARISON</span>

          <h1>
            Choose with <em>confidence.</em>
          </h1>

          <p>
            Compare your favorite pieces side by side.
          </p>

          <Link to="/products">
            Explore Products <FiArrowRight />
          </Link>

        </header>

        {items.length > 0 && (

          <div className="ncmp-selection">

            {items.map(item => (

              <div key={item.id}>

                <span>{item.name}</span>

                <button
                  type="button"
                  onClick={() => comparison.remove(item.id)}
                  aria-label={`Remove ${item.name}`}
                >
                  <FiX />
                </button>

              </div>

            ))}

            <button
              type="button"
              className="ncmp-reset"
              onClick={comparison.clear}
            >
              Clear All
            </button>

          </div>

        )}

        {items.length < 2 && (

          <section className="ncmp-empty-page">

            <FiColumns />

            <h2>Build your comparison</h2>

            <p>
              Select between 2 and 4 products from the collection.
            </p>

            <Link to="/products">

              <FiShoppingBag />
              Browse Products

            </Link>

          </section>

        )}

        {items.length >= 2 && (
          <ComparisonPreferences
            loading={loading}
            onApply={setPreferences}
            applied={preferences}
          />
        )}

        {loading && (

          <div className="ncmp-loading">
            <FiRefreshCw />
            Preparing your comparison...
          </div>

        )}

        {error && (

          <div className="ncmp-error" role="alert">
            <p>{error}</p>

            <button
              type="button"
              onClick={() => setRetry(value => value + 1)}
            >
              Try Again
            </button>
          </div>

        )}

        {result && !loading && !error && items.length >= 2 && (

          <section className="ncmp-table-section">

            <ComparisonInsights result={result} />

            <span className="ncmp-kicker">
              SIDE BY SIDE
            </span>

            <h2>Product comparison</h2>

            <div className="ncmp-scroll">

              <table className="ncmp-table">

                <thead>

                  <tr>

                    <th>Product</th>

                    {result.products.map(product => (

                      <th key={product.id}>

                        <div className="ncmp-photo">

                          <FiShoppingBag />

                          {product.image && (

                            <img
                              src={product.image}
                              alt={product.name}
                              onError={event => {
                                event.currentTarget.style.display = "none";
                              }}
                            />

                          )}

                        </div>

                        <Link
                          to={`/products/${encodeURIComponent(product.slug)}`}
                        >
                          {product.name}
                        </Link>

                        {result.highlights?.lowest_price_ids?.includes(
                          product.id
                        ) && (

                          <small className="ncmp-badge">
                            Lowest Price
                          </small>

                        )}

                      </th>

                    ))}

                  </tr>

                </thead>

                <tbody>

                  {[
                    ["Personal Match", product =>
                      <MatchScore evaluation={product.evaluation} />],

                    ["Recommended Size", product =>
                      product.recommended_size
                        ? String(product.recommended_size)
                        : "Not determined"],

                    ["Size Availability", product =>
                      product.matching_size_in_stock === true
                        ? "Available"
                        : product.matching_size_in_stock === false
                          ? "Unavailable"
                          : "Not assessed"],

                    ["Size Guidance", product =>
                      product.size_notice || product.fit_note],

                    ["Color Palette", product =>
                      <ColorSwatches product={product} />],

                    ["Price", product =>
                      `Rs. ${Number(product.final_price).toLocaleString("en-PK")}`],

                    ["Lowest Variant Price", product =>
                      product.minimum_price != null
                        ? `Rs. ${Number(product.minimum_price).toLocaleString("en-PK")}`
                        : null],

                    ["Highest Variant Price", product =>
                      product.maximum_price != null
                        ? `Rs. ${Number(product.maximum_price).toLocaleString("en-PK")}`
                        : null],

                    ["Discount", product =>
                      `${product.pricing?.discount_percentage || 0}%`],

                    ["Collection", product => product.gender],

                    ["Fabric", product => product.fabric],

                    ["Fit", product => product.fit],

                    ["Season", product =>
                      product.season?.replaceAll("_", " ")],

                    ["Clothing Style", product =>
                      product.clothing_type],

                    ["Available Sizes", product =>
                      product.available_sizes?.join(", ")],

                    ["Available Colors", product =>
                      product.available_colors?.join(", ")],

                    ["Available Stock", product =>
                      `${product.available_stock} units`],

                    ["Breathability", product =>
                      product.fabric_information?.breathability],

                    ["Warmth", product =>
                      product.fabric_information?.warmth],

                    ["Texture", product =>
                      product.fabric_information?.texture],

                    ["Rating", product =>
                      product.average_rating != null
                        ? `${product.average_rating} / 5`
                        : "No reviews"],

                    ["Reviews", product =>
                      String(product.review_count ?? 0)],

                    ["Why It Matches", product =>
                      Array.isArray(product.evaluation?.strengths)
                        ? product.evaluation.strengths.join(" / ")
                        : null],

                    ["Things to Consider", product =>
                      Array.isArray(product.evaluation?.considerations)
                        ? product.evaluation.considerations.join(" / ")
                        : null],

                    ["Care Instructions", product =>
                      product.care_instructions],

                  ].map(([label, getter]) => (

                    <tr key={label}>

                      <th>{label}</th>

                      {result.products.map(product => (

                        <td key={product.id}>
                          {getter(product) || "—"}
                        </td>

                      ))}

                    </tr>

                  ))}

                  <tr>

                    <th>View Product</th>

                    {result.products.map(product => (

                      <td key={product.id}>

                        <Link
                          className="ncmp-view"
                          to={`/products/${encodeURIComponent(product.slug)}`}
                        >
                          View Details
                          <FiArrowRight />
                        </Link>

                      </td>

                    ))}

                  </tr>

                </tbody>

              </table>

            </div>

            {result.demo_size_notice && (
              <p className="ncmp-disclaimer">
                {result.demo_size_notice}
              </p>
            )}

          </section>

        )}

      </div>

    </main>
  );
}
