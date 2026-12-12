export const base = (
  import.meta.env.VITE_API_URL || "http://localhost:8000"
).replace(/\/$/, "");
export function session() {
  return JSON.parse(sessionStorage.getItem("nexa-session") || "null");
}
export async function request(path, options = {}) {
  const token = session()?.token;
  const res = await fetch(base + path, {
    ...options,
    headers: {
      ...(typeof options.body === "string"
        ? { "Content-Type": "application/json" }
        : {}),
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...options.headers,
    },
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : res.status === 422
          ? "Check the fields and try again."
          : "Request failed (" + res.status + ")",
    );
  }
  return options.stream ? res : res.json();
}
export const post = (path, data) =>
  request(path, {
    method: "POST",
    body: data === undefined ? undefined : JSON.stringify(data),
  });
export async function readEvents(response, onEvent) {
  const reader = response.body.getReader(),
    decoder = new TextDecoder();
  let buffer = "",
    doneEvent = false;
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const lines = buffer.split("\n");
      buffer = lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.error) throw Error(event.error);
        if (event.done) doneEvent = true;
        onEvent(event);
      }
      if (done) break;
    }
    if (!doneEvent)
      throw Error("Connection interrupted before the answer was saved.");
  } finally {
    reader.releaseLock();
  }
}
