import OutfitCart from "../components/common/OutfitCart";

import React, {
  useEffect,
  useRef,
  useState,
} from "react";

import { Link } from "react-router-dom";

import {
  FiArrowRight,
  FiCheck,
  FiCheckCircle,
  FiCloud,
  FiLayers,
  FiRefreshCw,
  FiSearch,
  FiShoppingBag,
  FiUser,
  FiAward,
} from "react-icons/fi";

import apiClient from "../api/client";
import { resolveMediaUrl } from "../utils/media";

import "../styles/complete-my-look.css";


function money(value) {
  if (value == null || !Number.isFinite(Number(value))) {
    return "Unavailable";
  }

  return `Rs. ${Number(value).toLocaleString("en-PK")}`;
}


function unpack(response) {
  return response.data?.data ?? response.data;
}


function ProductPhoto({ item }) {
  const [failed, setFailed] = useState(false);

  const color = item?.options?.[0]?.color_code;

  return (
    <div className="nlo-photo">
      {item?.image && !failed ? (
        <img
          src={resolveMediaUrl(item.image)}
          alt={item.name}
          loading="lazy"
          onError={() => setFailed(true)}
        />
      ) : (
        <div
          className="nlo-placeholder"
          style={{
            backgroundColor:
              /^#[a-f0-9]{6}$/i.test(color || "")
                ? color
                : "#e7e2d7",
          }}
        >
          <FiShoppingBag />
          <small>Photo coming soon</small>
        </div>
      )}
    </div>
  );
}


