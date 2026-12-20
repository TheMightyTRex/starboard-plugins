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
  if (!r.ok) throw Object.assign(new Error(body.error || "That did not work. Try again"), { fields: body.fields, step: body.step, index: body.index });
  return body;
}

export function get(path) {
  return fetch(`${base}/api/${path}`, { cache: "no-store" }).then(answer);
}

export function op(body) {
  return fetch(`${base}/api/op`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(answer);
}

// A file sent to the studio's own upload route (phase 4): the file itself is the body, so it is streamed, never held in the page.
export function upload(kind, query, file) {
  const q = Object.entries({ ...query, name: file.name }).map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`).join("&");
  return fetch(`${base}/api/upload/${kind}?${q}`, { method: "POST", body: file }).then(answer);
}
