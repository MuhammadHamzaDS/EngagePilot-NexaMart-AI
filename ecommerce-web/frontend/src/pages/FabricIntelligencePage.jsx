import React, { useEffect, useState } from "react";

import {
  Link,
  useSearchParams,
} from "react-router-dom";

import {
  FiArrowRight,
  FiCloud,
  FiSun,
  FiWind,
  FiDroplet,
  FiLayers,
  FiGrid,
  FiColumns,
  FiCheck,
  FiShoppingBag,
  FiRefreshCw,
  FiUser,
  FiMapPin,
} from "react-icons/fi";

import apiClient from "../api/client";
import "../styles/fabric-intelligence.css";

const BASE = "/fabric-intelligence/";

const fabricColors = {
  Cotton: "#D9C8AC",
  Lawn: "#A8BFA5",
  Linen: "#DAD2BF",
  Silk: "#B98991",
  Chiffon: "#C1AFCE",
  Khaddar: "#9D7954",
  Karandi: "#94765E",
  Velvet: "#68354A",
  Wool: "#9E9990",
  Denim: "#426381",
  Organza: "#D9B8B3",
  Georgette: "#B18F9D",
  Satin: "#C7A873",
  Cambric: "#B6C9BF",
  Jacquard: "#A48357",
  Jersey: "#69877A",
  Rayon: "#A9BCD0",
  Polyester: "#87939D",
  Fleece: "#BCAFA0",
  Boski: "#E3D2AA",
};

function unpack(response) {
  return response.data?.data ?? response.data;
}

function errorMessage(error) {
  const body = error.response?.data;

  return (
    (typeof body?.error === "string" && body.error) ||
    body?.error?.message ||
    (typeof body?.detail === "string" && body.detail) ||
    "Unable to complete your request. Please try again."
  );
}

function FabricCard({ fabric, onSelect }) {
  return (
    <article className="nfi-fabric">

      <div
        className="nfi-texture"
        style={{
          backgroundColor: fabricColors[fabric.name] || "#c6b798",
        }}
      >
        <FiLayers />
      </div>

      <div className="nfi-fabric-content">

        <small>{fabric.seasons?.join(" / ")}</small>

        <h3>{fabric.name}</h3>

        <p>{fabric.description}</p>

        <div className="nfi-trait">
          <span>Breathability</span>
          <strong>{fabric.breathability}</strong>
        </div>

        <div className="nfi-trait">
          <span>Warmth</span>
          <strong>{fabric.warmth}</strong>
        </div>

        <div className="nfi-trait">
          <span>Texture</span>
          <strong>{fabric.texture}</strong>
        </div>

        {fabric.reasons?.length > 0 && (
          <div className="nfi-reasons">
            {fabric.reasons.map(reason => (
              <span key={reason}>
                <FiCheck /> {reason}
              </span>
            ))}
          </div>
        )}

        <button
          type="button"
          className="nfi-text-button"
          onClick={() => onSelect(fabric)}
        >
          Explore fabric <FiArrowRight />
        </button>

      </div>

    </article>
  );
}

