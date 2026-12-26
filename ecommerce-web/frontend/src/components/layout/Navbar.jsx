import { FiCamera as NxCamera } from "react-icons/fi";
import "../../styles/fashion-studio.css";
import {
  useEffect,
  useRef,
  useState,
} from "react";

import {
  FiBell,
  FiChevronDown,
  FiClock,
  FiGrid,
  FiHeart,
  FiHome,
  FiLogOut,
  FiMail,
  FiMenu,
  FiMessageCircle,
  FiPackage,
  FiRotateCcw,
  FiSearch,
  FiShield,
  FiShoppingBag,
  FiStar,
  FiTag,
  FiTruck,
  FiUser,
  FiX,
} from "react-icons/fi";

import {
  Link,
  NavLink,
  useLocation,
  useNavigate,
} from "react-router-dom";

import useAuth from "../../hooks/useAuth";
import useCart from "../../hooks/useCart";
import useNotifications from "../../hooks/useNotifications";
import useStoreSettings from "../../hooks/useStoreSettings";
import useWishlist from "../../hooks/useWishlist";


const accountLinks = [
  {
    label: "My Account",
    path: "/account",
    icon: FiUser,
  },
  {
    label: "Security Center",
    path: "/security",
    icon: FiShield,
  },
  {
    label: "Email Preferences",
    path: "/email-preferences",
    icon: FiMail,
  },
  {
    label: "Coupons & Offers",
    path: "/coupons",
    icon: FiTag,
  },
  {
    label: "My Orders",
    path: "/orders",
    icon: FiPackage,
  },
  {
    label: "My Shipments",
    path: "/shipments",
    icon: FiTruck,
  },
  {
    label: "Recently Viewed",
    path: "/recently-viewed",
    icon: FiClock,
  },
  {
    label: "My Reviews",
    path: "/reviews",
    icon: FiStar,
  },
  {
    label: "My Returns",
    path: "/returns",
    icon: FiRotateCcw,
  },
  {
    label: "Support Tickets",
    path: "/tickets",
    icon: FiMessageCircle,
  },
  {
    label: "Notifications",
    path: "/notifications",
    icon: FiBell,
  },
];



function NxTryLink({ close }) {
  return (
    <NavLink
      to="/virtual-try-on"
      onClick={close}
      aria-label="Virtual Try-On"
      style={{
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 6,
        padding: "9px 12px",
        borderRadius: 8,
        background: "linear-gradient(115deg,#f7e6be,#dcb572)",
        color: "#241b0e",
        whiteSpace: "nowrap",
        fontSize: 13,
        fontWeight: 700,
        textDecoration: "none",
        border: "1px solid #cbae72",
        boxShadow: "0 3px 10px rgba(174,137,65,.16)",
        flexShrink: 0,
        cursor: "pointer"
      }}
    >
      <NxCamera size={17} aria-hidden="true" />
      <span>Virtual Try-On</span>
    </NavLink>
  );
}


