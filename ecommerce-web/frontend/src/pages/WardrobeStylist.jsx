import { SaveLook } from "./WardrobeLookbook";

import React, { useEffect, useRef, useState } from "react";

import {
  FiSun,
  FiHeart,
  FiLayers,
  FiRefreshCw,
  FiCheckCircle,
  FiCloud,
  FiArrowRight,
  FiAlertCircle,
  FiMapPin,
  FiStar,
  FiShoppingBag
} from "react-icons/fi";

import api from "../api/client";
import "./WardrobeStylist.css";

const CITIES = ["Sahiwal", "Lahore", "Karachi", "Islamabad", "Rawalpindi", "Faisalabad", "Multan", "Peshawar", "Quetta", "Gujranwala", "Sialkot", "Bahawalpur", "Okara", "Chichawatni", "Pakpattan", "Vehari", "Khanewal", "Sargodha", "Hyderabad", "Murree"];
const OCCASIONS = ["casual", "office", "wedding", "eid", "party", "formal", "everyday", "traditional"];

function title(value) {
  if (!value) return "";
  return String(value)
    .replaceAll("_", " ")
    .replace(/\b\w/g, c => c.toUpperCase());
}

function percentage(value) {
  const number = Number(value);

  if (value == null || !Number.isFinite(number)) {
    return "N/A";
  }

  return `${Math.round(number * 10) / 10}%`;
}

function list(value) {
  return Array.isArray(value) ? value : [];
}

function description(value) {
  if (typeof value === "string") return value;

  return value?.message ||
    value?.reason ||
    value?.description ||
    value?.name ||
    "";
}

