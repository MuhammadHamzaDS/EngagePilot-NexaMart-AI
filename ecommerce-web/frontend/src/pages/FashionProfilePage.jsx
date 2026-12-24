import { SavedColorPalette } from "../components/ColorProfileSync";
import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import {
  FiCheck,
  FiSave,
  FiTrash2,
  FiShield,
  FiArrowRight,
  FiRefreshCw,
  FiUser,
  FiHeart,
  FiLayers,
  FiSliders,
  FiShoppingBag,
  FiDroplet,
} from "react-icons/fi";

import apiClient from "../api/client";
import "../styles/fashion-profile.css";

const endpoint = "/fashion-profile/me/";

const emptyProfile = {
  preferred_collection: "",
  preferred_clothing: "",
  preferred_fit: "",
  preferred_size: "",
  height_cm: "",
  chest_cm: "",
  waist_cm: "",
  hips_cm: "",
  shoulder_cm: "",
  minimum_budget: "",
  maximum_budget: "",
  favorite_colors: [],
  favorite_fabrics: [],
  preferred_occasions: [],
  style_preferences: [],
  seasonal_palette: "",
  recommended_colors: [],
  personalization_enabled: false,
  color_profile_consent: false,
};

const colors = {
  Black: "#151515",
  White: "#FFFFFF",
  Ivory: "#FFFBEF",
  Beige: "#D9C3A5",
  Camel: "#BC8B54",
  Brown: "#704731",
  Chocolate: "#422A20",
  Olive: "#737649",
  Emerald: "#17604B",
  Green: "#39734D",
  Sage: "#A4B49A",
  Mint: "#B4D7C0",
  Navy: "#192D49",
  Blue: "#345B94",
  "Sky Blue": "#91C9E7",
  Teal: "#267D7C",
  Maroon: "#722F3D",
  Red: "#BE3838",
  Pink: "#E8ACBC",
  Rose: "#B97583",
  Peach: "#F2BDA2",
  Lavender: "#B5A4CE",
  Purple: "#74558B",
  Mustard: "#C79830",
  Gold: "#C6A565",
  Grey: "#969A9D",
  Charcoal: "#41464B",
  Rust: "#A95132",
};

const fabrics = [
  "Cotton", "Lawn", "Silk", "Chiffon",
  "Linen", "Khaddar", "Velvet", "Denim",
  "Wool", "Organza", "Georgette", "Satin",
  "Cambric", "Jacquard", "Jersey", "Rayon",
];

const occasions = [
  "Everyday", "University", "Office",
  "Wedding", "Eid", "Party", "Dinner",
  "Formal Events", "Travel", "Sports",
];

const styles = [
  "Minimal", "Classic", "Luxury",
  "Traditional", "Modern", "Streetwear",
  "Modest", "Elegant", "Casual", "Vintage",
];

const measurements = [
  ["height_cm", "Height", 300],
  ["chest_cm", "Chest", 400],
  ["waist_cm", "Waist", 400],
  ["hips_cm", "Hips", 400],
  ["shoulder_cm", "Shoulders", 150],
];

const numericFields = [
  ...measurements.map(item => item[0]),
  "minimum_budget",
  "maximum_budget",
];

function normalize(data) {
  const result = { ...emptyProfile };

  for (const key of Object.keys(emptyProfile)) {
    const value = data?.[key];

    if (Array.isArray(emptyProfile[key])) {
      result[key] = Array.isArray(value) ? value : [];
    } else {
      result[key] = value ?? emptyProfile[key];
    }
  }

  return result;
}

function errorText(error) {
  const body = error.response?.data;

  if (error.response?.status === 403) {
    return "Please sign in with a customer account.";
  }

  const details = body?.error?.details ?? body;

  if (details && typeof details === "object") {
    for (const [key, value] of Object.entries(details)) {
      if (Array.isArray(value) && typeof value[0] === "string") {
        return `${key.replaceAll("_", " ")}: ${value[0]}`;
      }
    }
  }

  return (
    body?.error?.message ||
    (typeof body?.error === "string" ? body.error : "") ||
    body?.detail ||
    "Unable to connect to your fashion profile. Please try again."
  );
}

function Section({ number, title, icon: Icon, children }) {
  return (
    <section className="fp-section">
      <div className="fp-section-heading">
        <div className="fp-section-icon"><Icon /></div>
        <div>
          <span>CHAPTER {number}</span>
          <h2>{title}</h2>
        </div>
      </div>
      {children}
    </section>
  );
}

