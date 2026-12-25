
import React, {
  useEffect,
  useRef,
  useState
} from "react";

import { Link } from "react-router-dom";

import {
  FiShoppingCart,
  FiShoppingBag,
  FiPlus,
  FiMinus,
  FiX,
  FiCheckCircle,
  FiRefreshCw,
  FiAlertCircle,
  FiArrowRight
} from "react-icons/fi";

import useCart from "../hooks/useCart";

import {
  fetchProductBySlug,
  fetchProductVariants
} from "../services/productService";

import {
  getApiErrorMessage
} from "../utils/apiData";

import "./WardrobeQuickCart.css";


function money(value) {
  const number = Number(value);

  if (!Number.isFinite(number)) {
    return "Price unavailable";
  }

  return "Rs. " + number.toLocaleString("en-PK",{
    maximumFractionDigits:2
  });
}


function optionValue(variant,names) {
  const options = Array.isArray(variant?.options)
    ? variant.options : [];

  const found = options.find(option => {
    const label = String(
      option.attribute_slug ||
      option.attribute_name ||
      option.attribute?.name ||
      ""
    ).toLowerCase().trim();

    return names.includes(label);
  });

  if (!found) return "";

  return String(
    found.display_value ||
    found.value_name ||
    found.value?.display_value ||
    found.value?.name ||
    (typeof found.value === "string"
      ? found.value : "")
  ).trim();
}


function decorate(variant,product) {
  const options = Array.isArray(variant?.options)
    ? variant.options : [];

  const colorOption = options.find(option => {
    const label = String(
      option.attribute_slug ||
      option.attribute_name ||
      ""
    ).toLowerCase();

    return ["color","colour"].includes(label);
  });

  return {
    ...variant,
    color:optionValue(variant,["color","colour"]),
    size:optionValue(variant,["size"]),
    colorCode:colorOption?.color_code || "",
    available:Number(variant.stock ?? 0),
    unitPrice:Number(
      variant.final_price ??
      variant.price_override ??
      product.final_price ??
      product.price
    )
  };
}


function normalize(value) {
  return String(value || "").trim().toLowerCase();
}


function sizeRank(size) {
  const order = [
    "XXS","XS","S","M","L","XL",
    "XXL","2XL","3XL","4XL","5XL"
  ];

  const index = order.indexOf(
    String(size).toUpperCase()
  );

  return index === -1 ? 100 : index;
}


async function loadProduct(recommendation) {
  const [response,variantResponse] = await Promise.all([
    fetchProductBySlug(recommendation.slug),
    fetchProductVariants(recommendation.slug)
  ]);

  const product = response?.data ?? response;

  if (
    !product?.id ||
    String(product.id) !== String(recommendation.id) ||
    product.is_active === false
  ) {
    throw new Error("This product is no longer available.");
  }

  if (!Array.isArray(variantResponse)) {
    throw new Error("Unable to verify product options.");
  }

  const variants = variantResponse
    .filter(variant =>
      variant.is_active !== false &&
      variant.in_stock !== false &&
      Number(variant.stock ?? 0) > 0 &&
      (
        variant.product == null ||
        String(variant.product) === String(product.id)
      )
    )
    .map(variant => decorate(variant,product));

  const hasVariants = Boolean(
    product.has_variants ||
    recommendation.requires_variant_selection ||
    variantResponse.length
  );

  return {
    product,
    variants,
    hasVariants
  };
}


