import { SaveLook } from "./TryOnHistory";
import TryOnComparison from "./TryOnComparison";
import React, { useEffect, useState, useRef } from "react";
import apiClient from "../../api/client";
import "./VirtualTryOn.css";

export default function VirtualTryOn({ product, productImage, isAuthenticated, onStudioClose }) {
  const [open, setOpen] = useState(Boolean(onStudioClose));
  const [photo, setPhoto] = useState(null);
  const [preview, setPreview] = useState("");
  const [consent, setConsent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState("");
  const [saveTicket, setSaveTicket] = useState("");
  const [error, setError] = useState("");
  const [seconds, setSeconds] = useState(0);
  const busyRef = useRef(false);
  const deadlineRef = useRef(0);

  function startCooldown(value) {
    const duration = Number(value);

    if (!Number.isFinite(duration) || duration <= 0) return;

    deadlineRef.current = Date.now() + duration * 1000;
    setSeconds(Math.ceil(duration));
  }

  useEffect(() => {
    const timer = window.setInterval(() => {
      const left = Math.max(
        0,
        Math.ceil((deadlineRef.current - Date.now()) / 1000)
      );

      setSeconds(left);
    }, 1000);

    return () => window.clearInterval(timer);
  }, []);


  const [quota, setQuota] = useState(null);
  const [quotaRefresh, setQuotaRefresh] = useState(0);

  const refreshQuota = () => {
    setQuota(null);
    setQuotaRefresh(n => n + 1);
  };

  useEffect(() => {
    if (!open || !isAuthenticated || loading) {
      setQuota(null);
      return;
    }

    const controller = new AbortController();

    const now = new Date();
    const reset = new Date(now);

    reset.setUTCHours(19, 0, 0, 0);

    if (reset <= now) {
      reset.setUTCDate(reset.getUTCDate() + 1);
    }

    const timer = window.setTimeout(
      refreshQuota,
      reset.getTime() - now.getTime() + 1000
    );

    apiClient.get("/virtual-tryon/status/", {
      signal: controller.signal,
      timeout: 12000,
    })
      .then(({ data }) => {
        if (controller.signal.aborted) return;

        const body = data?.data ?? data;
        const q = body?.daily_usage;

        if (
          ![q?.limit, q?.used, q?.remaining].every(
            value => Number.isInteger(value) && value >= 0
          )
        ) {
          throw new Error("Invalid quota response.");
        }

        if (body.retry_after > 0) {
          startCooldown(body.retry_after);
        }

        setQuota({
          ...q,
          enabled: body.enabled === true,
        });
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setQuota({ failed: true });
        }
      });

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [open, isAuthenticated, loading, quotaRefresh]);

  const quotaReady =
    quota?.enabled === true &&
    quota.remaining > 0;


  useEffect(() => {
    if (!photo) {
      setPreview("");
      return;
    }

    const url = URL.createObjectURL(photo);
    setPreview(url);

    return () => URL.revokeObjectURL(url);
  }, [photo]);

  function reset() {
    setPhoto(null);
    setConsent(false);
    setResult("");
    setError("");
  }

  function selectPhoto(event) {
    const file = event.target.files?.[0];
    setError("");
    setResult("");
    setPhoto(null);
    setConsent(false);

    if (!file) return;

    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setError("Please upload a JPG, PNG or WEBP image.");
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setError("Maximum image size is 10 MB.");
      return;
    }

    setPhoto(file);
  }

  async function generate() {
    if (
      !photo || !consent || loading ||
      !quotaReady || busyRef.current ||
      deadlineRef.current > Date.now()
    ) return;

    busyRef.current = true;

    setLoading(true);
    setError("");
    setResult("");

    try {
      const data = new FormData();
      data.append("photo", photo);
      data.append("consent", "true");

      const response = await apiClient.post(
        `/virtual-tryon/generate/${product.id}/`,
        data,
        { timeout: 180000 }
      );

      const image = response.data?.result_image;

      if (
        typeof image !== "string" ||
        !/^data:image\/(jpeg|png);base64,/.test(image)
      ) {
        throw new Error("Invalid AI result.");
      }

      setSaveTicket(response.data?.save_ticket || "");
      setResult(image);
      startCooldown(response.data?.retry_after || 30);

    } catch (err) {
      const data = err.response?.data;
      const detail = data?.error;

      const message =
        typeof detail === "string"
          ? detail
          : detail?.message || data?.detail;

      const retry = Number(
        data?.retry_after ||
        err.response?.headers?.["retry-after"] ||
        0
      );

      if (retry > 0) {
        startCooldown(retry);
      } else if (!err.response) {
        startCooldown(120);
      }

      setError(
        typeof message === "string"
          ? message
          : "Unable to verify your result. Check generation history before retrying."
      );

    } finally {
      busyRef.current = false;
      setLoading(false);
    }
  }

  if (!["MEN", "WOMEN", "UNISEX"].includes(product.gender)) {
    return null;
  }

  return (
    <div className="nx-vto">
      <button
        type="button"
        className="nx-vto-launch"
        onClick={() => setOpen(true)}
      >
        AI Virtual Try-On
        <small>Discover your new look</small>
      </button>

      {open && (
        <div className="nx-vto-overlay">
          <section
            className="nx-vto-modal"
            role="dialog"
            aria-modal="true"
            aria-label="AI Virtual Try-On"
          >
            <button
              type="button"
              className="nx-vto-close"
              disabled={loading}
              onClick={() => {
                reset();
                setOpen(false);
                onStudioClose?.();
              }}
              aria-label="Close"
            >
              X
            </button>

            <span className="nx-vto-label">NEXAMART AI STUDIO</span>
            {isAuthenticated && !loading && !result && (
              <div className="nth-save"><a href="/try-on-history">My Try-On History</a></div>
            )}
            <h2>Try It On. Virtually.</h2>
            <p>Preview how {product.name} could look on you.</p>

            {!isAuthenticated ? (
              <p>Please sign in to use Virtual Try-On.</p>
            ) : (
              <>
                
                <aside
                  className="nx-quota"
                  aria-live="polite"
                >
                  {loading ? (
                    <p>Processing your virtual try-on...</p>
                  ) : !quota ? (
                    <p>Checking your daily availability...</p>
                  ) : quota.failed ? (
                    <p>Unable to check daily availability.</p>
                  ) : !quota.enabled ? (
                    <p>Virtual Try-On is currently unavailable.</p>
                  ) : (
                    <>
                      <div className="nx-quota-top">

                        <div>
                          <span className="nx-quota-label">
                            YOUR DAILY ACCESS
                          </span>

                          <h4>Daily Try-Ons</h4>
                        </div>

                        <div
                          className={
                            quota.remaining > 0
                              ? "nx-quota-count"
                              : "nx-quota-count nx-quota-empty"
                          }
                        >
                          {quota.remaining} / {quota.limit}
                        </div>

                      </div>

                      <progress
                        className="nx-quota-progress"
                        max={Math.max(1, quota.limit)}
                        value={quota.remaining}
                        aria-label="Available virtual try-ons"
                      />

                      <div className="nx-quota-bottom">

                        <span>
                          {quota.used >= quota.limit
                            ? "Daily limit reached"
                            : quota.remaining === 0
                            ? "Store limit reached"
                            : `${quota.remaining} try-on${quota.remaining === 1 ? "" : "s"} available`}
                        </span>

                        <span>Resets at 12:00 AM PKT</span>

                      </div>

                      {quota.remaining < quota.limit - quota.used && (
                        <small>
                          Store-wide availability is limited.
                        </small>
                      )}
                    </>
                  )}

                  {!loading && quota && !quotaReady && (
                    <button
                      type="button"
                      className="nx-quota-refresh"
                      onClick={refreshQuota}
                    >
                      Refresh availability
                    </button>
                  )}

                </aside>

                <div className="nx-vto-grid">
                  <div>
                    <h4>Your Photo</h4>

                    <label
                      className="nx-vto-upload"
                      onDragOver={event => {
                        event.preventDefault();
                      }}
                      onDrop={event => {
                        event.preventDefault();

                        if (loading) return;

                        const files = event.dataTransfer.files;

                        if (files?.length) {
                          selectPhoto({
                            target: { files }
                          });
                        }
                      }}
                    >
                      {preview ? (
                        <img src={preview} alt="Your uploaded photo" />
                      ) : (
                        <span>
                          Upload or drop your photo
                          <small>JPG, PNG, WEBP - Max 10 MB</small>
                        </span>
                      )}

                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        onChange={selectPhoto}
                        disabled={loading}
                      />
                    </label>
                  </div>

                  <div>
                    <h4>Selected Outfit</h4>
                    <div className="nx-vto-image">
                      <img src={productImage} alt={product.name} />
                    </div>
                  </div>
                </div>

                <p className="nx-vto-tip">
                  Use a clear, front-facing full-body photo with good lighting.
                  Only upload a photo you have permission to use.
                </p>

                <label className="nx-vto-consent">
                  <input
                    type="checkbox"
                    checked={consent}
                    disabled={loading}
                    onChange={e => setConsent(e.target.checked)}
                  />
                  I consent to sending my photo to the external
                  AI provider FASHN for virtual try-on processing.
                </label>

                <button
                  type="button"
                  className="nx-vto-generate"
                  disabled={!photo || !consent || loading || seconds > 0 || !quotaReady}
                  onClick={generate}
                >
                  {loading
                    ? "AI is creating your look..."
                    : seconds > 0
                      ? `Please wait ${seconds}s`
                      : !quota
                      ? "Checking availability..."
                      : quota.failed
                      ? "Availability unavailable"
                      : !quota.enabled
                      ? "Try-On unavailable"
                      : quota.remaining === 0
                      ? "Daily limit reached"
                      : "Generate My Look"}
                </button>

                {loading && (
                  <div className="nx-vto-loading" role="status">
                    <div className="nx-vto-spinner" />
                    Generating your AI outfit preview...
                  </div>
                )}

                {error && (
                  <p className="nx-vto-error" role="alert">{error}</p>
                )}

                {result && (
                  <div className="nx-vto-result">
                    
                    <TryOnComparison
                      key={result.slice(-80)}
                      original={preview}
                      generated={result}
                    />

                    <SaveLook result={result} ticket={saveTicket} />
                    <div className="nx-vto-actions">
                      <a href={result} download={
                          result.startsWith("data:image/png")
                            ? "nexamart-tryon.png"
                            : "nexamart-tryon.jpg"
                        }>
                        Download Result
                      </a>

                      <button type="button" onClick={reset}>
                        Try Again
                      </button>
                    </div>
                  </div>
                )}

                <p className="nx-vto-tip">
                  AI-generated visual preview. Actual fit, color
                  and garment details may differ.
                </p>
              </>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
