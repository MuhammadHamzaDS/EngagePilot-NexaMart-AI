import React, {
  useState,
  useEffect
} from "react";

import { Link } from "react-router-dom";

import useAuth from "../hooks/useAuth";

import useStoreSettings from
  "../hooks/useStoreSettings";

import {
  fetchProductCatalog
} from "../services/productService";

import {
  getProductImage
} from "../utils/media";

import VirtualTryOn from
  "../components/products/VirtualTryOn";

import "./TryOnStudio.css";


const groups = [
  "ALL",
  "MEN",
  "WOMEN",
  "UNISEX",
];


function eligible(product) {

  const name =
    product.name + " " +
    (product.category?.name || "");

  const excluded =
    /footwear|shoes?|sandals?|khussa|chappal|slippers?|sneakers?|loafers?|accessor|jewel|watch|earring|bags?|belt|scarf|dupatta/i;

  return (
    groups.slice(1).includes(product.gender) &&
    product.is_active !== false &&
    Array.isArray(product.images) &&
    product.images.some(image => image.image) &&
    !excluded.test(name)
  );
}


export default function TryOnStudio() {

  const [items, setItems] = useState(null);
  const [error, setError] = useState(false);
  const [refresh, reload] = useState(0);

  const [group, setGroup] = useState("ALL");
  const [search, setSearch] = useState("");

  const [selected, choose] = useState(null);
  const [broken, mark] = useState({});

  const auth = useAuth();

  const {
    formatMoney
  } = useStoreSettings();


  useEffect(() => {

    let active = true;

    async function load() {

      setError(false);
      setItems(null);

      const found = new Map();

      for (let page = 1; page <= 100; page++) {

        const result = await fetchProductCatalog({
          fashion_only: true,
          page,
        });

        if (!active) return;

        const before = found.size;

        for (const product of result.items) {
          found.set(product.id, product);
        }

        if (!result.next) {

          setItems(
            [...found.values()].filter(eligible)
          );

          return;
        }

        if (before === found.size) break;
      }

      throw new Error("Catalog loading failed.");
    }

    load().catch(() => {
      if (active) setError(true);
    });

    return () => {
      active = false;
    };

  }, [refresh]);


  const list = (items || []).filter(product => (

    (
      group === "ALL" ||
      product.gender === group ||
      (
        group !== "UNISEX" &&
        product.gender === "UNISEX"
      )
    ) &&

    [
      product.name,
      product.fabric,
      product.category?.name,
    ]
      .join(" ")
      .toLowerCase()
      .includes(search.trim().toLowerCase())

  ));


  return (
    <main className="nts">

      <section className="nts-hero">

        <div className="nts-hero-content">

          <span className="nts-eyebrow">
            NEXAMART / AI FASHION STUDIO
          </span>

          <h1>
            Virtual
            <br />
            <em>Try-On Studio</em>
          </h1>

          <p>
            Discover how your favorite outfits
            could look on you before you buy.
          </p>

          <div className="nts-hero-actions">

            <a href="#nts-collection">
              Start Exploring
            </a>

            <Link to="/try-on-history">
              My Try-On History
            </Link>

          </div>

        </div>

        <div className="nts-hero-decoration">
          <span>01</span>
          <small>THE DIGITAL FITTING ROOM</small>
        </div>

      </section>


      <section className="nts-steps">

        <div>
          <b>01</b>
          <h3>Choose an outfit</h3>
          <p>Explore our fashion collection.</p>
        </div>

        <div>
          <b>02</b>
          <h3>Upload your photo</h3>
          <p>Use a clear, full-body photograph.</p>
        </div>

        <div>
          <b>03</b>
          <h3>Discover your look</h3>
          <p>Compare, download and save your preview.</p>
        </div>

      </section>


      <section
        className="nts-collection"
        id="nts-collection"
      >

        <div className="nts-heading">

          <div>
            <span>PERSONALIZED FASHION</span>
            <h2>Choose Your Look</h2>
          </div>

          <Link to="/digital-wardrobe">
            My Digital Wardrobe &rarr;
          </Link>

        </div>


        <div className="nts-tools">

          <div className="nts-filters">

            {groups.map(g => (
              <button
                type="button"
                key={g}
                aria-pressed={group === g}
                onClick={() => setGroup(g)}
              >
                {g === "ALL" ? "All Outfits" : g}
              </button>
            ))}

          </div>

          <input
            type="search"
            aria-label="Search clothing"
            placeholder="Search by name or fabric..."
            value={search}
            onChange={event =>
              setSearch(event.target.value)
            }
          />

        </div>


        {items && (
          <div className="nts-result-count">
            {list.length} eligible outfits
          </div>
        )}


        {error ? (

          <div className="nts-state" role="alert">

            <h3>Unable to load clothing.</h3>

            <button
              type="button"
              onClick={() => reload(x => x + 1)}
            >
              Retry
            </button>

          </div>

        ) : !items ? (

          <div className="nts-state" role="status">
            Loading your fashion collection...
          </div>

        ) : !list.length ? (

          <div className="nts-state">

            <h3>No matching outfits</h3>

            <p>
              Try another search or collection.
            </p>

            <button
              type="button"
              onClick={() => {
                setSearch("");
                setGroup("ALL");
              }}
            >
              Clear Filters
            </button>

          </div>

        ) : (

          <div className="nts-grid">

            {list.map(product => (

              <article
                className="nts-card"
                key={product.id}
              >

                <div className="nts-product-image">

                  <img
                    src={getProductImage(product)}
                    alt={product.name}
                    loading="lazy"
                    onError={() =>
                      mark(old => ({
                        ...old,
                        [product.id]: true
                      }))
                    }
                  />

                  {!broken[product.id] && (
                    <span>AI TRY-ON</span>
                  )}

                </div>


                <div className="nts-card-body">

                  <small>
                    {product.gender} /{" "}
                    {product.fabric || "Collection"}
                  </small>

                  <h2>{product.name}</h2>

                  <strong>
                    {formatMoney(
                      product.final_price ??
                      product.discount_price ??
                      product.price
                    )}
                  </strong>

                  <button
                    className="nts-try-button"
                    type="button"
                    disabled={broken[product.id]}
                    onClick={() => choose(product)}
                  >
                    {broken[product.id]
                      ? "Image unavailable"
                      : "Try It On"}
                  </button>

                  <Link
                    to={
                      "/products/" +
                      encodeURIComponent(product.slug)
                    }
                  >
                    View Product &amp; Sizes &rarr;
                  </Link>

                </div>

              </article>

            ))}

          </div>
        )}

      </section>


      <section className="nts-privacy">

        <h3>Your photos. Your choice.</h3>

        <p>
          Virtual Try-On sends your selected photo
          to FASHN for AI processing with your consent.
          Generated previews can be saved to your
          private history.
        </p>

        <small>
          AI-generated previews are visual estimates.
          Actual fit and garment details may vary.
        </small>

      </section>


      {selected && (

        <VirtualTryOn
          key={selected.id}
          product={selected}
          productImage={getProductImage(selected)}
          isAuthenticated={
            auth.isAuthenticated ??
            Boolean(
              auth.user ?? auth.currentUser
            )
          }
          onStudioClose={() => choose(null)}
        />

      )}

    </main>
  );
}