export default function FabricIntelligencePage() {

  const [params] = useSearchParams();

  const [fabrics, setFabrics] = useState([]);
  const [cities, setCities] = useState([]);
  const [occasions, setOccasions] = useState([]);

  const [tab, setTab] = useState("finder");

  const [city, setCity] = useState("Sahiwal");
  const [weather, setWeather] = useState(null);
  const [weatherLoading, setWeatherLoading] = useState(false);
  const [weatherError, setWeatherError] = useState("");

  const [mode, setMode] = useState("live");
  const [temperature, setTemperature] = useState("");

  const [collection, setCollection] = useState("");
  const [season, setSeason] = useState("");
  const [occasion, setOccasion] = useState("");
  const [fabric, setFabric] = useState("");
  const [clothing, setClothing] = useState("");
  const [minimum, setMinimum] = useState("");
  const [maximum, setMaximum] = useState("");
  const [useProfile, setUseProfile] = useState(false);

  const [first, setFirst] = useState("Cotton");
  const [second, setSecond] = useState("Lawn");

  const [comparison, setComparison] = useState(null);
  const [selected, setSelected] = useState(null);
  const [result, setResult] = useState(null);
  const [search, setSearch] = useState("");

  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");

  const requestedFabric = params.get("fabric") || "";

  useEffect(() => {

    let alive = true;

    async function initialize() {
      setLoading(true);

      try {

        const [fabricResponse, cityResponse] = await Promise.all([
          apiClient.get(BASE + "fabrics/"),
          apiClient.get(BASE + "cities/"),
        ]);

        const library = unpack(fabricResponse);
        const locations = unpack(cityResponse);

        if (!Array.isArray(library?.fabrics)) {
          throw new Error("Invalid fabric library.");
        }

        if (alive) {

          setFabrics(library.fabrics);
          setOccasions(library.occasions || []);
          setCities(locations.cities || []);

          const match = library.fabrics.find(
            item => item.name.toLowerCase() ===
              requestedFabric.toLowerCase()
          );

          if (match) {
            setSelected(match);
            setFabric(match.name);
            setTab("library");
          }
        }

      } catch (err) {
        if (alive) setError(errorMessage(err));
      } finally {
        if (alive) setLoading(false);
      }
    }

    initialize();

    return () => {
      alive = false;
    };

  }, [requestedFabric]);

  useEffect(() => {

    if (mode !== "live" || !cities.includes(city)) {
      return;
    }

    let alive = true;

    setWeatherLoading(true);
    setWeather(null);
    setWeatherError("");

    apiClient.get(BASE + "weather/", {
      params: { city },
      timeout: 15000,
    }).then(response => {

      if (alive) {
        setWeather(unpack(response).weather);
      }

    }).catch(() => {

      if (alive) {
        setWeatherError(
          "Live weather unavailable. You can enter temperature manually."
        );
      }

    }).finally(() => {
      if (alive) setWeatherLoading(false);
    });

    return () => {
      alive = false;
    };

  }, [city, mode, cities]);

  function explore(item) {
    setSelected(item);
    setTab("library");

    requestAnimationFrame(() => {
      document.getElementById("nfi-detail")?.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
    });
  }

  async function recommend(event) {

    event.preventDefault();

    if (working) return;

    setError("");
    setResult(null);

    if (
      minimum !== "" &&
      maximum !== "" &&
      Number(minimum) > Number(maximum)
    ) {
      setError("Maximum budget must be greater than minimum budget.");
      return;
    }

    if (mode === "manual" && temperature === "") {
      setError("Enter a temperature.");
      return;
    }

    setWorking(true);

    try {

      const payload = {
        collection,
        season,
        occasion,
        fabric,
        clothing_type: clothing,
        use_profile: useProfile,
      };

      if (mode === "live") {
        payload.city = city;
      }

      if (mode === "manual") {
        payload.temperature = Number(temperature);
      }

      if (minimum !== "") {
        payload.minimum_budget = minimum;
      }

      if (maximum !== "") {
        payload.maximum_budget = maximum;
      }

      const response = await apiClient.post(
        BASE + "recommend/",
        payload,
        { timeout: 25000 }
      );

      const data = unpack(response);

      if (!Array.isArray(data?.recommended_fabrics)) {
        throw new Error("Invalid recommendation response.");
      }

      setResult(data);

      if (data.weather?.mode === "live") {
        setWeather(data.weather);
        setWeatherError("");
      }

      requestAnimationFrame(() => {
        document.getElementById("nfi-results")?.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      });

    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setWorking(false);
    }
  }

  async function compare() {

    if (working) return;

    setComparison(null);
    setError("");

    if (first === second) {
      setError("Select two different fabrics.");
      return;
    }

    setWorking(true);

    try {

      const response = await apiClient.post(
        BASE + "compare/",
        { first, second }
      );

      setComparison(unpack(response));

    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setWorking(false);
    }
  }

  const filtered = fabrics.filter(item =>
    item.name.toLowerCase().includes(search.trim().toLowerCase())
  );

  if (loading) {
    return (
      <div className="nfi-loading">
        <FiRefreshCw />
        Preparing your fabric studio...
      </div>
    );
  }

  return (
    <main className="nfi-page">
      <div className="nfi-container">

        <div className="nfi-breadcrumb">
          <Link to="/fashion-studio">Fashion Studio</Link>
          <span>/</span>
          Fabric Intelligence
        </div>

        <header className="nfi-hero">

          <div className="nfi-hero-copy">

            <span>NEXAMART / MATERIAL INTELLIGENCE</span>

            <h1>
              Feel the
              <br />
              <em>difference.</em>
            </h1>

            <p>
              Discover fabrics for your lifestyle,
              your climate and your personal style.
            </p>

            <div className="nfi-hero-stats">
              <div>
                <strong>{fabrics.length}</strong>
                <small>Fabrics</small>
              </div>
              <div>
                <strong>{cities.length}</strong>
                <small>Cities</small>
              </div>
              <div>
                <strong>{occasions.length}</strong>
                <small>Occasions</small>
              </div>
            </div>

          </div>

          <div className="nfi-hero-image">
            <img
              src="/fashion/collections/women.png"
              alt="NexaMart elegant fabric collection"
            />
          </div>

        </header>

        <nav className="nfi-tabs">

          {[
            ["finder", "Fabric Finder", FiLayers],
            ["library", "Fabric Library", FiGrid],
            ["compare", "Compare Fabrics", FiColumns],
          ].map(([id, title, Icon]) => (
            <button
              type="button"
              key={id}
              className={tab === id ? "active" : ""}
              onClick={() => {
                setTab(id);
                setError("");
              }}
              disabled={working}
            >
              <Icon />
              {title}
            </button>
          ))}

        </nav>

        {error && (
          <div className="nfi-error" role="alert">
            {error}
          </div>
        )}

        {tab === "finder" && (
          <>
            <div className="nfi-layout">

              <section className="nfi-panel">

                <span className="nfi-kicker">
                  YOUR PERSONAL PREFERENCES
                </span>

                <h2>Find your fabric</h2>

                <form onSubmit={recommend}>

                  <fieldset
                    className="nfi-fields"
                    disabled={working}
                    onChange={() => setResult(null)}
                  >

                    <label className="nfi-profile">

                      <FiUser />

                      <div>
                        <strong>Use my Fashion Profile</strong>
                        <p>
                          Include your saved preferences when
                          personalization is enabled.
                        </p>
                      </div>

                      <input
                        type="checkbox"
                        checked={useProfile}
                        onChange={event =>
                          setUseProfile(event.target.checked)
                        }
                      />

                    </label>

                    <div className="nfi-inputs">

                      <label>
                        Collection

                        <select
                          value={collection}
                          onChange={e => setCollection(e.target.value)}
                        >
                          <option value="">All collections</option>
                          <option value="MEN">Men</option>
                          <option value="WOMEN">Women</option>
                          <option value="KIDS">Kids</option>
                          <option value="UNISEX">Unisex</option>
                        </select>
                      </label>

                      <label>
                        Clothing style

                        <select
                          value={clothing}
                          onChange={e => setClothing(e.target.value)}
                        >
                          <option value="">Any style</option>
                          <option value="EASTERN">Eastern</option>
                          <option value="WESTERN">Western</option>
                          <option value="BOTH">Both</option>
                        </select>
                      </label>

                      <label>
                        Occasion

                        <select
                          value={occasion}
                          onChange={e => setOccasion(e.target.value)}
                        >
                          <option value="">Any occasion</option>

                          {occasions.map(item => (
                            <option key={item} value={item}>
                              {item}
                            </option>
                          ))}
                        </select>
                      </label>

                      <label>
                        Season

                        <select
                          value={season}
                          onChange={e => setSeason(e.target.value)}
                        >
                          <option value="">Any season</option>
                          <option value="SUMMER">Summer</option>
                          <option value="WINTER">Winter</option>
                          <option value="ALL_SEASON">All Season</option>
                        </select>
                      </label>

                      <label>
                        Minimum budget (Rs.)

                        <input
                          type="number"
                          min="0"
                          step="0.01"
                          placeholder="2000"
                          value={minimum}
                          onChange={e => setMinimum(e.target.value)}
                        />
                      </label>

                      <label>
                        Maximum budget (Rs.)

                        <input
                          type="number"
                          min="0"
                          step="0.01"
                          placeholder="10000"
                          value={maximum}
                          onChange={e => setMaximum(e.target.value)}
                        />
                      </label>

                    </div>

                    <label className="nfi-field">
                      Specific fabric (optional)

                      <select
                        value={fabric}
                        onChange={e => setFabric(e.target.value)}
                      >
                        <option value="">Recommend for me</option>

                        {fabrics.map(item => (
                          <option key={item.name} value={item.name}>
                            {item.name}
                          </option>
                        ))}
                      </select>

                    </label>

                    <button
                      type="submit"
                      className="nfi-primary"
                      disabled={working}
                    >
                      <FiLayers />

                      {working
                        ? "Finding your fabrics..."
                        : "Discover My Fabrics"}

                      <FiArrowRight />
                    </button>

                  </fieldset>

                </form>

              </section>

              <aside className="nfi-weather">

                <span>WEATHER INTELLIGENCE</span>

                <h2>Your local climate</h2>

                <div className="nfi-weather-modes">

                  {[
                    ["live", "Live weather"],
                    ["manual", "Manual"],
                    ["none", "Skip"],
                  ].map(([id, name]) => (
                    <button
                      key={id}
                      type="button"
                      disabled={working}
                      className={mode === id ? "active" : ""}
                      onClick={() => {
                        setMode(id);
                        setResult(null);
                        setError("");
                      }}
                    >
                      {name}
                    </button>
                  ))}

                </div>

                {mode === "live" && (
                  <>
                    <label>
                      <FiMapPin /> Select city

                      <select
                        value={city}
                        disabled={working}
                        onChange={event => {
                          setCity(event.target.value);
                          setResult(null);
                        }}
                      >
                        {cities.map(item => (
                          <option key={item} value={item}>
                            {item}
                          </option>
                        ))}
                      </select>

                    </label>

                    {weatherLoading && <p>Loading weather...</p>}

                    {weatherError && <p>{weatherError}</p>}

                    {weather && (
                      <>
                        <div className="nfi-temperature">

                          {weather.weather_code === 0
                            ? <FiSun />
                            : <FiCloud />}

                          <strong>
                            {Math.round(weather.temperature)}°C
                          </strong>

                        </div>

                        <h3>{weather.condition}</h3>

                        <p>{weather.city}, Pakistan</p>

                        <div className="nfi-weather-grid">

                          <div>
                            <FiSun />
                            <small>Feels like</small>
                            <strong>{weather.feels_like}°C</strong>
                          </div>

                          <div>
                            <FiDroplet />
                            <small>Humidity</small>
                            <strong>{weather.humidity}%</strong>
                          </div>

                          <div>
                            <FiWind />
                            <small>Wind</small>
                            <strong>{weather.wind_speed} km/h</strong>
                          </div>

                        </div>

                        <small className="nfi-weather-source">
                          {weather.observed_at?.replace("T", " ")}
                          {" "}PKT
                          {weather.cached ? " · Cached" : ""}
                        </small>

                        <a
                          href="https://open-meteo.com/"
                          target="_blank"
                          rel="noreferrer"
                        >
                          Weather data by Open-Meteo
                        </a>

                      </>
                    )}
                  </>
                )}

                {mode === "manual" && (
                  <label>
                    Enter temperature in °C

                    <input
                      type="number"
                      min="-50"
                      max="60"
                      step="0.1"
                      value={temperature}
                      disabled={working}
                      placeholder="Example: 38"
                      onChange={e => {
                        setTemperature(e.target.value);
                        setResult(null);
                      }}
                    />

                  </label>
                )}

                {mode === "none" && (
                  <p>
                    Recommendations will use your selected
                    preferences without weather data.
                  </p>
                )}

              </aside>

            </div>

            {result && (

              <div id="nfi-results">

                <section className="nfi-panel">

                  <span className="nfi-kicker">
                    YOUR PERSONAL MATERIAL EDIT
                  </span>

                  <h2>Recommended for you</h2>

                  <div className="nfi-stats">

                    <div>
                      <strong>
                        {result.statistics?.recommended_fabrics}
                      </strong>
                      <span>Recommended fabrics</span>
                    </div>

                    <div>
                      <strong>
                        {result.statistics?.matched_products}
                      </strong>
                      <span>Matching products</span>
                    </div>

                    <div>
                      <strong>
                        {result.statistics?.available_units}
                      </strong>
                      <span>Available units</span>
                    </div>

                  </div>

                  {result.profile_used && (
                    <p className="nfi-notice">
                      Your saved Fashion Profile was included.
                    </p>
                  )}

                  {result.weather_guidance?.map(item => (
                    <div className="nfi-notice" key={item}>
                      <FiCheck /> {item}
                    </div>
                  ))}

                  <div className="nfi-grid">
                    {result.recommended_fabrics
                      .slice(0, 6)
                      .map(item => (
                        <FabricCard
                          key={item.name}
                          fabric={item}
                          onSelect={explore}
                        />
                      ))}
                  </div>

                  <p className="nfi-muted">{result.notice}</p>

                </section>

                <section className="nfi-panel">

                  <span className="nfi-kicker">
                    SHOP YOUR RECOMMENDATIONS
                  </span>

                  <h2>Pieces you may love</h2>

                  {!result.products?.length && (
                    <p>
                      No matching products are currently available.
                      Try another fabric or budget.
                    </p>
                  )}

                  <div className="nfi-product-grid">

                    {result.products?.map(product => (

                      <Link
                        key={product.id}
                        to={`/products/${encodeURIComponent(product.slug)}`}
                        className="nfi-product"
                      >

                        <div className="nfi-product-image">

                          {product.image ? (
                            <img
                              src={product.image}
                              alt={product.name}
                              loading="lazy"
                            />
                          ) : (
                            <FiShoppingBag />
                          )}

                        </div>

                        <div className="nfi-product-body">

                          <small>{product.fabric}</small>

                          <h3>{product.name}</h3>

                          <strong>
                            {product.has_variants ? "From " : ""}
                            Rs. {Number(product.price).toLocaleString("en-PK")}
                          </strong>

                          <span>
                            {product.available_stock} available
                          </span>

                        </div>

                      </Link>

                    ))}

                  </div>

                </section>

              </div>
            )}

          </>
        )}

        {tab === "library" && (
          <section className="nfi-panel">

            <span className="nfi-kicker">
              THE MATERIAL COLLECTION
            </span>

            <h2>Explore our fabric library</h2>

            <input
              className="nfi-search"
              placeholder="Search Cotton, Lawn, Silk..."
              aria-label="Search fabrics"
              value={search}
              onChange={e => setSearch(e.target.value)}
            />

            {selected && (
              <div className="nfi-detail" id="nfi-detail">

                <div
                  className="nfi-detail-texture nfi-texture"
                  style={{
                    backgroundColor: fabricColors[selected.name],
                  }}
                >
                  <FiLayers />
                </div>

                <div>

                  <span className="nfi-kicker">
                    FABRIC DETAILS
                  </span>

                  <h2>{selected.name}</h2>

                  <p>{selected.description}</p>

                  <h4>Suitable occasions</h4>
                  <p>{selected.occasions?.join(", ")}</p>

                  <h4>Care guidance</h4>
                  <p>{selected.care_guidance}</p>

                  <h4>Texture</h4>
                  <p>{selected.texture}</p>

                  <button
                    type="button"
                    className="nfi-primary"
                    onClick={() => {
                      setFabric(selected.name);
                      setTab("finder");
                      setResult(null);
                    }}
                  >
                    Find matching clothes <FiArrowRight />
                  </button>

                </div>

              </div>
            )}

            <div className="nfi-grid">

              {filtered.map(item => (
                <FabricCard
                  key={item.name}
                  fabric={item}
                  onSelect={explore}
                />
              ))}

            </div>

            {!filtered.length && <p>No fabrics found.</p>}

            <p className="nfi-muted">
              Swatches are illustrative. Actual texture and color
              vary by fabric composition and construction.
            </p>

          </section>
        )}

        {tab === "compare" && (

          <section className="nfi-panel">

            <span className="nfi-kicker">
              SIDE BY SIDE
            </span>

            <h2>Compare two fabrics</h2>

            <div className="nfi-inputs">

              {[
                [first, setFirst, "First fabric"],
                [second, setSecond, "Second fabric"],
              ].map(([value, setter, label]) => (

                <label key={label}>
                  {label}

                  <select
                    value={value}
                    disabled={working}
                    onChange={e => {
                      setter(e.target.value);
                      setComparison(null);
                    }}
                  >
                    {fabrics.map(item => (
                      <option key={item.name} value={item.name}>
                        {item.name}
                      </option>
                    ))}
                  </select>

                </label>
              ))}

            </div>

            <button
              className="nfi-primary"
              type="button"
              onClick={compare}
              disabled={working}
            >
              <FiColumns />
              {working ? "Comparing..." : "Compare Fabrics"}
            </button>

            {comparison && (

              <div className="nfi-comparison">

                <div className="nfi-table-wrap">

                  <table>

                    <thead>
                      <tr>
                        <th>Property</th>
                        <th>{comparison.first.name}</th>
                        <th>{comparison.second.name}</th>
                      </tr>
                    </thead>

                    <tbody>

                      {[
                        ["Breathability", "breathability"],
                        ["Warmth", "warmth"],
                        ["Texture", "texture"],
                        ["Seasons", "seasons"],
                        ["Occasions", "occasions"],
                        ["Care guidance", "care_guidance"],
                      ].map(([label, key]) => (
                        <tr key={key}>

                          <th>{label}</th>

                          {[comparison.first, comparison.second].map(item => (
                            <td key={item.name}>
                              {Array.isArray(item[key])
                                ? item[key].join(", ")
                                : item[key]}
                            </td>
                          ))}

                        </tr>
                      ))}

                    </tbody>

                  </table>

                </div>

                <p className="nfi-muted">
                  {comparison.notice}
                </p>

              </div>
            )}

          </section>

        )}

      </div>
    </main>
  );
}
