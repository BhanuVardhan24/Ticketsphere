const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const { webcrypto } = require("node:crypto");

const source = fs.readFileSync(
  "app/static/app.js",
  "utf8"
);

const context = {
  crypto: {
    getRandomValues: webcrypto.getRandomValues.bind(webcrypto)
  },

  document: {
    getElementById() {
      return {};
    }
  },

  fetch: () => new Promise(() => {}),

  location: {
    replace() {}
  },

  console
};

vm.createContext(context);

vm.runInContext(source, context);

const ids = new Set();

for (let i = 0; i < 1000; i++) {
  const id = context.generateRequestId();

  assert.match(
    id,
    /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
  );

  assert.equal(ids.has(id), false);

  ids.add(id);
}

console.log("PASS: UUID generation without crypto.randomUUID");
console.log("PASS: 1000 valid unique UUID v4 identifiers");