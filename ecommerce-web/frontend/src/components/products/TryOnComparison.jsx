import React, { useState } from "react";

export default function TryOnComparison({
  original,
  generated,
}) {
  const [position, setPosition] = useState(50);

  if (!original || !generated) return null;

  return (
    <section className="nx-compare">

      <div className="nx-compare-header">
        <span>THE TRANSFORMATION</span>
        <h3>Before &amp; After</h3>
        <p>Drag the slider to compare your new look.</p>
      </div>

      <div
        className="nx-compare-stage"
        style={{ "--split": `${position}%` }}
      >
        <img
          className="nx-compare-photo"
          src={generated}
          alt="AI generated outfit"
          draggable={false}
        />

        <div className="nx-compare-before">
          <img
            className="nx-compare-photo"
            src={original}
            alt="Original uploaded photograph"
            draggable={false}
          />
        </div>

        {position > 18 && (
          <span className="nx-compare-tag nx-compare-left">
            BEFORE
          </span>
        )}

        {position < 82 && (
          <span className="nx-compare-tag nx-compare-right">
            AI LOOK
          </span>
        )}

        <div className="nx-compare-divider" aria-hidden="true">
          <div className="nx-compare-handle">
            <span>&#8249;</span>
            <span>&#8250;</span>
          </div>
        </div>

        <input
          type="range"
          min="0"
          max="100"
          step="1"
          value={position}
          onChange={e => setPosition(Number(e.target.value))}
          className="nx-compare-range"
          aria-label="Compare original and AI generated outfit"
          aria-valuetext={`${position}% original photo`}
        />

      </div>

      <div className="nx-compare-controls">

        <button
          type="button"
          onClick={() => setPosition(100)}
          aria-pressed={position === 100}
        >
          Original
        </button>

        <button
          type="button"
          onClick={() => setPosition(50)}
          aria-pressed={position === 50}
        >
          Compare
        </button>

        <button
          type="button"
          onClick={() => setPosition(0)}
          aria-pressed={position === 0}
        >
          AI Look
        </button>

      </div>

      <p className="nx-compare-caption">
        AI styling preview. Actual garment fit may vary.
      </p>

    </section>
  );
}
