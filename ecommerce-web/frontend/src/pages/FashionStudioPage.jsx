import { Link as StudioTryOnLink } from "react-router-dom";
import { FiCamera as StudioCamera } from "react-icons/fi";
import React from "react";
import { Link } from "react-router-dom";

import {
  FiArrowUpRight,
  FiArrowRight,
  FiCamera,
  FiLayers,
  FiShoppingBag,
  FiUser,
  FiSliders,
  FiGrid,
  FiHeart,
  FiColumns,
  FiDroplet,
} from "react-icons/fi";

import "../styles/fashion-studio.css";

const tools = [
  {
    title: "Personal Color Studio",
    description:
      "Discover your seasonal palette, signature colors and personalized style report.",
    icon: FiDroplet,
    image: "/fashion/collections/women.png",
    link: "/color-advisor",
    available: true,
    label: "COLOR INTELLIGENCE",
  },
  {
    title: "Smart Size Finder",
    description:
      "Find your ideal clothing size based on measurements and fitting preferences.",
    icon: FiSliders,
    image: "/fashion/collections/men.png",
    link: "/size-finder",
    available: true,
    label: "PERSONAL FIT",
  },
  {
    title: "Visual Fashion Search",
    description:
      "Upload an inspiration photo and discover visually similar clothing.",
    icon: FiCamera,
    label: "VISUAL DISCOVERY",
  },
  {
    title: "Complete My Look",
    description:
      "Explore coordinated outfits, matching footwear and accessories.",
    icon: FiLayers,
    link: "/complete-my-look",
    available: true,
    label: "OUTFIT STYLING",
  },
  {
    title: "Budget Stylist",
    description:
      "Build an outfit for your occasion within your preferred budget.",
    icon: FiShoppingBag,
    label: "SMART SHOPPING",
  },
  {
    title: "Fabric Intelligence",
    description:
      "Understand fabric properties, seasonal suitability and garment care.",
    icon: FiGrid,
    link: "/fabric-intelligence",
    available: true,
    label: "MATERIAL GUIDE",
  },
  {
    title: "Digital Wardrobe",
    description:
      "Organize your personal clothing collection and explore new combinations.",
    icon: FiHeart,
    link: "/digital-wardrobe",
    available: true,
    label: "YOUR COLLECTION",
  },
  {
    title: "My Fashion Profile",
    description:
      "Manage your favorite styles, colors, sizes and shopping preferences.",
    icon: FiUser,
    link: "/fashion-profile",
    available: true,
    label: "PERSONALIZATION",
  },
  {
    title: "Product Comparison",
    description:
      "Compare prices, fabric, fit and available sizes before choosing.",
    icon: FiColumns,
    link: "/product-comparison",
    available: true,
    label: "COMPARE & CHOOSE",
  },
];

export default function FashionStudioPage() {
  return (
    <main className="nfs-page">

      <section className="nfs-hero">

        <div className="nfs-hero-content">

          <div className="nfs-brand">
            <span />
            NEXAMART AI STUDIO
          </div>

          <h1>
            Your style.
            <br />
            <em>Intelligently</em>
            <br />
            curated.
          </h1>
            <div
              style={{
                display: "flex",
                flexWrap: "wrap",
                gap: "12px",
                margin: "22px 0"
              }}
            >
              <StudioTryOnLink
                to="/virtual-try-on"
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "12px",
                  padding: "16px 25px",
                  background: "#e8d3a8",
                  color: "#211b13",
                  border: "1px solid #c7a968",
                  borderRadius: "9px",
                  textDecoration: "none",
                  fontWeight: 600,
                  fontSize: "14px",
                  boxShadow:
                    "0 8px 24px rgba(0,0,0,.12)"
                }}
              >
                <StudioCamera size={20} />
                Open Virtual Try-On Studio
                <span>&rarr;</span>
              </StudioTryOnLink>
            </div>


          <p>
            Discover the colors that complement you
            and build a wardrobe around your personal style.
          </p>

          <div className="nfs-actions">

            <Link
              to="/color-advisor"
              className="nfs-primary"
            >
              Discover My Colors
              <FiArrowUpRight />
            </Link>

            <a href="#fashion-tools" className="nfs-secondary">
              Explore Studio
              <FiArrowRight />
            </a>

          </div>

        </div>

        <div className="nfs-hero-photo">

          <img
            src="/fashion/collections/women.png"
            alt="NexaMart fashion collection"
          />

          <div className="nfs-photo-caption">
            <span>THE PERSONAL EDIT</span>
            <strong>Tradition. Reimagined.</strong>
          </div>

        </div>

      </section>

      <section className="nfs-feature">

        <div className="nfs-feature-image">

          <img
            src="/fashion/collections/men.png"
            alt="NexaMart signature menswear"
            loading="lazy"
          />

        </div>

        <div className="nfs-feature-content">

          <span className="nfs-kicker">
            PERSONAL COLOR ANALYSIS
          </span>

          <h2>
            A palette that's
            <br />
            <em>uniquely yours.</em>
          </h2>

          <p>
            Upload a portrait to explore recommended shades,
            seasonal palettes, outfit combinations and a
            downloadable personal color report.
          </p>

          <div className="nfs-swatches" aria-label="Example color palette">

            {[
              "#173E34",
              "#84906A",
              "#D7BE96",
              "#A96942",
              "#733F47",
              "#283B57",
            ].map(color => (
              <span
                key={color}
                style={{ backgroundColor: color }}
              />
            ))}

          </div>

          <small>Illustrative palette</small>

          <Link to="/color-advisor" className="nfs-dark-button">
            Start Color Analysis
            <FiArrowUpRight />
          </Link>

        </div>

      </section>

      <section className="nfs-tools" id="fashion-tools">

        <div className="nfs-section-heading">

          <span className="nfs-kicker">
            EXPLORE THE STUDIO
          </span>

          <h2>
            Your personal <em>fashion tools.</em>
          </h2>

          <p>
            Choose a styling experience to get started.
          </p>

        </div>

        <div className="nfs-grid">

          {tools.map(tool => {

            const Icon = tool.icon;

            return (
              <article
                key={tool.title}
                className={
                  "nfs-card " +
                  (tool.available ? "nfs-live" : "")
                }
              >

                <div className="nfs-card-top">

                  <div className="nfs-icon">
                    <Icon />
                  </div>

                  <span className={
                    tool.available
                      ? "nfs-status-live"
                      : "nfs-status"
                  }>
                    {tool.available ? "Available" : "Coming Soon"}
                  </span>

                </div>

                <span className="nfs-tool-label">
                  {tool.label}
                </span>

                <h3>{tool.title}</h3>

                <p>{tool.description}</p>

                {tool.available && (
                  <Link to={tool.link} className="nfs-card-link">
                    Open Studio <FiArrowUpRight />
                  </Link>
                )}

              </article>
            );
          })}

        </div>

      </section>

      <section className="nfs-bottom">

        <div>
          <span>THE NEXAMART COLLECTION</span>
          <h2>Find your next favorite piece.</h2>
        </div>

        <Link to="/products" className="nfs-primary">
          Explore Collection <FiArrowRight />
        </Link>

      </section>

    </main>
  );
}