export default function WardrobeQuickCart({
  recommendation
}) {
  const { addItem } = useCart();

  const [open,setOpen] = useState(false);
  const [loading,setLoading] = useState(false);
  const [adding,setAdding] = useState(false);
  const [data,setData] = useState(null);
  const [color,setColor] = useState("");
  const [variantId,setVariantId] = useState("");
  const [quantity,setQuantity] = useState(1);
  const [error,setError] = useState("");
  const [success,setSuccess] = useState("");

  const request = useRef(0);
  const lock = useRef(false);

  useEffect(() => {
    return () => {
      request.current += 1;
    };
  },[]);

  async function initialize() {
    if (loading || adding) return;

    const token = ++request.current;

    setOpen(true);
    setLoading(true);
    setError("");
    setSuccess("");
    setQuantity(1);
    setVariantId("");
    setData(null);

    try {
      const next = await loadProduct(recommendation);

      if (request.current !== token) return;

      setData(next);

      const recommended = next.variants.find(
        item => String(item.id) ===
          String(recommendation.recommended_variant_id)
      );

      const matchingColor = next.variants.find(
        item => normalize(item.color) ===
          normalize(recommendation.recommended_color)
      );

      const initial = recommended ||
        matchingColor ||
        next.variants[0];

      setColor(initial?.color || "");

      if (
        next.variants.length === 1 &&
        !next.variants[0].size
      ) {
        setVariantId(String(next.variants[0].id));
      }

    } catch(err) {
      if (request.current === token) {
        setError(
          err.response
            ? getApiErrorMessage(
                err,
                "Unable to load product options."
              )
            : err.message || "Unable to load product."
        );
      }
    } finally {
      if (request.current === token) {
        setLoading(false);
      }
    }
  }

  function close() {
    if (adding) return;

    request.current += 1;

    setOpen(false);
    setLoading(false);
    setData(null);
    setError("");
    setSuccess("");
  }

  const product = data?.product;
  const variants = data?.variants || [];
  const hasVariants = data?.hasVariants || false;

  const colors = [
    ...new Set(variants.map(item => item.color))
  ];

  const options = variants
    .filter(item => item.color === color)
    .sort((a,b) =>
      sizeRank(a.size) - sizeRank(b.size) ||
      a.size.localeCompare(
        b.size,
        undefined,
        {numeric:true}
      )
    );

  const selected = variants.find(
    item => String(item.id) === variantId &&
      item.color === color
  );

  const stock = hasVariants
    ? Number(selected?.available ?? 0)
    : Number(
        product?.available_stock ??
        product?.stock ??
        0
      );

  const unitPrice = hasVariants
    ? selected?.unitPrice
    : Number(product?.final_price ?? product?.price);

  const validPrice =
    unitPrice != null &&
    Number.isFinite(unitPrice) &&
    unitPrice >= 0;

  const ready = Boolean(
    product &&
    product.in_stock !== false &&
    (!hasVariants || selected) &&
    validPrice &&
    Number.isInteger(quantity) &&
    quantity >= 1 &&
    quantity <= stock
  );

  async function add() {
    if (!ready || adding || lock.current) return;

    if (typeof addItem !== "function") {
      setError("Cart service is unavailable.");
      return;
    }

    lock.current = true;

    setAdding(true);
    setError("");
    setSuccess("");

    let submitted = false;

    try {
      const latest = await loadProduct(recommendation);

      if (latest.hasVariants !== hasVariants) {
        setData(latest);
        setVariantId("");
        setColor(latest.variants[0]?.color || "");
        setQuantity(1);

        setError(
          "Product options changed. Please select again."
        );
        return;
      }

      const freshVariant = hasVariants
        ? latest.variants.find(
            item => String(item.id) === variantId
          )
        : null;

      if (hasVariants && !freshVariant) {
        setData(latest);
        setVariantId("");
        setColor(latest.variants[0]?.color || "");
        setQuantity(1);

        setError(
          "This option is no longer available. Select another."
        );
        return;
      }

      const freshStock = hasVariants
        ? freshVariant.available
        : Number(
            latest.product.available_stock ??
            latest.product.stock ??
            0
          );

      const freshPrice = hasVariants
        ? freshVariant.unitPrice
        : Number(
            latest.product.final_price ??
            latest.product.price
          );

      setData(latest);

      if (
        hasVariants &&
        (
          freshVariant.color !== selected.color ||
          freshVariant.size !== selected.size
        )
      ) {
        setColor(freshVariant.color);
        setVariantId("");
        setQuantity(1);
        setError("Product options changed. Please confirm again.");
        return;
      }

      if (
        latest.product.in_stock === false ||
        !Number.isFinite(freshStock) ||
        freshStock < quantity
      ) {
        setQuantity(
          Math.max(1,Math.min(quantity,freshStock || 1))
        );

        setError("Stock changed. Please review the quantity.");
        return;
      }

      if (
        !Number.isFinite(freshPrice) ||
        freshPrice !== unitPrice
      ) {
        setError(
          "Price changed. Review the updated price before adding."
        );
        return;
      }

      submitted = true;

      await addItem({
        productId:latest.product.id,
        quantity,
        variantId:freshVariant?.id ?? null
      });

      setSuccess(
        `${quantity} x ${latest.product.name} added to cart.`
      );

    } catch(err) {
      if (submitted && !err.response) {
        setError(
          "Cart confirmation is unavailable. Check your cart before retrying."
        );
      } else {
        setError(
          err.response
            ? getApiErrorMessage(
                err,
                "Unable to add product to cart."
              )
            : err.message || "Unable to verify product."
        );
      }
    } finally {
      lock.current = false;
      setAdding(false);
    }
  }

  return (
    <div className="wqc-root">

      {!open ? (
        <button
          className="wqc-open"
          type="button"
          onClick={initialize}>

          <FiShoppingCart />
          Quick add to cart

        </button>
      ) : (
        <div className="wqc-panel">

          <div className="wqc-header">
            <strong>
              <FiShoppingBag /> Quick shopping
            </strong>

            <button
              type="button"
              disabled={adding}
              aria-label="Close quick shopping"
              onClick={close}>
              <FiX />
            </button>
          </div>

          {loading && (
            <div className="wqc-loading">
              <FiRefreshCw className="ws-spin" />
              Checking available options...
            </div>
          )}

          {error && (
            <div className="wqc-error" role="alert">
              <FiAlertCircle />
              <span>{error}</span>
            </div>
          )}

          {error && !data && !loading && (
            <button type="button" onClick={initialize}>
              <FiRefreshCw /> Retry
            </button>
          )}

          {success ? (
            <div className="wqc-success" role="status">

              <FiCheckCircle />

              <p>{success}</p>

              <Link to="/cart" className="wqc-view">
                View cart <FiArrowRight />
              </Link>

              <button type="button" onClick={close}>
                Continue shopping
              </button>

            </div>
          ) : data && !loading ? (
            <>

              {hasVariants && variants.length === 0 ? (
                <p className="wqc-error">
                  No variants currently in stock.
                </p>
              ) : (
                <>
                  {hasVariants && colors.some(Boolean) && (
                    <div className="wqc-field">

                      <label>Available colors</label>

                      <div className="wqc-colors">

                        {colors.map(value => {
                          const option = variants.find(
                            item => item.color === value
                          );

                          return (
                            <button
                              type="button"
                              key={value || "unspecified"}
                              disabled={adding}
                              aria-pressed={color === value}
                              className={
                                color === value
                                  ? "wqc-selected" : ""
                              }
                              onClick={() => {
                                if (value === color) return;
                                setColor(value);
                                setVariantId("");
                                setQuantity(1);
                                setError("");
                              }}>

                              <i style={{
                                background:
                                  option?.colorCode || "#d6d9d4"
                              }} />

                              {value || "Other"}

                            </button>
                          );
                        })}

                      </div>

                    </div>
                  )}

                  {hasVariants && (
                    <div className="wqc-field">

                      <label>
                        {options.some(item => item.size)
                          ? "Select size"
                          : "Select option"}
                      </label>

                      <div className="wqc-sizes">

                        {options.map(item => {
                          const duplicateSize = options.filter(
                            other => other.size === item.size
                          ).length > 1;

                          return (
                            <button
                              type="button"
                              key={item.id}
                              disabled={adding}
                              aria-pressed={
                                variantId === String(item.id)
                              }
                              className={
                                variantId === String(item.id)
                                  ? "wqc-selected" : ""
                              }
                              onClick={() => {
                                setVariantId(String(item.id));
                                setQuantity(1);
                                setError("");
                              }}>

                              {item.size && !duplicateSize
                                ? item.size
                                : item.variant_name ||
                                  item.sku ||
                                  `Option ${item.id}`}

                            </button>
                          );
                        })}

                      </div>

                    </div>
                  )}

                  {(!hasVariants || selected) && (
                    <>
                      <div className="wqc-stock">

                        <span>
                          {stock > 0
                            ? `${stock} in stock`
                            : "Out of stock"}
                        </span>

                        <strong>
                          {validPrice
                            ? money(unitPrice)
                            : "Price unavailable"}
                        </strong>

                      </div>

                      <div className="wqc-quantity">

                        <span>Quantity</span>

                        <div>

                          <button
                            type="button"
                            aria-label="Decrease quantity"
                            disabled={adding || quantity <= 1}
                            onClick={() => setQuantity(
                              q => Math.max(1,q-1)
                            )}>
                            <FiMinus />
                          </button>

                          <strong>{quantity}</strong>

                          <button
                            type="button"
                            aria-label="Increase quantity"
                            disabled={adding || quantity >= stock}
                            onClick={() => setQuantity(
                              q => Math.min(stock,q+1)
                            )}>
                            <FiPlus />
                          </button>

                        </div>

                      </div>

                      {validPrice && stock > 0 && (
                        <div className="wqc-total">
                          <span>Subtotal</span>

                          <strong>
                            {money(unitPrice * quantity)}
                          </strong>
                        </div>
                      )}

                    </>
                  )}

                  {hasVariants && !selected && (
                    <p className="wqc-hint">
                      Select an available option to continue.
                    </p>
                  )}

                  <button
                    type="button"
                    className="wqc-add"
                    disabled={!ready || adding}
                    onClick={add}>

                    {adding ? (
                      <>
                        <FiRefreshCw className="ws-spin" />
                        Checking & adding...
                      </>
                    ) : (
                      <>
                        <FiShoppingCart />
                        Add to cart
                      </>
                    )}

                  </button>

                </>
              )}

            </>
          ) : null}

          {error && (
            <Link to="/cart" className="wqc-check-cart">
              Check your cart
            </Link>
          )}

        </div>
      )}

    </div>
  );
}
