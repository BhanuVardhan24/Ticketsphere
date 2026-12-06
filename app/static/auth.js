const el = id => document.getElementById(id);
let signup = false;

function mode(create) {
  signup = create;
  const title = create ? "Create account" : "Sign in";
  el("heading").textContent = el("submit").textContent = title;
  el("name-row").hidden = !create;
  el("name").required = create;
  el("password").minLength = create ? 10 : 1;
  el("password").autocomplete = create ? "new-password" : "current-password";
  el("login-mode").setAttribute("aria-pressed", String(!create));
  el("signup-mode").setAttribute("aria-pressed", String(create));
  el("message").textContent = create ? "Use at least 10 characters for your password." : "";
}

el("login-mode").onclick = () => mode(false);
el("signup-mode").onclick = () => mode(true);

el("auth").onsubmit = async event => {
  event.preventDefault();
  el("submit").disabled = true;
  const data = { email: el("email").value, password: el("password").value };
  if (signup) data.display_name = el("name").value;
  try {
    const res = await fetch(signup ? "/api/signup" : "/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data)
    });
    const body = await res.json();
    if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Check your account details.");
    location.replace("/book");
  } catch (error) {
    el("message").textContent = error.message;
  } finally {
    el("submit").disabled = false;
  }
};

fetch("/api/me", { cache: "no-store" }).then(res => {
  if (res.ok) location.replace("/book");
}).catch(() => {});