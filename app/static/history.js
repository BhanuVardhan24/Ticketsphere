(() => {
  const element = id => document.getElementById(id);

  let currentPage = 1;
  let currentStatus = "all";
  let totalPages = 0;
  let requestVersion = 0;

  function formatTimestamp(value) {
    if (!value) {
      return "Unavailable";
    }

    return new Intl.DateTimeFormat("en-IN", {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: "Asia/Kolkata"
    }).format(new Date(value)) + " IST";
  }

  function formatServiceDate(value) {
    if (!value) {
      return "Unavailable";
    }

    return new Intl.DateTimeFormat("en-IN", {
      dateStyle: "long",
      timeZone: "Asia/Kolkata"
    }).format(new Date(`${value}T12:00:00+05:30`));
  }

  function formatAmount(value) {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0
    }).format(value);
  }

  function createText(tag, className, value) {
    const node = document.createElement(tag);

    node.className = className;
    node.textContent = value;

    return node;
  }

  function addField(container, label, value) {
    const field = document.createElement("div");

    field.className = "history-field";

    field.append(
      createText("span", "field-label", label),
      createText("strong", "field-value", value)
    );

    container.append(field);
  }

  function renderBooking(record) {
    const card = document.createElement("article");

    card.className = "history-card";

    const header = document.createElement("div");

    header.className = "history-card-header";

    const titleGroup = document.createElement("div");

    titleGroup.append(
      createText(
        "span",
        "history-category",
        record.category
      ),
      createText(
        "h2",
        "history-title",
        record.title
      ),
      createText(
        "p",
        "history-venue",
        record.venue
      )
    );

    const badge = createText(
      "span",
      `booking-status status-${record.booking_status}`,
      record.booking_status.toUpperCase()
    );

    header.append(titleGroup, badge);

    card.append(header);

    const details = document.createElement("div");

    details.className = "history-grid";

    addField(
      details,
      "Service date",
      formatServiceDate(record.service_date)
    );

    addField(
      details,
      "Time",
      record.departure
    );

    addField(
      details,
      "Seat",
      record.seat_no
    );

    addField(
      details,
      "Ticket price",
      formatAmount(record.price_inr)
    );

    addField(
      details,
      "Payment status",
      record.payment_status.replaceAll("_", " ")
    );

    addField(
      details,
      "Payment attempts",
      record.attempts
    );

    addField(
      details,
      "Transaction time",
      formatTimestamp(record.created_at)
    );

    addField(
      details,
      "Last updated",
      formatTimestamp(record.updated_at)
    );

    card.append(details);

    const references = document.createElement("div");

    references.className = "history-references";

    if (record.booking_reference) {
      references.append(
        createText(
          "p",
          "reference",
          `Booking reference: ${record.booking_reference}`
        )
      );
    }

    references.append(
      createText(
        "p",
        "reference",
        `Payment ID: ${record.payment_id}`
      )
    );

    card.append(references);

    return card;
  }

  async function loadHistory() {
    const version = ++requestVersion;

    const container = element("history-list");

    container.replaceChildren();

    element("history-summary").textContent =
      "Loading booking history…";

    element("history-previous").disabled = true;
    element("history-next").disabled = true;
    element("history-page").textContent = "";

    try {
      const params = new URLSearchParams({
        page: String(currentPage),
        status: currentStatus
      });

      const data = await api(
        `/api/bookings?${params.toString()}`
      );

      if (version !== requestVersion) {
        return;
      }

      totalPages = data.total_pages;

      element("history-summary").textContent =
        `${data.total} transaction${data.total === 1 ? "" : "s"}`;

      if (data.bookings.length === 0) {
        const empty = createText(
          "div",
          "history-empty",
          "No transactions found."
        );

        container.append(empty);
      }

      for (const record of data.bookings) {
        container.append(renderBooking(record));
      }

      element("history-page").textContent =
        totalPages > 0
          ? `Page ${currentPage} of ${totalPages}`
          : "";

      element("history-previous").disabled =
        currentPage <= 1;

      element("history-next").disabled =
        currentPage >= totalPages;

    } catch (error) {
      if (version !== requestVersion) {
        return;
      }

      element("history-summary").textContent =
        `Unable to load booking history. ${error.message}`;
    }
  }

  element("show-catalog").onclick = () => {
    element("catalog-section").hidden = false;
    element("history-section").hidden = true;

    element("show-catalog").setAttribute(
      "aria-pressed",
      "true"
    );

    element("show-history").setAttribute(
      "aria-pressed",
      "false"
    );
  };

  element("show-history").onclick = () => {
    element("catalog-section").hidden = true;
    element("history-section").hidden = false;

    element("show-catalog").setAttribute(
      "aria-pressed",
      "false"
    );

    element("show-history").setAttribute(
      "aria-pressed",
      "true"
    );

    currentPage = 1;

    loadHistory();
  };

  const filterButtons = document.querySelectorAll(
    "#history-filters button"
  );

  for (const button of filterButtons) {
    button.onclick = () => {
      currentStatus = button.dataset.status;

      currentPage = 1;

      for (const other of filterButtons) {
        other.setAttribute(
          "aria-pressed",
          String(other === button)
        );
      }

      loadHistory();
    };
  }

  element("refresh-history").onclick = loadHistory;

  element("history-previous").onclick = () => {
    if (currentPage > 1) {
      currentPage--;
      loadHistory();
    }
  };

  element("history-next").onclick = () => {
    if (currentPage < totalPages) {
      currentPage++;
      loadHistory();
    }
  };
})();