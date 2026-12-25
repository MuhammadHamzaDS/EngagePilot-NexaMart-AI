
import React, {
  useRef,
  useState,
} from "react";

import { Link } from "react-router-dom";

import {
  FiShoppingCart,
  FiCheckCircle,
  FiArrowRight,
  FiRefreshCw,
} from "react-icons/fi";

import apiClient from "../../api/client";
import useCart from "../../hooks/useCart";

import "../../styles/outfit-cart.css";


function money(value) {
  return `Rs. ${Number(value).toLocaleString("en-PK")}`;
}


function getErrorMessage(error) {

  const body = error.response?.data;

  const detail =
    body?.error?.details?.detail ??
    body?.error?.details?.quantity ??
    body?.error?.details?.variant_id ??
    body?.detail;

  if (typeof detail === "string") return detail;

  if (Array.isArray(detail)) {
    return String(detail[0]);
  }

  return (
    body?.error?.message ||
    "Unable to add this outfit. Please check your cart."
  );
}


export default function OutfitCart({
  result,
  look,
}) {

  const {
    refreshCart,
    cartItems,
    isCartLoading,
  } = useCart();

  const [choices, setChoices] = useState({});
  const [adding, setAdding] = useState(false);
  const [success, setSuccess] = useState(null);
  const [error, setError] = useState("");
  const [syncWarning, setSyncWarning] = useState("");

  const submitting = useRef(false);

  const base = result.base_product;

  const pieces = [
    {
      ...base,
      starting: true,
      price: result.base_price,
      matching_options: base.options || [],
    },
    ...look.items,
  ];

  function getOptions(item) {

    const options =
      item.matching_options || item.options || [];

    return options.filter(
      option => Number(option.stock) > 0
    );
  }

  function getChoice(item) {

    const options = getOptions(item);

    if (item.starting && result.base_variant_id != null) {
      return options.find(
        option =>
          option.variant_id === result.base_variant_id
      );
    }

    if (options.length === 1) {
      return options[0];
    }

    return options.find(
      option =>
        String(option.variant_id) ===
        String(choices[item.id] ?? "")
    );
  }

  function quantityInCart(item, option) {

    const existing = cartItems.find(
      cartItem =>
        Number(cartItem.product?.id) === Number(item.id) &&
        (cartItem.variant?.id ?? null) ===
        (option?.variant_id ?? null)
    );

    return Number(existing?.quantity || 0);
  }

  const complete = pieces.every(
    item => Boolean(getChoice(item))
  );

  const stockProblem = pieces.some(item => {

    const option = getChoice(item);

    return option &&
      quantityInCart(item, option) + 1 >
      Number(option.stock);
  });

  const total = pieces.reduce(
    (sum, item) =>
      sum + Number(
        getChoice(item)?.price ?? item.price
      ),
    0
  );

  const overBudget =
    result.maximum_budget != null &&
    total > Number(result.maximum_budget);

  async function addLook() {

    if (
      submitting.current ||
      !complete ||
      stockProblem ||
      overBudget ||
      success
    ) {
      return;
    }

    submitting.current = true;

    setAdding(true);
    setError("");
    setSyncWarning("");

    const items = pieces.map(item => {

      const option = getChoice(item);

      return {
        product_id: item.id,
        variant_id: option.variant_id ?? null,
        expected_price: option.price,
        expected_quantity: quantityInCart(item, option),
      };
    });

    try {

      const response = await apiClient.post(
        "/cart/outfit/",
        { items },
        { timeout: 30000 }
      );

      const body = response.data?.data ?? response.data;

      setSuccess(body);

      try {
        await refreshCart();
      } catch {
        setSyncWarning(
          "Outfit added. Refresh the cart to see the latest count."
        );
      }

    } catch (err) {

      if (!err.response || err.response.status >= 500) {

        setError(
          "The request could not be confirmed. Check your cart before retrying."
        );

      } else {

        setError(getErrorMessage(err));

      }

      try {
        await refreshCart();
      } catch {
        setSyncWarning(
          "Unable to refresh the cart. Please open your cart to verify."
        );
      }

    } finally {

      submitting.current = false;
      setAdding(false);

    }
  }


  return (
    <section className="noc-panel">

      <div className="noc-header">

        <div>
          <span>04 / FINISH YOUR LOOK</span>
          <h2>Ready to wear.</h2>
          <p>
            Confirm your sizes and add every piece together.
          </p>
        </div>

        <FiShoppingCart />

      </div>

      <div className="noc-items">

        {pieces.map(item => {

          const options = getOptions(item);

          const choice = getChoice(item);

          const count = choice
            ? quantityInCart(item, choice)
            : 0;

          return (
            <div className="noc-row" key={item.id}>

              <div className="noc-product">

                <small>
                  {item.starting
                    ? "STARTING PIECE"
                    : item.role.replaceAll("_", " ")}
                </small>

                <strong>{item.name}</strong>

                {choice && (
                  <span>
                    {choice.stock} available
                    {count > 0 && ` / ${count} already in cart`}
                  </span>
                )}

              </div>

              <div className="noc-selection">

                {(
                  item.starting &&
                  result.base_variant_id != null
                ) || options.length === 1 ? (

                  <div className="noc-fixed">

                    <FiCheckCircle />

                    {[
                      choice?.color,
                      choice?.size,
                    ].filter(Boolean).join(" / ") ||
                      "Standard option"}

                  </div>

                ) : (

                  <select
                    value={choices[item.id] || ""}
                    disabled={adding || Boolean(success)}
                    aria-label={`Select size for ${item.name}`}
                    onChange={event => {

                      setError("");

                      setChoices(previous => ({
                        ...previous,
                        [item.id]: event.target.value,
                      }));

                    }}
                  >

                    <option value="">
                      Select size &amp; color
                    </option>

                    {options.map(option => (

                      <option
                        key={option.variant_id}
                        value={option.variant_id}
                      >
                        {[
                          option.color,
                          option.size,
                          money(option.price),
                        ].filter(Boolean).join(" / ")}
                      </option>

                    ))}

                  </select>

                )}

              </div>

              <strong className="noc-price">
                {money(choice?.price ?? item.price)}
              </strong>

            </div>
          );
        })}

      </div>

      <div className="noc-summary">

        <div>
          <small>OUTFIT SUBTOTAL</small>
          <strong>{money(total)}</strong>
        </div>

        <div>
          <small>TOTAL PIECES</small>
          <strong>{pieces.length}</strong>
        </div>

        {result.maximum_budget != null && (
          <div>
            <small>REMAINING BUDGET</small>
            <strong>
              {money(Number(result.maximum_budget) - total)}
            </strong>
          </div>
        )}

      </div>

      {!complete && !success && (
        <p className="noc-note">
          Select the size for each remaining piece.
        </p>
      )}

      {stockProblem && !success && (
        <p className="noc-error">
          Your current cart quantity exceeds available stock
          for this selection.
        </p>
      )}

      {overBudget && (
        <p className="noc-error">
          This selection exceeds your outfit budget.
        </p>
      )}

      {error && (
        <p className="noc-error" role="alert">
          {error}
        </p>
      )}

      {syncWarning && (
        <p className="noc-note">
          {syncWarning}
        </p>
      )}

      {success ? (

        <div className="noc-success" role="status">

          <FiCheckCircle />

          <div>
            <strong>Your complete look is in the cart!</strong>
            <p>
              {success.added_count} pieces added
              {" / "}
              {money(success.added_total)}
            </p>
          </div>

          <Link to="/cart">
            View Cart <FiArrowRight />
          </Link>

        </div>

      ) : (

        <button
          type="button"
          className="noc-add"
          onClick={addLook}
          disabled={
            !complete ||
            adding ||
            isCartLoading ||
            stockProblem ||
            overBudget
          }
        >

          {adding ? (
            <>
              <FiRefreshCw className="nlo-spin" />
              Adding your outfit...
            </>
          ) : (
            <>
              <FiShoppingCart />
              Add Complete Look to Cart
              <FiArrowRight />
            </>
          )}

        </button>

      )}

      <p className="noc-note">
        One unit of each selected piece will be added.
        Existing matching items increase by one.
        Shipping and taxes are calculated at checkout.
      </p>

    </section>
  );
}
