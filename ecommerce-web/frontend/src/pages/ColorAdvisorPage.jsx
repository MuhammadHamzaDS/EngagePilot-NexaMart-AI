import ColorProfileSync from "../components/ColorProfileSync";
import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import apiClient from "../api/client";
import "./ColorAdvisorPage.css";

const CATEGORY_NAMES = {
  signature_colors: "Signature Colors",
  everyday_essentials: "Everyday Essentials",
  formal_and_luxury: "Formal & Luxury",
  eastern_wear: "Eastern Wear",
  western_wear: "Western Wear",
  festive_and_wedding: "Festive & Wedding",
  summer_and_pastels: "Summer & Pastels",
  winter_and_deep_colors: "Winter & Deep Colors",
  accessory_colors: "Accessories",
  statement_colors: "Statement Colors",
};

function imageUrl(path) {
  if (!path) return null;
  if (/^https?:\/\//i.test(path)) return path;

  const base =
    import.meta.env.VITE_API_BASE_URL ||
    "http://127.0.0.1:8001/api";

  return new URL(path, new URL(base).origin).href;
}

function ColorCard({ color }) {
  return (
    <div className="pcs-color-card">
      <div
        className="pcs-swatch"
        style={{ backgroundColor: color.hex }}
      />
      <div className="pcs-color-info">
        <strong>{color.name}</strong>
        <small>{color.hex}</small>
      </div>
    </div>
  );
}


function NexaMartPDFButton({ result }) {

  const [generating, setGenerating] = useState(false);
  const [pdfError, setPdfError] = useState("");
  const [success, setSuccess] = useState(false);

  async function handleDownload() {

    if (generating || !result) return;

    setGenerating(true);
    setPdfError("");
    setSuccess(false);

    try {

      const { generateColorReport } = await import(
        "../utils/colorReportPDF.js"
      );

      await generateColorReport(result, CATEGORY_NAMES);

      setSuccess(true);

    } catch (error) {

      console.error("PDF generation failed", error);

      setPdfError(
        "Unable to generate your report. Please try again."
      );

    } finally {

      setGenerating(false);

    }
  }

  return (
    <div
      style={{
        background: "linear-gradient(135deg,#103A31,#22584A)",
        padding: "28px",
        borderRadius: "18px",
        margin: "24px 0 32px",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        flexWrap: "wrap",
        gap: "20px",
        border: "1px solid #B79962",
        boxShadow: "0 12px 35px rgba(18,61,52,0.14)"
      }}
    >

      <div style={{ flex: "1 1 260px" }}>

        <span
          style={{
            color: "#E4C897",
            fontSize: "10px",
            fontWeight: "600",
            letterSpacing: "2.5px"
          }}
        >
          PERSONAL COLOR STUDIO
        </span>

        <h3
          style={{
            fontFamily: "Georgia, serif",
            color: "#FFF9EF",
            fontSize: "27px",
            fontWeight: "400",
            margin: "10px 0"
          }}
        >
          Your Personal Color Report
        </h3>

        <p
          style={{
            color: "#D4E2DB",
            fontSize: "14px",
            lineHeight: "1.7",
            margin: 0
          }}
        >
          Save your personalized palettes, style profile,
          outfit combinations and clothing recommendations.
        </p>

      </div>

      <div>

        <button
          type="button"
          onClick={handleDownload}
          disabled={generating}
          style={{
            background: generating
              ? "#D6C8AB"
              : "linear-gradient(135deg,#F3E1BC,#D8B97E)",
            color: "#123D34",
            padding: "16px 24px",
            border: "none",
            borderRadius: "10px",
            fontWeight: "700",
            fontSize: "14px",
            cursor: generating ? "wait" : "pointer",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "10px",
            boxShadow: "0 5px 15px rgba(0,0,0,0.12)"
          }}
        >

          <svg
            width="20"
            height="20"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M12 3v12" />
            <path d="m7 10 5 5 5-5" />
            <path d="M4 16v4h16v-4" />
          </svg>

          {generating
            ? "Preparing your PDF..."
            : "Download My Report"}

        </button>

        <div aria-live="polite">

          {success && (
            <p style={{
              color: "#C3F3D7",
              fontSize: "12px",
              marginTop: "10px"
            }}>
              Report generated. Check your downloads.
            </p>
          )}

          {pdfError && (
            <p style={{
              color: "#FFD0C7",
              fontSize: "12px",
              marginTop: "10px"
            }}>
              {pdfError}
            </p>
          )}

        </div>

      </div>

    </div>
  );
}

export default function ColorAdvisorPage() {
  const [photo, setPhoto] = useState(null);
  const [preview, setPreview] = useState("");
  const [consent, setConsent] = useState(false);
  const [gender, setGender] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [category, setCategory] = useState("all");

  const inputRef = useRef(null);
  const resultRef = useRef(null);

  useEffect(() => {
    if (!photo) {
      setPreview("");
      return;
    }

    const url = URL.createObjectURL(photo);
    setPreview(url);

    return () => URL.revokeObjectURL(url);
  }, [photo]);

  function handlePhoto(event) {
    const file = event.target.files?.[0];

    setResult(null);
    setError("");
    setPhoto(null);

    if (!file) return;

    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setError("Please select a JPG, PNG or WEBP photo.");
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setError("Maximum photo size is 10 MB.");
      return;
    }

    setPhoto(file);
  }

  async function analyze(event) {
    event.preventDefault();

    if (!photo || !consent || loading) return;

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const form = new FormData();

      form.append("photo", photo);
      form.append("consent", "true");
      form.append("gender", gender);

      const response = await apiClient.post(
        "/color-advisor/analyze/",
        form,
        { timeout: 120000 }
      );

      const body = response.data;

      const data = body?.palettes
        ? body
        : body?.data;

      if (!data?.palettes || !data?.analysis) {
        throw new Error("Unexpected analysis response.");
      }

      setResult(data);
      setCategory("all");

      requestAnimationFrame(() => {
        resultRef.current?.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      });

    } catch (err) {
      const data = err.response?.data;

      const message =
        typeof data?.error === "string"
          ? data.error
          : data?.error?.message;

      setError(
        message ||
        (typeof data?.detail === "string" ? data.detail : "") ||
        "Unable to analyze your photo. Please try again."
      );

    } finally {
      setLoading(false);
    }
  }

  function reset() {
    setPhoto(null);
    setResult(null);
    setConsent(false);
    setGender("");
    setError("");
    setCategory("all");

    if (inputRef.current) {
      inputRef.current.value = "";
    }
  }

  const analysis = result?.analysis;
  const appearance = analysis?.appearance;
  const profile = result?.personal_profile;
  const statistics = result?.statistics || {};

  const palettes = Object.entries(
    result?.palettes || {}
  ).filter(([key]) => (
    category === "all" || key === category
  ));

  return (
    <main className="pcs-page">

      <header className="pcs-hero">
        <span className="pcs-eyebrow">
          NEXAMART / AI FASHION INTELLIGENCE
        </span>

        <h1>Discover Your True Colors</h1>

        <p>
          Explore personalized colors, outfit combinations
          and wardrobe recommendations from a single photo.
        </p>

        <div className="pcs-hero-tags">
          <span>360 Color Entries</span>
          <span>12 Seasonal Profiles</span>
          <span>10 Palette Categories</span>
        </div>
      </header>

      <section className="pcs-upload-section">

        <form onSubmit={analyze}>

          <fieldset disabled={loading}>

            <div className="pcs-upload-grid">

              <div className="pcs-preview">

                {preview ? (
                  <img src={preview} alt="Your selected portrait" />
                ) : (
                  <div className="pcs-placeholder">
                    <span className="pcs-upload-icon">+</span>
                    <h3>Your portrait</h3>
                    <p>Upload a clear front-facing photo</p>
                  </div>
                )}

              </div>

              <div className="pcs-upload-content">

                <span className="pcs-eyebrow">
                  YOUR PERSONAL STYLE JOURNEY
                </span>

                <h2>One photo. Endless possibilities.</h2>

                <p>
                  Use natural daylight, avoid heavy filters,
                  and make sure only one face is visible.
                </p>

                <label className="pcs-field-label">
                  Select portrait
                </label>

                <input
                  ref={inputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={handlePhoto}
                />

                <label className="pcs-field-label">
                  Clothing collection (optional)
                </label>

                <select
                  value={gender}
                  onChange={(e) => {
                    setGender(e.target.value);
                    setResult(null);
                  }}
                >
                  <option value="">All collections</option>
                  <option value="MEN">Men</option>
                  <option value="WOMEN">Women</option>
                  <option value="UNISEX">Unisex</option>
                </select>

                <label className="pcs-consent">
                  <input
                    type="checkbox"
                    checked={consent}
                    onChange={(e) => setConsent(e.target.checked)}
                  />
                  <span>
                    I consent to local server processing of my
                    photo for personalized color recommendations.
                  </span>
                </label>

                <button
                  className="pcs-primary"
                  disabled={!photo || !consent || loading}
                  type="submit"
                >
                  {loading
                    ? "Analyzing your colors..."
                    : "Discover My Colors"}
                </button>

                <button
                  className="pcs-secondary"
                  type="button"
                  onClick={reset}
                >
                  Start Over
                </button>

                <small className="pcs-muted">
                  JPG, PNG or WEBP. Maximum 10 MB.
                  No external AI provider is used.
                </small>

              </div>

            </div>

          </fieldset>

        </form>

        {error && (
          <div className="pcs-error" role="alert">
            {error}
          </div>
        )}

        {loading && (
          <div className="pcs-loading" role="status">
            <div className="pcs-spinner" />
            <h3>Creating your personal color profile</h3>
            <p>
              Analyzing facial colors, contrast,
              personalized palettes and wardrobe matches.
            </p>
          </div>
        )}

      </section>

      {result && (
        <div className="pcs-results" ref={resultRef}>

          <section className="pcs-section">

            <span className="pcs-eyebrow">
              YOUR PERSONAL COLOR REPORT
            </span>

            <h2>Your Style Profile</h2>

            <NexaMartPDFButton result={result} />

            <ColorProfileSync result={result} />


            <div className="pcs-profile-grid">

              <div className="pcs-profile-card">
                <small>Suggested seasonal palette</small>
                <h3>{profile?.suggested_season || "Uncertain"}</h3>
                <p>Photo-based styling suggestion</p>
              </div>

              <div className="pcs-profile-card">
                <small>Estimated skin color</small>
                <div className="pcs-profile-sample">
                  <span style={{
                    backgroundColor: analysis?.sampled_color
                  }} />
                  <h3>{analysis?.estimated_skin_tone}</h3>
                </div>
                <p>{analysis?.sampled_color}</p>
              </div>

              <div className="pcs-profile-card">
                <small>Facial contrast</small>
                <h3>
                  {appearance?.contrast_level || "Uncertain"}
                </h3>
                <p>Visible contrast estimate</p>
              </div>

              <div className="pcs-profile-card">
                <small>Visible iris color</small>
                <div className="pcs-profile-sample">
                  {appearance?.visible_iris_color?.hex && (
                    <span style={{
                      backgroundColor:
                        appearance.visible_iris_color.hex
                    }} />
                  )}
                  <h3>
                    {appearance?.visible_iris_color?.hex ||
                      "Unavailable"}
                  </h3>
                </div>
                <p>Photo-based estimate</p>
              </div>

            </div>

            <div className="pcs-notice">
              {result.notice}
              {" "}Undertone and true seasonal classification
              cannot be reliably established from one photo.
            </div>

            {profile?.alternative_seasons?.length > 0 && (
              <p className="pcs-muted">
                Alternative palettes:{" "}
                {profile.alternative_seasons
                  .map((item) => item.name)
                  .join(" / ")}
              </p>
            )}

            {analysis?.image_quality?.warnings?.map(
              (warning, index) => (
                <p className="pcs-notice" key={index}>
                  {warning}
                </p>
              )
            )}

          </section>

          <section className="pcs-stats">
            {[
              ["Master Colors", statistics.master_colors],
              ["Your Colors", statistics.personalized_colors],
              ["Categories", statistics.palette_categories],
              ["Outfits", statistics.outfit_combinations],
              ["Products", statistics.matched_products],
            ].map(([label, value]) => (
              <div key={label}>
                <strong>{value ?? 0}</strong>
                <small>{label}</small>
              </div>
            ))}
          </section>

          <section className="pcs-section">

            <span className="pcs-eyebrow">
              YOUR PERSONALIZED COLOR COLLECTION
            </span>

            <h2>Explore Your Palettes</h2>

            <div className="pcs-tabs">
              <button
                className={category === "all" ? "active" : ""}
                onClick={() => setCategory("all")}
              >
                All Colors
              </button>

              {Object.keys(result.palettes).map((key) => (
                <button
                  key={key}
                  className={category === key ? "active" : ""}
                  onClick={() => setCategory(key)}
                >
                  {CATEGORY_NAMES[key] || key}
                </button>
              ))}
            </div>

            {palettes.map(([key, colors]) => (
              <div className="pcs-palette" key={key}>

                <h3>{CATEGORY_NAMES[key] || key}</h3>

                <div className="pcs-color-grid">
                  {colors.map((color) => (
                    <ColorCard
                      key={color.id || color.hex}
                      color={color}
                    />
                  ))}
                </div>

              </div>
            ))}

          </section>

          <section className="pcs-section">

            <span className="pcs-eyebrow">
              COMPLETE COLOR COMBINATIONS
            </span>

            <h2>Your Outfit Lookbook</h2>

            <div className="pcs-outfit-grid">

              {(result.outfits || []).map((outfit) => (
                <article
                  className="pcs-outfit-card"
                  key={outfit.id}
                >
                  <h3>{outfit.name}</h3>
                  <p>{outfit.occasion}</p>

                  <div className="pcs-outfit-colors">
                    {outfit.items.map((item) => (
                      <div key={item.role}>
                        <div
                          className="pcs-outfit-swatch"
                          style={{ backgroundColor: item.hex }}
                        />
                        <strong>{item.role}</strong>
                        <small>{item.color_name}</small>
                      </div>
                    ))}
                  </div>

                  <p className="pcs-muted">
                    {outfit.styling_tip}
                  </p>
                </article>
              ))}

            </div>

          </section>

          <section className="pcs-section">

            <span className="pcs-eyebrow">
              SHOP YOUR PERSONAL COLORS
            </span>

            <h2>Recommended For You</h2>

            {!result.products?.length && (
              <p>No matching in-stock products found.</p>
            )}

            <div className="pcs-product-grid">

              {(result.products || []).map((product) => (
                <article
                  className="pcs-product-card"
                  key={product.id}
                >

                  {product.image ? (
                    <img
                      src={imageUrl(product.image)}
                      alt={product.name}
                      loading="lazy"
                    />
                  ) : (
                    <div className="pcs-product-placeholder">
                      Image unavailable
                    </div>
                  )}

                  <div className="pcs-product-info">

                    <h3>{product.name}</h3>

                    <strong>
                      Rs. {Number(product.price).toLocaleString("en-PK")}
                    </strong>

                    <div className="pcs-product-match">
                      <span style={{
                        backgroundColor: product.product_hex
                      }} />
                      {product.product_color}
                    </div>

                    <small>
                      Suggested shade: {product.recommended_color}
                    </small>

                    <small>
                      Available variant stock: {product.variant_stock}
                    </small>

                    <Link
                      className="pcs-primary"
                      to={`/products/${product.id}`}
                    >
                      View Product & Try On
                    </Link>

                  </div>

                </article>
              ))}

            </div>

          </section>

          <footer className="pcs-report-footer">
            NexaMart AI Personal Color Studio Pro
            <p>
              Personal styling guidance, not a definitive
              assessment of your natural coloring.
            </p>
          </footer>

        </div>
      )}

    </main>
  );
}
