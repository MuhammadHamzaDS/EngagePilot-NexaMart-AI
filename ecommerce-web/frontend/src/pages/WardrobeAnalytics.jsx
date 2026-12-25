
import React, {
  useEffect,
  useMemo,
  useState
} from "react";

import {
  FiActivity,
  FiBarChart2,
  FiCalendar,
  FiCheckCircle,
  FiClock,
  FiLayers,
  FiRefreshCw,
  FiTrendingUp,
  FiX
} from "react-icons/fi";

import api from "../api/client";
import "./WardrobeAnalytics.css";

const ROOT = "/digital-wardrobe/";

function unpack(response) {
  return response.data?.data ?? response.data;
}

function money(value) {
  const number = Number(value);

  if (!Number.isFinite(number)) return "N/A";

  return "Rs. " + number.toLocaleString("en-PK",{
    maximumFractionDigits:2
  });
}

function today() {
  const d = new Date();

  return [
    d.getFullYear(),
    String(d.getMonth()+1).padStart(2,"0"),
    String(d.getDate()).padStart(2,"0")
  ].join("-");
}

function displayDate(value) {
  if (!value) return "Not recorded";

  return new Date(
    value + "T12:00:00"
  ).toLocaleDateString("en-GB",{
    day:"numeric",
    month:"short",
    year:"numeric"
  });
}

function title(value) {
  return String(value || "")
    .replaceAll("_"," ")
    .replace(/\b\w/g,c => c.toUpperCase());
}

