import VirtualLooks from "../components/products/TryOnHistory";
import WardrobeShopping from "./WardrobeShopping";
import WardrobeAnalytics from "./WardrobeAnalytics";
import WardrobePlanner from "./WardrobePlanner";
import WardrobeLookbook from "./WardrobeLookbook";
import WardrobeStylist from "./WardrobeStylist";

import React, { useEffect, useState } from "react";
import {
  FiPlus, FiHeart, FiEdit2, FiTrash2,
  FiArchive, FiImage, FiX, FiRefreshCw
} from "react-icons/fi";
import api from "../api/client";
import "./DigitalWardrobePage.css";

const ROOT = "/digital-wardrobe/items/";

const empty = {
  name: "",
  category: "",
  brand: "",
  fabric: "",
  size: "",
  season: "ALL_SEASON",
  clothing_type: "OTHER",
  condition: "GOOD",
  laundry_status: "CLEAN",
  purchase_price: "",
  notes: ""
};

function unpack(response) {
  return response.data?.data ?? response.data;
}

function message(error) {
  const d = error.response?.data;
  const detail = d?.error?.details ?? d?.details ?? d;

  if (detail && typeof detail === "object") {
    const field = Object.entries(detail).find(
      ([, value]) => Array.isArray(value)
    );
    if (field) return `${field[0]} - ${field[1].join(" ")}`;
  }

  return d?.error?.message ||
    (typeof d?.error === "string" ? d.error : "") ||
    (typeof d?.detail === "string" ? d.detail : "") ||
    error.message || "Something went wrong.";
}

function Choices({ values = [] }) {
  return values.map(v => (
    <option key={v.value} value={v.value}>
      {v.label}
    </option>
  ));
}

function PrivateImage({ item }) {
  const [url, setUrl] = useState("");
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl;

    setUrl("");
    setFailed(false);

    if (item.has_image) {
      api.get(`${ROOT}${item.id}/image/`, {
        responseType: "blob",
        signal: controller.signal
      }).then(response => {
        if (controller.signal.aborted) return;
        if (!response.data.type.startsWith("image/")) {
          throw new Error("Invalid image");
        }
        objectUrl = URL.createObjectURL(response.data);
        setUrl(objectUrl);
      }).catch(() => {
        if (!controller.signal.aborted) setFailed(true);
      });
    }

    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [item.id, item.has_image, item.updated_at]);

  return url && !failed ? (
    <img src={url} alt={item.name}
      onError={() => setFailed(true)} />
  ) : (
    <div className="dw-placeholder">
      <FiImage />
      <span>{failed ? "Image unavailable" :
        item.has_image ? "Loading..." : "No photo"}</span>
    </div>
  );
}