function NexaFashionMenu() {

  const [open, setOpen] = useState(false);
  const menuRef = useRef(null);
  const triggerRef = useRef(null);
  const location = useLocation();

  useEffect(() => {
    setOpen(false);
  }, [location.pathname, location.search]);

  useEffect(() => {

    function outside(event) {
      if (
        menuRef.current &&
        !menuRef.current.contains(event.target)
      ) {
        setOpen(false);
      }
    }

    function escape(event) {
      if (event.key === "Escape" && open) {
        setOpen(false);
        triggerRef.current?.focus();
      }
    }

    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);

    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };

  }, [open]);

  return (
    <div
      className="nfs-navigation"
      ref={menuRef}
      onBlur={event => {
        if (!event.currentTarget.contains(event.relatedTarget)) {
          setOpen(false);
        }
      }}
    >

      <button
        ref={triggerRef}
        type="button"
        className="nfs-navigation-trigger"
        aria-expanded={open}
        aria-controls="nfs-navigation-panel"
        onClick={() => setOpen(previous => !previous)}
      >
        <FiStar />
        AI Fashion Studio
        <FiChevronDown
          style={{
            transform: open ? "rotate(180deg)" : "none",
            transition: "transform .25s"
          }}
        />
      </button>

      {open && (
        <div
          id="nfs-navigation-panel"
          className="nfs-navigation-panel"
        >

          <div className="nfs-navigation-header">
            <span>NEXAMART</span>
            <strong>AI Fashion Studio</strong>
            <p>Discover your personal style.</p>
          </div>

          <div className="nfs-navigation-body">
              <NxTryLink close={() => setOpen(false)} />
            <Link
              to="/digital-wardrobe"
              onClick={() => setOpen(false)}
            >
              <FiGrid />
              <div>
                <strong>Digital Wardrobe</strong>
                <small>Manage your personal collection</small>
              </div>
            </Link>


            <Link
              to="/complete-my-look"
              onClick={() => setOpen(false)}
            >
              <FiGrid />
              <div>
                <strong>Complete My Look</strong>
                <small>Discover your personalized outfit</small>
              </div>
            </Link>


            <Link
              to="/product-comparison"
              onClick={() => setOpen(false)}
            >
              <FiGrid />
              <div>
                <strong>Compare Products</strong>
                <small>Compare price, fit, fabric and style</small>
              </div>
            </Link>

            <Link
              to="/fabric-intelligence"
              onClick={() => setOpen(false)}
            >
              <FiGrid />
              <div>
                <strong>Fabric Intelligence</strong>
                <small>Weather and fabric recommendations</small>
              </div>
            </Link>


            <Link
              to="/fashion-studio"
              onClick={() => setOpen(false)}
            >
              <FiGrid />
              <div>
                <strong>Explore AI Studio</strong>
                <small>All fashion tools</small>
              </div>
            </Link>

            <Link
              to="/color-advisor"
              onClick={() => setOpen(false)}
            >
              <FiStar />
              <div>
                <strong>Personal Color Advisor</strong>
                <small>Discover your colors</small>
              </div>
            </Link>

            <Link
              to="/fashion-profile"
              onClick={() => setOpen(false)}
            >
              <FiUser />
              <div>
                <strong>My Fashion Profile</strong>
                <small>Sizes, colors and preferences</small>
              </div>
            </Link>

            <Link
              to="/size-finder"
              onClick={() => setOpen(false)}
            >
              <FiShoppingBag />
              <div>
                <strong>Smart Size Finder</strong>
                <small>Find your personal fit</small>
              </div>
            </Link>

          </div>

          <Link
            to="/fashion-studio#fashion-tools"
            className="nfs-navigation-footer"
            onClick={() => setOpen(false)}
          >
            View all fashion tools
          </Link>

        </div>
      )}

    </div>
  );
}