export function MarkWorn({
  outfitId,
  name,
  initialDate,
  onChange,
  message
}) {
  const [open,setOpen] = useState(false);
  const [date,setDate] = useState(today);
  const [laundry,setLaundry] = useState(true);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");

  function start() {
    setError("");

    const selected =
      initialDate && initialDate <= today()
        ? initialDate
        : today();

    setDate(selected);
    setLaundry(selected === today());
    setOpen(true);
  }

  async function submit(event) {
    event.preventDefault();

    if (busy || !outfitId) return;

    if (!date || date > today()) {
      setError("Select today or a previous date.");
      return;
    }

    setBusy(true);
    setError("");

    try {
      const response = await api.post(
        `${ROOT}outfits/${outfitId}/worn/`,
        {
          worn_on:date,
          mark_laundry:date === today() && laundry
        },
        {timeout:30000}
      );

      const result = unpack(response);

      setOpen(false);

      onChange({
        created:result.records_created,
        existing:result.already_recorded,
        laundry:result.laundry_updated
      });

    } catch(err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button
        type="button"
        className="wa-worn-button"
        disabled={busy || !outfitId}
        onClick={start}>
        <FiCheckCircle /> Mark as worn
      </button>

      {open && (
        <div className="dw-overlay">

          <form className="dw-modal wa-modal"
            role="dialog"
            aria-modal="true"
            aria-label="Record outfit wear"
            onSubmit={submit}
            onKeyDown={e => {
              if (e.key === "Escape" && !busy) {
                setOpen(false);
              }
            }}>

            <div className="dw-heading">

              <h2>Record a wear</h2>

              <button type="button"
                disabled={busy}
                aria-label="Close"
                onClick={() => setOpen(false)}>
                <FiX />
              </button>

            </div>

            <fieldset disabled={busy}>

              <div className="wa-selected">
                <FiLayers />
                <strong>{name || "Saved outfit"}</strong>
              </div>

              <label>
                When did you wear this outfit?

                <input
                  type="date"
                  required
                  max={today()}
                  value={date}
                  onChange={e => {
                    setDate(e.target.value);
                    setLaundry(e.target.value === today());
                  }}
                />
              </label>

              {date === today() && (
                <label className="wa-checkbox">
                  <input
                    type="checkbox"
                    checked={laundry}
                    onChange={e => setLaundry(e.target.checked)}
                  />
                  Update clean pieces to Worn
                </label>
              )}

              <p>
                Each clothing piece can be recorded once
                per day. Worn pieces will be excluded from
                clean outfit recommendations.
              </p>

              {error && (
                <p className="dw-error" role="alert">
                  {error}
                </p>
              )}

              <button
                type="submit"
                className="wa-worn-button"
                disabled={busy}>
                <FiCheckCircle />
                {busy ? "Recording..." : "Confirm wear"}
              </button>

            </fieldset>

          </form>

        </div>
      )}
    </>
  );
}

export default function WardrobeAnalytics({
  refresh,
  revision,
  message
}) {
  const [items,setItems] = useState([]);
  const [history,setHistory] = useState([]);
  const [historyPage,setHistoryPage] = useState(1);
  const [historyCount,setHistoryCount] = useState(0);
  const [loading,setLoading] = useState(true);
  const [historyLoading,setHistoryLoading] = useState(true);
  const [error,setError] = useState("");
  const [historyError,setHistoryError] = useState("");
  const [retry,setRetry] = useState(0);
  const [tab,setTab] = useState("most");
  const [expanded,setExpanded] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setError("");

      try {
        let page = 1;
        let more = true;
        let rows = [];

        while (more && !controller.signal.aborted) {
          const response = await api.get(
            ROOT + "items/",
            {
              params:{
                page,
                page_size:100,
                archived:false
              },
              signal:controller.signal,
              timeout:30000
            }
          );

          const data = unpack(response);

          const batch = Array.isArray(data)
            ? data : data?.results;

          if (!Array.isArray(batch)) {
            throw new Error("Unexpected wardrobe response.");
          }

          rows = rows.concat(batch);

          more = Boolean(data.next);

          if (more && batch.length === 0) {
            throw new Error("Invalid wardrobe pagination.");
          }

          page++;
        }

        if (!controller.signal.aborted) {
          const unique = Array.from(
            new Map(rows.map(item => [item.id,item])).values()
          );

          setItems(unique);
        }

      } catch(err) {
        if (!controller.signal.aborted) {
          setError(message(err));
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    load();

    return () => controller.abort();

  },[refresh,revision,retry,message]);

  useEffect(() => {
    const controller = new AbortController();

    async function loadHistory() {
      setHistoryLoading(true);
      setHistoryError("");

      try {
        const response = await api.get(
          ROOT + "history/",
          {
            params:{
              page:historyPage,
              page_size:10
            },
            signal:controller.signal,
            timeout:30000
          }
        );

        if (controller.signal.aborted) return;

        const data = unpack(response);

        const rows = Array.isArray(data)
          ? data : data.results || [];

        setHistory(rows);
        setHistoryCount(data.count ?? rows.length);

      } catch(err) {
        if (!controller.signal.aborted) {
          if (err.response?.status === 404 && historyPage > 1) {
            setHistoryPage(1);
          } else {
            setHistoryError(message(err));
          }
        }
      } finally {
        if (!controller.signal.aborted) {
          setHistoryLoading(false);
        }
      }
    }

    loadHistory();

    return () => controller.abort();

  },[historyPage,refresh,revision,retry,message]);

  const stats = useMemo(() => {
    const rows = items.map(item => {
      const hasPrice =
        item.purchase_price !== null &&
        item.purchase_price !== undefined &&
        item.purchase_price !== "" &&
        Number.isFinite(Number(item.purchase_price));

      const price = hasPrice
        ? Number(item.purchase_price) : null;

      const wears = Math.max(
        0,Number(item.wear_count) || 0
      );

      return {
        ...item,
        price,
        wears,
        costPerWear:
          price !== null && wears > 0
            ? price / wears : null
      };
    });

    const worn = rows.filter(item => item.wears > 0);
    const unused = rows.filter(item => item.wears === 0);

    const most = [...worn].sort(
      (a,b) => b.wears - a.wears ||
        a.name.localeCompare(b.name)
    );

    const least = [...worn].sort(
      (a,b) => a.wears - b.wears ||
        a.name.localeCompare(b.name)
    );

    const cost = rows.filter(
      item => item.costPerWear !== null
    ).sort(
      (a,b) => a.costPerWear - b.costPerWear
    );

    const total = rows.length;

    const known = rows.filter(
      item => item.price !== null
    );

    const value = known.reduce(
      (sum,item) => sum+item.price,0
    );

    const wears = rows.reduce(
      (sum,item) => sum+item.wears,0
    );

    const unusedValue = unused.reduce(
      (sum,item) => sum+(item.price ?? 0),0
    );

    const categories = {};

    rows.forEach(item => {
      const key = item.category || "other";

      categories[key] = (categories[key] || 0)+1;
    });

    return {
      total,
      most,
      least,
      unused,
      cost,
      value,
      wears,
      unusedValue,
      known:known.length,
      used:worn.length,
      utilization:total
        ? Math.round(worn.length/total*100)
        : 0,
      categories:Object.entries(categories)
        .sort((a,b) => b[1]-a[1])
    };

  },[items]);

  const visible = stats[tab] || [];

  return (
    <section className="wa-section">

      <header className="wa-header">

        <div>
          <span>
            <FiActivity /> WARDROBE INTELLIGENCE
          </span>

          <h2>Your style, in numbers</h2>

          <p>
            Understand what you wear, what you love
            and how your collection is working for you.
          </p>
        </div>

        <button
          aria-label="Refresh analytics"
          disabled={loading}
          onClick={() => setRetry(n => n+1)}>
          <FiRefreshCw /> Refresh
        </button>

      </header>

      {loading ? (
        <div className="wa-empty">
          Calculating wardrobe insights...
        </div>
      ) : error ? (
        <p role="alert" className="dw-error">{error}</p>
      ) : (
        <>
          <div className="wa-metrics">

            <div>
              <FiLayers />
              <span>Active pieces</span>
              <strong>{stats.total}</strong>
            </div>

            <div>
              <FiTrendingUp />
              <span>Recorded item wears</span>
              <strong>{stats.wears}</strong>
            </div>

            <div>
              <FiCheckCircle />
              <span>Pieces worn</span>
              <strong>{stats.used}</strong>
            </div>

            <div>
              <FiClock />
              <span>Never worn</span>
              <strong>{stats.unused.length}</strong>
            </div>

          </div>

          <div className="wa-charts">

            <article className="wa-utilization">

              <h3>Wardrobe utilization</h3>

              <div className="wa-ring"
                role="img"
                aria-label={`${stats.utilization}% of active clothes worn`}
                style={{
                  background:
                    `conic-gradient(#e6c891 ${stats.utilization}%, #ffffff20 0)`
                }}>

                <div>
                  <strong>{stats.utilization}%</strong>
                  <small>Worn at least once</small>
                </div>

              </div>

              <p>
                {stats.used} of {stats.total} active pieces
                have a recorded wear.
              </p>

            </article>

            <article className="wa-category">

              <h3>Collection breakdown</h3>

              {!stats.categories.length && (
                <p>Add clothing to see your breakdown.</p>
              )}

              {stats.categories.map(([category,count]) => (
                <div className="wa-bar-row" key={category}>

                  <div>
                    <span>{title(category)}</span>
                    <strong>{count}</strong>
                  </div>

                  <div className="wa-track">
                    <div style={{
                      width:`${count/stats.total*100}%`
                    }} />
                  </div>

                </div>
              ))}

            </article>

          </div>

          <div className="wa-investment">

            <div>
              <span>Recorded wardrobe value</span>

              <strong>
                {stats.known ? money(stats.value) : "N/A"}
              </strong>

              <small>
                Price recorded for {stats.known} of {stats.total} items
              </small>
            </div>

            <div>
              <span>Unused clothing value</span>

              <strong>
                {stats.unused.some(x => x.price !== null)
                  ? money(stats.unusedValue)
                  : stats.unused.length ? "N/A" : money(0)}
              </strong>

              <small>
                Known prices of never-worn pieces
              </small>
            </div>

          </div>

          <article className="wa-ranking">

            <h3>
              <FiBarChart2 /> Clothing insights
            </h3>

            <div className="wa-tabs">

              {[
                ["most","Most worn"],
                ["least","Least worn"],
                ["unused","Never worn"],
                ["cost","Cost per wear"]
              ].map(([key,label]) => (
                <button
                  key={key}
                  className={tab === key ? "wa-active" : ""}
                  onClick={() => {
                    setTab(key);
                    setExpanded(false);
                  }}>
                  {label}
                </button>
              ))}

            </div>

            {tab === "cost" && (
              <p className="wa-caption">
                Purchase price divided by recorded wears.
                Items with no price or no wears are excluded.
              </p>
            )}

            {tab === "least" && (
              <p className="wa-caption">
                Includes pieces worn at least once.
              </p>
            )}

            {!visible.length ? (
              <div className="wa-empty">
                No matching clothing records yet.
              </div>
            ) : (
              <>
                {(expanded ? visible : visible.slice(0,5))
                  .map((item,index) => (
                    <div className="wa-row" key={item.id}>

                      <span className="wa-number">
                        {index+1}
                      </span>

                      <i style={{
                        background:item.color_hex || "#dfdfd9"
                      }} />

                      <div className="wa-details">
                        <strong>{item.name}</strong>
                        <small>
                          {title(item.category)}
                          {" / "}
                          {item.last_worn
                            ? displayDate(item.last_worn)
                            : "Never worn"}
                        </small>
                      </div>

                      <div className="wa-result">

                        {tab === "cost" ? (
                          <>
                            <strong>{money(item.costPerWear)}</strong>
                            <small>per wear</small>
                          </>
                        ) : (
                          <>
                            <strong>{item.wears}</strong>
                            <small>wears</small>
                          </>
                        )}

                      </div>

                    </div>
                  ))}

                {visible.length > 5 && (
                  <button
                    className="wa-expand"
                    onClick={() => setExpanded(v => !v)}>
                    {expanded ? "Show less" : "View all"}
                  </button>
                )}
              </>
            )}

          </article>
        </>
      )}

      <article className="wa-history">

        <h3>
          <FiCalendar /> Wear history
        </h3>

        <p className="wa-caption">
          Each individual clothing piece has its own record.
        </p>

        {historyError && (
          <p className="dw-error" role="alert">
            {historyError}
          </p>
        )}

        {historyLoading ? (
          <div className="wa-empty">Loading history...</div>
        ) : !history.length ? (
          <div className="wa-empty">
            <FiClock />
            <h4>No wear history yet</h4>
            <p>
              Select Mark as worn from a saved outfit
              to start tracking your clothing.
            </p>
          </div>
        ) : (
          <>
            {history.map(record => (
              <div className="wa-history-row"
                key={record.id}>

                <div className="wa-history-date">
                  <FiCalendar />
                  {displayDate(record.worn_on)}
                </div>

                <div className="wa-details">
                  <strong>{record.item_name}</strong>
                  <small>
                    {record.outfit_name || title(record.category)}
                  </small>
                </div>

                <span>
                  {title(record.occasion) || "Recorded"}
                </span>

              </div>
            ))}

            {historyCount > 10 && (
              <div className="dw-pagination">

                <button
                  disabled={historyPage <= 1}
                  onClick={() => setHistoryPage(n => n-1)}>
                  Previous
                </button>

                <span>
                  {historyPage} / {Math.ceil(historyCount/10)}
                </span>

                <button
                  disabled={historyPage*10 >= historyCount}
                  onClick={() => setHistoryPage(n => n+1)}>
                  Next
                </button>

              </div>
            )}

          </>
        )}

      </article>

    </section>
  );
}
