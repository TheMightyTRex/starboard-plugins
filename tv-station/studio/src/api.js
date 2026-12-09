// The studio's JSON API, under /t/<token>/studio/api/ (phase 1, and the reads added in phase 2).
let base = "";

export function setBase(b) {
  base = b;
}

export const rootUrl = () => base.replace(/\/studio$/, "");

async function answer(r) {
  let body = {};
  try {
    body = await r.json();
  } catch {
    // An answer with no body is read as the status alone.
  }
  if (!r.ok) throw new Error(body.error || "That did not work. Try again");
  return body;
}

export function get(path) {
  return fetch(`${base}/api/${path}`, { cache: "no-store" }).then(answer);
}

export function op(body) {
  return fetch(`${base}/api/op`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(answer);
}
