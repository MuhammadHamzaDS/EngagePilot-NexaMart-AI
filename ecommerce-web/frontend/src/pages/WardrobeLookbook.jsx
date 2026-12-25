import { MarkWorn } from "./WardrobeAnalytics";

import React, {
  useEffect,
  useState
} from "react";

import {
  FiHeart,
  FiBookmark,
  FiTrash2,
  FiEdit2,
  FiCheckCircle,
  FiLayers,
  FiX,
  FiAlertCircle
} from "react-icons/fi";

import api from "../api/client";
import "./WardrobeLookbook.css";

const ROOT = "/digital-wardrobe/outfits/";

function unpack(response) {
  return response.data?.data ?? response.data;
}

function title(value) {
  return String(value || "")
    .replaceAll("_"," ")
    .replace(/\b\w/g, c => c.toUpperCase());
}

export function SaveLook({
  look,
  occasion,
  onSaved,
  message
}) {
  const [open,setOpen] = useState(false);
  const [name,setName] = useState("");
  const [notes,setNotes] = useState("");
  const [favorite,setFavorite] = useState(false);
  const [extras,setExtras] = useState([]);
  const [busy,setBusy] = useState(false);
  const [saved,setSaved] = useState(false);
  const [error,setError] = useState("");

  const items = Array.isArray(look?.items)
    ? look.items : [];

  const optional = Array.isArray(look?.optional_items)
    ? look.optional_items.map(x => x.item || x)
      .filter(x => x?.id)
    : [];

  function toggleExtra(id) {
    setExtras(old => old.includes(id)
      ? old.filter(x => x !== id)
      : [...old,id]
    );
  }

  async function save(event) {
    event.preventDefault();

    if (busy || saved) return;

    const itemIds = [
      ...new Set([
        ...items.map(item => item.id),
        ...extras
      ])
    ];

    if (
      itemIds.length < 2 ||
      itemIds.length > 12 ||
      itemIds.some(id => !Number.isInteger(id) || id < 1)
    ) {
      setError("Choose between 2 and 12 valid wardrobe items.");
      return;
    }

    if (!name.trim()) {
      setError("Please enter an outfit name.");
      return;
    }

    setBusy(true);
    setError("");

    try {
      const payload = {
        name: name.trim(),
        notes: notes.trim(),
        item_ids: itemIds,
        is_favorite: favorite
      };

      if (occasion) payload.occasion = occasion;

      await api.post(ROOT,payload);

      setSaved(true);
      setOpen(false);
      onSaved();

    } catch(err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  if (saved) {
    return (
      <div className="lb-success" role="status">
        <FiCheckCircle />
        Outfit saved to your personal lookbook.
      </div>
    );
  }

  return (
    <div className="lb-save-area">

      {!open ? (
        <button type="button"
          className="lb-primary"
          onClick={() => setOpen(true)}>
          <FiBookmark /> Save this outfit
        </button>
      ) : (
        <form className="lb-editor" onSubmit={save}>

          <div className="lb-heading">
            <h3>Save your look</h3>

            <button type="button"
              aria-label="Close editor"
              disabled={busy}
              onClick={() => setOpen(false)}>
              <FiX />
            </button>
          </div>

          <label>
            Outfit name
            <input
              required
              maxLength={100}
              placeholder="My Eid Look"
              value={name}
              onChange={e => setName(e.target.value)}
            />
          </label>

          <label>
            Personal notes
            <textarea
              maxLength={500}
              placeholder="Perfect for an evening gathering..."
              value={notes}
              onChange={e => setNotes(e.target.value)}
            />
          </label>

          {optional.length > 0 && (
            <div className="lb-accessories">

              <strong>Include optional accessories</strong>

              {optional.map(item => (
                <label className="lb-check" key={item.id}>
                  <input type="checkbox"
                    checked={extras.includes(item.id)}
                    onChange={() => toggleExtra(item.id)}
                  />
                  {item.name}
                </label>
              ))}

            </div>
          )}

          <label className="lb-check">
            <input
              type="checkbox"
              checked={favorite}
              onChange={e => setFavorite(e.target.checked)}
            />
            <FiHeart /> Add to favorites
          </label>

          {error && (
            <p role="alert" className="dw-error">{error}</p>
          )}

          <button type="submit"
            disabled={busy}
            className="lb-primary">
            <FiBookmark />
            {busy ? "Saving..." : "Save to lookbook"}
          </button>

        </form>
      )}

    </div>
  );
}

export default function WardrobeLookbook({
  PrivateImage,
  refresh,
  revision,
  onChange,
  message
}) {
  const [outfits,setOutfits] = useState([]);
  const [favorites,setFavorites] = useState(false);
  const [loading,setLoading] = useState(true);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  const [notice,setNotice] = useState("");
  const [editing,setEditing] = useState(null);
  const [page,setPage] = useState(1);
  const [count,setCount] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setError("");

      try {
        const params = {
          page,
          page_size: 6
        };

        if (favorites) params.favorite = true;

        const response = await api.get(ROOT,{
          params,
          signal: controller.signal
        });

        if (controller.signal.aborted) return;

        const data = unpack(response);

        const rows = Array.isArray(data)
          ? data : data.results || [];

        if (!rows.length && page > 1) {
          setPage(p => p - 1);
          return;
        }

        setOutfits(rows);
        setCount(data.count ?? rows.length);

      } catch(err) {
        if (!controller.signal.aborted) {
          if (err.response?.status === 404 && page > 1) {
            setPage(1);
          } else {
            setError(message(err));
          }
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    load();

    return () => controller.abort();
  }, [refresh,revision,favorites,page,message]);

  async function update(item,data) {
    if (busy) return;

    setBusy(true);
    setError("");
    setNotice("");

    try {
      await api.patch(`${ROOT}${item.id}/`,data);

      setEditing(null);
      setNotice("Your outfit has been updated.");
      onChange();

    } catch(err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove(item) {
    if (busy) return;

    if (!window.confirm(
      "Delete this saved outfit and its scheduled plans? Your individual clothes will remain in your wardrobe."
    )) return;

    setBusy(true);
    setError("");
    setNotice("");

    try {
      await api.delete(`${ROOT}${item.id}/`);

      setNotice("Saved outfit removed.");

      if (outfits.length === 1 && page > 1) {
        setPage(p => p - 1);
      }

      onChange();

    } catch(err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="lb-section" id="personal-lookbook">

      <div className="lb-heading">

        <div>
          <small className="lb-eyebrow">
            NEXAMART / SAVED STYLES
          </small>

          <h2>My Lookbook</h2>

          <p>
            Your favorite combinations, ready whenever you are.
          </p>
        </div>

        <div className="lb-total">
          <FiLayers />
          {count} {count === 1 ? "outfit" : "outfits"}
        </div>

      </div>

      <div className="lb-tabs">

        <button
          className={!favorites ? "lb-primary" : ""}
          onClick={() => {
            setFavorites(false);
            setPage(1);
            setEditing(null);
          }}>
          All outfits
        </button>

        <button
          className={favorites ? "lb-primary" : ""}
          onClick={() => {
            setFavorites(true);
            setPage(1);
            setEditing(null);
          }}>
          <FiHeart /> Favorites
        </button>

      </div>

      {error && (
        <p role="alert" className="dw-error">{error}</p>
      )}

      {notice && (
        <p role="status" className="lb-success">{notice}</p>
      )}

      {loading ? (
        <div className="lb-empty">
          Loading your lookbook...
        </div>
      ) : !outfits.length ? (
        <div className="lb-empty">
          <FiBookmark />

          <h3>
            {favorites
              ? "No favorite outfits yet"
              : "Your lookbook starts here"}
          </h3>

          <p>
            Generate a look in your wardrobe stylist
            and save the combinations you love.
          </p>
        </div>
      ) : (
        <div className="lb-grid">

          {outfits.map(outfit => {
            const items = Array.isArray(outfit.items)
              ? outfit.items : [];

            return (
              <article className="lb-card" key={outfit.id}>

                <div className="lb-collage">

                  {items.slice(0,4).map(item => (
                    <div className="dw-photo" key={item.id}>
                      <PrivateImage item={item} />
                    </div>
                  ))}

                  {!items.length && (
                    <div className="lb-no-image">
                      <FiLayers />
                    </div>
                  )}

                  <button
                    aria-label="Toggle favorite outfit"
                    aria-pressed={outfit.is_favorite}
                    disabled={busy}
                    className="lb-heart"
                    onClick={() => update(outfit,{
                      is_favorite: !outfit.is_favorite
                    })}>
                    <FiHeart
                      fill={outfit.is_favorite ? "#ae3851" : "none"}
                      color={outfit.is_favorite ? "#ae3851" : "#153e34"}
                    />
                  </button>

                  {items.length > 4 && (
                    <span className="lb-more">
                      +{items.length - 4} more
                    </span>
                  )}

                </div>

                <div className="lb-content">

                  <div className="lb-meta">

                    <span>
                      {title(outfit.occasion) || "Everyday"}
                    </span>

                    <span>
                      {outfit.item_count ?? items.length} pieces
                    </span>

                  </div>

                  {editing?.id === outfit.id ? (
                    <form
                      className="lb-editor"
                      onSubmit={e => {
                        e.preventDefault();

                        if (!editing.name.trim()) {
                          setError("Enter an outfit name.");
                          return;
                        }

                        update(outfit,{
                          name: editing.name.trim(),
                          notes: editing.notes.trim()
                        });
                      }}>

                      <label>
                        Outfit name
                        <input
                          required
                          maxLength={100}
                          value={editing.name}
                          onChange={e => setEditing({
                            ...editing,
                            name:e.target.value
                          })}
                        />
                      </label>

                      <label>
                        Notes
                        <textarea
                          maxLength={500}
                          value={editing.notes}
                          onChange={e => setEditing({
                            ...editing,
                            notes:e.target.value
                          })}
                        />
                      </label>

                      <div className="lb-actions">

                        <button type="submit"
                          className="lb-primary"
                          disabled={busy}>
                          Save changes
                        </button>

                        <button type="button"
                          disabled={busy}
                          onClick={() => setEditing(null)}>
                          Cancel
                        </button>

                      </div>

                    </form>
                  ) : (
                    <>
                      <h3>{outfit.name}</h3>

                      {outfit.notes && (
                        <p className="lb-notes">{outfit.notes}</p>
                      )}

                      <div className={
                        outfit.available_now
                          ? "lb-ready"
                          : "lb-unavailable"
                      }>
                        {outfit.available_now ? (
                          <>
                            <FiCheckCircle />
                            Ready to wear
                          </>
                        ) : (
                          <>
                            <FiAlertCircle />
                            Some pieces unavailable
                          </>
                        )}
                      </div>

                      <div className="lb-pieces">

                        {items.map(item => (
                          <div key={item.id}>
                            <i style={{
                              background:item.color_hex || "#d7d9d3"
                            }} />

                            <span>{item.name}</span>

                            {(item.is_archived ||
                              item.laundry_status !== "CLEAN") && (
                              <small>
                                {item.is_archived
                                  ? "Archived"
                                  : title(item.laundry_status)}
                              </small>
                            )}
                          </div>
                        ))}

                      </div>

                      <div className="lb-actions">

                        <button
                          disabled={busy}
                          onClick={() => setEditing({
                            id:outfit.id,
                            name:outfit.name,
                            notes:outfit.notes || ""
                          })}>
                          <FiEdit2 /> Edit
                        </button>

                        <button
                          disabled={busy}
                          className="lb-delete"
                          onClick={() => remove(outfit)}>
                          <FiTrash2 /> Delete
                        </button>

                      </div>

                      <MarkWorn
                        outfitId={outfit.id}
                        name={outfit.name}
                        onChange={onChange}
                        message={message}
                      />

                      {/* LOOKBOOK_PLANNER_ACTIONS */}

                    </>
                  )}

                </div>

              </article>
            );
          })}

        </div>
      )}

      {count > 6 && (
        <div className="dw-pagination">

          <button
            disabled={loading || page === 1}
            onClick={() => setPage(p => p - 1)}>
            Previous
          </button>

          <span>{page} / {Math.ceil(count / 6)}</span>

          <button
            disabled={loading || page * 6 >= count}
            onClick={() => setPage(p => p + 1)}>
            Next
          </button>

        </div>
      )}

    </section>
  );
}