export default function DigitalWardrobePage() {
  const [items, setItems] = useState([]);
  const [lookRevision, setLookRevision] = useState(0);

  const refreshLooks = (wearResult) => {
    if (wearResult && typeof wearResult === "object") {
      const created = Array.isArray(wearResult.created)
        ? wearResult.created.length
        : wearResult.created;

      const existing = Array.isArray(wearResult.existing)
        ? wearResult.existing.length
        : wearResult.existing;

      setNotice(
        created === 0 && existing > 0
          ? "This wear was already recorded."
          : "Wear history updated successfully."
      );

      setRefresh(value => value + 1);
    }

    setLookRevision(value => value + 1);
  };
  const [stats, setStats] = useState({});
  const [config, setConfig] = useState(null);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [tab, setTab] = useState("all");
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState(null);
  const [photo, setPhoto] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [formError, setFormError] = useState("");

  const reload = () => setRefresh(n => n + 1);

  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;

    Promise.all([
      api.get(ROOT + "config/", { signal }),
      api.get(ROOT + "statistics/", { signal })
    ]).then(([a,b]) => {
      if (signal.aborted) return;
      setConfig(unpack(a));
      setStats(unpack(b));
    }).catch(err => {
      if (!signal.aborted) setError(message(err));
    });

    return () => controller.abort();
  }, [refresh, lookRevision]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);

    const timer = setTimeout(async () => {
      try {
        const params = {
          page,
          page_size: 12,
          archived: tab === "archived"
        };

        if (query.trim()) params.search = query.trim();
        if (category) params.category = category;
        if (tab === "favorites") params.favorite = true;
        if (tab === "clean") params.available = true;

        const response = await api.get(ROOT, {
          params,
          signal: controller.signal
        });

        if (controller.signal.aborted) return;
        const data = unpack(response);
        const rows = Array.isArray(data) ? data : data.results || [];

        if (!rows.length && page > 1) {
          setPage(p => p - 1);
          return;
        }

        setItems(rows);
        setCount(data.count ?? rows.length);

      } catch (err) {
        if (!controller.signal.aborted) {
          setItems([]);
          setError(message(err));
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 250);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [page, query, category, tab, refresh]);

  function openForm(item = null) {
    const initial = { ...empty };

    if (item) {
      for (const key of Object.keys(empty)) {
        initial[key] = item[key] ?? "";
      }
      initial.id = item.id;
    }

    setPhoto(null);
    setFormError("");
    setForm(initial);
  }

  async function save(event) {
    event.preventDefault();
    if (busy) return;

    if (!form.name.trim()) {
      setFormError("Enter a clothing name.");
      return;
    }

    if (photo && (
      photo.size > 10 * 1024 * 1024 ||
      !["image/jpeg","image/png","image/webp"].includes(photo.type)
    )) {
      setFormError("Use a JPG, PNG or WEBP image under 10 MB.");
      return;
    }

    setBusy(true);
    setFormError("");
    setError("");
    setNotice("");

    let savedId = form.id;
    let saved = false;

    try {
      const { id, ...data } = form;
      data.name = data.name.trim();
      data.purchase_price = data.purchase_price === ""
        ? null : data.purchase_price;

      const response = id
        ? await api.patch(`${ROOT}${id}/`, data)
        : await api.post(ROOT, data);

      const result = unpack(response);
      savedId = id || result?.id || result?.item?.id;

      if (!savedId) {
        setForm(null);
        reload();
        setError("Check your collection before adding this item again.");
        return;
      }

      saved = true;
      setForm(prev => ({ ...prev, id: savedId }));

      if (photo) {
        const upload = new FormData();
        upload.append("image", photo);

        await api.post(`${ROOT}${savedId}/image/`, upload, {
          timeout: 120000
        });
      }

      setForm(null);
      setPhoto(null);
      setNotice("Your wardrobe has been updated.");

      if (!id) {
        setTab("all");
        setQuery("");
        setCategory("");
        setPage(1);
      }

      reload();

    } catch (err) {
      setFormError(
        (saved ? "Item saved. Photo upload failed. Retry here. " : "")
        + message(err)
      );

      if (saved) reload();
    } finally {
      setBusy(false);
    }
  }

  async function action(item, type, data = {}) {
    if (busy) return;

    if (type === "delete" && !window.confirm(
      "Permanently delete this item and its wear history? Saved outfits may be affected. You can archive it instead."
    )) return;

    setBusy(true);
    setError("");
    setNotice("");

    try {
      if (type === "delete") {
        await api.delete(`${ROOT}${item.id}/`);
      } else {
        await api.post(`${ROOT}${item.id}/${type}/`, data);
      }

      reload();
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  function field(key, label, options = null) {
    const props = {
      value: form[key],
      required: ["name","category"].includes(key),
      onChange: e => setForm({
        ...form, [key]: e.target.value
      })
    };

    return (
      <label>
        {label}
        {options ? (
          <select {...props}>
            <option value="">Select {label}</option>
            <Choices values={options} />
          </select>
        ) : (
          <input {...props}
            type={key === "purchase_price" ? "number" : "text"}
            min={key === "purchase_price" ? 0 : undefined}
            step={key === "purchase_price" ? "0.01" : undefined}
            maxLength={key === "name" ? 150 : undefined}
          />
        )}
      </label>
    );
  }

  return (
    <main className="dw-page">
      <header className="dw-hero">
        <div>
          <small>NEXAMART / PERSONAL COLLECTION</small>
          <h1>My Wardrobe</h1>
          <p>Rediscover the clothes you already own.</p>

          <button className="dw-gold"
            disabled={!config || busy}
            onClick={() => openForm()}>
            <FiPlus /> Add clothing
          </button>
        </div>
      </header>

      <section className="dw-stats">
        {[
          ["Total pieces", stats.total_items],
          ["Favorites", stats.favorites],
          ["Ready to wear", stats.clean],
          ["Saved outfits", stats.saved_outfits],
          ["Collection value", stats.total_value != null
            ? "Rs. " + Number(stats.total_value).toLocaleString("en-PK")
            : null]
        ].map(([label, value]) => (
          <div key={label}>
            <small>{label}</small>
            <strong>{value ?? "-"}</strong>
          </div>
        ))}
      </section>

      <WardrobeStylist
        onLookSaved={refreshLooks}
        PrivateImage={PrivateImage}
        refresh={refresh}
        message={message}
      />

      <div id="virtual-looks" style={{scrollMarginTop:100}}>
        <VirtualLooks wardrobe />
      </div>

      <WardrobeLookbook
        PrivateImage={PrivateImage}
        refresh={refresh}
        revision={lookRevision}
        onChange={refreshLooks}
        message={message}
      />

      <WardrobePlanner
        PrivateImage={PrivateImage}
        refresh={refresh}
        revision={lookRevision}
        onChange={refreshLooks}
        message={message}
      />

      <WardrobeAnalytics
        refresh={refresh}
        revision={lookRevision}
        message={message}
      />

      <WardrobeShopping
        refresh={refresh}
        revision={lookRevision}
        message={message}
      />

      {/* WARDROBE_SHOPPING_COMPLETE */}

      <section className="dw-collection">
        <div className="dw-heading">
          <h2>Your collection</h2>
          <button aria-label="Refresh wardrobe" onClick={() => {
            setError("");
            reload();
          }}><FiRefreshCw /></button>
        </div>

        <div className="dw-filters">
          <input placeholder="Search your wardrobe..."
            aria-label="Search wardrobe"
            value={query}
            onChange={e => {
              setQuery(e.target.value);
              setPage(1);
            }} />

          <select value={category}
            aria-label="Filter by category"
            onChange={e => {
              setCategory(e.target.value);
              setPage(1);
            }}>
            <option value="">All categories</option>
            <Choices values={config?.categories} />
          </select>
        </div>

        <div className="dw-tabs">
          {[
            ["all","All items"],
            ["favorites","Favorites"],
            ["clean","Ready to wear"],
            ["archived","Archived"]
          ].map(([key,label]) => (
            <button key={key}
              className={tab === key ? "dw-active" : ""}
              onClick={() => {
                setTab(key);
                setPage(1);
              }}>{label}</button>
          ))}
        </div>

        {error && <p role="alert" className="dw-error">{error}</p>}
        {notice && <p role="status" className="dw-notice">{notice}</p>}

        {loading ? (
          <div className="dw-empty">Loading your collection...</div>
        ) : !items.length ? (
          <div className="dw-empty">
            <FiImage />
            <h3>{query || category || tab !== "all"
              ? "No matching items"
              : "Your collection starts here"}</h3>
            <p>Add your clothes to create your personal wardrobe.</p>
          </div>
        ) : (
          <div className="dw-grid">
            {items.map(item => (
              <article className="dw-card" key={item.id}>
                <div className="dw-photo">
                  <PrivateImage item={item} />

                  <button
                    disabled={busy}
                    aria-label="Toggle favorite"
                    aria-pressed={item.is_favorite}
                    className="dw-heart"
                    onClick={() => action(item,"favorite",{
                      is_favorite: !item.is_favorite
                    })}>
                    <FiHeart
                      fill={item.is_favorite ? "#ad344c" : "none"}
                      color={item.is_favorite ? "#ad344c" : "#183b32"}
                    />
                  </button>
                </div>

                <div className="dw-info">
                  <small>
                    {item.category?.replaceAll("_"," ")}
                    {item.size ? ` / ${item.size}` : ""}
                  </small>

                  <h3>{item.name}</h3>

                  <p>
                    <i style={{
                      background: item.color_hex || "#e9e8e3"
                    }} />
                    {item.color_name || "Color pending"}
                  </p>

                  <p>{item.fabric || "Fabric unspecified"}
                    {" / "}Worn {item.wear_count ?? 0} times</p>

                  <select
                    aria-label={`Laundry status for ${item.name}`}
                    disabled={busy || !config}
                    value={item.laundry_status}
                    onChange={e => action(item,"laundry",{
                      laundry_status: e.target.value
                    })}>
                    <Choices values={config?.laundry_statuses} />
                  </select>

                  <div className="dw-actions">
                    <button disabled={busy || !config}
                      onClick={() => openForm(item)}>
                      <FiEdit2 /> Edit
                    </button>

                    <button disabled={busy}
                      onClick={() => action(item,"archive",{
                        is_archived: !item.is_archived
                      })}>
                      <FiArchive />
                      {item.is_archived ? "Restore" : "Archive"}
                    </button>

                    <button disabled={busy}
                      aria-label={`Delete ${item.name}`}
                      onClick={() => action(item,"delete")}>
                      <FiTrash2 />
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}

        {count > 12 && (
          <div className="dw-pagination">
            <button disabled={page <= 1 || loading}
              onClick={() => setPage(p => p - 1)}>
              Previous
            </button>
            <span>{page} / {Math.ceil(count / 12)}</span>
            <button disabled={page * 12 >= count || loading}
              onClick={() => setPage(p => p + 1)}>
              Next
            </button>
          </div>
        )}
      </section>

      {form && config && (
        <div className="dw-overlay">
          <form className="dw-modal"
            role="dialog" aria-modal="true"
            aria-label="Clothing details"
            onSubmit={save}
            onKeyDown={e => {
              if (e.key === "Escape" && !busy) setForm(null);
            }}>

            <div className="dw-heading">
              <h2>{form.id ? "Edit clothing" : "Add clothing"}</h2>
              <button type="button" disabled={busy}
                aria-label="Close"
                onClick={() => setForm(null)}>
                <FiX />
              </button>
            </div>

            <fieldset disabled={busy}>
              <label className="dw-upload">
                <FiImage />
                {form.id ? "Replace clothing photo" : "Upload clothing photo"}
                <input type="file" accept="image/jpeg,image/png,image/webp"
                  onChange={e => setPhoto(e.target.files?.[0] || null)} />
                <small>JPG, PNG or WEBP up to 10 MB. Automatic color detection.</small>
              </label>

              <div className="dw-fields">
                {field("name","Clothing name")}
                {field("category","Category",config.categories)}
                {field("brand","Brand")}
                {field("fabric","Fabric")}
                {field("size","Size")}
                {field("purchase_price","Purchase price (PKR)")}
                {field("season","Season",config.seasons)}
                {field("clothing_type","Clothing type",config.clothing_types)}
                {field("condition","Condition",config.conditions)}
                {field("laundry_status","Laundry",config.laundry_statuses)}
              </div>

              <label>
                Notes
                <textarea value={form.notes}
                  onChange={e => setForm({
                    ...form, notes: e.target.value
                  })} />
              </label>

              {formError && (
                <p role="alert" className="dw-error">{formError}</p>
              )}

              <button type="submit" className="dw-save">
                {busy ? "Saving..." : "Save to wardrobe"}
              </button>
            </fieldset>
          </form>
        </div>
      )}
    </main>
  );
}
