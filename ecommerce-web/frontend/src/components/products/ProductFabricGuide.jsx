import React, { useState } from "react";

import { Link } from "react-router-dom";

import {
  FiLayers,
  FiArrowRight,
  FiChevronDown,
  FiDroplet,
  FiSun,
  FiUser,
  FiShield,
} from "react-icons/fi";

import "../../styles/product-fabric-guide.css";

function formatValue(value) {
  return String(value || "")
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/\b\w/g, letter => letter.toUpperCase());
}

export default function ProductFabricGuide({ product }) {

  const [open, setOpen] = useState(false);

  if (!product?.fabric?.trim()) return null;

  const fabric = product.fabric.trim();

  return (
    <section className="npfg-card">

      <div className="npfg-heading">

        <div className="npfg-icon">
          <FiLayers />
        </div>

        <div>
          <span>MATERIAL INTELLIGENCE</span>
          <h3>{fabric}</h3>
        </div>

        <Link
          to={`/fabric-intelligence?fabric=${encodeURIComponent(fabric)}`}
          className="npfg-arrow"
          aria-label={`Explore ${fabric} fabric`}
        >
          <FiArrowRight />
        </Link>

      </div>

      <div className="npfg-properties">

        {product.season && (
          <div>
            <FiSun />
            <span>Season</span>
            <strong>{formatValue(product.season)}</strong>
          </div>
        )}

        {product.fit && (
          <div>
            <FiUser />
            <span>Fit</span>
            <strong>{formatValue(product.fit)}</strong>
          </div>
        )}

        {product.clothing_type && (
          <div>
            <FiLayers />
            <span>Style</span>
            <strong>{formatValue(product.clothing_type)}</strong>
          </div>
        )}

      </div>

      <button
        type="button"
        className="npfg-care"
        aria-expanded={open}
        onClick={() => setOpen(value => !value)}
      >

        <FiDroplet />

        <span>Washing & Care Instructions</span>

        <FiChevronDown
          className={open ? "npfg-rotate" : ""}
        />

      </button>

      {open && (
        <div className="npfg-care-content">

          <FiShield />

          <p>
            {product.care_instructions?.trim() ||
              "Please follow the garment care label for washing, drying and ironing instructions."}
          </p>

        </div>
      )}

      <Link
        to={`/fabric-intelligence?fabric=${encodeURIComponent(fabric)}`}
        className="npfg-button"
      >
        <FiLayers />
        Know Your Fabric
        <FiArrowRight />
      </Link>

    </section>
  );
}
