import React, { useState } from "react";
import { Link } from "react-router-dom";

import {
  FiCheck,
  FiSave,
  FiShield,
  FiArrowRight,
  FiDroplet,
} from "react-icons/fi";

import apiClient from "../api/client";
import "../styles/color-profile-sync.css";

function extractColors(result) {
  const source = result?.palettes?.signature_colors;

  const list = Array.isArray(source)
    ? source
    : Array.isArray(source?.colors)
      ? source.colors
      : [];

  const unique = new Map();

  for (const color of list) {
    const name = String(color?.name || "").trim();
    const hex = String(color?.hex || "").trim().toUpperCase();

    if (
      name &&
      name.length <= 52 &&
      /^#[0-9A-F]{6}$/.test(hex) &&
      !unique.has(hex)
    ) {
      unique.set(hex, { name, hex });
    }
  }

  return Array.from(unique.values()).slice(0, 12);
}

export function SavedColorPalette({ colors = [], season }) {
  if (!Array.isArray(colors) || !colors.length) return null;

  const items = colors.map(value => {
    const text = String(value);
    const match = text.match(/#[0-9a-f]{6}$/i);

    return {
      name: match
        ? text.slice(0, -7).trim()
        : text,
      hex: match ? match[0] : null,
    };
  });

  return (
    <div className="nxcp-saved">

      <div className="nxcp-heading">
        <FiDroplet />
        <div>
          <span>YOUR PERSONAL COLOR EDIT</span>
          <h3>{season || "Your Signature Colors"}</h3>
        </div>
      </div>

      <p>
        Your saved recommendations from Personal Color Studio.
      </p>

      <div className="nxcp-grid">
        {items.map((item, index) => (
          <div
            key={`${item.name}-${index}`}
            className="nxcp-item"
          >
            {item.hex && (
              <div
                className="nxcp-swatch"
                style={{ backgroundColor: item.hex }}
              />
            )}

            <strong>{item.name}</strong>
            <small>{item.hex}</small>
          </div>
        ))}
      </div>

      <Link to="/color-advisor" className="nxcp-link">
        Analyze another photo <FiArrowRight />
      </Link>

    </div>
  );
}

export default function ColorProfileSync({ result }) {
  const [consent, setConsent] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  const colors = extractColors(result);

  const season = String(
    result?.personal_profile?.suggested_season || ""
  ).trim();

  async function saveProfile() {
    if (!consent || saving || saved) return;

    if (!colors.length || !season || season.length > 80) {
      setError("A complete color analysis is required.");
      return;
    }

    setSaving(true);
    setError("");

    try {
      const payload = {
        color_profile_consent: true,
        seasonal_palette: season,
        recommended_colors: colors.map(
          color => `${color.name} ${color.hex}`
        ),
      };

      const response = await apiClient.patch(
        "/fashion-profile/me/",
        payload,
        { timeout: 30000 }
      );

      const data = response.data?.data ?? response.data;

      if (
        !data?.profile ||
        data.profile.seasonal_palette !== season ||
        !data.profile.color_profile_consent ||
        JSON.stringify(data.profile.recommended_colors)
          !== JSON.stringify(payload.recommended_colors)
      ) {
        throw new Error("Profile verification failed.");
      }

      setSaved(true);

    } catch (err) {
      const body = err.response?.data;

      setError(
        body?.error?.message ||
        (typeof body?.error === "string" ? body.error : "") ||
        "Unable to save your colors. Please try again."
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="nxcp-box">

      <div className="nxcp-heading">
        <FiDroplet />

        <div>
          <span>PERSONAL COLOR COLLECTION</span>
          <h3>Keep your colors with you.</h3>
        </div>
      </div>

      <p>
        Save your seasonal palette and signature shades
        to your personal fashion profile.
      </p>

      <div className="nxcp-preview">
        {colors.map(color => (
          <span
            key={color.hex}
            title={`${color.name} ${color.hex}`}
            style={{ backgroundColor: color.hex }}
          />
        ))}
      </div>

      <div className="nxcp-info">
        <div>
          <small>Seasonal palette</small>
          <strong>{season || "Unavailable"}</strong>
        </div>

        <div>
          <small>Signature colors</small>
          <strong>{colors.length}</strong>
        </div>
      </div>

      {!saved && (
        <>
          <label className="nxcp-consent">
            <input
              type="checkbox"
              checked={consent}
              disabled={saving}
              onChange={event => setConsent(event.target.checked)}
            />

            <span>
              I agree to save these colors and seasonal palette
              to my fashion profile, replacing any previously
              saved color recommendations.
            </span>
          </label>

          <button
            type="button"
            className="nxcp-button"
            disabled={!consent || saving || !colors.length || !season}
            onClick={saveProfile}
          >
            <FiSave />
            {saving ? "Saving..." : "Save to My Fashion Profile"}
          </button>

          {(!colors.length || !season) && (
            <p className="nxcp-error">
              Signature colors or seasonal palette unavailable.
            </p>
          )}
        </>
      )}

      {saved && (
        <div className="nxcp-success" role="status">

          <div>
            <FiCheck />
            Your colors have been saved successfully.
          </div>

          <Link to="/fashion-profile" className="nxcp-link">
            View My Fashion Profile <FiArrowRight />
          </Link>

        </div>
      )}

      {error && (
        <p className="nxcp-error" role="alert">{error}</p>
      )}

      <div className="nxcp-privacy">
        <FiShield />
        Only your palette and color recommendations are saved.
        Your portrait is excluded.
      </div>

    </section>
  );
}
