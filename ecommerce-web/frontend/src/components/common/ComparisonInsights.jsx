
import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  FiAward,
  FiSliders,
  FiRefreshCw,
  FiCheckCircle,
  FiCloud,
  FiArrowRight,
} from "react-icons/fi";

import apiClient from "../../api/client";
import "../../styles/comparison-insights.css";

const fields = [
  ["height", "Height"],
  ["chest", "Chest"],
  ["waist", "Waist"],
  ["hips", "Hips"],
  ["shoulder", "Shoulder"],
];

function initialForm(applied = {}) {
  return {
    use_profile: Boolean(applied.use_profile),
    city: applied.city || "",
    temperature: applied.temperature ?? "",
    minimum_budget: applied.minimum_budget ?? "",
    maximum_budget: applied.maximum_budget ?? "",
    unit: applied.unit || "cm",
    ...Object.fromEntries(
      fields.map(([key]) => [
        key,
        applied.measurements?.[key] ?? "",
      ])
    ),
  };
}

function money(value) {
  if (value == null || !Number.isFinite(Number(value))) {
    return "Unavailable";
  }

  return `Rs. ${Number(value).toLocaleString("en-PK")}`;
}

function percent(value) {
  if (value == null || !Number.isFinite(Number(value))) {
    return null;
  }

  return Math.min(100, Math.max(0, Number(value)));
}

function readable(value) {
  if (typeof value === "string") return value;
  if (typeof value === "number") return String(value);

  return value?.message || value?.name || value?.label || "";
}

export function ComparisonPreferences({
  onApply,
  loading,
  applied,
}) {
  const [form, setForm] = useState(() => initialForm(applied));
  const [cities, setCities] = useState([]);
  const [warning, setWarning] = useState("");
  const [error, setError] = useState("");
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    apiClient.get("/product-comparison/config/", {
      signal: controller.signal,
      timeout: 12000,
    }).then(response => {
      const data = response.data?.data ?? response.data;
      const list = Array.isArray(data?.cities)
        ? data.cities
        : [];

      setCities(
        list.map(city =>
          typeof city === "string" ? city : city?.name
        ).filter(Boolean)
      );
    }).catch(() => {
      if (!controller.signal.aborted) {
        setWarning(
          "City list unavailable. You can enter temperature manually."
        );
      }
    });

    return () => controller.abort();
  }, []);

  function update(key, value) {
    setError("");
    setDirty(true);

    setForm(previous => {
      const next = { ...previous, [key]: value };

      if (key === "unit" && value !== previous.unit) {
        for (const [field] of fields) {
          if (previous[field] !== "") {
            const converted = value === "in"
              ? Number(previous[field]) / 2.54
              : Number(previous[field]) * 2.54;

            next[field] = Number(converted.toFixed(2));
          }
        }
      }

      return next;
    });
  }

  function apply(event) {
    event.preventDefault();

    if (loading) return;

    const payload = {
      use_profile: form.use_profile,
    };

    if (
      form.minimum_budget !== "" &&
      form.maximum_budget !== "" &&
      Number(form.minimum_budget) > Number(form.maximum_budget)
    ) {
      setError("Minimum budget cannot exceed maximum budget.");
      return;
    }

    for (const key of [
      "minimum_budget",
      "maximum_budget",
      "temperature",
    ]) {
      if (form[key] !== "") {
        payload[key] = Number(form[key]);
      }
    }

    if (form.city && form.temperature === "") {
      payload.city = form.city;
    }

    const measurements = {};

    for (const [key] of fields) {
      if (form[key] !== "") {
        measurements[key] = Number(form[key]);
      }
    }

    if (Object.keys(measurements).length) {
      payload.unit = form.unit;
      payload.measurements = measurements;
    }

    setError("");
    setDirty(false);
    onApply(payload);
  }

  function reset() {
    setForm(initialForm());
    setError("");
    setDirty(false);
    onApply({ use_profile: false });
  }

  return (
    <form className="ncp-settings" onSubmit={apply}>
      <div className="ncp-heading">
        <div>
          <span className="ncp-eyebrow">
            <FiSliders /> PERSONALIZE YOUR RESULTS
          </span>
          <h2>What matters to you?</h2>
          <p>Choose your preferences for a more relevant comparison.</p>
        </div>

        <button
          type="button"
          className="ncp-reset"
          onClick={reset}
          disabled={loading}
        >
          <FiRefreshCw /> Reset
        </button>
      </div>

      <fieldset disabled={loading}>
        <label className="ncp-profile">
          <input
            type="checkbox"
            checked={form.use_profile}
            onChange={e => update("use_profile", e.target.checked)}
          />

          <span>
            <strong>Use my Fashion Profile</strong>
            <small>
              Include my saved style and sizing preferences where available.
            </small>
          </span>
        </label>

        <div className="ncp-fields">
          <label>
            Minimum budget (PKR)
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder="2,000"
              value={form.minimum_budget}
              onChange={e => update("minimum_budget", e.target.value)}
            />
          </label>

          <label>
            Maximum budget (PKR)
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder="10,000"
              value={form.maximum_budget}
              onChange={e => update("maximum_budget", e.target.value)}
            />
          </label>

          <label>
            Your city
            <select
              value={form.city}
              disabled={form.temperature !== ""}
              onChange={e => update("city", e.target.value)}
            >
              <option value="">Select city</option>
              {cities.map(city => (
                <option key={city} value={city}>
                  {city}
                </option>
              ))}
            </select>
          </label>

          <label>
            Temperature (&deg;C)
            <input
              type="number"
              min="-50"
              max="60"
              step="0.1"
              placeholder="Optional"
              value={form.temperature}
              onChange={e => update("temperature", e.target.value)}
            />
          </label>
        </div>

        <p className="ncp-note">
          Manual temperature overrides city weather.
        </p>

        {warning && <p className="ncp-note">{warning}</p>}

        <details className="ncp-measure">
          <summary>Personal measurements (optional)</summary>

          <div className="ncp-fields">
            <label>
              Measurement unit
              <select
                value={form.unit}
                onChange={e => update("unit", e.target.value)}
              >
                <option value="cm">Centimeters</option>
                <option value="in">Inches</option>
              </select>
            </label>

            {fields.map(([key, label]) => (
              <label key={key}>
                {label} ({form.unit})
                <input
                  type="number"
                  min="0.01"
                  step="0.01"
                  placeholder="Optional"
                  value={form[key]}
                  onChange={e => update(key, e.target.value)}
                />
              </label>
            ))}
          </div>
        </details>

        {error && (
          <p className="ncp-validation" role="alert">{error}</p>
        )}

        <div className="ncp-actions">
          <button className="ncp-apply" type="submit">
            {loading ? "Comparing..." : "Apply Preferences"}
            <FiArrowRight />
          </button>

          <Link to="/fashion-profile">Manage Fashion Profile</Link>

          {dirty && <small>Changes have not been applied yet.</small>}
        </div>
      </fieldset>
    </form>
  );
}