export default function CompleteMyLookPage() {

  const [products, setProducts] = useState([]);
  const [config, setConfig] = useState(null);

  const [selectedId, setSelectedId] = useState(null);
  const [variantId, setVariantId] = useState("");

  const [gender, setGender] = useState("");
  const [search, setSearch] = useState("");

  const [occasion, setOccasion] = useState("");
  const [budget, setBudget] = useState("");

  const [city, setCity] = useState("");
  const [temperature, setTemperature] = useState("");

  const [useProfile, setUseProfile] = useState(false);

  const [result, setResult] = useState(null);
  const [lookIndex, setLookIndex] = useState(0);

  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);

  const resultRef = useRef(null);
  const requestRef = useRef(null);

  const selected = products.find(
    item => item.id === selectedId
  );

  const selectedVariant = selected?.options?.find(
    option => String(option.variant_id) === variantId
  );

  const filtered = products.filter(item => {

    const matchesGender =
      !gender ||
      item.gender === gender ||
      (
        item.gender === "UNISEX" &&
        ["MEN", "WOMEN"].includes(gender)
      );

    const matchesSearch = [
      item.name,
      item.fabric,
      item.category,
    ].join(" ").toLowerCase().includes(
      search.trim().toLowerCase()
    );

    return matchesGender && matchesSearch;
  });

  const looks = result?.looks || [];
  const look = looks[lookIndex];

  useEffect(() => {

    const controller = new AbortController();

    async function load() {

      setLoading(true);
      setError("");

      try {

        const options = {
          signal: controller.signal,
          timeout: 20000,
        };

        const [settings, catalog] = await Promise.all([
          apiClient.get(
            "/outfit-recommender/config/",
            options,
          ),
          apiClient.get(
            "/outfit-recommender/products/",
            {
              ...options,
              params: { page_size: 60 },
            }
          ),
        ]);

        const configuration = unpack(settings);
        let data = unpack(catalog);

        if (
          !Array.isArray(configuration?.occasions) ||
          !Array.isArray(data?.results)
        ) {
          throw new Error("Invalid catalog response.");
        }

        const items = [...data.results];

        let currentPage = 1;

        while (data.next) {

          currentPage += 1;

          const next = await apiClient.get(
            "/outfit-recommender/products/",
            {
              ...options,
              params: {
                page_size: 60,
                page: currentPage,
              },
            }
          );

          data = unpack(next);

          if (!Array.isArray(data?.results)) {
            throw new Error("Invalid catalog page.");
          }

          items.push(...data.results);
        }

        if (!controller.signal.aborted) {
          setConfig(configuration);
          setProducts(items);
        }

      } catch (err) {

        if (!controller.signal.aborted) {
          setError(
            err.response?.data?.error?.message ||
            "Unable to load your styling studio."
          );
        }

      } finally {

        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    load();

    return () => {
      controller.abort();
      requestRef.current?.abort();
    };

  }, [retry]);


  function invalidate() {
    requestRef.current?.abort();
    setGenerating(false);
    setResult(null);
    setLookIndex(0);
    setError("");
  }


  function selectProduct(item) {

    invalidate();

    setSelectedId(item.id);

    const options = item.options || [];

    setVariantId(
      options.length === 1 &&
      options[0].variant_id != null
        ? String(options[0].variant_id)
        : ""
    );
  }


  async function generate(event) {

    event.preventDefault();

    if (!selected || generating) return;

    const needsVariant = selected.options?.some(
      item => item.variant_id != null
    );

    if (needsVariant && !variantId) {
      setError("Please select your preferred size and color.");
      return;
    }

    const controller = new AbortController();

    requestRef.current = controller;

    setGenerating(true);
    setError("");
    setResult(null);
    setLookIndex(0);

    try {

      const payload = {
        product_id: selected.id,
        use_profile: useProfile,
        limit: 5,
      };

      if (variantId) {
        payload.variant_id = Number(variantId);
      }

      if (occasion) {
        payload.occasion = occasion;
      }

      if (budget !== "") {
        payload.maximum_budget = Number(budget);
      }

      if (temperature !== "") {
        payload.temperature = Number(temperature);
      } else if (city) {
        payload.city = city;
      }

      const response = await apiClient.post(
        "/outfit-recommender/recommend/",
        payload,
        {
          timeout: 35000,
          signal: controller.signal,
        }
      );

      const data = unpack(response);

      if (!Array.isArray(data?.looks)) {
        throw new Error("Invalid outfit response.");
      }

      if (!controller.signal.aborted) {

        setResult(data);

        requestAnimationFrame(() => {
          resultRef.current?.scrollIntoView({
            behavior: "smooth",
            block: "start",
          });
        });
      }

    } catch (err) {

      if (!controller.signal.aborted) {

        const body = err.response?.data;

        setError(
          typeof body?.error === "string"
            ? body.error
            : body?.error?.message ||
              "Unable to generate an outfit. Please try again."
        );
      }

    } finally {

      if (!controller.signal.aborted) {
        setGenerating(false);
      }
    }
  }


  function reset() {

    invalidate();

    setSelectedId(null);
    setVariantId("");
    setSearch("");
    setGender("");
    setCity("");
    setTemperature("");
    setBudget("");
    setOccasion("");
    setUseProfile(false);
  }


  return (
    <main className="nlo-page">

      <section className="nlo-hero">

        <div className="nlo-hero-content">

          <Link to="/fashion-studio" className="nlo-brand">
            NEXAMART / AI FASHION STUDIO
          </Link>

          <h1>
            Complete
            <br />
            <em>My Look.</em>
          </h1>

          <p>
            Start with one piece. Discover a coordinated
            outfit for your occasion, weather and budget.
          </p>

          <a href="#nlo-catalog" className="nlo-gold">
            Start Styling <FiArrowRight />
          </a>

        </div>

      </section>

      <div className="nlo-container">

        <div className="nlo-steps">
          <span>01 &nbsp; Choose a piece</span>
          <span>02 &nbsp; Personalize</span>
          <span>03 &nbsp; Discover your look</span>
        </div>

        {loading && (
          <div className="nlo-message" role="status">
            <FiRefreshCw className="nlo-spin" />
            Preparing your wardrobe...
          </div>
        )}

        {!loading && !config && error && (
          <div className="nlo-message" role="alert">
            <p>{error}</p>
            <button
              className="nlo-button"
              onClick={() => setRetry(value => value + 1)}
            >
              Try Again
            </button>
          </div>
        )}

        {!loading && config && (

          <>

            <section className="nlo-section" id="nlo-catalog">

              <span className="nlo-kicker">
                01 / THE COLLECTION
              </span>

              <h2>Choose your starting piece.</h2>

              <div className="nlo-toolbar">

                <div className="nlo-tabs">

                  {[
                    ["", "All"],
                    ["MEN", "Men"],
                    ["WOMEN", "Women"],
                    ["KIDS", "Kids"],
                    ["UNISEX", "Unisex"],
                  ].map(([value, label]) => (

                    <button
                      type="button"
                      key={label}
                      aria-pressed={gender === value}
                      onClick={() => setGender(value)}
                    >
                      {label}
                    </button>

                  ))}

                </div>

                <label className="nlo-search">
                  <FiSearch />
                  <input
                    value={search}
                    placeholder="Search your collection"
                    aria-label="Search products"
                    onChange={e => setSearch(e.target.value)}
                  />
                </label>

              </div>

              <p className="nlo-muted">
                {filtered.length} pieces available
              </p>

              <div className="nlo-catalog">

                {filtered.map(item => (

                  <button
                    type="button"
                    key={item.id}
                    className="nlo-card"
                    aria-pressed={selectedId === item.id}
                    onClick={() => selectProduct(item)}
                  >

                    <ProductPhoto item={item} />

                    {selectedId === item.id && (
                      <span className="nlo-selected">
                        <FiCheck /> Selected
                      </span>
                    )}

                    <div className="nlo-card-info">

                      <small>{item.category}</small>

                      <strong>{item.name}</strong>

                      <span>{money(item.price)}</span>

                    </div>

                  </button>

                ))}

              </div>

              {!filtered.length && (
                <p className="nlo-message">
                  No matching products found.
                </p>
              )}

            </section>

            <form
              className="nlo-settings"
              onSubmit={generate}
            >

              <div className="nlo-setting-head">

                <div>
                  <span className="nlo-kicker">
                    02 / YOUR PREFERENCES
                  </span>

                  <h2>Make it yours.</h2>
                </div>

                <button
                  type="button"
                  className="nlo-reset"
                  onClick={reset}
                >
                  <FiRefreshCw /> Reset
                </button>

              </div>

              {selected ? (

                <div className="nlo-current">

                  <ProductPhoto
                    key={selected.id}
                    item={selected}
                  />

                  <div>
                    <small>YOUR STARTING PIECE</small>
                    <h3>{selected.name}</h3>
                    <strong>
                      {money(selectedVariant?.price ?? selected.price)}
                    </strong>
                  </div>

                  {selected.options?.some(
                    option => option.variant_id != null
                  ) && (

                    <label>
                      Size &amp; Color

                      <select
                        required
                        value={variantId}
                        onChange={e => {
                          invalidate();
                          setVariantId(e.target.value);
                        }}
                      >

                        <option value="">Choose variant</option>

                        {selected.options.map(option => (

                          <option
                            key={option.variant_id}
                            value={option.variant_id}
                          >
                            {[
                              option.color,
                              option.size,
                              money(option.price),
                            ].filter(Boolean).join(" / ")}
                          </option>

                        ))}

                      </select>

                    </label>

                  )}

                </div>

              ) : (

                <a className="nlo-empty" href="#nlo-catalog">
                  <FiShoppingBag />
                  Select a product to begin
                </a>

              )}

              <h3>What's the occasion?</h3>

              <div className="nlo-occasions">

                {config.occasions.map(item => (

                  <button
                    type="button"
                    key={item.value}
                    aria-pressed={occasion === item.value}
                    onClick={() => {
                      invalidate();
                      setOccasion(
                        occasion === item.value ? "" : item.value
                      );
                    }}
                  >
                    {occasion === item.value && <FiCheck />}
                    {item.label}
                  </button>

                ))}

              </div>

              <div className="nlo-fields">

                <label>

                  Your city

                  <select
                    value={city}
                    disabled={temperature !== ""}
                    onChange={e => {
                      invalidate();
                      setCity(e.target.value);
                    }}
                  >

                    <option value="">Select city</option>

                    {config.cities.map(item => (
                      <option key={item} value={item}>
                        {item}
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
                    value={temperature}
                    placeholder="Optional override"
                    onChange={e => {
                      invalidate();
                      setTemperature(e.target.value);
                    }}
                  />

                </label>

                <label>

                  Maximum budget (PKR)

                  <input
                    type="number"
                    min="0"
                    max="9999999999.99"
                    step="0.01"
                    placeholder="Optional"
                    value={budget}
                    onChange={e => {
                      invalidate();
                      setBudget(e.target.value);
                    }}
                  />

                </label>

              </div>

              <div className="nlo-budget">

                <div>
                  <span>Complete outfit budget</span>
                  <strong>
                    {budget === ""
                      ? useProfile
                        ? "Use saved budget if available"
                        : "No limit"
                      : money(budget)}
                  </strong>
                </div>

                <input
                  type="range"
                  min="0"
                  max={Math.max(50000, Number(budget) || 0)}
                  step="1"
                  aria-label="Maximum outfit budget"
                  value={budget === "" ? 12000 : Number(budget)}
                  onChange={e => {
                    invalidate();
                    setBudget(e.target.value);
                  }}
                />

                <div>
                  <small>Rs. 0</small>
                  <small>{money(Math.max(50000, Number(budget) || 0))}</small>
                </div>

              </div>

              <label className="nlo-profile">

                <FiUser />

                <span>
                  <strong>Use my Fashion Profile</strong>
                  <small>
                    Include saved colors, fabrics, sizing and preferences.
                  </small>
                </span>

                <input
                  type="checkbox"
                  checked={useProfile}
                  onChange={e => {
                    invalidate();
                    setUseProfile(e.target.checked);
                  }}
                />

              </label>

              <Link
                className="nlo-profile-link"
                to="/fashion-profile"
              >
                Manage Fashion Profile
              </Link>

              {error && (
                <p className="nlo-error" role="alert">{error}</p>
              )}

              <button
                type="submit"
                className="nlo-button nlo-generate"
                disabled={!selected || generating}
              >

                {generating ? (
                  <>
                    <FiRefreshCw className="nlo-spin" />
                    Styling your outfit...
                  </>
                ) : (
                  <>
                    <FiLayers />
                    Complete My Look
                    <FiArrowRight />
                  </>
                )}

              </button>

            </form>

          </>

        )}

        <div ref={resultRef} className="nlo-result-anchor">

          {result && (

            <section className="nlo-section">

              <span className="nlo-kicker">
                03 / YOUR PERSONAL EDIT
              </span>

              <h2>Styled for you.</h2>

              {result.weather?.temperature != null && (

                <div className="nlo-weather">

                  <FiCloud />

                  <strong>
                    {result.weather.city || "Manual weather"}
                  </strong>

                  <span>
                    {result.weather.temperature}&deg;C
                  </span>

                  <span>{result.weather.condition}</span>

                  {result.weather.mode === "live" && (
                    <a
                      href="https://open-meteo.com/"
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Weather by Open-Meteo
                    </a>
                  )}

                </div>

              )}

              {result.weather?.warning && (
                <p className="nlo-muted">
                  {result.weather.warning}
                </p>
              )}

              {result.profile_requested && (
                <p className="nlo-muted">
                  {result.profile_used
                    ? "Your Fashion Profile was included."
                    : "No enabled Fashion Profile was available."}
                </p>
              )}

              {!look ? (

                <div className="nlo-message">

                  <FiShoppingBag />

                  <h3>No complete look found</h3>

                  <p>
                    Try a different starting piece or increase
                    your budget.
                  </p>

                  <button
                    type="button"
                    className="nlo-button"
                    onClick={() => {
                      document.querySelector(".nlo-settings")
                        ?.scrollIntoView({ behavior: "smooth" });
                    }}
                  >
                    Adjust Preferences
                  </button>

                </div>

              ) : (

                <>

                  <div className="nlo-tabs">

                    {looks.map((item, index) => (

                      <button
                        type="button"
                        key={index}
                        aria-pressed={lookIndex === index}
                        onClick={() => setLookIndex(index)}
                      >
                        {index === 0
                          ? "Best Match"
                          : `Look ${index + 1}`}
                      </button>

                    ))}

                  </div>

                  <div className="nlo-result">

                    <div className="nlo-result-head">

                      <div>
                        <span>
                          <FiAward />
                          {lookIndex === 0
                            ? " RECOMMENDED LOOK"
                            : " ALTERNATIVE LOOK"}
                        </span>

                        <h2>
                          {result.occasion
                            ? result.occasion.charAt(0).toUpperCase()
                              + result.occasion.slice(1)
                            : "Personal"} Edit
                        </h2>

                      </div>

                      <div className="nlo-score">
                        <strong>{Math.round(look.score)}%</strong>
                        <small>Style Match</small>
                      </div>

                    </div>

                    <div className="nlo-outfit">

                      {[
                        {
                          ...result.base_product,
                          price: result.base_price,
                          recommended_color: result.base_color,
                          starting: true,
                        },
                        ...look.items,
                      ].map(item => (

                        <article className="nlo-piece" key={item.id}>

                          <ProductPhoto item={item} />

                          <div className="nlo-piece-body">

                            <small>
                              {item.starting
                                ? "YOUR PIECE"
                                : item.role.replaceAll("_", " ")}
                            </small>

                            <h3>{item.name}</h3>

                            <strong>{money(item.price)}</strong>

                            <p>
                              {item.recommended_color || "Color unavailable"}
                            </p>

                            {!item.starting && (
                              <div className="nlo-reasons">

                                {(item.reasons || []).slice(0, 4).map(
                                  (reason, index) => (
                                    <div key={index}>
                                      <FiCheckCircle />
                                      {reason}
                                    </div>
                                  )
                                )}

                                {(item.considerations || []).map(
                                  (reason, index) => (
                                    <p key={index}>{reason}</p>
                                  )
                                )}

                              </div>
                            )}

                            <Link
                              to={`/products/${encodeURIComponent(item.slug)}`}
                            >
                              View Product <FiArrowRight />
                            </Link>

                          </div>

                        </article>

                      ))}

                    </div>

                    <div className="nlo-total">

                      <div>
                        <small>COMPLETE OUTFIT</small>
                        <strong>{money(look.total_price)}</strong>
                      </div>

                      {look.remaining_budget != null && (
                        <div>
                          <small>REMAINING BUDGET</small>
                          <strong>{money(look.remaining_budget)}</strong>
                        </div>
                      )}

                      <div>
                        <small>TOTAL PIECES</small>
                        <strong>{look.items.length + 1}</strong>
                      </div>

                    </div>

                  </div>

                  <OutfitCart
                    key={JSON.stringify([
                      result.base_product.id,
                      result.base_variant_id,
                      lookIndex,
                      look.items.map(item => item.id),
                    ])}
                    result={result}
                    look={look}
                  />

                  <p className="nlo-muted">{result.notice}</p>

                  <p className="nlo-muted">
                    Match percentages represent styling scores.
                    Confirm each product's size before purchasing.
                  </p>

                </>

              )}

            </section>

          )}

        </div>

      </div>

    </main>
  );
}
