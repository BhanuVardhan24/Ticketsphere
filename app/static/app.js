const el = id => document.getElementById(id);
let catalog = [], active = null, seat = null, filter = "All";
let busy = false, mapVersion = 0, requestId = null, retryId = null;

const categoryRoutes = {
  Movie: "movies",
  Train: "trains",
  Bus: "buses"
};

function categoryRoute(event) {
  const route = categoryRoutes[event.category];

  if (!route) {
    throw new Error("Unknown booking category");
  }

  return route;
}

function generateRequestId() {
  if (typeof globalThis.crypto?.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }

  if (typeof globalThis.crypto?.getRandomValues !== "function") {
    throw new Error("This browser cannot generate a secure payment ID.");
  }

  const bytes = new Uint8Array(16);

  globalThis.crypto.getRandomValues(bytes);

  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;

  const hex = Array.from(bytes, byte =>
    byte.toString(16).padStart(2, "0")
  ).join("");

  return [
    hex.slice(0, 8),
    hex.slice(8, 12),
    hex.slice(12, 16),
    hex.slice(16, 20),
    hex.slice(20, 32)
  ].join("-");
}

async function api(path, options = {}) {
  const res = await fetch(path, { cache: "no-store", ...options });
  if (res.status === 401) {
    location.replace("/");
    throw new Error("Session expired.");
  }
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed.");
  return data;
}

function button(label, action) {
  const node = document.createElement("button");
  node.type = "button";
  node.textContent = label;
  node.onclick = action;
  return node;
}

function controls() {
  el("pay").disabled = busy || !seat || Boolean(retryId);
  el("pay").textContent = seat ? `Pay ₹${active.price_inr} · Seat ${seat}` : "Choose a seat";
  el("retry").hidden = !retryId;
  el("retry").disabled = busy;
  el("scenario").disabled = busy;
}

function clearAttempt() {
  requestId = null;
  retryId = null;
  el("message").textContent = "";
  controls();
}

function renderCatalog() {
  el("filters").replaceChildren();
  for (const category of ["All", "Movie", "Bus", "Train"]) {
    const b = button(category, () => {
      if (busy) return;
      filter = category;
      selectEvent(catalog.find(e => filter === "All" || e.category === filter));
    });
    b.setAttribute("aria-pressed", String(category === filter));
    b.disabled =
      category !== "All" &&
      !catalog.some(event => event.category === category);
    el("filters").append(b);
  }
  el("events").replaceChildren();
  for (const e of catalog.filter(e => filter === "All" || e.category === filter)) {
    const b = button("", () => { if (!busy) selectEvent(e); });
    b.className = e.id === active?.id ? "event active" : "event";
    for (const [tag, value] of [
      ["small", e.category], ["strong", e.title],
      ["span", `${e.venue} · ${e.departure} · ₹${e.price_inr}`]
    ]) {
      const child = document.createElement(tag);
      child.textContent = value;
      b.append(child);
    }
    el("events").append(b);
  }
}

async function refreshMap() {
  const version = ++mapVersion;
  seat = null;
  controls();
  el("seats").replaceChildren();
  try {
    const rows = await api(`/api/${categoryRoute(active)}/events/${active.id}/seats`);
    if (version !== mapVersion) return;
    for (const row of rows) {
      const b = button(String(row.seat_no), () => {
        if (busy) return;
        seat = row.seat_no;
        clearAttempt();
        for (const other of el("seats").children) {
          other.setAttribute("aria-pressed", String(other === b));
        }
      });
      b.className = "seat";
      b.disabled = !row.available;
      b.setAttribute("aria-label", `Seat ${row.seat_no}, ${row.available ? "available" : "booked"}`);
      b.setAttribute("aria-pressed", "false");
      el("seats").append(b);
    }
  } catch (err) {
    if (version === mapVersion) el("error").textContent = err.message;
  }
}

function selectEvent(e) {
  if (!e) return;
  active = e;
  clearAttempt();
  el("selection").textContent = e.title;
  el("details").textContent = `${e.venue} · ${e.departure}`;
  renderCatalog();
  return refreshMap();
}

async function waitForPayment(paymentId) {
  for (let attempt = 0; attempt < 60; attempt++) {
    await new Promise(resolve => setTimeout(resolve, 2000));

    const result = await api(`/api/payments/${paymentId}`);

    if (result.status !== "pending") {
      return result;
    }

    el("message").textContent =
      `Payment processing… ${2 * (attempt + 1)} seconds`;
  }

  return null;
}

async function pay(retry) {
  if (busy || !seat) return;

  busy = true;
  controls();

  try {
    requestId ??= generateRequestId();

    const path = retry
      ? `/api/payments/${retryId}/retry`
      : `/api/${categoryRoute(active)}/events/${active.id}/checkout`;

    const options = retry
      ? { method: "POST" }
      : {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            seat_no: seat,
            scenario: el("scenario").value,
            request_id: requestId
          })
        };

    let result = await api(path, options);

    if (result.status === "pending") {
      el("message").textContent =
        "Payment submitted. Waiting for confirmation…";

      result = await waitForPayment(result.id);

      if (!result) {
        el("message").textContent =
          "Payment is still pending. Check My Bookings for updates.";

        await refreshMap();

        requestId = null;
        retryId = null;

        return;
      }
    }

    retryId = null;

    if (result.status === "succeeded") {
      el("message").textContent =
        `Payment successful on attempt ${result.attempts}. ` +
        `Seat ${seat} confirmed. Reference ${result.booking_ref}`;

      requestId = null;

      await refreshMap();

    } else if (result.status === "seat_taken") {
      el("message").textContent =
        "This seat is already booked.";

      requestId = null;

      await refreshMap();

    } else {
      el("message").textContent =
        result.failure_reason || "Payment failed.";

      if (result.scenario === "retry_success") {
        retryId = result.id;
      } else {
        requestId = null;
      }
    }

  } catch (error) {
    el("message").textContent =
      `${error.message} Check My Bookings before submitting again.`;

  } finally {
    busy = false;
    controls();
  }
}

el("scenario").onchange = clearAttempt;
el("pay").onclick = () => pay(false);
el("retry").onclick = () => pay(true);
el("logout").onclick = async () => {
  try {
    await api("/api/logout", { method: "POST" });
    location.replace("/");
  } catch (err) {
    el("error").textContent = err.message;
  }
};

async function start() {
  const user = await api("/api/me");

  const categories = [
    "movies",
    "trains",
    "buses"
  ];

  const results = await Promise.allSettled(
    categories.map(category =>
      api(`/api/${category}/events`)
    )
  );

  const unavailable = [];

  catalog = [];

  results.forEach((result, index) => {
    if (result.status === "fulfilled") {
      catalog.push(...result.value);
    } else {
      unavailable.push(categories[index]);
    }
  });

  el("booking").hidden = false;

  if (unavailable.length > 0) {
    el("error").textContent =
      `Temporarily unavailable: ${unavailable.join(", ")}`;
  } else {
    el("error").textContent = "";
  }

  if (!catalog.length) {
    el("summary").textContent =
      "No listings are currently available.";

    return;
  }

  const day = new Intl.DateTimeFormat("en-IN", {
    dateStyle: "full"
  }).format(
    new Date(`${catalog[0].service_date}T12:00:00`)
  );

  el("summary").textContent =
    `${day} · ${catalog.length} listings · Signed in as ${user.display_name}`;

  await selectEvent(catalog[0]);
}

start().catch(err => { el("error").textContent = err.message; });