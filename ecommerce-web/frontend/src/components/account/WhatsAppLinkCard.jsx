import { useEffect, useState } from "react";
import { createWhatsAppLinkCode, getWhatsAppLinkStatus, unlinkWhatsApp } from "../../services/whatsappService";
import { getApiErrorMessage } from "../../utils/apiData";

export default function WhatsAppLinkCard() {
  const [linked, setLinked] = useState(false);
  const [optIn, setOptIn] = useState(false);
  const [code, setCode] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const refresh = async () => {
    setError("");
    try {
      const status = await getWhatsAppLinkStatus();
      setLinked(status.linked === true);
      setOptIn(status.notifications_opt_in === true);
      if (status.linked) setCode("");
    } catch (exception) {
      setError(getApiErrorMessage(exception, "Could not load WhatsApp link status."));
    }
  };

  useEffect(() => { void refresh(); }, []);

  const generate = async () => {
    setLoading(true); setError("");
    try {
      const response = await createWhatsAppLinkCode(optIn);
      setCode(response.code); setExpiresAt(response.expires_at);
    } catch (exception) {
      setError(getApiErrorMessage(exception, "Unable to create link code."));
    } finally { setLoading(false); }
  };

  const revoke = async () => {
    if (!window.confirm("Unlink your WhatsApp account from NexaMart?")) return;
    setLoading(true); setError("");
    try {
      await unlinkWhatsApp();
      setLinked(false); setCode(""); setOptIn(false);
    } catch (exception) {
      setError(getApiErrorMessage(exception, "Could not unlink WhatsApp."));
    } finally { setLoading(false); }
  };

  return (
    <section className="account-center-card" aria-label="WhatsApp AI account connection">
      <div className="account-card-heading"><div><span>EngagePilot AI</span><h2>Connect WhatsApp</h2></div></div>
      <p>Connect your WhatsApp account securely to use your NexaMart cart, orders and support through the AI agent.</p>
      <p><strong>Status:</strong> {linked ? "Linked" : "Not linked"}</p>
      {error && <p className="store-message error" role="alert">{error}</p>}
      {!linked && <>
        <label style={{ display: "flex", gap: 10, alignItems: "center", marginBottom: 12 }}>
          <input type="checkbox" checked={optIn} onChange={(e) => setOptIn(e.target.checked)} />
          <span>I agree to receive order confirmation notifications on WhatsApp (optional).</span>
        </label>
        <button type="button" onClick={generate} disabled={loading}>
          {loading ? "Generating..." : "Generate Secure Link Code"}
        </button>
        {code && <div style={{ marginTop: 12 }}>
          <p>Send this to the NexaMart official WhatsApp number. Do not share this code with others.</p>
          <code style={{ display: "block", overflowWrap: "anywhere", padding: 12, background: "#f3f4f6", color: "#1f2937" }}>LINK {code}</code>
          <p>Expires: {new Date(expiresAt).toLocaleString()}</p>
          <button type="button" onClick={() => navigator.clipboard?.writeText(`LINK ${code}`)}>Copy link command</button>
          <button type="button" onClick={refresh} style={{ marginLeft: 10 }}>Check link status</button>
        </div>}
      </>}
      {linked && <>
        <p>Order WhatsApp notifications: {optIn ? "Enabled" : "Off"}</p>
        <button type="button" disabled={loading} onClick={revoke}>Unlink WhatsApp</button>
      </>}
    </section>
  );
}
