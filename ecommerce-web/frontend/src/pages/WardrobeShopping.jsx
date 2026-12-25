import WardrobeQuickCart from "./WardrobeQuickCart";

import React, {
  useEffect,
  useRef,
  useState
} from "react";

import { Link } from "react-router-dom";

import {
  FiShoppingBag,
  FiArrowRight,
  FiCheckCircle,
  FiRefreshCw,
  FiStar,
  FiCloud,
  FiAlertCircle,
  FiImage,
  FiUser,
  FiSliders,
  FiLayers
} from "react-icons/fi";

import api from "../api/client";
import { resolveMediaUrl } from "../utils/media";

import "./WardrobeShopping.css";

const ROOT = "/digital-wardrobe/shopping/";

function unpack(response) {
  return response.data?.data ?? response.data;
}

function title(value) {
  return String(value || "")
    .replaceAll("_"," ")
    .replace(/\b\w/g,c => c.toUpperCase());
}

function money(value) {
  const number = Number(value);

  return Number.isFinite(number)
    ? "Rs. " + number.toLocaleString("en-PK",{
        maximumFractionDigits:2
      })
    : "Price unavailable";
}

function ShoppingCard({ product }) {
  const [failed,setFailed] = useState(false);

  const score = Number(product.match_score);

  const sizes = Array.isArray(product.available_sizes)
    ? product.available_sizes : [];

  const reasons = Array.isArray(product.reasons)
    ? product.reasons : [];

  const considerations =
    Array.isArray(product.considerations)
      ? product.considerations : [];

  return (
    <article className="wsc-card">

      <div className="wsc-image">

        {product.image && !failed ? (
          <img
            loading="lazy"
            src={resolveMediaUrl(product.image)}
            alt={product.name}
            onError={() => setFailed(true)}
          />
        ) : (
          <div className="wsc-placeholder">
            <FiImage />
            <span>Image unavailable</span>
          </div>
        )}

        {product.match_score != null &&
          Number.isFinite(score) && (
          <span className="wsc-badge">
            <FiStar /> {score.toFixed(1)}% match
          </span>
        )}

      </div>

      <div className="wsc-content">

        <div className="wsc-meta">
          <span>{title(product.gender)}</span>

          <span className="wsc-stock">
            <FiCheckCircle />
            {product.available_stock} available
          </span>
        </div>

        <h4>{product.name}</h4>

        <strong className="wsc-price">
          {money(product.price)}
        </strong>

        {product.recommended_color && (
          <div className="wsc-color">

            <i style={{
              backgroundColor:
                product.recommended_color_hex || "#ddd"
            }} />

            {product.recommended_color}

          </div>
        )}

        {product.fabric && (
          <p className="wsc-fabric">
            {product.fabric}
            {product.season
              ? ` / ${title(product.season)}`
              : ""}
          </p>
        )}

        {sizes.length > 0 && (
          <div className="wsc-sizes">

            {sizes.map(size => (
              <span key={size}>{size}</span>
            ))}

          </div>
        )}

        <details className="wsc-reasons">

          <summary>Why this recommendation?</summary>

          {reasons.map((reason,index) => (
            <p key={index}>
              <FiCheckCircle /> {reason}
            </p>
          ))}

          {considerations.map((reason,index) => (
            <p className="wsc-consideration" key={index}>
              <FiAlertCircle /> {reason}
            </p>
          ))}

          {product.color_score != null && (
            <p>
              Color compatibility {product.color_score}%
            </p>
          )}

          {product.weather_score != null && (
            <p>
              Weather suitability {product.weather_score}%
            </p>
          )}

        </details>

        <WardrobeQuickCart
          recommendation={product}
        />

        <Link
          to={`/products/${encodeURIComponent(product.slug)}`}
          className="wsc-shop">

          View product details

          <FiArrowRight />

        </Link>

      </div>

    </article>
  );
}