export default function FashionProfilePage() {
  const [form, setForm] = useState(normalize(null));
  const [exists, setExists] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loadFailed, setLoadFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    let active = true;

    async function load() {
      setLoading(true);
      setError("");
      setLoadFailed(false);

      try {
        const response = await apiClient.get(endpoint);
        const data = response.data?.data ?? response.data;

        if (typeof data?.exists !== "boolean") {
          throw new Error("Unexpected profile response.");
        }

        if (active) {
          setForm(normalize(data.profile));
          setExists(data.exists);
          setDirty(false);
        }
      } catch (err) {
        if (active) {
          setError(errorText(err));
          setLoadFailed(true);
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    load();

    return () => {
      active = false;
    };
  }, [retry]);

  function update(key, value) {
    setForm(previous => {
      const next = { ...previous, [key]: value };

      if (key === "color_profile_consent" && !value) {
        next.seasonal_palette = "";
        next.recommended_colors = [];
      }

      return next;
    });

    setDirty(true);
    setMessage("");
    setError("");
  }

  function toggle(key, value) {
    const current = form[key];

    update(
      key,
      current.includes(value)
        ? current.filter(item => item !== value)
        : [...current, value]
    );
  }

  const completionFields = [
    "preferred_collection",
    "preferred_clothing",
    "preferred_fit",
    "preferred_size",
    "favorite_colors",
    "favorite_fabrics",
    "preferred_occasions",
    "style_preferences",
    "minimum_budget",
    "maximum_budget",
  ];

  const completed = completionFields.filter(key => {
    const value = form[key];

    return Array.isArray(value)
      ? value.length > 0
      : value !== "" && value !== null;
  }).length;

  const progress = Math.round(
    completed / completionFields.length * 100
  );

  async function save(event) {
    event.preventDefault();

    if (busy || loadFailed) return;

    setError("");
    setMessage("");

    if (
      form.minimum_budget !== "" &&
      form.maximum_budget !== "" &&
      Number(form.minimum_budget) > Number(form.maximum_budget)
    ) {
      setError("Maximum budget must be at least your minimum budget.");
      return;
    }

    setBusy(true);

    try {
      const payload = { ...form };

      for (const key of numericFields) {
        payload[key] = payload[key] === ""
          ? null
          : payload[key];
      }

      if (!payload.color_profile_consent) {
        payload.seasonal_palette = "";
        payload.recommended_colors = [];
      }

      const response = await apiClient.patch(endpoint, payload);
      const data = response.data?.data ?? response.data;

      if (!data?.profile) {
        throw new Error("Invalid save response.");
      }

      setForm(normalize(data.profile));
      setExists(true);
      setDirty(false);
      setMessage("Your fashion profile has been saved.");
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function removeProfile() {
    if (busy || !exists) return;

    const confirmed = window.confirm(
      "Delete your fashion profile, measurements and saved preferences? This cannot be undone."
    );

    if (!confirmed) return;

    setBusy(true);
    setError("");
    setMessage("");

    try {
      await apiClient.delete(endpoint);
      setForm(normalize(null));
      setExists(false);
      setDirty(false);
      setMessage("Your fashion profile has been deleted.");
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  function single(key, values) {
    return (
      <div className="fp-options">
        {values.map(value => (
          <button
            type="button"
            key={value}
            aria-pressed={form[key] === value}
            className={form[key] === value ? "fp-selected" : ""}
            onClick={() => update(
              key,
              form[key] === value ? "" : value
            )}
          >
            {form[key] === value && <FiCheck />}
            {value}
          </button>
        ))}
      </div>
    );
  }

  function multiple(key, values) {
    return (
      <div className="fp-options">
        {[...new Set([...values, ...form[key]])].map(value => (
          <button
            type="button"
            key={value}
            aria-pressed={form[key].includes(value)}
            className={form[key].includes(value) ? "fp-selected" : ""}
            onClick={() => toggle(key, value)}
          >
            {form[key].includes(value) && <FiCheck />}
            {value}
          </button>
        ))}
      </div>
    );
  }

  if (loading) {
    return (
      <main className="fp-loading">
        <FiRefreshCw />
        <p>Preparing your personal style space...</p>
      </main>
    );
  }

  if (loadFailed) {
    return (
      <main className="fp-loading">
        <p role="alert">{error}</p>
        <button
          className="fp-save"
          onClick={() => setRetry(value => value + 1)}
        >
          Try Again
        </button>
      </main>
    );
  }

  return (
    <main className="fp-page">

      <div className="fp-container">

        <div className="fp-breadcrumb">
          <Link to="/fashion-studio">Fashion Studio</Link>
          <span>/</span>
          My Fashion Profile
        </div>

        <header className="fp-hero">

          <div className="fp-hero-content">
            <span className="fp-eyebrow">
              NEXAMART / THE PERSONAL EDIT
            </span>

            <h1>
              My Fashion<br />
              <em>Profile.</em>
            </h1>

            <p>
              Your measurements, your favorite colors,
              your individual sense of style.
            </p>

            <div className="fp-hero-status">
              <FiShield />
              Private customer profile
            </div>
          </div>

          <div className="fp-hero-image">
            <img
              src="/fashion/collections/women.png"
              alt="NexaMart fashion editorial"
            />
          </div>

        </header>

        <form onSubmit={save}>

          <div className="fp-layout">

            <aside className="fp-sidebar">

              <div className="fp-summary">

                <span className="fp-kicker">
                  YOUR STYLE PROFILE
                </span>

                <div
                  className="fp-ring"
                  style={{ "--progress": `${progress * 3.6}deg` }}
                >
                  <div>
                    <strong>{progress}%</strong>
                    <small>Complete</small>
                  </div>
                </div>

                <h3>
                  {progress === 100
                    ? "All preferences complete"
                    : "Make it yours"}
                </h3>

                <p>
                  {completed} of {completionFields.length} preferences completed.
                  Measurements are optional.
                </p>

                <div className="fp-summary-row">
                  <span>Collection</span>
                  <strong>{form.preferred_collection || "—"}</strong>
                </div>

                <div className="fp-summary-row">
                  <span>Size</span>
                  <strong>{form.preferred_size || "—"}</strong>
                </div>

                <div className="fp-summary-row">
                  <span>Fit</span>
                  <strong>{form.preferred_fit || "—"}</strong>
                </div>

                <div className="fp-summary-row">
                  <span>Favorite colors</span>
                  <strong>{form.favorite_colors.length}</strong>
                </div>

                <div className="fp-mini-colors">
                  {form.favorite_colors.slice(0, 8).map(color => (
                    <span
                      key={color}
                      title={color}
                      style={{
                        backgroundColor: colors[color] || "#ddd",
                      }}
                    />
                  ))}
                </div>

                <button
                  type="submit"
                  className="fp-save"
                  disabled={busy}
                >
                  <FiSave />
                  {busy ? "Please wait..." : "Save Profile"}
                </button>

                {dirty && (
                  <small className="fp-unsaved">
                    You have unsaved changes
                  </small>
                )}

                <div aria-live="polite">
                  {message && <p className="fp-success">{message}</p>}
                  {error && <p className="fp-error">{error}</p>}
                </div>

              </div>

              <Link
                to="/color-advisor"
                className="fp-advisor"
              >
                <FiDroplet />
                <strong>Personal Color Studio</strong>
                <span>Discover your seasonal palette</span>
                <FiArrowRight />
              </Link>

            </aside>

            <fieldset className="fp-content" disabled={busy}>

              <Section number="01" title="Style identity" icon={FiUser}>

                <h4>Preferred collection</h4>
                {single("preferred_collection", [
                  "MEN", "WOMEN", "KIDS", "UNISEX",
                ])}

                <h4>Clothing preference</h4>
                {single("preferred_clothing", [
                  "EASTERN", "WESTERN", "BOTH", "OTHER",
                ])}

                <h4>Your personal aesthetic</h4>
                {multiple("style_preferences", styles)}

              </Section>

              <Section number="02" title="Size & fit" icon={FiSliders}>

                <h4>Your usual size</h4>

                {single("preferred_size", [
                  "XS", "S", "M", "L", "XL", "XXL", "XXXL",
                ])}

                <h4>How do you like your clothes to fit?</h4>

                {single("preferred_fit", [
                  "SLIM", "REGULAR", "RELAXED", "OVERSIZED",
                ])}

                <h4>Body measurements</h4>

                <p className="fp-description">
                  Optional. Enter your measurements in centimeters.
                </p>

                <div className="fp-input-grid">

                  {measurements.map(([key, label, max]) => (
                    <label key={key}>
                      {label}

                      <div className="fp-input">
                        <input
                          type="number"
                          min="1"
                          max={max}
                          step="0.01"
                          placeholder="0"
                          value={form[key]}
                          onChange={event => update(
                            key, event.target.value
                          )}
                        />
                        <span>cm</span>
                      </div>
                    </label>
                  ))}

                </div>

              </Section>

              <Section number="03" title="Favorite colors" icon={FiHeart}>

                <p className="fp-description">
                  Select the shades you love wearing.
                </p>

                <div className="fp-color-grid">

                  {Object.entries(colors).map(([name, hex]) => {
                    const selected = form.favorite_colors.includes(name);

                    return (
                      <button
                        type="button"
                        key={name}
                        className={selected ? "fp-color-active" : ""}
                        aria-pressed={selected}
                        onClick={() => toggle("favorite_colors", name)}
                      >
                        <span
                          className="fp-swatch"
                          style={{ backgroundColor: hex }}
                        >
                          {selected && <FiCheck />}
                        </span>

                        <small>{name}</small>
                      </button>
                    );
                  })}

                </div>

              </Section>

              <Section number="04" title="Fabrics & textures" icon={FiLayers}>

                <p className="fp-description">
                  Choose the fabrics you feel most comfortable in.
                </p>

                {multiple("favorite_fabrics", fabrics)}

              </Section>

              <Section number="05" title="Your occasions" icon={FiShoppingBag}>

                <p className="fp-description">
                  Where do you usually wear your favorite outfits?
                </p>

                {multiple("preferred_occasions", occasions)}

              </Section>

              <Section number="06" title="Shopping budget" icon={FiShoppingBag}>

                <p className="fp-description">
                  Set a comfortable spending range for an outfit.
                </p>

                <div className="fp-input-grid">

                  {[
                    ["minimum_budget", "Minimum budget"],
                    ["maximum_budget", "Maximum budget"],
                  ].map(([key, label]) => (
                    <label key={key}>
                      {label}

                      <div className="fp-input">
                        <span>Rs.</span>
                        <input
                          type="number"
                          min="0"
                          max="9999999999.99"
                          step="0.01"
                          placeholder="0"
                          value={form[key]}
                          onChange={event => update(
                            key, event.target.value
                          )}
                        />
                      </div>
                    </label>
                  ))}

                </div>

                <div className="fp-options fp-budget">

                  {[
                    [0, 3000],
                    [3000, 6000],
                    [6000, 10000],
                    [10000, 20000],
                    [20000, 50000],
                  ].map(([min, max]) => (
                    <button
                      key={max}
                      type="button"
                      onClick={() => {
                        update("minimum_budget", String(min));
                        update("maximum_budget", String(max));
                      }}
                    >
                      Rs. {min.toLocaleString("en-PK")} - {max.toLocaleString("en-PK")}
                    </button>
                  ))}

                </div>

              </Section>

              <Section number="07" title="Personalization & privacy" icon={FiShield}>

                <label className="fp-consent">
                  <input
                    type="checkbox"
                    checked={form.personalization_enabled}
                    onChange={event => update(
                      "personalization_enabled",
                      event.target.checked
                    )}
                  />

                  <div>
                    <strong>Personalized recommendations</strong>
                    <p>
                      Allow NexaMart to use your saved preferences
                      for personalized shopping suggestions.
                    </p>
                  </div>
                </label>

                <label className="fp-consent">
                  <input
                    type="checkbox"
                    checked={form.color_profile_consent}
                    onChange={event => update(
                      "color_profile_consent",
                      event.target.checked
                    )}
                  />

                  <div>
                    <strong>Save my color profile</strong>
                    <p>
                      Allow seasonal palette and recommended colors
                      to be stored. Turning this off and saving removes
                      previously saved color results.
                    </p>
                  </div>
                </label>

                {form.color_profile_consent && (
                  <SavedColorPalette
                    season={form.seasonal_palette}
                    colors={form.recommended_colors}
                  />
                )}

                {exists && (
                  <button
                    type="button"
                    className="fp-delete"
                    onClick={removeProfile}
                  >
                    <FiTrash2 />
                    Delete Fashion Profile
                  </button>
                )}

              </Section>

              <div className="fp-bottom-save">

                <button type="submit" className="fp-save">
                  <FiSave />
                  {busy ? "Please wait..." : "Save My Fashion Profile"}
                </button>

                {message && <p className="fp-success">{message}</p>}
                {error && <p className="fp-error" role="alert">{error}</p>}

              </div>

            </fieldset>

          </div>

        </form>

      </div>

    </main>
  );
}