function Navbar() {
  const navigate = useNavigate();
  const location = useLocation();
  const accountMenuRef = useRef(null);

  const authContext = useAuth();
  const cartContext = useCart();
  const wishlistContext = useWishlist();
  const notificationContext = useNotifications();

  const {
    storeSettings,
  } = useStoreSettings();

  const user =
    authContext.user
    ?? authContext.currentUser;

  const isAuthenticated =
    authContext.isAuthenticated
    ?? Boolean(user);

  const logoutAction =
    authContext.logout
    ?? authContext.signOut;

  const cartCount = Number(
    cartContext.cartCount
    ?? cartContext.totalItems
    ?? cartContext.cart?.item_count
    ?? cartContext.cart?.items?.length
    ?? 0,
  );

  const wishlistCount = Number(
    wishlistContext.wishlistCount
    ?? wishlistContext.totalItems
    ?? wishlistContext.wishlist?.items?.length
    ?? wishlistContext.wishlistItems?.length
    ?? 0,
  );

  const unreadCount = Number(
    notificationContext.unreadCount
    ?? 0,
  );

  const [
    searchTerm,
    setSearchTerm,
  ] = useState("");

  const [
    isSearchOpen,
    setIsSearchOpen,
  ] = useState(false);

  const [
    isMobileMenuOpen,
    setIsMobileMenuOpen,
  ] = useState(false);

  const [
    isAccountMenuOpen,
    setIsAccountMenuOpen,
  ] = useState(false);

  useEffect(() => {
    setIsSearchOpen(false);
    setIsMobileMenuOpen(false);
    setIsAccountMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    function handleOutsideClick(event) {
      if (
        accountMenuRef.current
        && !accountMenuRef.current.contains(
          event.target,
        )
      ) {
        setIsAccountMenuOpen(false);
      }
    }

    function handleEscape(event) {
      if (event.key !== "Escape") {
        return;
      }

      setIsSearchOpen(false);
      setIsMobileMenuOpen(false);
      setIsAccountMenuOpen(false);
    }

    document.addEventListener(
      "mousedown",
      handleOutsideClick,
    );

    document.addEventListener(
      "keydown",
      handleEscape,
    );

    return () => {
      document.removeEventListener(
        "mousedown",
        handleOutsideClick,
      );

      document.removeEventListener(
        "keydown",
        handleEscape,
      );
    };
  }, []);

  useEffect(() => {
    document.body.style.overflow =
      isMobileMenuOpen ? "hidden" : "";

    return () => {
      document.body.style.overflow = "";
    };
  }, [isMobileMenuOpen]);

  const handleSearchSubmit = (event) => {
    event.preventDefault();

    const normalizedSearch =
      searchTerm.trim();

    navigate(
      normalizedSearch
        ? `/products?search=${encodeURIComponent(
          normalizedSearch,
        )}`
        : "/products",
    );

    setIsSearchOpen(false);
    setIsMobileMenuOpen(false);
  };

  const handleLogout = async () => {
    setIsAccountMenuOpen(false);
    setIsMobileMenuOpen(false);

    try {
      if (
        typeof logoutAction
        === "function"
      ) {
        await logoutAction();
      }
    } finally {
      navigate("/login", {
        replace: true,
      });
    }
  };

  const storeName =
    storeSettings?.store_name
    || "NexaMart";

  const userLabel =
    user?.first_name
    || user?.username
    || "Account";

  const brandInitial =
    storeName.charAt(0).toUpperCase();

  const userInitial =
    userLabel.charAt(0).toUpperCase();

  return (
    
    <header className="ec-navbar">
      <div className="nx-announcement">
        NEXAMART &nbsp; | &nbsp; THE SIGNATURE COLLECTION
      </div>
      <div className="container ec-navbar__row">
        <Link
          to="/"
          className="ec-navbar__brand"
          aria-label={`${storeName} home`}
        >
          {storeSettings?.logo_url ? (
            <img
              src={storeSettings.logo_url}
              alt={storeName}
            />
          ) : (
            <span className="ec-navbar__brand-mark">
              {brandInitial}
            </span>
          )}

          <span className="ec-navbar__brand-name">
            {storeName}
          </span>
        </Link>

        <nav
          className="ec-navbar__nav"
          aria-label="Primary navigation"
        >
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              isActive ? "active" : ""
            }
          >
            <FiHome />
            Home
          </NavLink>

          <NavLink
            to="/products"
            className={({ isActive }) =>
              isActive ? "active" : ""
            }
          >
            <FiShoppingBag />
            Shop
          </NavLink>

          {isAuthenticated && (
            <NavLink
              to="/coupons"
              className={({ isActive }) =>
                isActive ? "active" : ""
              }
            >
              <FiTag />
              Coupons
            </NavLink>
          )}

          
          <Link to="/products?gender=WOMEN">Women</Link>
          <Link to="/products?gender=MEN">Men</Link>
          <Link to="/products?gender=KIDS">Kids</Link>
          <NexaFashionMenu />

          <Link to="/products?browse=categories">
            <FiGrid />
            Categories
          </Link>
          <NxTryLink />
        </nav>

        <form
          className="ec-navbar__search"
          onSubmit={handleSearchSubmit}
          role="search"
        >
          <FiSearch />

          <input
            type="search"
            value={searchTerm}
            onChange={(event) =>
              setSearchTerm(event.target.value)
            }
            placeholder="Search products"
            aria-label="Search products"
          />

          <button type="submit">
            Search
          </button>
        </form>

        <div className="ec-navbar__desktop-actions">
          {isAuthenticated && (
            <>
              <Link
                to="/wishlist"
                className="ec-navbar__icon-button"
                aria-label="Wishlist"
              >
                <FiHeart />

                {wishlistCount > 0 && (
                  <span>
                    {wishlistCount > 99
                      ? "99+"
                      : wishlistCount}
                  </span>
                )}
              </Link>

              <Link
                to="/notifications"
                className="ec-navbar__icon-button"
                aria-label="Notifications"
              >
                <FiBell />

                {unreadCount > 0 && (
                  <span className="ec-navbar__count-danger">
                    {unreadCount > 99
                      ? "99+"
                      : unreadCount}
                  </span>
                )}
              </Link>
            </>
          )}

          <Link
            to="/cart"
            className="ec-navbar__icon-button"
            aria-label="Shopping cart"
          >
            <FiShoppingBag />

            {cartCount > 0 && (
              <span>
                {cartCount > 99
                  ? "99+"
                  : cartCount}
              </span>
            )}
          </Link>

          {isAuthenticated ? (
            <div
              className="ec-navbar__account"
              ref={accountMenuRef}
            >
              <button
                type="button"
                className="ec-navbar__account-trigger"
                onClick={() =>
                  setIsAccountMenuOpen(
                    (currentValue) =>
                      !currentValue,
                  )
                }
                aria-expanded={isAccountMenuOpen}
                aria-haspopup="menu"
              >
                <span className="ec-navbar__avatar">
                  {userInitial}
                </span>

                <strong>{userLabel}</strong>

                <FiChevronDown
                  className={
                    isAccountMenuOpen
                      ? "open"
                      : ""
                  }
                />
              </button>

              {isAccountMenuOpen && (
                <div
                  className="ec-navbar__dropdown"
                  role="menu"
                >
                  <div className="ec-navbar__dropdown-profile">
                    <span className="ec-navbar__avatar ec-navbar__avatar--large">
                      {userInitial}
                    </span>

                    <div>
                      <strong>{userLabel}</strong>
                      <span>{user?.email}</span>
                    </div>
                  </div>

                  <div className="ec-navbar__dropdown-links">
                    {accountLinks.map(
                      (accountLink) => {
                        const Icon =
                          accountLink.icon;

                        const isNotificationLink =
                          accountLink.path
                          === "/notifications";

                        return (
                          <Link
                            key={accountLink.path}
                            to={accountLink.path}
                            role="menuitem"
                          >
                            <Icon />
                            <span>
                              {accountLink.label}
                            </span>

                            {isNotificationLink
                              && unreadCount > 0 && (
                                <small>
                                  {unreadCount > 99
                                    ? "99+"
                                    : unreadCount}
                                </small>
                              )}
                          </Link>
                        );
                      },
                    )}
                  </div>

                  <button
                    type="button"
                    className="ec-navbar__logout"
                    onClick={handleLogout}
                  >
                    <FiLogOut />
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="ec-navbar__guest-actions">
              <Link
                to="/login"
                className="ec-navbar__login"
              >
                Sign In
              </Link>

              <Link
                to="/register"
                className="ec-navbar__register"
              >
                Create Account
              </Link>
            </div>
          )}
        </div>

        <div className="ec-navbar__mobile-actions">
          <button
            type="button"
            className="ec-navbar__mobile-button"
            onClick={() =>
              setIsSearchOpen(
                (currentValue) =>
                  !currentValue,
              )
            }
            aria-label="Open search"
            aria-expanded={isSearchOpen}
          >
            <FiSearch />
          </button>

          <Link
            to="/cart"
            className="ec-navbar__mobile-button"
            aria-label="Shopping cart"
          >
            <FiShoppingBag />

            {cartCount > 0 && (
              <span>
                {cartCount > 99
                  ? "99+"
                  : cartCount}
              </span>
            )}
          </Link>

          <button
            type="button"
            className="ec-navbar__mobile-button"
            onClick={() =>
              setIsMobileMenuOpen(true)
            }
            aria-label="Open navigation menu"
            aria-expanded={isMobileMenuOpen}
          >
            <FiMenu />
          </button>
        </div>
      </div>

      {isSearchOpen && (
        <div className="ec-navbar__mobile-search">
          <form
            className="container"
            onSubmit={handleSearchSubmit}
            role="search"
          >
            <FiSearch />

            <input
              type="search"
              value={searchTerm}
              onChange={(event) =>
                setSearchTerm(
                  event.target.value,
                )
              }
              placeholder="Search products"
              aria-label="Search products"
              autoFocus
            />

            <button type="submit">
              Search
            </button>

            <button
              type="button"
              className="ec-navbar__search-close"
              onClick={() =>
                setIsSearchOpen(false)
              }
              aria-label="Close search"
            >
              <FiX />
            </button>
          </form>
        </div>
      )}

      {isMobileMenuOpen && (
        <div className="ec-drawer">
          <button
            type="button"
            className="ec-drawer__backdrop"
            onClick={() =>
              setIsMobileMenuOpen(false)
            }
            aria-label="Close menu"
          />

          <aside className="ec-drawer__panel">
            <div className="ec-drawer__header">
              <Link
                to="/"
                className="ec-drawer__brand"
              >
                {storeSettings?.logo_url ? (
                  <img
                    src={storeSettings.logo_url}
                    alt={storeName}
                  />
                ) : (
                  <span>
                    {brandInitial}
                  </span>
                )}

                <strong>{storeName}</strong>
              </Link>

              <button
                type="button"
                onClick={() =>
                  setIsMobileMenuOpen(false)
                }
                aria-label="Close menu"
              >
                <FiX />
              </button>
            </div>

            {isAuthenticated && (
              <div className="ec-drawer__profile">
                <span className="ec-navbar__avatar ec-navbar__avatar--large">
                  {userInitial}
                </span>

                <div>
                  <strong>{userLabel}</strong>
                  <span>{user?.email}</span>
                </div>
              </div>
            )}

            
            <nav className="ec-drawer__nav">
              <NxTryLink close={() => setIsMobileMenuOpen(false)} />
              <Link
                to="/digital-wardrobe"
                onClick={() => setIsMobileMenuOpen(false)}
              >
                <FiGrid />
                Digital Wardrobe
              </Link>


              <Link
                to="/complete-my-look"
                onClick={() => setIsMobileMenuOpen(false)}
              >
                <FiGrid />
                Complete My Look
              </Link>


              <Link
                to="/product-comparison"
                onClick={() => setIsMobileMenuOpen(false)}
              >
                <FiGrid />
                Compare Products
              </Link>

              <Link
                to="/fabric-intelligence"
                onClick={() => setIsMobileMenuOpen(false)}
              >
                <FiGrid />
                Fabric Intelligence
              </Link>

              <Link
                to="/size-finder"
                onClick={() => setIsMobileMenuOpen(false)}
              >
                <FiShoppingBag />
                Smart Size Finder
              </Link>

              <Link
                to="/fashion-profile"
                onClick={() => setIsMobileMenuOpen(false)}
              >
                <FiUser />
                My Fashion Profile
              </Link>

              <><Link
                to="/fashion-studio"
                onClick={() => setIsMobileMenuOpen(false)}
              >
                <FiGrid />
                AI Fashion Studio
              </Link>
</>

              <Link
                to="/color-advisor"
                onClick={() => setIsMobileMenuOpen(false)}
              >
                <FiStar />
                AI Style Advisor
              </Link>

              {["WOMEN","MEN","KIDS"].map(gender => (
                <Link key={gender}
                  to={`/products?gender=${gender}`}
                  onClick={() => setIsMobileMenuOpen(false)}>
                  {gender}
                </Link>
              ))}

              <Link to="/">
                <FiHome />
                Home
              </Link>

              <Link to="/products">
                <FiShoppingBag />
                Shop Products
              </Link>

              {isAuthenticated && (
                <Link to="/coupons">
                  <FiTag />
                  Coupons & Offers
                </Link>
              )}

              <Link to="/store-information">
                <FiGrid />
                Store Information
              </Link>

              {isAuthenticated && (
                <>
                  <Link to="/wishlist">
                    <FiHeart />
                    Wishlist

                    {wishlistCount > 0 && (
                      <small>
                        {wishlistCount > 99
                          ? "99+"
                          : wishlistCount}
                      </small>
                    )}
                  </Link>

                  {accountLinks.map(
                    (accountLink) => {
                      const Icon =
                        accountLink.icon;

                      const isNotificationLink =
                        accountLink.path
                        === "/notifications";

                      return (
                        <Link
                          key={accountLink.path}
                          to={accountLink.path}
                        >
                          <Icon />
                          {accountLink.label}

                          {isNotificationLink
                            && unreadCount > 0 && (
                              <small>
                                {unreadCount > 99
                                  ? "99+"
                                  : unreadCount}
                              </small>
                            )}
                        </Link>
                      );
                    },
                  )}

                  <button
                    type="button"
                    onClick={handleLogout}
                  >
                    <FiLogOut />
                    Sign Out
                  </button>
                </>
              )}

              {!isAuthenticated && (
                <>
                  <Link to="/login">
                    <FiUser />
                    Sign In
                  </Link>

                  <Link to="/register">
                    <FiUser />
                    Create Account
                  </Link>
                </>
              )}
            </nav>
          </aside>
        </div>
      )}
    </header>
  );
}


export default Navbar;