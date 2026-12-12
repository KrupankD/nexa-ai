import React, { useState } from "react";
export function Bars({ title, data }) {
  const [selected, set] = useState(null);
  const max = Math.max(1, ...data.map((x) => Math.abs(x.n)));
  return (
    <section className="chart">
      <h3>{title}</h3>
      {!data.length ? (
        <p>No observations yet.</p>
      ) : (
        data.map((x) => (
          <button
            title={String(x.n)}
            key={x.label}
            onClick={() => set(x.label === selected ? null : x.label)}
            aria-expanded={selected === x.label}
          >
            <span>{x.label}</span>
            <i
              style={{ width: Math.max(1, (Math.abs(x.n) / max) * 100) + "%" }}
            />
            <b>{Number(x.n.toFixed(2))}</b>
            {selected === x.label && (
              <small>
                {title} · {x.label} · {x.n}
              </small>
            )}
          </button>
        ))
      )}
    </section>
  );
}
export function Dashboard({ data }) {
  const cards = {
    Conversations: data.conversations,
    Messages: data.messages,
    Documents: data.documents,
    "Avg. response time":
      data.latency == null ? "—" : data.latency.toFixed(2) + " s",
    "Reported tokens": data.tokens ?? "—",
    "Positive feedback": data.ratings.votes
      ? Math.round(data.ratings.positive) +
        "% (" +
        data.ratings.votes +
        " votes)"
      : "No votes",
  };
  return (
    <div className="dashboard">
      <p className="eyebrow">WORKSPACE</p>
      <h1>Usage analytics</h1>
      <div className="metrics">
        {Object.entries(cards).map(([k, v]) => (
          <article key={k}>
            <small>{k}</small>
            <strong>{v}</strong>
          </article>
        ))}
      </div>
      <Bars title="Completed responses by day" data={data.daily} />
      <Bars title="Responses by assistant mode" data={data.modes} />
    </div>
  );
}
