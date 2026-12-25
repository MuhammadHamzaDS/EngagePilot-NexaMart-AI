import { MarkWorn } from "./WardrobeAnalytics";

import React, {
  useEffect,
  useState
} from "react";

import {
  FiCalendar,
  FiChevronLeft,
  FiChevronRight,
  FiPlus,
  FiX,
  FiTrash2,
  FiCheckCircle,
  FiAlertCircle,
  FiLayers,
  FiClock,
  FiRefreshCw
} from "react-icons/fi";

import api from "../api/client";
import "./WardrobePlanner.css";

const ROOT = "/digital-wardrobe/planner/";

function unpack(response) {
  return response.data?.data ?? response.data;
}

function dateKey(date) {
  return [
    date.getFullYear(),
    String(date.getMonth()+1).padStart(2,"0"),
    String(date.getDate()).padStart(2,"0")
  ].join("-");
}

function parseDate(value) {
  return new Date(`${value}T12:00:00`);
}

function todayKey() {
  return dateKey(new Date());
}

function shiftDate(value,amount) {
  const date = parseDate(value);
  date.setDate(date.getDate()+amount);
  return dateKey(date);
}

function displayDate(value) {
  if (!value) return "";

  return parseDate(value).toLocaleDateString(
    "en-GB",
    {
      day:"numeric",
      month:"short",
      year:"numeric"
    }
  );
}

function title(value) {
  return String(value || "")
    .replaceAll("_"," ")
    .replace(/\b\w/g,c => c.toUpperCase());
}