export default function WardrobeShopping({
  refresh,
  revision,
  message
}) {
  const [config,setConfig] = useState(null);
  const [clothes,setClothes] = useState([]);
  const [gender,setGender] = useState("");
  const [category,setCategory] = useState("");
  const [budget,setBudget] = useState("");
  const [size,setSize] = useState("");
  const [city,setCity] = useState("Sahiwal");
  const [mode,setMode] = useState("none");
  const [temperature,setTemperature] = useState("25");
  const [profile,setProfile] = useState(false);
  const [itemId,setItemId] = useState("");
  const [limit,setLimit] = useState(5);
  const [result,setResult] = useState(null);
  const [loading,setLoading] = useState(false);
  const [error,setError] = useState("");
  const [setupError,setSetupError] = useState("");
  const [retry,setRetry] = useState(0);

  const resultsRef = useRef(null);
  const requestRef = useRef(null);

  useEffect(() => {
    const controller = new AbortController();

    requestRef.current?.abort();

    setLoading(false);
    setResult(null);
    setError("");
    setSetupError("");

    async function initialize() {
      try {
        const response = await api.get(
          ROOT+"config/",
          {
            signal:controller.signal,
            timeout:20000
          }
        );

        if (controller.signal.aborted) return;

        const data = unpack(response);

        if (
          !Array.isArray(data.categories) ||
          !Array.isArray(data.collections) ||
          !Array.isArray(data.cities)
        ) {
          throw new Error("Invalid shopping configuration.");
        }

        setConfig(data);

        setCity(old => data.cities.includes(old)
          ? old : data.cities[0] || ""
        );

        let page = 1;
        let more = true;
        let rows = [];

        while (more && !controller.signal.aborted) {
          const response = await api.get(
            "/digital-wardrobe/items/",
            {
              params:{
                page,
                page_size:100,
                available:true,
                archived:false
              },
              signal:controller.signal,
              timeout:20000
            }
          );

          const body = unpack(response);

          const batch = Array.isArray(body)
            ? body : body.results || [];

          rows = rows.concat(batch);

          more = Boolean(body.next);

          if (more && batch.length === 0) {
            throw new Error("Invalid wardrobe pagination.");
          }

          page++;
        }

        if (!controller.signal.aborted) {
          setClothes(rows);

          setItemId(old =>
            rows.some(item => String(item.id) === old)
              ? old : ""
          );
        }

      } catch(err) {
        if (!controller.signal.aborted) {
          setSetupError(
            err.response?.status === 404
              ? "Shopping API not found. Restart the Django backend."
              : message(err)
          );
        }
      }
    }

    initialize();

    return () => {
      controller.abort();
      requestRef.current?.abort();
    };

  },[refresh,revision,retry,message]);

  async function recommend(event) {
    event.preventDefault();

    if (loading || !config) return;

    const payload = {
      limit:Number(limit),
      use_profile:profile
    };

    if (gender) payload.gender = gender;
    if (category) payload.category = category;
    if (itemId) payload.item_id = Number(itemId);

    if (budget !== "") {
      payload.budget = budget;
    }

    if (category && size.trim()) {
      payload.size = size.trim();
    }

    if (mode === "live") {
      payload.city = city;
    }

    if (mode === "manual") {
      payload.temperature = Number(temperature);
    }

    requestRef.current?.abort();

    const controller = new AbortController();
    requestRef.current = controller;

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const response = await api.post(
        ROOT+"recommend/",
        payload,
        {
          signal:controller.signal,
          timeout:60000
        }
      );

      if (controller.signal.aborted) return;

      const data = unpack(response);

      if (
        !data?.recommendations ||
        typeof data.recommendations !== "object"
      ) {
        throw new Error("Invalid shopping response.");
      }

      setResult(data);

      requestAnimationFrame(() => {
        resultsRef.current?.scrollIntoView({
          behavior:"smooth",
          block:"start"
        });
      });

    } catch(err) {
      if (!controller.signal.aborted) {
        setError(
          err.response?.status === 429
            ? "Please wait a minute before trying again."
            : message(err)
        );
      }
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false);
      }
    }
  }

  const groups = Object.entries(
    result?.recommendations || {}
  ).filter(([,items]) => (
    Array.isArray(items) && items.length > 0
  ));

  const unavailable = Array.isArray(
    result?.temporarily_unavailable
  ) ? result.temporarily_unavailable : [];

  return (
    <section className="wsc-section" id="wardrobe-shopping">

      <div className="wsc-hero">

        <span>
          <FiShoppingBag />
          NEXAMART / SMART SHOPPING
        </span>

        <h2>Complete your wardrobe</h2>

        <p>
          Discover pieces that complement what you own
          and fit your personal style.
        </p>

      </div>

      <div className="wsc-body">

        {setupError && (
          <div className="dw-error" role="alert">
            {setupError}

            <button
              type="button"
              onClick={() => setRetry(n => n+1)}>
              <FiRefreshCw /> Retry
            </button>
          </div>
        )}

        {!config && !setupError && (
          <p>Loading shopping preferences...</p>
        )}

        {config && (
          <form onSubmit={recommend} className="wsc-form">

            <fieldset disabled={loading}>

              <div className="wsc-heading">
                <FiSliders />
                <h3>Shopping preferences</h3>
              </div>

              <div className="wsc-fields">

                <label>
                  Collection

                  <select value={gender}
                    onChange={e => setGender(e.target.value)}>

                    <option value="">Automatic / Adults</option>

                    {config.collections.map(item => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}

                  </select>
                </label>

                <label>
                  Shopping category

                  <select value={category}
                    onChange={e => {
                      setCategory(e.target.value);
                      setSize("");
                    }}>

                    <option value="">
                      Detect missing items
                    </option>

                    {config.categories.map(item => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}

                  </select>
                </label>

                <label>
                  Match with my clothes

                  <select value={itemId}
                    onChange={e => setItemId(e.target.value)}>

                    <option value="">My available wardrobe</option>

                    {clothes.map(item => (
                      <option key={item.id} value={item.id}>
                        {item.name}
                      </option>
                    ))}

                  </select>
                </label>

                <label>
                  Maximum per product (PKR)

                  <input
                    type="number"
                    min="0.01"
                    step="0.01"
                    placeholder="e.g. 5000"
                    value={budget}
                    onChange={e => setBudget(e.target.value)}
                  />
                </label>

                {category && (
                  <label>
                    Preferred size

                    <input
                      maxLength={30}
                      placeholder="M, XL or 42"
                      value={size}
                      onChange={e => setSize(e.target.value)}
                    />
                  </label>
                )}

                <label>
                  Weather preference

                  <select value={mode}
                    onChange={e => setMode(e.target.value)}>

                    <option value="none">Any weather</option>
                    <option value="live">Live weather</option>
                    <option value="manual">Manual temperature</option>

                  </select>
                </label>

                {mode === "live" && (
                  <label>
                    Your city

                    <select value={city}
                      required
                      onChange={e => setCity(e.target.value)}>

                      {config.cities.map(value => (
                        <option key={value} value={value}>
                          {value}
                        </option>
                      ))}

                    </select>
                  </label>
                )}

                {mode === "manual" && (
                  <label>
                    Temperature (&deg;C)

                    <input
                      type="number"
                      required
                      min="-50"
                      max="60"
                      step="0.1"
                      value={temperature}
                      onChange={e => setTemperature(e.target.value)}
                    />
                  </label>
                )}

                <label>
                  Products per category

                  <select value={limit}
                    onChange={e => setLimit(Number(e.target.value))}>

                    {[3,5,8,10].map(n => (
                      <option key={n} value={n}>
                        {n} products
                      </option>
                    ))}

                  </select>
                </label>

              </div>

              <div className="wsc-controls">

                <label className="wsc-profile">
                  <input
                    type="checkbox"
                    checked={profile}
                    onChange={e => setProfile(e.target.checked)}
                  />

                  <FiUser />
                  Use my saved Fashion Profile
                </label>

                <button type="submit" className="wsc-primary">

                  {loading ? (
                    <>
                      <FiRefreshCw className="ws-spin" />
                      Finding matches...
                    </>
                  ) : (
                    <>
                      <FiShoppingBag />
                      Find matching products
                    </>
                  )}

                </button>

              </div>

            </fieldset>

          </form>
        )}

        {error && (
          <p role="alert" className="dw-error">{error}</p>
        )}

        {result && (
          <div ref={resultsRef} className="wsc-results">

            <div className="wsc-summary">

              <div>
                <small>Matching products</small>
                <strong>{result.total_recommendations}</strong>
              </div>

              <div>
                <small>Product categories</small>
                <strong>{groups.length}</strong>
              </div>

              <div>
                <small>Personalization</small>
                <strong>
                  {result.profile_used ? "Active" : "Standard"}
                </strong>
              </div>

            </div>

            {result.weather?.temperature != null && (
              <div className="wsc-weather">

                <FiCloud />

                <strong>
                  {result.weather.city || "Manual weather"}
                  {" / "}
                  {result.weather.temperature}&deg;C
                </strong>

                {result.weather.condition && (
                  <span>{result.weather.condition}</span>
                )}

                {result.weather.mode === "live" && (
                  <a href="https://open-meteo.com/"
                    target="_blank"
                    rel="noreferrer">
                    Weather by Open-Meteo
                  </a>
                )}

              </div>
            )}

            {unavailable.length > 0 && (
              <div className="wsc-warning">

                <FiAlertCircle />

                <p>
                  You already own these categories:
                  {" "}
                  {unavailable.map(title).join(", ")}.
                  Check their laundry status before buying.
                </p>

              </div>
            )}

            {groups.length === 0 && (
              <div className="wsc-empty">

                <FiLayers />

                <h3>
                  {result.message || "No matching items found."}
                </h3>

                <p>
                  Choose a specific category or adjust
                  your budget and size preferences.
                </p>

              </div>
            )}

            {groups.map(([role,products]) => (
              <div className="wsc-group" key={role}>

                <div className="wsc-group-title">

                  <h3>{title(role)}</h3>

                  <span>{products.length} matches</span>

                </div>

                <div className="wsc-grid">

                  {products.map(product => (
                    <ShoppingCard
                      key={product.id}
                      product={product}
                    />
                  ))}

                </div>

              </div>
            ))}

            <p className="wsc-caption">
              {result.notice ||
                "Matching scores are styling estimates."}
            </p>

          </div>
        )}

      </div>

    </section>
  );
}
