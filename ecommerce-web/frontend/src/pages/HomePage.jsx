import "../styles/home-fashion-categories.css";
import "../styles/nexamart-fashion.css";
import {
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  FiArrowRight,
  FiHeadphones,
  FiRefreshCcw,
  FiShield,
  FiTruck,
} from "react-icons/fi";

import {
  Link,
  useLocation,
  useNavigate,
} from "react-router-dom";

import ProductCard from
  "../components/common/ProductCard";

import HeroBannerSlider from
  "../components/home/HeroBannerSlider";

import PromotionBanner from
  "../components/home/PromotionBanner";

import RecentlyViewedProducts from
  "../components/products/RecentlyViewedProducts";

import useAuth from
  "../hooks/useAuth";

import useCart from
  "../hooks/useCart";

import useStoreSettings from
  "../hooks/useStoreSettings";

import {
  fetchHeroBanners,
  fetchPromotionalBanners,
} from "../services/bannerService";

import {
  fetchCategories,
  fetchProducts,
} from "../services/productService";

import {
  extractList,
  getApiErrorMessage,
} from "../utils/apiData";

import {
  resolveMediaUrl,
} from "../utils/media";


function HomePage() {
  const navigate = useNavigate();
  const location = useLocation();

  const authContext = useAuth();
  const cartContext = useCart();

  const {
    storeSettings,
  } = useStoreSettings();

  const isAuthenticated =
    authContext.isAuthenticated
    ?? Boolean(
      authContext.user
      ?? authContext.currentUser,
    );

  const addItem =
    cartContext.addItem
    ?? cartContext.addToCart;

  const [
    categories,
    setCategories,
  ] = useState([]);

  const [
    featuredProducts,
    setFeaturedProducts,
  ] = useState([]);

  const [
    heroBanners,
    setHeroBanners,
  ] = useState([]);

  const [
    promotionalBanners,
    setPromotionalBanners,
  ] = useState([]);

  const [
    isLoading,
    setIsLoading,
  ] = useState(true);

  const [
    errorMessage,
    setErrorMessage,
  ] = useState("");

  const [
    noticeMessage,
    setNoticeMessage,
  ] = useState("");

  const [
    addingProductId,
    setAddingProductId,
  ] = useState(null);

  useEffect(() => {
    let isActive = true;

    async function loadHomeData() {
      setIsLoading(true);
      setErrorMessage("");

      const results =
        await Promise.allSettled([
          fetchCategories(),
          fetchProducts(),
          fetchHeroBanners(),
          fetchPromotionalBanners(),
        ]);

      if (!isActive) {
        return;
      }

      const [
        categoriesResult,
        productsResult,
        heroResult,
        promotionResult,
      ] = results;

      try {
        if (
          categoriesResult.status
          === "rejected"
        ) {
          throw categoriesResult.reason;
        }

        if (
          productsResult.status
          === "rejected"
        ) {
          throw productsResult.reason;
        }

        const categoryList =
          extractList(
            categoriesResult.value,
          );

        const productList =
          extractList(
            productsResult.value,
          );

        setCategories(
          categoryList
            .filter(
              (category) =>
                category.is_active
                !== false,
            )
            .slice(0, 4),
        );

        const featured =
          productList.filter(
            (product) =>
              product.is_featured
              === true,
          );

        setFeaturedProducts(
          (
            featured.length > 0
              ? featured
              : productList
          ).slice(0, 8),
        );

        setHeroBanners(
          heroResult.status
          === "fulfilled"
            ? extractList(
              heroResult.value,
            )
            : [],
        );

        setPromotionalBanners(
          promotionResult.status
          === "fulfilled"
            ? extractList(
              promotionResult.value,
            )
            : [],
        );
      } catch (error) {
        setErrorMessage(
          getApiErrorMessage(
            error,
            "Unable to load store products.",
          ),
        );
      } finally {
        if (isActive) {
          setIsLoading(false);
        }
      }
    }

    loadHomeData();

    return () => {
      isActive = false;
    };
  }, []);

  const handleAddToCart =
    async (product) => {
      if (product.gender || product.clothing_type) {
        navigate(`/products/${product.slug}`);
        return;
      }

      if (!isAuthenticated) {
        navigate("/login", {
          state: {
            from: location.pathname,
          },
        });

        return;
      }

      if (
        typeof addItem
        !== "function"
      ) {
        setErrorMessage(
          "Cart service is unavailable.",
        );

        return;
      }

      setAddingProductId(
        product.id,
      );

      setNoticeMessage("");
      setErrorMessage("");

      try {
        await addItem({
          productId: product.id,
          quantity: 1,
        });

        setNoticeMessage(
          `${product.name} added to your cart.`,
        );
      } catch (error) {
        setErrorMessage(
          getApiErrorMessage(
            error,
            "Unable to add the product to cart.",
          ),
        );
      } finally {
        setAddingProductId(null);
      }
    };

  const fallbackBanner =
    useMemo(() => {
      const heroProduct =
        featuredProducts[0];

      const image =
        resolveMediaUrl(
          heroProduct?.primary_image
          ?? heroProduct
            ?.images?.[0]?.image,
        );

      return {
        id: "store-fallback-banner",

        title:
          `Discover products from ${
            storeSettings.store_name
          }.`,

        subtitle:
          storeSettings.tagline
          || "Premium ecommerce collection",

        description:
          storeSettings.description
          || (
            "Explore quality products "
            + "with secure checkout and "
            + "dependable delivery."
          ),

        image:
          image
          || "/product-placeholder.svg",

        mobile_image: null,

        button_text:
          "Shop Collection",

        button_url:
          "/products",

        background_color:
          "#11130f",

        text_color:
          "#ffffff",
      };
    }, [
      featuredProducts,
      storeSettings.description,
      storeSettings.store_name,
      storeSettings.tagline,
    ]);

  const benefits = [
    {
      id: "delivery",
      icon: FiTruck,
      title: "Reliable Delivery",
      description: (
        "Track your order and shipment "
        + "directly from your account."
      ),
    },
    {
      id: "security",
      icon: FiShield,
      title: "Secure Payments",
      description: (
        "Protected checkout with configured "
        + "store payment methods."
      ),
    },
    {
      id: "returns",
      icon: FiRefreshCcw,
      title: "Easy Returns",
      description: (
        `Return eligible products within ${
          storeSettings.return_window_days
        } days.`
      ),
    },
    {
      id: "support",
      icon: FiHeadphones,
      title: "Customer Support",
      description:
        storeSettings.support_email
          ? (
            `Contact us at ${
              storeSettings.support_email
            }.`
          )
          : (
            "Helpful support whenever "
            + "you need assistance."
          ),
    },
  ];

  return (
    <>

      <section className="nx-hero">
        <img src="/fashion/banners/hero.png"
             alt="NexaMart signature eastern wear collection" />
        <div className="nx-hero-overlay">
          <span>THE SIGNATURE EDIT</span>
          <h1>Tradition.<br/>Reimagined.</h1>
          <p>Timeless elegance for every occasion.</p>
          <Link to="/products?gender=WOMEN"
                className="nx-shop-button">
            SHOP THE COLLECTION
          </Link>
        </div>
      </section>

      <section className="nx-collection-section">
        <div className="nx-section-heading">
          <span>DISCOVER YOUR STYLE</span>
          <h2>Shop by Collection</h2>
          <p>Thoughtfully curated fashion for everyone.</p>
        </div>

        <div className="nx-collections">
          {[
            ["WOMEN", "women", "Women's Collection", "Elegance in every detail"],
            ["MEN", "men", "Men's Collection", "Classic meets contemporary"],
            ["KIDS", "kids", "Kids' Collection", "Little moments, big style"]
          ].map(([gender, image, title, subtitle]) => (
            <Link key={gender}
                  to={`/products?gender=${gender}`}
                  className="nx-collection-card">
              <div className="nx-collection-image">
                <img src={`/fashion/collections/${image}.png`}
                     alt={title} loading="lazy" />
              </div>
              <div className="nx-collection-copy">
                <h3>{title}</h3>
                <p>{subtitle}</p>
                <span>EXPLORE COLLECTION &rarr;</span>
              </div>
            </Link>
          ))}
        </div>
      </section>

      

      {noticeMessage && (
        <div className="container store-message success">
          {noticeMessage}
        </div>
      )}

      {errorMessage && (
        <div className="container store-message error">
          {errorMessage}
        </div>
      )}

      
      <section className="nx-fashion-categories">
        <div className="container">

          <div className="nx-fc-heading">

            <div>
              <span className="nx-fc-eyebrow">
                NEXAMART / THE COLLECTIONS
              </span>

              <h2>Shop by Category</h2>

              <p>
                Discover the collection that defines your style.
              </p>
            </div>

          </div>

          <div className="nx-fc-grid">

            {[
              {
                            "slug": "women-eastern-wear",
                            "title": "Women's Eastern Wear",
                            "subtitle": "Grace in every detail",
                            "image": "/fashion/collections/women.png"
              },
              {
                            "slug": "men-eastern-wear",
                            "title": "Men's Eastern Wear",
                            "subtitle": "Timeless traditions",
                            "image": "/fashion/collections/men.png"
              },
              {
                            "slug": "kids-wear",
                            "title": "Kids Collection",
                            "subtitle": "Little looks, big smiles",
                            "image": "/fashion/collections/kids.png"
              },
              {
                            "slug": "men-western-wear",
                            "title": "Western Wear",
                            "subtitle": "Modern essentials",
                            "image": "/fashion/category-covers/men-western-wear.webp"
              },
              {
                            "slug": "fashion-clothing",
                            "title": "Everyday Clothing",
                            "subtitle": "Designed for everyday life",
                            "image": "/fashion/category-covers/fashion-clothing.jpg"
              },
              {
                            "slug": "shoes-footwear",
                            "title": "Footwear",
                            "subtitle": "Step into style",
                            "image": "/fashion/category-covers/shoes-footwear.webp"
              },
              {
                            "slug": "fashion-accessories",
                            "title": "Accessories",
                            "subtitle": "The finishing touch",
                            "image": "/fashion/category-covers/fashion-accessories.webp"
              }
].map((item) => (
              <Link
                key={item.slug}
                to={`/products?category=${encodeURIComponent(item.slug)}`}
                className="nx-fc-card"
              >

                <img
                  src={item.image}
                  alt={item.title}
                  loading="lazy"
                  decoding="async"
                />

                <div className="nx-fc-overlay" />

                <div className="nx-fc-content">

                  <span>{item.subtitle}</span>

                  <h3>{item.title}</h3>

                  <div className="nx-fc-action">
                    Shop Collection
                    <FiArrowRight />
                  </div>

                </div>

              </Link>
            ))}

          </div>

        </div>
      </section>




      <section className="section featured-section">
        <div className="container">
          <div className="section-heading">
            <div>
              <span className="section-label">
                NEW ARRIVALS
              </span>

              <h2>
                The Latest Edit
              </h2>
            </div>

            <Link
              to="/products"
              className="text-link"
            >
              Explore all products
              <FiArrowRight />
            </Link>
          </div>

          {isLoading ? (
            <div className="content-loading">
              <div className="loading-spinner" />

              <p>
                Loading products...
              </p>
            </div>
          ) : featuredProducts.length
            === 0 ? (
            <div className="empty-content">
              <h3>
                No products available
              </h3>

              <p>
                Add active products from
                the administration panel.
              </p>
            </div>
          ) : (
            <div className="products-grid">
              {featuredProducts
                .slice(0, 4)
                .map(
                  (product) => (
                    <ProductCard
                      key={product.id}
                      product={product}
                      onAddToCart={
                        handleAddToCart
                      }
                      isAdding={
                        addingProductId
                        === product.id
                      }
                    />
                  ),
                )}
            </div>
          )}
        </div>
      </section>

      <RecentlyViewedProducts
        limit={4}
        title={
          "Recently Viewed Products"
        }
        description={
          "Continue exploring the products "
          + "you recently opened."
        }
      />

      <section className="benefits-section">
        <div className="container benefits-grid">
          {benefits.map(
            (benefit) => {
              const Icon =
                benefit.icon;

              return (
                <article
                  key={benefit.id}
                  className="benefit-card"
                >
                  <div className="benefit-icon">
                    <Icon />
                  </div>

                  <div>
                    <h3>
                      {benefit.title}
                    </h3>

                    <p>
                      {
                        benefit.description
                      }
                    </p>
                  </div>
                </article>
              );
            },
          )}
        </div>
      </section>

    </>
  );
}


export default HomePage;