export default function WardrobePlanner({
  PrivateImage,
  refresh,
  revision,
  onChange,
  message
}) {
  const [current,setCurrent] = useState(todayKey);
  const [week,setWeek] = useState(null);
  const [outfits,setOutfits] = useState([]);
  const [loading,setLoading] = useState(true);
  const [busy,setBusy] = useState(false);
  const [editor,setEditor] = useState(null);
  const [error,setError] = useState("");
  const [formError,setFormError] = useState("");
  const [notice,setNotice] = useState("");
  const [retry,setRetry] = useState(0);
  const [outfitError,setOutfitError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadWeek() {
      setLoading(true);
      setError("");
      setWeek(null);

      try {
        const response = await api.get(ROOT,{
          params:{date:current},
          signal:controller.signal
        });

        if (controller.signal.aborted) return;

        const data = unpack(response);

        if (!Array.isArray(data?.days)) {
          throw new Error("Unexpected weekly planner response.");
        }

        setWeek(data);

      } catch(err) {
        if (!controller.signal.aborted) {
          setError(message(err));
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    loadWeek();

    return () => controller.abort();

  },[current,refresh,revision,retry,message]);

  useEffect(() => {
    const controller = new AbortController();

    async function loadOutfits() {
      setOutfitError("");

      try {
        let page = 1;
        let more = true;
        let all = [];

        while (more && !controller.signal.aborted) {
          const response = await api.get(
            "/digital-wardrobe/outfits/",
            {
              params:{
                page,
                page_size:100
              },
              signal:controller.signal
            }
          );

          const data = unpack(response);

          const rows = Array.isArray(data)
            ? data
            : data.results || [];

          all = all.concat(rows);

          more = Boolean(data.next);
          page++;
        }

        if (!controller.signal.aborted) {
          setOutfits(all);
        }

      } catch(err) {
        if (!controller.signal.aborted) {
          setOutfits([]);
          setOutfitError(message(err));
        }
      }
    }

    loadOutfits();

    return () => controller.abort();

  },[refresh,revision,retry,message]);

  function openEditor(date) {
    setFormError("");
    setNotice("");

    setEditor({
      date,
      outfit_id:"",
      notes:""
    });
  }

  async function savePlan(event) {
    event.preventDefault();

    if (busy || !editor) return;

    if (!editor.outfit_id) {
      setFormError("Select a saved outfit.");
      return;
    }

    if (!editor.date || editor.date < todayKey()) {
      setFormError("Choose today or a future date.");
      return;
    }

    setBusy(true);
    setFormError("");

    try {
      const payload = {
        outfit_id:Number(editor.outfit_id),
        date:editor.date,
        notes:editor.notes.trim()
      };

      await api.post(ROOT,payload);

      setCurrent(editor.date);
      setEditor(null);
      setNotice("Your outfit has been scheduled.");
      onChange();

    } catch(err) {
      setFormError(message(err));
    } finally {
      setBusy(false);
    }
  }

  async function removePlan(plan) {
    if (busy) return;

    if (!window.confirm(
      "Remove this plan from your calendar? Your saved outfit will remain in the lookbook."
    )) return;

    setBusy(true);
    setError("");
    setNotice("");

    try {
      await api.delete(`${ROOT}${plan.id}/`);

      setNotice("Outfit plan removed.");
      onChange();

    } catch(err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  const days = Array.isArray(week?.days)
    ? week.days : [];

  const plannedDays = days.filter(
    day => day.plans?.length
  ).length;

  const totalPlans = days.reduce(
    (total,day) => total + (day.plans?.length || 0),
    0
  );

  const readyPlans = days.reduce(
    (total,day) => total +
      (day.plans || []).filter(plan => plan.available_now).length,
    0
  );

  const progress = Math.round(plannedDays / 7 * 100);

  const selectedOutfit = outfits.find(
    item => String(item.id) === editor?.outfit_id
  );

  return (
    <section className="wp-section">

      <header className="wp-header">

        <div>
          <span className="wp-eyebrow">
            <FiCalendar /> YOUR PERSONAL CALENDAR
          </span>

          <h2>Plan your week</h2>

          <p>
            Seven days of style, thoughtfully planned.
          </p>
        </div>

        <button
          className="wp-primary"
          disabled={busy}
          onClick={() => openEditor(todayKey())}>
          <FiPlus /> Schedule outfit
        </button>

      </header>

      <div className="wp-stats">

        <div>
          <small>Days planned</small>
          <strong>{plannedDays}/7</strong>
        </div>

        <div>
          <small>Scheduled looks</small>
          <strong>{totalPlans}</strong>
        </div>

        <div>
          <small>Ready to wear</small>
          <strong>{readyPlans}</strong>
        </div>

        <div>
          <small>Unplanned days</small>
          <strong>{7-plannedDays}</strong>
        </div>

      </div>

      <div className="wp-progress">

        <div>
          <span>Weekly planning progress</span>
          <strong>{progress}%</strong>
        </div>

        <div className="wp-track"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={progress}>

          <div style={{width:`${progress}%`}} />

        </div>

      </div>

      <div className="wp-navigation">

        <button
          disabled={loading || busy}
          aria-label="Previous week"
          onClick={() => setCurrent(
            old => shiftDate(old,-7)
          )}>
          <FiChevronLeft />
        </button>

        <div className="wp-range">

          <strong>
            {week
              ? `${displayDate(week.week_start)} - ${displayDate(week.week_end)}`
              : "Weekly calendar"}
          </strong>

          <button
            disabled={loading || busy}
            onClick={() => setCurrent(todayKey())}>
            This week
          </button>

        </div>

        <button
          disabled={loading || busy}
          aria-label="Next week"
          onClick={() => setCurrent(
            old => shiftDate(old,7)
          )}>
          <FiChevronRight />
        </button>

      </div>

      {error && (
        <div role="alert" className="dw-error">
          {error}
          <button onClick={() => setRetry(n => n+1)}>
            <FiRefreshCw /> Retry
          </button>
        </div>
      )}

      {outfitError && (
        <p role="alert" className="dw-error">
          {outfitError}
        </p>
      )}

      {notice && (
        <p role="status" className="dw-notice">
          <FiCheckCircle /> {notice}
        </p>
      )}

      {loading ? (
        <div className="wp-loading">
          <FiCalendar />
          Loading your weekly calendar...
        </div>
      ) : (
        <div className="wp-calendar">

          {days.map(day => {
            const date = parseDate(day.date);

            const plans = Array.isArray(day.plans)
              ? day.plans : [];

            const isToday = day.is_today ??
              (day.date === todayKey());

            const isPast = day.date < todayKey();

            return (
              <article
                key={day.date}
                className={
                  "wp-day" +
                  (isToday ? " wp-today" : "") +
                  (isPast ? " wp-past" : "")
                }>

                <div className="wp-day-heading">

                  <span>
                    {date.toLocaleDateString(
                      "en-GB",
                      {weekday:"short"}
                    )}
                  </span>

                  <strong>{date.getDate()}</strong>

                  {isToday && (
                    <small>Today</small>
                  )}

                </div>

                <div className="wp-day-body">

                  {plans.length === 0 && (
                    <div className="wp-empty-day">
                      <FiClock />
                      <span>No outfit planned</span>
                    </div>
                  )}

                  {plans.map(plan => {
                    const pieces = Array.isArray(plan.items)
                      ? plan.items : [];

                    return (
                      <div className="wp-plan" key={plan.id}>

                        {pieces.length > 0 ? (
                          <div className="wp-images">

                            {pieces.slice(0,4).map(item => (
                              <div className="dw-photo"
                                key={item.id}>
                                <PrivateImage item={item} />
                              </div>
                            ))}

                          </div>
                        ) : (
                          <div className="wp-plan-icon">
                            <FiLayers />
                          </div>
                        )}

                        <h4>{plan.name}</h4>

                        <small>
                          {plan.item_count ?? pieces.length} pieces
                        </small>

                        {plan.occasion && (
                          <p>{title(plan.occasion)}</p>
                        )}

                        <div className={
                          plan.available_now
                            ? "wp-ready"
                            : "wp-unavailable"
                        }>
                          {plan.available_now ? (
                            <>
                              <FiCheckCircle /> Ready
                            </>
                          ) : (
                            <>
                              <FiAlertCircle /> Check items
                            </>
                          )}
                        </div>

                        {plan.notes && (
                          <p className="wp-notes">
                            {plan.notes}
                          </p>
                        )}

                        {pieces.length > 0 && (
                          <details>
                            <summary>View pieces</summary>

                            {pieces.map(item => (
                              <p key={item.id}>
                                {item.name}
                                {item.laundry_status &&
                                item.laundry_status !== "CLEAN"
                                  ? ` (${title(item.laundry_status)})`
                                  : ""}
                              </p>
                            ))}
                          </details>
                        )}

                        <button
                          disabled={busy}
                          className="wp-remove"
                          onClick={() => removePlan(plan)}>
                          <FiTrash2 /> Remove
                        </button>

                        {day.date <= todayKey() && (
                          <MarkWorn
                            outfitId={plan.outfit_id}
                            name={plan.name}
                            initialDate={day.date}
                            onChange={onChange}
                            message={message}
                          />
                        )}

                        {/* PLANNER_WEAR_ACTION */}

                      </div>
                    );
                  })}

                </div>

                {!isPast && (
                  <button
                    className="wp-add"
                    disabled={busy}
                    onClick={() => openEditor(day.date)}>
                    <FiPlus /> Add
                  </button>
                )}

              </article>
            );
          })}

        </div>
      )}

      {editor && (
        <div className="dw-overlay">

          <form
            className="dw-modal wp-modal"
            role="dialog"
            aria-modal="true"
            aria-label="Schedule outfit"
            onSubmit={savePlan}
            onKeyDown={event => {
              if (event.key === "Escape" && !busy) {
                setEditor(null);
              }
            }}>

            <div className="dw-heading">

              <h2>Schedule outfit</h2>

              <button
                type="button"
                disabled={busy}
                aria-label="Close"
                onClick={() => setEditor(null)}>
                <FiX />
              </button>

            </div>

            <fieldset disabled={busy}>

              <label>
                Choose date

                <input
                  type="date"
                  required
                  min={todayKey()}
                  value={editor.date}
                  onChange={e => setEditor({
                    ...editor,
                    date:e.target.value
                  })}
                />
              </label>

              <label>
                Select saved outfit

                <select
                  required
                  value={editor.outfit_id}
                  onChange={e => setEditor({
                    ...editor,
                    outfit_id:e.target.value
                  })}>

                  <option value="">Choose an outfit</option>

                  {outfits.map(outfit => (
                    <option key={outfit.id}
                      value={outfit.id}>
                      {outfit.name}
                      {outfit.available_now
                        ? " - Ready"
                        : " - Check availability"}
                    </option>
                  ))}

                </select>

              </label>

              {!outfits.length && (
                <p className="wp-warning">
                  Save an outfit in your lookbook before
                  scheduling it.
                </p>
              )}

              {selectedOutfit && (
                <div className="wp-preview">

                  <strong>{selectedOutfit.name}</strong>

                  <div className="wp-preview-images">

                    {(selectedOutfit.items || []).map(item => (
                      <div className="dw-photo" key={item.id}>
                        <PrivateImage item={item} />
                      </div>
                    ))}

                  </div>

                  {!selectedOutfit.available_now && (
                    <p className="wp-warning">
                      Some pieces are currently unavailable.
                      Check their laundry or archive status.
                    </p>
                  )}

                </div>
              )}

              <label>
                Personal notes

                <textarea
                  maxLength={500}
                  value={editor.notes}
                  placeholder="Dinner, university or a special event..."
                  onChange={e => setEditor({
                    ...editor,
                    notes:e.target.value
                  })}
                />
              </label>

              {formError && (
                <p role="alert" className="dw-error">
                  {formError}
                </p>
              )}

              <button
                type="submit"
                disabled={busy || !editor.outfit_id}
                className="wp-primary">

                <FiCalendar />

                {busy ? "Scheduling..." : "Add to calendar"}

              </button>

            </fieldset>

          </form>

        </div>
      )}

    </section>
  );
}
