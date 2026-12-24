import React, { useEffect, useState } from "react";

import {
  Link,
  useSearchParams,
} from "react-router-dom";

import {
  FiArrowRight,
  FiCheck,
  FiCheckCircle,
  FiUser,
  FiShield,
  FiSliders,
  FiShoppingBag,
  FiRefreshCw,
  FiInfo,
  FiTarget,
} from "react-icons/fi";

import apiClient from "../api/client";
import "../styles/size-finder.css";

const measurements = [
  {
    key: "height",
    label: "Height",
    guide: "Stand straight without shoes. Measure from the floor to the top of your head.",
    y: 30,
  },
  {
    key: "chest",
    label: "Chest / Bust",
    guide: "Wrap the measuring tape around the fullest part of your chest. Keep it level and relaxed.",
    y: 119,
  },
  {
    key: "waist",
    label: "Waist",
    guide: "Measure around your natural waistline without tightening the tape.",
    y: 172,
  },
  {
    key: "hips",
    label: "Hips",
    guide: "Stand with your feet together and measure around the fullest part of your hips.",
    y: 210,
  },
  {
    key: "shoulder",
    label: "Shoulders",
    guide: "Measure across your upper back from one shoulder tip to the other.",
    y: 82,
  },
];

const initial = {
  height: "",
  chest: "",
  waist: "",
  hips: "",
  shoulder: "",
};

function BodyGuide({ active, onSelect }) {
  const current = measurements.find(
    item => item.key === active
  ) || measurements[1];

  return (
    <div className="nsf-body-guide">

      <div className="nsf-kicker">
        HOW TO MEASURE
      </div>

      <h3>Measurement guide</h3>

      <svg
        viewBox="0 0 300 405"
        className="nsf-body"
        role="img"
        aria-label="Illustration showing body measurement positions"
      >

        <ellipse
          cx="146"
          cy="386"
          rx="67"
          ry="8"
          fill="#dce5dc"
        />

        <circle
          cx="145"
          cy="37"
          r="24"
          fill="#d6ded4"
          stroke="#527363"
          strokeWidth="1.5"
        />

        <path
          d="M132 59 L132 69
          L95 81 Q80 86 77 112
          L57 195 Q54 207 65 213
          Q75 218 81 203
          L104 133 L111 164
          Q104 184 104 214
          L110 293 L113 365
          Q109 380 127 380
          L139 380 L146 246
          L153 380 L166 380
          Q183 380 179 365
          L181 293 L187 214
          Q187 184 179 164
          L186 133 L209 203
          Q215 218 225 213
          Q236 207 233 195
          L213 112 Q210 86 195 81
          L158 69 L158 59 Z"
          fill="#d6ded4"
          stroke="#527363"
          strokeWidth="1.5"
          strokeLinejoin="round"
        />

        <line
          x1="34" y1="13"
          x2="34" y2="380"
          stroke={active === "height" ? "#ad823c" : "#9bad9e"}
          strokeWidth={active === "height" ? 3 : 1.5}
          strokeDasharray="5 4"
        />

        <path
          d="M27 13 H41 M27 380 H41"
          stroke="#527363"
          strokeWidth="2"
        />

        {measurements.filter(
          item => item.key !== "height"
        ).map(item => (
          <g key={item.key}>

            <line
              x1={item.key === "shoulder" ? 95 : 103}
              y1={item.y}
              x2={item.key === "shoulder" ? 195 : 187}
              y2={item.y}
              stroke={active === item.key ? "#b08038" : "#81988a"}
              strokeWidth={active === item.key ? 4 : 1.5}
              strokeDasharray={active === item.key ? "0" : "5 3"}
            />

            <line
              x1="192"
              y1={item.y}
              x2="246"
              y2={item.y}
              stroke="#9aaa9b"
              strokeDasharray="3 3"
            />

            <circle
              cx="250"
              cy={item.y}
              r={active === item.key ? 7 : 4}
              fill={active === item.key ? "#b08038" : "#285440"}
            />

          </g>
        ))}

      </svg>

      <div className="nsf-guide-tabs">
        {measurements.map(item => (
          <button
            key={item.key}
            type="button"
            className={active === item.key ? "selected" : ""}
            onClick={() => onSelect(item.key)}
          >
            {item.label}
          </button>
        ))}
      </div>

      <div className="nsf-instruction">
        <FiInfo />
        <div>
          <strong>{current.label}</strong>
          <p>{current.guide}</p>
        </div>
      </div>

    </div>
  );
}

