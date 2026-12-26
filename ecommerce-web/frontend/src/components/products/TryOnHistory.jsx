import React, { useEffect, useState, useRef } from "react";
import { Link } from "react-router-dom";
import apiClient from "../../api/client";
import "./TryOnHistory.css";

const base = "/virtual-tryon/history/";
function message(e, fallback) {
  const data = e.response?.data;
  const msg = data?.error?.message ?? data?.error ?? data?.detail;
  return typeof msg === "string" ? msg : fallback;
}

export function SaveLook({ result, ticket }) {
  const [status, change] = useState("");
  const [error, warn] = useState("");
  const busy = useRef(false);
  async function save() {
    if (!ticket || busy.current || status === "saved") return;
    busy.current = true;
    change("saving");
    warn("");
    try {
      const binary = atob(result.split(",")[1]);
      const png = result.startsWith("data:image/png");
      const file = new Blob([Uint8Array.from(binary, c => c.charCodeAt(0))],
        {type: png ? "image/png" : "image/jpeg"});
      const data = new FormData();
      data.append("ticket", ticket);
      data.append("result", file, png ? "look.png" : "look.jpg");
      await apiClient.post(base, data, {timeout: 30000});
      change("saved");
    } catch (e) {
      change("");
      warn(message(e, "Could not confirm this save. Check your history before retrying."));
    } finally { busy.current = false; }
  }
  return <div className="nth-save">
    {ticket && <button type="button" disabled={!!status} onClick={save}>
      {status === "saving" ? "Saving..." : status === "saved" ? "Saved to history" : "Save to My History"}
    </button>}
    <Link to="/try-on-history">View My Try-On History</Link>
    <small>{status === "saved" ? "Your generated look is saved privately." :
      ticket ? "Only the generated image is saved. Save within one hour." :
        "Saving is unavailable for this preview. You can still download it."}</small>
    {error && <span role="alert">{error}</span>}
  </div>;
}

function Look({ item, remove, wardrobe, update }) {
  const [busy, setBusy] = useState(false);

  async function toggle() {
    if (busy || deleting) return;

    setBusy(true);
    warn("");

    try {
      await apiClient.request({
        url: base + item.id + "/wardrobe/",
        method: item.in_wardrobe ? "delete" : "put",
        timeout: 15000
      });

      update(item.id, !item.in_wardrobe);

    } catch (e) {
      warn(
        message(
          e,
          "Could not confirm the update. Refresh to check."
        )
      );
    } finally {
      setBusy(false);
    }
  }
  const [src, setSrc] = useState("");
  const [failed, fail] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, warn] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    let url;
    apiClient.get(base + item.id + "/image/", {responseType:"blob",
      signal:controller.signal, timeout:30000}).then(({data}) => {
      if (controller.signal.aborted) return;
      url = URL.createObjectURL(data);
      setSrc(url);
    }).catch(() => { if (!controller.signal.aborted) fail(true); });
    return () => { controller.abort(); if (url) URL.revokeObjectURL(url); };
  }, [item.id]);

  async function erase() {
    if (deleting || !window.confirm("Delete permanently from history and virtual looks?")) return;
    setDeleting(true);
    try {
      await apiClient.delete(base + item.id + "/", {timeout:20000});
      remove(item.id);
    } catch (e) {
      warn(message(e, "Could not confirm deletion. Refresh the page."));
      setDeleting(false);
    }
  }
  return <article>
    <div className="nth-frame">{failed ? "Preview unavailable" : src ?
      <img src={src} alt={item.name + " virtual try-on"} onError={() => fail(true)} /> :
      "Loading preview..."}</div>
    <time>{new Date(item.created_at).toLocaleDateString(undefined,
      {day:"numeric",month:"short",year:"numeric"})}</time>
    <h2><Link to={"/products/" + encodeURIComponent(item.slug)}>{item.name}</Link></h2>
    <div className="nth-row">
      {src && !failed && <a href={src} download={"NexaMart-" + item.id + "." + item.format}>Download</a>}
      {!wardrobe && (
        <button
          type="button"
          onClick={erase}
          disabled={busy || deleting}
        >
          {deleting ? "Deleting..." : "Delete"}
        </button>
      )}
    </div>
    <button
      type="button"
      disabled={busy || deleting}
      onClick={toggle}
    >
      {busy
        ? "Updating..."
        : item.in_wardrobe
          ? "Remove from Wardrobe"
          : "Add to Wardrobe"}
    </button>

    {error && <p role="alert">{error}</p>}
  </article>;
}

export default function TryOnHistory({ wardrobe = false }) {
  const Container = wardrobe ? "section" : "main";

  function update(id, value) {
    setItems(old =>
      old.map(x =>
        x.id === id
          ? {...x, in_wardrobe: value}
          : x
      ).filter(x => !wardrobe || x.in_wardrobe)
    );
  }
  const [items, setItems] = useState(null);
  const [error, warn] = useState("");
  const [page, setPage] = useState(0);
  useEffect(() => {
    const c = new AbortController();
    apiClient.get(base, {signal:c.signal, timeout:20000}).then(({data}) => {
      const list = data?.items ?? data?.data?.items;
      if (!Array.isArray(list)) throw new Error();
      if (!c.signal.aborted) setItems(wardrobe ? list.filter(x => x.in_wardrobe) : list);
    }).catch(e => { if (!c.signal.aborted) warn(message(e, "Unable to load your looks. Refresh to retry.")); });
    return () => c.abort();
  }, [wardrobe]);
  const last = Math.max(0, Math.ceil((items?.length || 0)/6)-1);
  const current = Math.min(last,page);
  return <Container className="nth-page">
    {wardrobe
      ? <Link to="/try-on-history">Manage Try-On History</Link>
      : <Link to="/digital-wardrobe#virtual-looks">Open Digital Wardrobe</Link>
    }
    <header><small>NEXAMART / PRIVATE COLLECTION</small>
      {wardrobe
        ? <h2>My Virtual Looks</h2>
        : <h1>My Try-On History</h1>
      }
      <p>Revisit your saved looks without generating a new image.</p>
    </header>
    {error ? <p role="alert">{error}</p> : !items ? <p>Loading looks...</p> :
      !items.length ? <p>{wardrobe
        ? "Select Add to Wardrobe in your Try-On History."
        : "Choose Save to My History after your next try-on."
      }</p> :
      <div className="nth-grid">{items.slice(current*6,current*6+6).map(item =>
        <Look wardrobe={wardrobe} update={update} key={item.id} item={item} remove={id => setItems(old => old.filter(x => x.id !== id))} />
      )}</div>}
    {last > 0 && <nav aria-label="Saved looks">
      <button disabled={!current} onClick={() => setPage(current-1)}>Previous</button>
      <span>{current+1} / {last+1}</span>
      <button disabled={current === last} onClick={() => setPage(current+1)}>Next</button>
    </nav>}
  </Container>;
}
