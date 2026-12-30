import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent_core.service import (
    AgentRouterError,
    agent_router_service,
)
from app.core.config import settings
from app.models.agent_run import AgentRun
from app.repositories.agent_run import (
    agent_run_repository,
)
from app.repositories.conversation_message import (
    conversation_message_repository,
)
from app.schemas.agent_router import (
    AgentHistoryMessage,
    AgentRouterRequest,
)
from app.schemas.agent_run import AgentRunCreate
from app.services.conversation import (
    conversation_service,
)


logger = logging.getLogger(__name__)


class AgentRunNotFoundError(Exception):
    """Raised when an agent run does not exist."""


class AgentRunMessageNotFoundError(Exception):
    """Raised when the source message does not exist."""


class AgentRunValidationError(Exception):
    """Raised when an agent run request is invalid."""


class AgentRunProcessingError(Exception):
    """Raised when the routing model cannot process a message."""


class AgentRunService:
    """Create and manage conversation agent runs."""

    async def get(
        self,
        session: AsyncSession,
        agent_run_id: UUID,
    ) -> AgentRun:
        """Return an agent run or raise an error."""

        agent_run = await agent_run_repository.get_by_id(
            session,
            agent_run_id,
        )

        if agent_run is None:
            raise AgentRunNotFoundError(
                "Agent run was not found."
            )

        return agent_run

    @staticmethod
    def _normalize_optional_text(
        value: Any,
    ) -> str | None:
        """Normalize an optional trusted text value."""

        if not isinstance(
            value,
            str,
        ):
            return None

        normalized_value = " ".join(
            value.split()
        ).strip()

        return normalized_value or None

    @classmethod
    def _sanitize_order_item(
        cls,
        item: Any,
    ) -> dict[str, Any] | None:
        """
        Copy only safe order-item fields into router context.

        Raw conversation metadata is never forwarded wholesale.
        """

        if not isinstance(
            item,
            dict,
        ):
            return None

        sanitized_item: dict[str, Any] = {}

        text_fields = (
            "line_item_id",
            "product_id",
            "variant_id",
            "product_title",
            "variant_title",
            "sku",
            "unit_price",
            "currency",
        )

        for field_name in text_fields:
            value = cls._normalize_optional_text(
                item.get(
                    field_name
                )
            )

            if value is not None:
                sanitized_item[
                    field_name
                ] = value

        integer_fields = (
            "quantity",
            "current_quantity",
            "unfulfilled_quantity",
            "refundable_quantity",
        )

        for field_name in integer_fields:
            value = item.get(
                field_name
            )

            if (
                isinstance(
                    value,
                    int,
                )
                and not isinstance(
                    value,
                    bool,
                )
            ):
                sanitized_item[
                    field_name
                ] = value

        restockable = item.get(
            "restockable"
        )

        if isinstance(
            restockable,
            bool,
        ):
            sanitized_item[
                "restockable"
            ] = restockable

        if not sanitized_item:
            return None

        return sanitized_item

    @classmethod
    def _sanitize_order_candidate(
        cls,
        order: Any,
    ) -> dict[str, Any] | None:
        """
        Sanitize one backend-produced order candidate.

        The trusted internal order_id is preserved so a later
        deterministic router step can select the exact order without
        asking the language model to invent a platform identifier.
        """

        if not isinstance(
            order,
            dict,
        ):
            return None

        order_id = cls._normalize_optional_text(
            order.get(
                "order_id"
            )
        )

        if order_id is None:
            return None

        sanitized_order: dict[str, Any] = {
            "order_id": order_id,
        }

        text_fields = (
            "order_name",
            "created_at",
            "cancelled_at",
            "closed_at",
            "financial_status",
            "fulfillment_status",
            "total_amount",
            "currency",
        )

        for field_name in text_fields:
            value = cls._normalize_optional_text(
                order.get(
                    field_name
                )
            )

            if value is not None:
                sanitized_order[
                    field_name
                ] = value

        boolean_fields = (
            "closed",
            "confirmed",
            "fully_paid",
            "restockable",
            "is_cancelled",
            "potentially_cancellable",
        )

        for field_name in boolean_fields:
            value = order.get(
                field_name
            )

            if isinstance(
                value,
                bool,
            ):
                sanitized_order[
                    field_name
                ] = value

        item_count = order.get(
            "item_count"
        )

        if (
            isinstance(
                item_count,
                int,
            )
            and not isinstance(
                item_count,
                bool,
            )
        ):
            sanitized_order[
                "item_count"
            ] = item_count

        raw_items = order.get(
            "items"
        )

        sanitized_items: list[
            dict[str, Any]
        ] = []

        if isinstance(
            raw_items,
            list,
        ):
            for raw_item in raw_items[
                :50
            ]:
                sanitized_item = (
                    cls._sanitize_order_item(
                        raw_item
                    )
                )

                if sanitized_item is not None:
                    sanitized_items.append(
                        sanitized_item
                    )

        sanitized_order[
            "items"
        ] = sanitized_items

        return sanitized_order

    @classmethod
    def _build_trusted_router_context(
        cls,
        *,
        conversation_metadata: dict[str, Any],
        requester_type: str,
    ) -> dict[str, Any]:
        """
        Build trusted workflow context for the router.

        Only backend-produced conversational state is allowed here.
        Customer message metadata is intentionally excluded.
        """

        if requester_type != "customer":
            return {}

        raw_order_context = (
            conversation_metadata.get(
                "order_cancel_context"
            )
        )

        if not isinstance(
            raw_order_context,
            dict,
        ):
            return {}

        raw_orders = (
            raw_order_context.get(
                "orders"
            )
        )

        if not isinstance(
            raw_orders,
            list,
        ):
            return {}

        trusted_orders: list[
            dict[str, Any]
        ] = []

        for raw_order in raw_orders[
            :25
        ]:
            sanitized_order = (
                cls._sanitize_order_candidate(
                    raw_order
                )
            )

            if sanitized_order is None:
                continue

            trusted_orders.append(
                sanitized_order
            )

        if not trusted_orders:
            return {}

        trusted_order_context: dict[
            str,
            Any,
        ] = {
            "candidate_count": (
                len(
                    trusted_orders
                )
            ),
            "orders": trusted_orders,
        }

        source_execution_id = (
            cls._normalize_optional_text(
                raw_order_context.get(
                    "source_execution_id"
                )
            )
        )

        if source_execution_id is not None:
            trusted_order_context[
                "source_execution_id"
            ] = source_execution_id

        if len(
            trusted_orders
        ) == 1:
            trusted_order_context[
                "single_candidate_order_id"
            ] = trusted_orders[
                0
            ][
                "order_id"
            ]

        return {
            "order_cancel_context": (
                trusted_order_context
            )
        }

    async def create(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        payload: AgentRunCreate,
    ) -> AgentRun:
        """Route one saved customer or owner message."""

        conversation = await conversation_service.get(
            session,
            conversation_id,
        )

        source_message = (
            await conversation_message_repository.get_by_id(
                session,
                payload.message_id,
            )
        )

        if source_message is None:
            raise AgentRunMessageNotFoundError(
                "Source conversation message was not found."
            )

        if (
            source_message.conversation_id
            != conversation.id
        ):
            raise AgentRunValidationError(
                "The selected message does not belong "
                "to this conversation."
            )

        if source_message.sender_type not in {
            "customer",
            "owner",
        }:
            raise AgentRunValidationError(
                "Only customer or owner messages "
                "can start an agent run."
            )

        existing_run = (
            await agent_run_repository
            .get_by_source_message_id(
                session,
                source_message.id,
            )
        )

        if existing_run is not None:
            return existing_run

        available_capabilities = (
            await agent_run_repository
            .list_available_capability_keys(
                session,
                connected_system_id=(
                    conversation.connected_system_id
                ),
            )
        )

        requester_type = (
            source_message.sender_type
        )

        conversation_metadata = dict(
            conversation.conversation_metadata
            or {}
        )

        # Public widget guest sessions are intentionally read-only.
        # The browser receives a short-lived signed conversation token,
        # but it does not prove a merchant customer account identity.
        # Keep catalog reads available while preventing cart/order/checkout
        # capabilities from treating a generated guest ID as verified.
        if (
            requester_type == "customer"
            and conversation_metadata.get(
                "customer_identity_verified"
            )
            is False
        ):
            guest_safe_capabilities = {
                "products.search",
                "inventory.check",
            }

            available_capabilities = [
                capability_key
                for capability_key in available_capabilities
                if capability_key in guest_safe_capabilities
            ]

        trusted_context = (
            self._build_trusted_router_context(
                conversation_metadata=(
                    conversation_metadata
                ),
                requester_type=(
                    requester_type
                ),
            )
        )

        agent_run = (
            await agent_run_repository.create_routing_run(
                session,
                organization_id=(
                    conversation.organization_id
                ),
                connected_system_id=(
                    conversation.connected_system_id
                ),
                conversation_id=(
                    conversation.id
                ),
                source_message_id=(
                    source_message.id
                ),
                run_metadata={
                    "llm_provider": (
                        settings.llm_provider
                    ),
                    "llm_model": (
                        settings.groq_chat_model
                    ),
                    "available_capabilities": (
                        available_capabilities
                    ),
                    "requester_type": (
                        requester_type
                    ),
                    "trusted_context_keys": (
                        sorted(
                            trusted_context.keys()
                        )
                    ),
                },
            )
        )

        await session.commit()
        await session.refresh(
            agent_run
        )

        # Keep primitive identifiers before any later rollback.
        # SQLAlchemy expires ORM attributes during rollback.
        agent_run_id = agent_run.id
        source_message_id = source_message.id
        current_conversation_id = (
            conversation.id
        )

        history_limit = max(
            1,
            settings.agent_max_history_messages,
        )

        recent_messages = (
            await conversation_message_repository
            .list_recent_by_conversation(
                session,
                conversation_id=(
                    current_conversation_id
                ),
                limit=(
                    history_limit + 1
                ),
            )
        )

        history_messages = [
            AgentHistoryMessage(
                role=(
                    message.sender_type
                ),
                content=(
                    message.content
                ),
            )
            for message in recent_messages
            if message.id != source_message_id
        ]

        router_payload = AgentRouterRequest(
            latest_message=(
                source_message.content
            ),
            history=history_messages[
                -history_limit:
            ],
            available_capabilities=(
                available_capabilities
            ),
            requester_type=(
                requester_type
            ),
            trusted_context=(
                trusted_context
            ),
        )

        # Deterministic in-chat COD checkout routing.
        checkout_result = None

        if (
            requester_type == "customer"
            and "checkout.quote" in available_capabilities
            and conversation_metadata.get(
                "customer_identity_verified"
            ) is True
            and bool(conversation.external_customer_id)
        ):
            from sqlalchemy import select
            from app.models.conversation import Conversation
            from app.schemas.agent_router import AgentRouterResult
            from app.services.checkout_dialogue import handle_turn

            _, _, checkout_requested = handle_turn(
                conversation_metadata,
                source_message.content,
                True,
            )

            if checkout_requested:
                locked_conversation = await session.scalar(
                    select(Conversation)
                    .where(
                        Conversation.id == current_conversation_id
                    )
                    .with_for_update()
                )

                if locked_conversation is None:
                    raise AgentRunProcessingError(
                        "Checkout conversation not found."
                    )

                # Always read the latest committed checkout state.
                # Avoid a stale SQLAlchemy identity-map snapshot.
                await session.refresh(
                    locked_conversation,
                    attribute_names=["conversation_metadata"],
                )

                current_metadata = dict(
                    locked_conversation.conversation_metadata or {}
                )

                updated_metadata, reply, handled = handle_turn(
                    current_metadata,
                    source_message.content,
                    True,
                )

                if handled:
                    # Detect a NEW checkout, not a later checkout turn.
                    from app.services.checkout_dialogue import is_start
                    from app.services.checkout_session import get_checkout

                    previous_checkout_state = (
                        current_metadata.get("in_chat_checkout_v1")
                        or {}
                    )
                    new_checkout_state = (
                        updated_metadata.get("in_chat_checkout_v1")
                        or {}
                    )

                    initial_checkout = (
                        get_checkout(current_metadata) is None
                        and new_checkout_state.get("status") == "collecting"
                        and is_start(source_message.content)
                    )

                    if initial_checkout:
                        new_checkout_state = dict(new_checkout_state)
                        new_checkout_state["status"] = "loading_addresses"
                        updated_metadata = dict(updated_metadata)
                        updated_metadata["in_chat_checkout_v1"] = (
                            new_checkout_state
                        )

                    if updated_metadata != current_metadata:
                        locked_conversation.conversation_metadata = (
                            updated_metadata
                        )

                    await session.commit()

                    # Verified checkout address submission.
                    previous_checkout = (
                        current_metadata.get(
                            "in_chat_checkout_v1"
                        ) or {}
                    )
                    current_checkout = (
                        updated_metadata.get(
                            "in_chat_checkout_v1"
                        ) or {}
                    )

                    submit_address = (
                        previous_checkout.get("status") == "review"
                        and current_checkout.get(
                            "address_confirmed"
                        ) is True
                        and current_checkout.get(
                            "status"
                        ) == "awaiting_confirmation"
                    )

                    selected_address = (
                        previous_checkout.get("status")
                        == "address_selection"
                        and current_checkout.get("status")
                        == "address_selected"
                    )

                    if selected_address:
                        address_id = current_checkout.get(
                            "selected_address_id"
                        )
                        if not isinstance(address_id, int) or address_id <= 0:
                            raise AgentRunProcessingError(
                                "Invalid selected address."
                            )

                        checkout_result = AgentRouterResult(
                            route="tool",
                            workflow_status="tool_execution_required",
                            capability_key="shipping.methods",
                            arguments={"address_id": address_id},
                            normalized_user_request=(
                                "Calculate COD shipping for selected address"
                            ),
                            detected_language="unknown",
                            response_language="en",
                            clarification_question=None,
                            confidence=1.0,
                            decision_note="Selected checkout address shipping",
                        )

                    elif (
                        previous_checkout.get("status") in {"shipping_options", "quote_ready"}
                        and current_checkout.get("status") == "shipping_selected"
                    ):
                        checkout_result = AgentRouterResult(
                            route="tool",
                            workflow_status="tool_execution_required",
                            capability_key="checkout.quote",
                            arguments={
                                "address_id": current_checkout["selected_address_id"],
                                "shipping_method_code": current_checkout["shipping_method_code"],
                                "coupon_code": current_checkout.get("coupon_code", ""),
                                "payment_method": "CASH_ON_DELIVERY",
                            },
                            normalized_user_request="Calculate final COD total",
                            detected_language="unknown",
                            response_language="en",
                            clarification_question=None,
                            confidence=1.0,
                            decision_note="Verified checkout COD quote",
                        )

                    elif (
                        previous_checkout.get("status") == "quote_ready"
                        and current_checkout.get("status") == "quote_ready"
                        and " ".join(source_message.content.casefold().split())
                        == "confirm order"
                    ):
                        from decimal import Decimal, InvalidOperation

                        quote = current_checkout.get("quote") or {}
                        lines = quote.get("expected_lines")
                        snapshot = quote.get("address_snapshot")
                        cart_id = quote.get("cart_id")
                        total = quote.get("total_amount")
                        address_id = current_checkout.get(
                            "selected_address_id"
                        )
                        shipping_code = current_checkout.get(
                            "shipping_method_code"
                        )

                        valid = (
                            isinstance(address_id, int)
                            and address_id > 0
                            and isinstance(shipping_code, str)
                            and bool(shipping_code.strip())
                            and isinstance(cart_id, (str, int))
                            and bool(str(cart_id))
                            and isinstance(lines, list)
                            and bool(lines)
                            and all(
                                isinstance(line, dict)
                                and line.get("line_id")
                                and isinstance(line.get("quantity"), int)
                                and not isinstance(line.get("quantity"), bool)
                                and line["quantity"] > 0
                                for line in lines
                            )
                            and isinstance(snapshot, dict)
                            and all(
                                key in snapshot
                                for key in (
                                    "recipient_name",
                                    "phone_number",
                                    "address_line_1",
                                    "address_line_2",
                                    "city",
                                    "province",
                                    "postal_code",
                                    "country",
                                )
                            )
                            and quote.get("payment_method")
                            == "CASH_ON_DELIVERY"
                        )

                        try:
                            amount = Decimal(str(total))
                            valid = (
                                valid
                                and amount.is_finite()
                                and amount > 0
                            )
                        except (InvalidOperation, TypeError, ValueError):
                            valid = False

                        if not valid:
                            checkout_result = AgentRouterResult(
                                route="clarification",
                                workflow_status="clarification_required",
                                capability_key=None,
                                arguments={},
                                normalized_user_request="Confirm COD order",
                                detected_language="unknown",
                                response_language="en",
                                clarification_question=(
                                    "Checkout details incomplete hain. "
                                    "Cancel Checkout likhein aur fresh "
                                    "checkout start karein. "
                                    "Koi order place nahi hua."
                                ),
                                confidence=1.0,
                                decision_note="Incomplete trusted checkout snapshot",
                            )
                        else:
                            checkout_result = AgentRouterResult(
                                route="tool",
                                workflow_status="tool_execution_required",
                                capability_key="checkout.place",
                                arguments={
                                    "address_id": address_id,
                                    "shipping_method_code": shipping_code,
                                    "payment_method": "CASH_ON_DELIVERY",
                                    "cart_id": cart_id,
                                    "expected_lines": lines,
                                    "expected_address": snapshot,
                                    "expected_total_amount": str(amount),
                                    "coupon_code": quote.get("coupon_code", ""),
                                },
                                normalized_user_request=(
                                    "Place my confirmed Cash on Delivery order"
                                ),
                                detected_language="unknown",
                                response_language="en",
                                clarification_question=None,
                                confidence=1.0,
                                decision_note=(
                                    "Explicit COD order request; "
                                    "requires capability customer confirmation"
                                ),
                            )

                    elif initial_checkout:
                        # Start checkout by retrieving verified saved addresses.
                        checkout_result = AgentRouterResult(
                            route="tool",
                            workflow_status="tool_execution_required",
                            capability_key="addresses.list",
                            arguments={},
                            normalized_user_request=(
                                "Show my saved delivery addresses for checkout"
                            ),
                            detected_language="unknown",
                            response_language="en",
                            clarification_question=None,
                            confidence=1.0,
                            decision_note=(
                                "Start checkout with verified saved addresses"
                            ),
                        )

                    elif submit_address:
                        details = dict(
                            current_checkout.get("details") or {}
                        )

                        required_fields = (
                            "recipient_name",
                            "phone_number",
                            "address_line_1",
                            "city",
                            "province",
                        )

                        if not all(
                            isinstance(details.get(field), str)
                            and details[field].strip()
                            for field in required_fields
                        ):
                            raise AgentRunProcessingError(
                                "Confirmed delivery details are incomplete."
                            )

                        checkout_result = AgentRouterResult(
                            route="tool",
                            workflow_status="tool_execution_required",
                            capability_key="addresses.add",
                            arguments={
                                field: details[field].strip()
                                for field in required_fields
                            } | {
                                "country": "Pakistan",
                                "is_default": False,
                            },
                            normalized_user_request=(
                                "Save my confirmed delivery address"
                            ),
                            detected_language="unknown",
                            response_language="en",
                            clarification_question=None,
                            confidence=1.0,
                            decision_note=(
                                "Verified checkout address submission"
                            ),
                        )
                    else:
                        checkout_result = AgentRouterResult(
                            route="clarification",
                            workflow_status="clarification_required",
                            capability_key=None,
                            arguments={},
                            normalized_user_request=(
                                "In-chat COD checkout"
                            ),
                            detected_language="unknown",
                            response_language="en",
                            clarification_question=reply,
                            confidence=1.0,
                            decision_note=(
                                "Verified customer checkout dialogue"
                            ),
                        )

        try:
            router_result = (
                checkout_result
                if checkout_result is not None
                else await agent_router_service.route_message(
                    router_payload
                )
            )

        except AgentRouterError as exc:
            logger.exception(
                "Agent routing failed for message %s.",
                source_message_id,
            )

            await session.rollback()

            failed_run = (
                await agent_run_repository.get_by_id(
                    session,
                    agent_run_id,
                )
            )

            if failed_run is not None:
                failed_run.status = "failed"

                failed_run.error_message = (
                    "The language model could not route "
                    "the conversation message."
                )

                failed_run.completed_at = (
                    datetime.now(
                        UTC
                    )
                )

                await session.commit()
                await session.refresh(
                    failed_run
                )

            raise AgentRunProcessingError(
                "The agent could not understand and route "
                "the message."
            ) from exc

        agent_run.status = "routed"

        agent_run.route = (
            router_result.route
        )

        agent_run.workflow_status = (
            router_result.workflow_status
        )

        agent_run.capability_key = (
            router_result.capability_key
        )

        agent_run.arguments = (
            router_result.arguments
        )

        agent_run.normalized_user_request = (
            router_result
            .normalized_user_request
        )

        agent_run.detected_language = (
            router_result.detected_language
        )

        agent_run.response_language = (
            router_result.response_language
        )

        agent_run.clarification_question = (
            router_result
            .clarification_question
        )

        agent_run.confidence = (
            router_result.confidence
        )

        agent_run.decision_note = (
            router_result.decision_note
        )

        agent_run.error_message = None

        agent_run.completed_at = (
            datetime.now(
                UTC
            )
        )

        source_message.normalized_text = (
            router_result
            .normalized_user_request
        )

        if (
            source_message.language_code
            is None
            and router_result.detected_language
            != "unknown"
        ):
            source_message.language_code = (
                router_result
                .detected_language
            )

        source_message.message_metadata = {
            **(
                source_message
                .message_metadata
                or {}
            ),
            "agent_run_id": str(
                agent_run_id
            ),
            "agent_route": (
                router_result.route
            ),
            "capability_key": (
                router_result
                .capability_key
            ),
        }

        await session.commit()
        await session.refresh(
            agent_run
        )

        return agent_run


agent_run_service = AgentRunService()