export default function SizeFinderPage() {

  const [params] = useSearchParams();

  const requestedProduct = params.get("product") || "";

  const [products, setProducts] = useState([]);
  const [slug, setSlug] = useState(requestedProduct);
  const [gender, setGender] = useState("");
  const [unit, setUnit] = useState("cm");
  const [values, setValues] = useState(initial);
  const [fit, setFit] = useState("");
  const [color, setColor] = useState("");
  const [useProfile, setUseProfile] = useState(false);
  const [active, setActive] = useState("chest");
  const [chart, setChart] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const [chartError, setChartError] = useState("");

  useEffect(() => {
    let alive = true;

    async function loadProducts() {
      setLoading(true);
      setError("");

      try {
        const response = await apiClient.get(
          "/size-finder/products/"
        );

        const data = response.data?.data ?? response.data;

        if (!Array.isArray(data?.products)) {
          throw new Error("Invalid catalog response");
        }

        if (alive) {
          setProducts(data.products);

          if (requestedProduct) {
            const found = data.products.some(
              item => item.slug === requestedProduct
            );

            setSlug(found ? requestedProduct : "");
            if (!found) setError("This product is unavailable.");
          }
        }
      } catch {
        if (alive) {
          setError("Unable to load clothing products. Check your login and backend connection.");
        }
      } finally {
        if (alive) setLoading(false);
      }
    }

    loadProducts();

    return () => {
      alive = false;
    };
  }, [requestedProduct]);

  useEffect(() => {
    let alive = true;

    setChart(null);
    setChartError("");
    setResult(null);
    setColor("");

    if (!slug) return;

    apiClient.get(
      `/size-finder/chart/${encodeURIComponent(slug)}/`
    ).then(response => {
      if (alive) {
        setChart(response.data?.data ?? response.data);
      }
    }).catch(() => {
      if (alive) setChartError("Unable to load the product size chart.");
    });

    return () => {
      alive = false;
    };
  }, [slug]);

  const selected = products.find(
    product => product.slug === slug
  );

  const visibleProducts = products.filter(
    product => !gender ||
      product.gender === gender ||
      product.gender === "UNISEX"
  );

  const colors = [...new Set(
    Object.values(chart?.inventory || {})
      .flatMap(item => item.variants || [])
      .map(item => item.color)
      .filter(Boolean)
  )];

  const recommendation = result?.recommendation;

  const requiredFields = [...new Set(
    (chart?.size_chart || []).flatMap(
      row => Object.keys(row.measurements || {})
    )
  )];

  function changeUnit(next) {
    if (next === unit) return;

    const factor = next === "in" ? 1 / 2.54 : 2.54;

    const converted = {};

    for (const [key, value] of Object.entries(values)) {
      converted[key] = value === ""
        ? ""
        : String(Number((Number(value) * factor).toFixed(2)));
    }

    setValues(converted);
    setUnit(next);
    setResult(null);
  }

  function showMeasurement(value) {
    const number = Number(value);

    return unit === "in"
      ? Number((number / 2.54).toFixed(2))
      : number;
  }

  async function findSize(event) {
    event.preventDefault();

    if (working || !slug) return;

    setWorking(true);
    setError("");
    setResult(null);

    try {

      const manual = Object.fromEntries(
        Object.entries(values).filter(
          ([, value]) => value !== ""
        )
      );

      const response = await apiClient.post(
        "/size-finder/recommend/",
        {
          product_slug: slug,
          measurements: manual,
          unit,
          use_profile: useProfile,
          preferred_fit: fit,
          color,
        },
        { timeout: 30000 }
      );

      const data = response.data?.data ?? response.data;

      if (!data?.recommendation) {
        throw new Error("Invalid recommendation response");
      }

      setResult(data);

      requestAnimationFrame(() => {
        document.getElementById("nsf-result")?.scrollIntoView({
          behavior: "smooth",
          block: "center",
        });
      });

    } catch (err) {
      const data = err.response?.data;

      setError(
        data?.error?.message ||
        (typeof data?.detail === "string" ? data.detail : "") ||
        "Unable to calculate your size. Check your measurements."
      );
    } finally {
      setWorking(false);
    }
  }

  return (
    <main className="nsf-page">

      <div className="nsf-container">

        <div className="nsf-breadcrumb">
          <Link to="/fashion-studio">Fashion Studio</Link>
          <span>/</span>
          Smart Size Finder
        </div>

        <header className="nsf-hero">

          <div className="nsf-hero-text">

            <span>NEXAMART / PERSONAL FIT STUDIO</span>

            <h1>
              Find your
              <br />
              <em>perfect fit.</em>
            </h1>

            <p>
              Explore product-specific sizing with your
              measurements and live inventory.
            </p>

            <div className="nsf-hero-features">
              <span><FiTarget /> Personal sizing</span>
              <span><FiCheckCircle /> Live availability</span>
              <span><FiShield /> Private profile</span>
            </div>

          </div>

          <div className="nsf-hero-img">
            <img
              src="/fashion/collections/men.png"
              alt="NexaMart menswear collection"
            />
          </div>

        </header>

        <form onSubmit={findSize}>

          <fieldset
            className="nsf-fieldset"
            disabled={working}
          >

            <section className="nsf-panel">

              <span className="nsf-kicker">
                STEP 01 / YOUR SELECTION
              </span>

              <h2>Choose a product</h2>

              <div className="nsf-options">

                {[
                  ["", "All"],
                  ["MEN", "Men"],
                  ["WOMEN", "Women"],
                  ["KIDS", "Kids"],
                  ["UNISEX", "Unisex"],
                ].map(([value, name]) => (
                  <button
                    key={name}
                    type="button"
                    className={gender === value ? "selected" : ""}
                    onClick={() => {
                      setGender(value);
                      setSlug("");
                      setResult(null);
                    }}
                  >
                    {name}
                  </button>
                ))}

              </div>

              {loading && <p>Loading your collection...</p>}

              {!loading && !visibleProducts.length && (
                <p>No clothing products available.</p>
              )}

              <div className="nsf-products">

                {visibleProducts.map(product => (

                  <button
                    type="button"
                    key={product.id}
                    aria-pressed={slug === product.slug}
                    className={
                      "nsf-product " +
                      (slug === product.slug ? "selected" : "")
                    }
                    onClick={() => {
                      setSlug(product.slug);
                      setError("");
                    }}
                  >

                    <div className="nsf-product-photo">

                      {product.image ? (
                        <img
                          src={product.image}
                          alt={product.name}
                          loading="lazy"
                          onError={event => {
                            event.currentTarget.style.display = "none";
                          }}
                        />
                      ) : (
                        <FiShoppingBag />
                      )}

                      {slug === product.slug && (
                        <span><FiCheck /></span>
                      )}

                    </div>

                    <div className="nsf-product-info">
                      <small>{product.gender}</small>
                      <strong>{product.name}</strong>

                      <span>
                        Rs. {Number(product.price).toLocaleString("en-PK")}
                      </span>

                      <small>
                        {product.demo_mode
                          ? "Demo size chart"
                          : product.size_finder_available
                            ? "Size chart available"
                            : "Chart unavailable"}
                      </small>
                    </div>

                  </button>

                ))}

              </div>

              {selected && (
                <div className="nsf-selection">
                  <FiCheckCircle />
                  {selected.name}
                  <span>{selected.fabric} / {selected.fit}</span>
                </div>
              )}

              {chart?.demo_mode && (
                <div className="nsf-warning">
                  Demo sizing chart. Measurements are illustrative
                  and should be confirmed before purchase.
                </div>
              )}

              {chart && !chart.chart_available && (
                <div className="nsf-warning">
                  A usable size chart is currently unavailable
                  for this product.
                </div>
              )}

              {chartError && (
                <div className="nsf-warning">{chartError}</div>
              )}

            </section>

            <div className="nsf-layout">

              <section className="nsf-panel">

                <span className="nsf-kicker">
                  STEP 02 / PERSONAL MEASUREMENTS
                </span>

                <h2>Your measurements</h2>

                <label className="nsf-profile">

                  <FiUser />

                  <div>
                    <strong>Use my Fashion Profile</strong>
                    <p>
                      Use saved measurements when personalization
                      is enabled. Manual entries take priority.
                    </p>
                  </div>

                  <input
                    type="checkbox"
                    checked={useProfile}
                    onChange={event => {
                      setUseProfile(event.target.checked);
                      setResult(null);
                    }}
                  />

                </label>

                <Link to="/fashion-profile" className="nsf-link">
                  Manage Fashion Profile <FiArrowRight />
                </Link>

                <div className="nsf-unit">

                  <strong>Measurement unit</strong>

                  <div className="nsf-options">
                    {["cm", "in"].map(item => (
                      <button
                        type="button"
                        key={item}
                        onClick={() => changeUnit(item)}
                        className={unit === item ? "selected" : ""}
                      >
                        {item === "cm" ? "CM" : "Inches"}
                      </button>
                    ))}
                  </div>

                </div>

                <div className="nsf-input-grid">

                  {measurements.map(item => (

                    <label key={item.key}>

                      {item.label}

                      {requiredFields.includes(item.key) && (
                        <small> Chart measurement</small>
                      )}

                      <div className="nsf-input">

                        <input
                          type="number"
                          min="0.01"
                          step="0.01"
                          placeholder="Enter value"
                          value={values[item.key]}
                          onFocus={() => setActive(item.key)}
                          onChange={event => {
                            setValues({
                              ...values,
                              [item.key]: event.target.value,
                            });
                            setResult(null);
                          }}
                        />

                        <span>{unit}</span>

                      </div>

                    </label>

                  ))}

                </div>

                <h4>Preferred fit</h4>

                <div className="nsf-options">
                  {[
                    "SLIM",
                    "REGULAR",
                    "RELAXED",
                    "OVERSIZED",
                  ].map(item => (
                    <button
                      type="button"
                      key={item}
                      className={fit === item ? "selected" : ""}
                      onClick={() => {
                        setFit(fit === item ? "" : item);
                        setResult(null);
                      }}
                    >
                      {item}
                    </button>
                  ))}
                </div>

                {colors.length > 0 && (
                  <>
                    <h4>Garment color</h4>

                    <div className="nsf-options">

                      {["", ...colors].map(item => (
                        <button
                          key={item || "all"}
                          type="button"
                          className={color === item ? "selected" : ""}
                          onClick={() => {
                            setColor(item);
                            setResult(null);
                          }}
                        >
                          {item || "All colors"}
                        </button>
                      ))}

                    </div>
                  </>
                )}

                <button
                  className="nsf-submit"
                  type="submit"
                  disabled={
                    !slug ||
                    !chart?.chart_available ||
                    working
                  }
                >
                  {working ? <FiRefreshCw /> : <FiSliders />}

                  {working ? "Finding your fit..." : "Find My Size"}

                  <FiArrowRight />
                </button>

                {!slug && (
                  <p className="nsf-muted">
                    Select a product to begin.
                  </p>
                )}

                {error && (
                  <div className="nsf-warning" role="alert">
                    {error}
                  </div>
                )}

              </section>

              <aside className="nsf-panel nsf-guide-panel">
                <BodyGuide active={active} onSelect={setActive} />
              </aside>

            </div>

          </fieldset>

        </form>

        {result && (

          <section className="nsf-result" id="nsf-result">

            <div className="nsf-result-copy">

              <span>YOUR PERSONAL FIT RESULT</span>

              <h2>
                {recommendation.recommended_size
                  ? "Your suggested size"
                  : "Let's refine your measurements"}
              </h2>

              <p>{recommendation.message}</p>

              {recommendation.required_measurements?.length > 0 && (
                <p>
                  Required: {recommendation.required_measurements.join(", ")}
                </p>
              )}

              {recommendation.alternative_sizes?.length > 0 && (
                <p>
                  Other matching sizes:{" "}
                  {recommendation.alternative_sizes.join(", ")}
                </p>
              )}

              {result.fit_note && <p>{result.fit_note}</p>}

              {result.recommended_inventory && (
                <div className="nsf-stock">

                  <FiCheckCircle />

                  {result.availability === "in_stock"
                    ? `${result.recommended_inventory.stock} units available`
                    : "Currently out of stock"}

                </div>
              )}

              {result.availability === "variant_unavailable" && (
                <p>This size is unavailable in the selected color.</p>
              )}

              {result.demo_mode && (
                <p className="nsf-demo-result">
                  Demo recommendation using illustrative measurements.
                </p>
              )}

              <Link
                to={`/products/${encodeURIComponent(result.product.slug)}`}
                className="nsf-view"
              >
                View Product <FiArrowRight />
              </Link>

            </div>

            {recommendation.recommended_size && (
              <div className="nsf-size-circle">
                <small>SIZE</small>
                <strong>{recommendation.recommended_size}</strong>
                <span>{result.product.fit}</span>
              </div>
            )}

          </section>

        )}

        {chart?.size_chart?.length > 0 && (

          <section className="nsf-panel">

            <span className="nsf-kicker">
              PRODUCT SIZE GUIDE
            </span>

            <h2>Compare your measurements</h2>

            <p className="nsf-muted">
              {chart.demo_mode
                ? "Illustrative demo chart"
                : "Verified product chart"}
              {" "} / {unit === "cm" ? "Centimeters" : "Inches"}
            </p>

            <div className="nsf-table-wrap">

              <table className="nsf-table">

                <thead>
                  <tr>
                    <th>Size</th>

                    {requiredFields.map(field => (
                      <th key={field}>{field}</th>
                    ))}

                    <th>Stock</th>
                    <th>Availability</th>
                  </tr>
                </thead>

                <tbody>

                  {chart.size_chart.map(row => {

                    const stock = color
                      ? (
                        chart.inventory?.[row.size]?.variants || []
                      ).filter(
                        item => item.color === color
                      ).reduce(
                        (total, item) => total + item.stock, 0
                      )
                      : row.stock;

                    return (
                      <tr
                        key={row.size}
                        className={
                          recommendation?.recommended_size === row.size
                            ? "nsf-recommended"
                            : ""
                        }
                      >

                        <td><strong>{row.size}</strong></td>

                        {requiredFields.map(field => {
                          const range = row.measurements[field];

                          return (
                            <td key={field}>
                              {range
                                ? `${showMeasurement(range.min)} - ${showMeasurement(range.max)}`
                                : "—"}
                            </td>
                          );
                        })}

                        <td>{stock}</td>

                        <td>
                          <span className={
                            stock > 0 ? "nsf-available" : "nsf-sold"
                          }>
                            {stock > 0 ? "In stock" : "Unavailable"}
                          </span>
                        </td>

                      </tr>
                    );
                  })}

                </tbody>

              </table>

            </div>

          </section>

        )}

      </div>

    </main>
  );
}
