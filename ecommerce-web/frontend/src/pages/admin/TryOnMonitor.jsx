import React, {
  useState,
  useEffect,
  useRef
} from "react";

import { Link } from "react-router-dom";

import api from "../../api/client";
import useAuth from "../../hooks/useAuth";

import "./TryOnMonitor.css";


const url = "/virtual-tryon/admin/monitor/";

const fields = {
  site_limit: "Store limit / day",
  user_limit: "Customer limit / day",
  low_balance: "Low credit alert",
};

const kinds = [
  "completed",
  "failed",
  "unknown",
  "pending",
];


function useAdmin() {
  const auth = useAuth();

  return (
    auth.user ?? auth.currentUser
  )?.role === "ADMIN";
}


export function MonitorLink() {
  return useAdmin() ? (
    <Link
      className="nm-ai-link"
      to="/admin/ai-monitor"
    >
      AI Try-On Monitor &rarr;
    </Link>
  ) : null;
}


export default function TryOnMonitor() {
  return useAdmin() ? (
    <MonitorPanel />
  ) : (
    <p>Administrator access required.</p>
  );
}


function MonitorPanel() {

  const [data, setData] = useState(null);
  const [form, setForm] = useState(null);
  const [days, setDays] = useState(7);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [updated, setUpdated] = useState("");

  const lock = useRef(false);


  async function sync(save = false) {

    if (lock.current) return;

    if (
      save &&
      form.enabled !== data.settings.enabled &&
      !window.confirm(
        form.enabled
          ? "Enable new AI generations?"
          : "Pause new AI generations for all customers?"
      )
    ) return;

    lock.current = true;
    setBusy(true);
    setNote("");

    let saved = false;

    try {

      if (save) {
        await api.patch(
          url,
          form,
          { timeout: 15000 }
        );

        saved = true;
      }

      const response = await api.get(
        url,
        { timeout: 16000 }
      );

      const result =
        response.data?.data ?? response.data;

      if (
        !result?.settings ||
        !Array.isArray(result.series)
      ) {
        throw new Error("Invalid monitoring response.");
      }

      setData(result);
      setForm(result.settings);

      setUpdated(
        new Date().toLocaleTimeString(
          "en-GB",
          { timeZone: "Asia/Karachi" }
        )
      );

      if (saved) {
        setNote("Settings saved successfully.");
      }

    } catch (error) {

      if (
        error.response?.status === 403 ||
        error.response?.status === 401
      ) {
        setData(null);
        setNote("Administrator access required.");
      } else {
        setNote(
          saved
            ? "Settings saved. Refresh to verify."
            : save
              ? "Could not confirm changes. Reload before retrying."
              : "Unable to refresh. Check backend connectivity."
        );
      }

    } finally {
      setBusy(false);
      lock.current = false;
    }
  }


  useEffect(() => {
    sync();
  }, []);


  if (!data) {
    return (
      <div className="nm-ai">
        <p>{note || "Loading AI monitoring data..."}</p>

        {note && (
          <button onClick={() => sync()}>
            Retry
          </button>
        )}
      </div>
    );
  }


  const dirty =
    JSON.stringify(form) !==
    JSON.stringify(data.settings);


  const chart = Array.from(
    { length: days },
    (_, i) => {

      const time = new Date(
        data.day + "T00:00:00Z"
      );

      time.setUTCDate(
        time.getUTCDate() + i - days + 1
      );

      const date = time
        .toISOString()
        .slice(0, 10);

      const rows = data.series.filter(
        x => x.day === date
      );

      return {
        date,
        rows,
        total: rows.reduce(
          (n, x) => n + x.count,
          0
        ),
      };
    }
  );

  const peak = Math.max(
    1,
    ...chart.map(x => x.total)
  );

  const cards = [
    {
      title: "FASHN Credits",
      value: data.credits ?? "Unavailable",
      description: "Provider balance",
    },
    {
      title: "Daily Usage",
      value:
        data.used_today +
        " / " +
        data.settings.site_limit,
      description: "Today's reserved slots",
    },
    {
      title: "Customers",
      value: data.customer_count,
      description: "Customers using slots today",
    },
    {
      title: "Estimated Cost",
      value: "$" + data.estimated_usd_30d,
      description: "Last 30 days",
    },
  ];


  return (
    <section className="nm-ai">

      <div className="nm-hero">

        <div>
          <Link to="/admin/dashboard">
            &larr; Admin Dashboard
          </Link>

          <span className="nm-eyebrow">
            NEXAMART / AI OPERATIONS
          </span>

          <h1>AI Try-On Monitor</h1>

          <p>
            Monitor usage, manage credits and
            control AI generation.
          </p>

          <div className="nm-status-line">

            <span
              className={
                data.settings.enabled
                  ? "nm-online"
                  : "nm-offline"
              }
            >
              {data.settings.enabled
                ? "Generation Enabled"
                : "Generation Paused"}
            </span>

            <span>{data.day} PKT</span>

          </div>
        </div>

        <div className="nm-refresh-area">
          <button
            type="button"
            disabled={busy || dirty}
            onClick={() => sync()}
          >
            {busy ? "Updating..." : "Refresh Data"}
          </button>

          <small>
            Last updated {updated} PKT
          </small>
        </div>

      </div>


      {note && (
        <div className="nm-notice" role="status">
          {note}
        </div>
      )}

      {data.low && (
        <div className="nm-alert">
          Low AI credit balance.
          Review your FASHN credits.
        </div>
      )}

      {data.credits == null && (
        <div className="nm-alert">
          Provider balance unavailable.
          Check the API connection.
        </div>
      )}


      <div className="nm-cards">
        {cards.map(card => (
          <div
            className="nm-stat"
            key={card.title}
          >
            <span>{card.title}</span>

            <strong>{card.value}</strong>

            <small>{card.description}</small>
          </div>
        ))}
      </div>


      <div className="nm-box">

        <div className="nm-head">

          <div>
            <h2>Generation Activity</h2>
            <small>
              AI request performance
            </small>
          </div>

          <select
            aria-label="Chart period"
            value={days}
            onChange={event =>
              setDays(Number(event.target.value))
            }
          >
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
          </select>

        </div>


        <div className="nm-chart">

          {chart.map(day => (
            <div
              key={day.date}
              title={
                day.date + " / " +
                day.total + " requests"
              }
              aria-label={
                day.date + " / " +
                day.total + " requests"
              }
            >
              {day.rows.map(row => (
                <i
                  key={row.outcome}
                  className={"nm-" + row.outcome}
                  style={{
                    height:
                      (100 * row.count / peak) + "%"
                  }}
                />
              ))}
            </div>
          ))}

        </div>


        <div className="nm-head">
          <small>{chart[0].date}</small>
          <small>{data.day}</small>
        </div>


        <div className="nm-key">

          {kinds.map(kind => (
            <span key={kind}>

              <i className={"nm-" + kind} />

              {kind}

              <b>
                {chart
                  .flatMap(day => day.rows)
                  .filter(row =>
                    row.outcome === kind
                  )
                  .reduce(
                    (n, row) => n + row.count,
                    0
                  )}
              </b>

            </span>
          ))}

        </div>

        {!chart.some(day => day.total > 0) && (
          <p className="nm-empty">
            No generations recorded for this period.
          </p>
        )}

        <small>
          Tracking starts at monitor installation.
          Estimated cost uses $0.075 per completed
          preview. Unconfirmed requests may hold
          a daily slot.
        </small>

      </div>


      <form
        className="nm-box"
        onSubmit={event => {
          event.preventDefault();
          sync(true);
        }}
      >

        <h2>Generation Controls</h2>

        <p>
          Manage customer access and protect
          your AI credits.
        </p>

        <fieldset disabled={busy}>

          <label className="nm-switch">

            <input
              type="checkbox"
              checked={form.enabled}
              onChange={event =>
                setForm({
                  ...form,
                  enabled: event.target.checked,
                })
              }
            />

            Allow new AI generations

          </label>


          <div className="nm-fields">

            {Object.entries(fields).map(
              ([key, label]) => (

                <label key={key}>

                  {label}

                  <input
                    type="number"
                    required
                    min="0"
                    max={
                      key === "low_balance"
                        ? 1000000
                        : 10000
                    }
                    value={form[key]}
                    onChange={event =>
                      setForm({
                        ...form,
                        [key]:
                          event.target.value === ""
                            ? ""
                            : Number(event.target.value),
                      })
                    }
                  />

                </label>
              )
            )}

          </div>

          <div className="nm-actions">

            <button
              type="submit"
              disabled={!dirty}
            >
              {busy ? "Saving..." : "Save Settings"}
            </button>

            <button
              type="button"
              className="nm-secondary"
              disabled={!dirty}
              onClick={() =>
                setForm(data.settings)
              }
            >
              Discard Changes
            </button>

          </div>

        </fieldset>

      </form>


      <div className="nm-box">

        <h2>Customer Usage Today</h2>

        {!data.customers.length && (
          <p className="nm-empty">
            No daily slots used yet.
          </p>
        )}

        {data.customers.map(customer => (
          <div
            className="nm-line"
            key={customer.scope}
          >
            <span>
              Customer #
              {customer.scope.replace("user:", "")}
            </span>

            <b>
              {customer.used} used
            </b>
          </div>
        ))}

      </div>


      <div className="nm-box">

        <h2>Recent AI Activity</h2>

        {!data.recent.length && (
          <p className="nm-empty">
            No generation requests recorded yet.
          </p>
        )}

        {data.recent.map((item, index) => (
          <div
            className="nm-line"
            key={index}
          >

            <span>
              Customer #{item.customer}
            </span>

            <time>
              {new Date(
                item.created
              ).toLocaleString(
                "en-GB",
                {timeZone: "Asia/Karachi"}
              )} PKT
            </time>

            <b
              className={
                "nm-badge nm-" + item.outcome
              }
            >
              {item.outcome}
            </b>

          </div>
        ))}

      </div>

    </section>
  );
}