export default function WardrobeStylist({
  onLookSaved,
  PrivateImage,
  refresh,
  message
}) {
  const [occasion, setOccasion] = useState("");
  const [weatherMode, setWeatherMode] = useState("none");
  const [city, setCity] = useState(
    CITIES.includes("Sahiwal") ? "Sahiwal" : CITIES[0] || ""
  );
  const [temperature, setTemperature] = useState("25");
  const [limit, setLimit] = useState(3);
  const [favorites, setFavorites] = useState(true);
  const [rotation, setRotation] = useState(true);
  const [accessories, setAccessories] = useState(true);
  const [clothes, setClothes] = useState([]);
  const [baseItem, setBaseItem] = useState("");
  const [result, setResult] = useState(null);
  const [selected, setSelected] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [catalogError, setCatalogError] = useState("");

  const resultRef = useRef(null);
  const requestRef = useRef(null);

  useEffect(() => {
    const controller = new AbortController();

    requestRef.current?.abort();
    setLoading(false);
    setResult(null);
    setError("");
    setCatalogError("");
    setClothes([]);

    async function loadClothes() {
      try {
        let page = 1;
        let rows = [];
        let more = true;

        while (more && !controller.signal.aborted) {
          const response = await api.get(
            "/digital-wardrobe/items/",
            {
              params: {
                available: true,
                archived: false,
                page_size: 100,
                page
              },
              signal: controller.signal
            }
          );

          const data = response.data?.data ?? response.data;

          rows = rows.concat(
            Array.isArray(data) ? data : list(data.results)
          );

          more = Boolean(data.next);
          page += 1;
        }

        if (controller.signal.aborted) return;

        setClothes(rows);

        setBaseItem(old =>
          rows.some(item => String(item.id) === old)
            ? old
            : ""
        );

      } catch (err) {
        if (!controller.signal.aborted) {
          setBaseItem("");
          setCatalogError(message(err));
        }
      }
    }

    loadClothes();

    return () => {
      controller.abort();
      requestRef.current?.abort();
    };
  }, [refresh, message]);

  async function generate(event) {
    event.preventDefault();

    if (loading) return;

    const payload = {
      limit: Number(limit),
      prefer_favorites: favorites,
      avoid_recent: rotation,
      include_accessories: accessories
    };

    if (occasion) payload.occasion = occasion;
    if (baseItem) payload.item_id = Number(baseItem);

    if (weatherMode === "live") {
      payload.city = city;
    }

    if (weatherMode === "manual") {
      if (
        temperature === "" ||
        !Number.isFinite(Number(temperature)) ||
        Number(temperature) < -50 ||
        Number(temperature) > 60
      ) {
        setError("Enter a temperature between -50 and 60 degrees.");
        return;
      }

      payload.temperature = Number(temperature);
    }

    requestRef.current?.abort();

    const controller = new AbortController();
    requestRef.current = controller;

    setLoading(true);
    setError("");
    setResult(null);
    setSelected(0);

    try {
      const response = await api.post(
        "/digital-wardrobe/recommend/",
        payload,
        {
          timeout: 60000,
          signal: controller.signal
        }
      );

      if (controller.signal.aborted) return;

      const data = response.data?.data ?? response.data;

      if (!Array.isArray(data?.looks)) {
        throw new Error("Unexpected recommendation response.");
      }

      setResult({
        ...data,
        generatedOccasion: payload.occasion || ""
      });

      requestAnimationFrame(() => {
        resultRef.current?.scrollIntoView({
          behavior: "smooth",
          block: "start"
        });
      });

    } catch (err) {
      if (!controller.signal.aborted) {
        setError(
          err.response?.status === 429
            ? "Too many requests. Please wait a minute."
            : message(err)
        );
      }
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  const looks = list(result?.looks);
  const look = looks[selected];
  const weather = result?.weather;
  const missing = list(result?.missing_items);

  return (
    <section className="ws-studio">

      <div className="ws-intro">
        <span className="ws-eyebrow">
          <FiStar /> PERSONAL STYLING
        </span>

        <h2>What should I wear?</h2>

        <p>
          Turn the clothes you already own into looks
          for your day, your plans and your weather.
        </p>
      </div>

      <form onSubmit={generate} className="ws-form">

        <fieldset disabled={loading}>

          <div className="ws-fields">

            <label>
              Occasion
              <select value={occasion}
                onChange={e => setOccasion(e.target.value)}>
                <option value="">Any occasion</option>

                {OCCASIONS.map(value => (
                  <option key={value} value={value}>
                    {title(value)}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Start with a piece
              <select value={baseItem}
                onChange={e => setBaseItem(e.target.value)}>
                <option value="">Choose for me</option>

                {clothes.map(item => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                    {item.color_name ? ` - ${item.color_name}` : ""}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Weather
              <select value={weatherMode}
                onChange={e => setWeatherMode(e.target.value)}>
                <option value="none">Any weather</option>
                <option value="live">Live city weather</option>
                <option value="manual">Enter temperature</option>
              </select>
            </label>

            {weatherMode === "live" && (
              <label>
                City
                <select value={city}
                  onChange={e => setCity(e.target.value)}>
                  {CITIES.map(value => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
                </select>
              </label>
            )}

            {weatherMode === "manual" && (
              <label>
                Temperature (&deg;C)
                <input
                  type="number"
                  min="-50"
                  max="60"
                  step="0.1"
                  required
                  value={temperature}
                  onChange={e => setTemperature(e.target.value)}
                />
              </label>
            )}

            <label>
              Number of looks
              <select value={limit}
                onChange={e => setLimit(Number(e.target.value))}>
                {[1,2,3,4,5].map(n => (
                  <option value={n} key={n}>
                    {n} {n === 1 ? "look" : "looks"}
                  </option>
                ))}
              </select>
            </label>

          </div>

          <div className="ws-options">

            <label>
              <input type="checkbox"
                checked={favorites}
                onChange={e => setFavorites(e.target.checked)}
              />
              <FiHeart /> Prefer favorites
            </label>

            <label>
              <input type="checkbox"
                checked={rotation}
                onChange={e => setRotation(e.target.checked)}
              />
              <FiRefreshCw /> Avoid recent repeats
            </label>

            <label>
              <input type="checkbox"
                checked={accessories}
                onChange={e => setAccessories(e.target.checked)}
              />
              <FiShoppingBag /> Include accessories
            </label>

          </div>

          {catalogError && (
            <p className="dw-error" role="alert">
              {catalogError}
            </p>
          )}

          <div className="ws-form-footer">

            <span>
              <FiLayers /> {clothes.length} ready-to-wear pieces
            </span>

            <button type="submit" className="ws-generate">
              {loading ? (
                <>
                  <FiRefreshCw className="ws-spin" />
                  Styling your wardrobe...
                </>
              ) : (
                <>
                  Create my looks <FiArrowRight />
                </>
              )}
            </button>

          </div>

        </fieldset>

      </form>

      {error && (
        <p role="alert" className="dw-error">
          <FiAlertCircle /> {error}
        </p>
      )}

      {result && (
        <div className="ws-results" ref={resultRef}>

          {weather && weather.temperature != null && (
            <div className="ws-weather">

              <div className="ws-weather-icon">
                {Number(weather.temperature) > 25
                  ? <FiSun /> : <FiCloud />}
              </div>

              <div>
                <strong>
                  {weather.temperature}&deg;C
                </strong>

                <p>
                  {weather.city && (
                    <><FiMapPin /> {weather.city} </>
                  )}
                  {weather.condition || ""}
                </p>
              </div>

              <div className="ws-weather-details">
                {weather.humidity != null && (
                  <span>Humidity {weather.humidity}%</span>
                )}

                {weather.mode === "live" && (
                  <a href="https://open-meteo.com/"
                    target="_blank"
                    rel="noreferrer">
                    Weather by Open-Meteo
                  </a>
                )}
              </div>

            </div>
          )}

          {weather?.warning && (
            <p className="ws-warning">
              {description(weather.warning)}
            </p>
          )}

          {result.weather_guidance && (
            <p className="ws-guidance">
              {Array.isArray(result.weather_guidance)
                ? result.weather_guidance.map(description).join(" ")
                : description(result.weather_guidance)}
            </p>
          )}

          {!looks.length ? (
            <div className="ws-empty">

              <FiLayers />

              <h3>Let's complete your wardrobe</h3>

              <a
                href="#wardrobe-shopping"
                className="wsc-gap-link">
                <FiShoppingBag />
                Shop missing pieces
                <FiArrowRight />
              </a>

              <p>
                No complete look is available with these preferences.
                Try another occasion or add more clean clothing.
              </p>

              <p>
                Start with a top, bottom and footwear,
                or a complete outfit and footwear.
              </p>

              {missing.length > 0 && (
                <div className="ws-tags">
                  {missing.map((item, index) => (
                    <span key={index}>
                      {title(description(item))}
                    </span>
                  ))}
                </div>
              )}

            </div>
          ) : (
            <>
              <div className="ws-result-heading">
                <div>
                  <small>CURATED FROM YOUR COLLECTION</small>
                  <h3>Your recommended looks</h3>
                </div>

                <span>{looks.length} looks found</span>
              </div>

              <div className="ws-look-tabs">
                {looks.map((entry, index) => (
                  <button
                    key={index}
                    type="button"
                    aria-pressed={selected === index}
                    className={selected === index ? "ws-selected" : ""}
                    onClick={() => setSelected(index)}
                  >
                    {index === 0 ? "Best match" : `Look ${index + 1}`}
                    {" / "}
                    {percentage(entry.score)}
                  </button>
                ))}
              </div>

              {look && (
                <div className="ws-look">

                  <div className="ws-score-row">

                    <div className="ws-primary-score">
                      <strong>{percentage(look.score)}</strong>
                      <small>Overall style score</small>
                    </div>

                    {[
                      ["Compatibility", look.compatibility_score],
                      ["Freshness", look.freshness_score],
                      ["Occasion", look.occasion_score],
                      ["Weather", look.weather_score]
                    ].filter(([,value]) => value != null)
                      .map(([label,value]) => (
                        <div key={label} className="ws-score">
                          <strong>{percentage(value)}</strong>
                          <small>{label}</small>
                        </div>
                      ))}

                  </div>

                  <div className="ws-items">
                    {list(look.items).map(item => (
                      <article key={item.id} className="ws-item">

                        <div className="dw-photo">
                          <PrivateImage item={item} />
                        </div>

                        <div className="ws-item-info">
                          <small>{title(item.category)}</small>

                          <h4>{item.name}</h4>

                          <p>
                            <i style={{
                              backgroundColor: item.color_hex || "#eee"
                            }} />
                            {item.color_name || "Color unspecified"}
                          </p>

                          {item.fabric && <p>{item.fabric}</p>}

                        </div>
                      </article>
                    ))}
                  </div>

                  {list(look.optional_items).length > 0 && (
                    <div className="ws-extras">
                      <h4>Complete the look</h4>

                      <div className="ws-extra-grid">
                        {list(look.optional_items).map((entry,index) => {
                          const item = entry.item || entry;

                          if (!item?.id) return null;

                          return (
                            <div className="ws-extra" key={index}>
                              <div className="dw-photo">
                                <PrivateImage item={item} />
                              </div>

                              <div>
                                <strong>{item.name}</strong>
                                <small>
                                  {title(item.category)}
                                  {entry.combined_score != null
                                    ? ` / ${percentage(entry.combined_score)}`
                                    : ""}
                                </small>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {list(look.reasons).length > 0 && (
                    <div className="ws-reasons">
                      <h4>Why this outfit works</h4>

                      {list(look.reasons).map((reason,index) => (
                        <p key={index}>
                          <FiCheckCircle /> {description(reason)}
                        </p>
                      ))}
                    </div>
                  )}

                  {list(look.considerations).map((text,index) => (
                    <p className="ws-warning" key={index}>
                      <FiAlertCircle /> {description(text)}
                    </p>
                  ))}

                  <SaveLook
                    key={`${selected}-${look.items.map(i => i.id).join("-")}`}
                    look={look}
                    occasion={result.generatedOccasion}
                    onSaved={onLookSaved}
                    message={message}
                  />

                </div>
              )}
            </>
          )}

          {result.candidate_limit_applied && (
            <p className="ws-caption">
              A selection of your available items was considered.
            </p>
          )}

          <p className="ws-caption">
            Styling scores are estimates based on your clothes
            and selected preferences.
          </p>

        </div>
      )}

    </section>
  );
}
