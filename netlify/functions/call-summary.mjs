// Receives ElevenLabs post-call webhooks for the virtual receptionist and
// files each call as a "call-summary" Netlify form submission. Netlify then
// emails it to the owner, like the website's quote requests.
import { createHmac, timingSafeEqual } from "node:crypto";

const AGENT_ID = "agent_7501ma90zjx3fqq8dr49r18sw10g";
const MAX_AGE_SECS = 30 * 60;

function validSignature(header, body, secret) {
  if (!header || !secret) return false;
  const parts = Object.fromEntries(
    header.split(",").map((p) => {
      const i = p.indexOf("=");
      return [p.slice(0, i).trim(), p.slice(i + 1).trim()];
    })
  );
  const t = Number(parts.t);
  if (!parts.v0 || !Number.isFinite(t)) return false;
  if (Math.abs(Date.now() / 1000 - t) > MAX_AGE_SECS) return false;
  const expected = createHmac("sha256", secret).update(`${parts.t}.${body}`).digest("hex");
  const a = Buffer.from(expected);
  const b = Buffer.from(parts.v0);
  return a.length === b.length && timingSafeEqual(a, b);
}

function value(results, key) {
  const v = results?.[key]?.value;
  if (v === null || v === undefined) return "";
  return String(v).trim();
}

export default async (req) => {
  if (req.method !== "POST") return new Response("Method not allowed", { status: 405 });

  const body = await req.text();
  if (!validSignature(req.headers.get("elevenlabs-signature"), body, process.env.ELEVENLABS_WEBHOOK_SECRET)) {
    return new Response("Invalid signature", { status: 401 });
  }

  let event;
  try {
    event = JSON.parse(body);
  } catch {
    return new Response("Bad JSON", { status: 400 });
  }

  // Only transcript events for this agent become emails; acknowledge the rest.
  const data = event?.data ?? {};
  if (event?.type !== "post_call_transcription" || data.agent_id !== AGENT_ID) {
    return new Response("Ignored", { status: 200 });
  }

  const r = data.analysis?.data_collection_results ?? {};
  const urgent = value(r, "urgent").toLowerCase() === "true";
  const name = value(r, "caller_name") || "Unknown caller";
  const org = value(r, "organization");
  const reason = value(r, "call_reason") || data.analysis?.call_summary_title || "Call";

  const start = data.metadata?.start_time_unix_secs;
  const callTime = start
    ? new Date(start * 1000).toLocaleString("en-US", { timeZone: "America/New_York", dateStyle: "medium", timeStyle: "short" }) + " ET"
    : "";
  const secs = data.metadata?.call_duration_secs ?? 0;

  const fields = {
    "form-name": "call-summary",
    subject: `${urgent ? "URGENT - " : ""}New call: ${reason} - ${name}${org ? ` (${org})` : ""}`,
    urgent: urgent ? "YES - call back ASAP" : "No",
    caller_name: name,
    organization: org,
    phone: value(r, "phone"),
    email: value(r, "email"),
    call_reason: reason,
    work_needed: value(r, "work_needed"),
    solicitation_number: value(r, "solicitation_number"),
    due_date: value(r, "due_date"),
    meeting_request: value(r, "meeting_request"),
    language: value(r, "language"),
    summary: data.analysis?.transcript_summary ?? "",
    call_time: callTime,
    call_length: `${Math.floor(secs / 60)} min ${secs % 60} sec`,
    conversation_link: data.conversation_id
      ? `https://elevenlabs.io/app/agents/history/${data.conversation_id}`
      : "",
  };

  const site = process.env.URL || "https://malicksawadogollc.com";
  const res = await fetch(`${site}/forms/call-summary.html`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams(fields).toString(),
    redirect: "manual",
  });

  if (res.status >= 400) {
    console.error("Form submission failed", res.status);
    return new Response("Could not file call summary", { status: 502 });
  }
  return new Response("OK", { status: 200 });
};

export const config = { path: "/api/call-summary" };