export function MatchScore({ evaluation }) {
  const score = percent(evaluation?.match_score);
  const coverage = percent(evaluation?.coverage_percentage);

  if (score === null) {
    return <small>Not enough information</small>;
  }

  return (
    <div className="ncp-score">
      <div
        className="ncp-ring"
        style={{ "--match": `${score}%` }}
      >
        <strong>{Math.round(score)}%</strong>
      </div>

      {coverage !== null && (
        <small>{Math.round(coverage)}% criteria coverage</small>
      )}

      {evaluation?.eligible === false && (
        <small>Excluded from best match</small>
      )}
    </div>
  );
}

export function ColorSwatches({ product }) {
  const colors = Array.isArray(product.color_details)
    ? product.color_details
    : [];

  if (!colors.length) {
    return product.available_colors?.join(", ") || "Unavailable";
  }

  return (
    <div className="ncp-swatches">
      {colors.map((color, index) => (
        <span key={`${color.name}-${index}`}>
          <i
            style={{
              backgroundColor: /^#[0-9a-f]{6}$/i.test(color.hex || "")
                ? color.hex
                : "#deded8",
            }}
          />
          {color.name}
        </span>
      ))}
    </div>
  );
}

export function ComparisonInsights({ result }) {
  const products = result.products || [];
  const highlights = result.highlights || {};
  const statistics = result.statistics || {};
  const weather = result.weather;

  const best = products.find(
    product => String(product.id) === String(highlights.best_match_id)
  );

  const reasons = Array.isArray(highlights.best_match_reasons)
    ? highlights.best_match_reasons.map(readable).filter(Boolean)
    : [];

  return (
    <div className="ncp-insights">

      <div className="ncp-stats">
        <div>
          <small>PRODUCTS</small>
          <strong>{products.length}</strong>
        </div>

        <div>
          <small>LOWEST PRICE</small>
          <strong>{money(highlights.lowest_price)}</strong>
        </div>

        <div>
          <small>IN STOCK</small>
          <strong>
            {statistics.in_stock_products ??
              products.filter(product => product.in_stock).length}
            /{products.length}
          </strong>
        </div>

        <div>
          <small>APPROVED REVIEWS</small>
          <strong>
            {statistics.total_approved_reviews ??
              products.reduce(
                (total, item) => total + Number(item.review_count || 0),
                0
              )}
          </strong>
        </div>
      </div>

      {weather && (
        <div className="ncp-weather">
          <FiCloud />
          <div>
            <strong>
              {weather.city || "Manual temperature"}
              {" / "}
              {weather.temperature ?? result.recommendation_temperature}
              &deg;C
            </strong>

            {weather.humidity != null && (
              <small>Humidity {weather.humidity}%</small>
            )}

            {weather.mode === "live" && (
              <a
                href="https://open-meteo.com/"
                target="_blank"
                rel="noopener noreferrer"
              >
                Weather by Open-Meteo
              </a>
            )}
          </div>
        </div>
      )}

      {result.weather_warning && (
        <p className="ncp-note">{readable(result.weather_warning)}</p>
      )}

      {best ? (
        <div className="ncp-winner">
          <div className="ncp-winner-content">
            <span><FiAward /> YOUR BEST MATCH</span>

            <h2>{best.name}</h2>

            <strong>{money(best.final_price)}</strong>

            <p>
              {result.profile_used
                ? "Your saved profile was included in this comparison."
                : "Based on the available comparison criteria."}
            </p>

            {reasons.map((reason, index) => (
              <div className="ncp-reason" key={index}>
                <FiCheckCircle />
                {reason}
              </div>
            ))}

            <Link to={`/products/${encodeURIComponent(best.slug)}`}>
              Explore this piece <FiArrowRight />
            </Link>
          </div>

          <MatchScore evaluation={best.evaluation} />
        </div>
      ) : (
        <div className="ncp-unranked">
          <FiAward />
          <div>
            <strong>No clear best match yet</strong>
            <p>
              Try adding your budget, measurements or style preferences.
            </p>
          </div>
        </div>
      )}

      <p className="ncp-note">
        Match scores reflect the criteria that could be evaluated.
        Coverage shows how much information was available.
        Size recommendations are estimates.
      </p>

      {result.notice && (
        <p className="ncp-note">{readable(result.notice)}</p>
      )}

    </div>
  );
}
