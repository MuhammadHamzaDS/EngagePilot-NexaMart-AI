import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent_core.exceptions import (
    AgentResponseGenerationError,
)
from app.agent_core.response_generation import (
    generate_general_response,
    generate_tool_response,
)
from app.core.config import settings
from app.models.agent_run import AgentRun
from app.rag.exceptions import (
    RAGEmbeddingConfigurationError,
    RAGEmbeddingProviderError,
    RAGGenerationError,
    RAGRetrievalError,
    RAGValidationError,
)
from app.rag.pipeline import (
    RAGPipelineResult,
    run_rag_and_tool_pipeline,
    run_rag_pipeline,
)
from app.repositories.agent_run import (
    agent_run_repository,
)
from app.repositories.conversation_message import (
    conversation_message_repository,
)
from app.schemas.capability_execution import (
    CapabilityExecutionPrepare,
)
from app.services.agent_run import (
    AgentRunNotFoundError,
)
from app.services.capability_execution import (
    CapabilityExecutionCapabilityNotFoundError,
    CapabilityExecutionConflictError,
    CapabilityExecutionConnectionNotFoundError,
    CapabilityExecutionNotFoundError,
    CapabilityExecutionValidationError,
    capability_execution_service,
)
from app.services.conversation import (
    conversation_service,
)


logger = logging.getLogger(__name__)


class AgentResponseValidationError(Exception):
    """Raised when an agent run cannot be processed."""


class AgentResponseConflictError(Exception):
    """Raised when an agent run is already being processed."""


class AgentResponseProcessingError(Exception):
    """Raised when agent response processing fails."""


class AgentResponseService:
    """Process routed agent runs and create assistant messages."""

    async def process(
        self,
        session: AsyncSession,
        *,
        agent_run_id: UUID,
    ) -> AgentRun:
        """Process or resume one routed agent run."""

        agent_run = await agent_run_repository.get_by_id(
            session,
            agent_run_id,
        )

        if agent_run is None:
            raise AgentRunNotFoundError(
                "Agent run was not found."
            )

        stable_agent_run_id = agent_run.id

        if agent_run.status != "routed":
            raise AgentResponseValidationError(
                "Only successfully routed agent runs "
                "can be processed."
            )

        if agent_run.processing_status in {
            "completed",
            "blocked",
        }:
            return agent_run

        if agent_run.processing_status == "processing":
            raise AgentResponseConflictError(
                "This agent run is already being processed."
            )

        if agent_run.processing_status == "failed":
            raise AgentResponseConflictError(
                "This agent run previously failed processing."
            )

        if agent_run.route is None:
            raise AgentResponseValidationError(
                "The agent run does not contain a route."
            )

        route = agent_run.route

        agent_run.processing_status = "processing"
        agent_run.processing_started_at = datetime.now(UTC)
        agent_run.processing_error_message = None

        await session.commit()

        try:
            if route == "tool":
                return await self._process_tool_route(
                    session,
                    agent_run_id=stable_agent_run_id,
                    include_rag=False,
                )

            if route == "rag":
                return await self._process_rag_route(
                    session,
                    agent_run_id=stable_agent_run_id,
                )

            if route == "rag_and_tool":
                return await self._process_tool_route(
                    session,
                    agent_run_id=stable_agent_run_id,
                    include_rag=True,
                )

            if route == "clarification":
                response_text = agent_run.clarification_question

                if not response_text:
                    raise AgentResponseValidationError(
                        "The clarification route does not "
                        "contain a clarification question."
                    )

                return await self._save_terminal_response(
                    session,
                    agent_run_id=stable_agent_run_id,
                    response_text=response_text,
                    message_type="text",
                    processing_status="completed",
                    generated_by="router_clarification",
                )

            if route == "general":
                response_text = await self._generate_general_reply(
                    session,
                    agent_run=agent_run,
                )

                return await self._save_terminal_response(
                    session,
                    agent_run_id=stable_agent_run_id,
                    response_text=response_text,
                    message_type="text",
                    processing_status="completed",
                    generated_by="llm",
                )

            raise AgentResponseValidationError(
                f"Unsupported agent route: {route}"
            )

        except AgentResponseValidationError:
            await self._mark_failed(
                session,
                agent_run_id=stable_agent_run_id,
                error_message=(
                    "The routed agent run contained invalid "
                    "processing information."
                ),
            )
            raise

        except (
            AgentResponseGenerationError,
            RAGGenerationError,
        ) as exc:
            logger.exception(
                "Agent response generation failed "
                "for agent run %s.",
                stable_agent_run_id,
            )

            await self._mark_failed(
                session,
                agent_run_id=stable_agent_run_id,
                error_message=(
                    "The language model could not generate "
                    "the customer response."
                ),
            )

            raise AgentResponseProcessingError(
                "The agent could not generate a response."
            ) from exc

        except RAGValidationError as exc:
            logger.exception(
                "RAG validation failed for agent run %s.",
                stable_agent_run_id,
            )

            await self._mark_failed(
                session,
                agent_run_id=stable_agent_run_id,
                error_message=str(exc),
            )

            raise AgentResponseProcessingError(
                "The knowledge request could not be processed."
            ) from exc

        except (
            RAGRetrievalError,
            RAGEmbeddingConfigurationError,
            RAGEmbeddingProviderError,
        ) as exc:
            logger.exception(
                "RAG retrieval failed for agent run %s.",
                stable_agent_run_id,
            )

            await self._mark_failed(
                session,
                agent_run_id=stable_agent_run_id,
                error_message=(
                    "Verified business knowledge could not "
                    "be retrieved."
                ),
            )

            raise AgentResponseProcessingError(
                "The knowledge search could not be completed."
            ) from exc

        except (
            CapabilityExecutionNotFoundError,
            CapabilityExecutionConnectionNotFoundError,
            CapabilityExecutionCapabilityNotFoundError,
            CapabilityExecutionConflictError,
            CapabilityExecutionValidationError,
        ) as exc:
            if isinstance(exc, CapabilityExecutionValidationError):
                cause = exc.__cause__

                if (
                    cause is not None
                    and type(cause).__name__
                    == "CapabilityArgumentResolutionError"
                ):
                    reason = str(cause)
                    clarification = None

                    if reason.startswith(
                        "This product has multiple variants."
                    ):
                        clarification = (
                            "Which product variant would you like "
                            "to check? Please specify the size, "
                            "color, or other required option."
                        )

                        marker = "Available variants include:"

                        if marker in reason:
                            options = reason.split(marker, 1)[1]
                            options = " ".join(options.split())[:800]

                            clarification += (
                                " Available options: " + options
                            )

                    elif reason.startswith(
                        "No product variant matched "
                    ):
                        clarification = (
                            "I could not find the requested variant. "
                            "Please specify another size, color, "
                            "or product option."
                        )

                    elif reason.startswith(
                        "More than one product variant matched "
                    ):
                        clarification = (
                            "Multiple variants match your request. "
                            "Please specify the exact variant."
                        )

                    elif reason.startswith(
                        "Multiple products matched the inventory request."
                    ):
                        clarification = (
                            "Multiple products match your request. "
                            "Which exact product would you like to check?"
                        )

                    if clarification is not None:
                        await session.rollback()

                        current_run = (
                            await agent_run_repository.get_by_id(
                                session,
                                stable_agent_run_id,
                            )
                        )

                        if (
                            current_run is not None
                            and current_run.capability_key
                            == "inventory.check"
                        ):
                            return await self._save_terminal_response(
                                session,
                                agent_run_id=stable_agent_run_id,
                                response_text=clarification,
                                message_type="text",
                                processing_status="completed",
                                generated_by="router_clarification",
                            )

            logger.exception(
                "Capability processing failed "
                "for agent run %s.",
                stable_agent_run_id,
            )

            await self._mark_failed(
                session,
                agent_run_id=stable_agent_run_id,
                error_message=str(exc),
            )

            raise AgentResponseProcessingError(
                "The requested store action could not be processed."
            ) from exc

        except Exception as exc:
            logger.exception(
                "Agent response processing failed "
                "for agent run %s.",
                stable_agent_run_id,
            )

            await self._mark_failed(
                session,
                agent_run_id=stable_agent_run_id,
                error_message=(
                    "An unexpected error occurred while "
                    "processing the agent response."
                ),
            )

            raise AgentResponseProcessingError(
                "The agent response could not be processed."
            ) from exc

    async def _process_rag_route(
        self,
        session: AsyncSession,
        *,
        agent_run_id: UUID,
    ) -> AgentRun:
        """Retrieve knowledge and save a grounded assistant reply."""

        await session.rollback()

        agent_run = await agent_run_repository.get_by_id(
            session,
            agent_run_id,
        )

        if agent_run is None:
            raise AgentRunNotFoundError(
                "Agent run was not found."
            )

        source_message = (
            await conversation_message_repository.get_by_id(
                session,
                agent_run.source_message_id,
            )
        )

        if source_message is None:
            raise AgentResponseValidationError(
                "The source message was not found."
            )

        history = await self._load_conversation_history(
            session,
            agent_run=agent_run,
        )

        query = self._resolve_rag_query(
            agent_run=agent_run,
            source_message_content=source_message.content,
        )

        result = await run_rag_pipeline(
            session,
            organization_id=agent_run.organization_id,
            connected_system_id=agent_run.connected_system_id,
            query=query,
            latest_message=source_message.content,
            history=history,
            response_language=self._get_response_language(
                agent_run
            ),
        )

        rag_metadata = self._build_rag_metadata(
            result
        )

        response_language = self._get_response_language(
            agent_run
        )

        agent_run = await self._record_rag_state(
            session,
            agent_run_id=agent_run.id,
            rag_metadata=rag_metadata,
        )

        if result.answer is None:
            response_text = self._build_no_context_message(
                language=response_language
            )
            generated_by = "rag_no_context"
        else:
            response_text = result.answer
            generated_by = "rag_llm"

        return await self._save_terminal_response(
            session,
            agent_run_id=agent_run.id,
            response_text=response_text,
            message_type="text",
            processing_status="completed",
            generated_by=generated_by,
            extra_metadata=rag_metadata,
        )

    async def _process_tool_route(
        self,
        session: AsyncSession,
        *,
        agent_run_id: UUID,
        include_rag: bool,
    ) -> AgentRun:
        """Prepare, resume or execute a routed tool action."""

        await session.rollback()

        agent_run = await agent_run_repository.get_by_id(
            session,
            agent_run_id,
        )

        if agent_run is None:
            raise AgentRunNotFoundError(
                "Agent run was not found."
            )

        if not agent_run.capability_key:
            raise AgentResponseValidationError(
                "The tool route does not contain a capability key."
            )

        if agent_run.connected_system_id is None:
            raise AgentResponseValidationError(
                "The tool route does not contain "
                "a connected system."
            )

        source_message = (
            await conversation_message_repository.get_by_id(
                session,
                agent_run.source_message_id,
            )
        )

        if source_message is None:
            raise AgentResponseValidationError(
                "The source message was not found."
            )

        conversation = await conversation_service.get(
            session,
            agent_run.conversation_id,
        )

        stable_conversation_id = conversation.id

        # Some helper methods intentionally call session.rollback().
        # SQLAlchemy expires ORM instances on rollback, so preserve all
        # agent-run values that are needed before _record_tool_state()
        # reloads the run.
        stable_capability_key = agent_run.capability_key
        stable_arguments = dict(
            agent_run.arguments or {}
        )

        execution_input_payload = dict(
            stable_arguments
        )

        cart_capabilities = {
            "cart.add_item",
            "cart.get",
            "cart.remove_item",
            "cart.update_quantity",
            "cart.clear",
            "checkout.prepare",
        }

        if (
            stable_capability_key
            in cart_capabilities
        ):
            # The router/model is never trusted to choose a cart ID.
            execution_input_payload.pop(
                "cart_id",
                None,
            )

            conversation_metadata = dict(
                conversation.conversation_metadata
                or {}
            )

            saved_cart_reference = (
                conversation_metadata.get(
                    "cart_reference"
                )
            )

            if (
                isinstance(
                    saved_cart_reference,
                    str,
                )
                and saved_cart_reference.strip()
            ):
                # Conversation cart state is a trusted hint, not the source
                # of truth. The argument resolver re-reads the live cart from
                # the connected store before every cart read/write action.
                execution_input_payload[
                    "cart_id"
                ] = saved_cart_reference.strip()

            # With no saved hint, continue without cart_id. A connector may
            # resolve the verified customer's current cart dynamically.

        if agent_run.capability_execution_id is None:
            requested_by_type = (
                source_message.sender_type
                if source_message.sender_type
                in {"customer", "owner"}
                else "agent"
            )

            requested_by_id = self._resolve_requester_id(
                source_message_metadata=(
                    source_message.message_metadata or {}
                ),
                external_customer_id=(
                    conversation.external_customer_id
                ),
                requested_by_type=requested_by_type,
            )

            capability_execution = (
                await capability_execution_service.prepare(
                    session,
                    CapabilityExecutionPrepare(
                        connection_id=(
                            agent_run.connected_system_id
                        ),
                        capability_key=(
                            stable_capability_key
                        ),
                        requested_by_type=requested_by_type,
                        requested_by_id=requested_by_id,
                        input_payload=execution_input_payload,
                        idempotency_key=(
                            f"agent-run:{agent_run.id}"
                        ),
                    ),
                )
            )

            # SQLAlchemy expires ORM instances on rollback. Preserve
            # the values needed after the transaction is reset.
            prepared_execution_id = capability_execution.id
            prepared_execution_status = capability_execution.status
            prepared_access_decision = (
                capability_execution.access_decision
            )
            prepared_execution_mode = (
                capability_execution.execution_mode
            )

            await session.rollback()

            agent_run = await agent_run_repository.get_by_id(
                session,
                agent_run_id,
            )

            if agent_run is None:
                raise AgentRunNotFoundError(
                    "Agent run was not found."
                )

            agent_run.capability_execution_id = (
                prepared_execution_id
            )

            agent_run.run_metadata = {
                **(agent_run.run_metadata or {}),
                "capability_execution_id": str(
                    prepared_execution_id
                ),
                "capability_execution_status": (
                    prepared_execution_status
                ),
                "capability_access_decision": (
                    prepared_access_decision
                ),
                "capability_execution_mode": (
                    prepared_execution_mode
                ),
            }

            await session.commit()
            await session.refresh(agent_run)

        capability_execution = (
            await capability_execution_service.get(
                session,
                agent_run.capability_execution_id,
            )
        )

        if capability_execution.status == "ready":
            capability_execution = (
                await capability_execution_service.execute(
                    session,
                    capability_execution.id,
                )
            )

        # _record_tool_state() starts with session.rollback(), so the
        # ORM execution becomes expired. Detach all values first.
        execution_id = capability_execution.id
        execution_status = capability_execution.status
        access_decision = capability_execution.access_decision
        execution_mode = capability_execution.execution_mode
        execution_requester_type = (
            capability_execution.requested_by_type
        )
        execution_error_message = (
            capability_execution.error_message
        )
        resolved_execution_input = dict(
            capability_execution.input_payload or {}
        )
        tool_output = dict(
            capability_execution.output_payload or {}
        )

        if (
            execution_status == "succeeded"
            and stable_capability_key
            in cart_capabilities
        ):
            await self._persist_cart_context(
                session,
                conversation_id=stable_conversation_id,
                tool_output=tool_output,
            )

        orders_list_purpose: str | None = None

        if stable_capability_key == "orders.list":
            orders_list_purpose = (
                self._resolve_orders_list_purpose(
                    tool_output=tool_output,
                    arguments=dict(
                        stable_arguments
                    ),
                )
            )

        if (
            execution_status == "succeeded"
            and stable_capability_key == "orders.list"
        ):
            if (
                orders_list_purpose
                == "cancellation"
            ):
                await self._persist_order_cancel_context(
                    session,
                    conversation_id=stable_conversation_id,
                    execution_id=execution_id,
                    tool_output=tool_output,
                )
            else:
                await self._clear_order_cancel_context(
                    session,
                    conversation_id=stable_conversation_id,
                )

        agent_run = await self._record_tool_state(
            session,
            agent_run_id=agent_run_id,
            execution_id=execution_id,
            execution_status=execution_status,
            access_decision=access_decision,
            execution_mode=execution_mode,
        )

        if execution_status == "blocked":
            return await self._save_terminal_response(
                session,
                agent_run_id=agent_run.id,
                response_text=self._build_status_message(
                    language=self._get_response_language(
                        agent_run
                    ),
                    status="blocked",
                ),
                message_type="error",
                processing_status="blocked",
                generated_by="tool_workflow",
                extra_metadata={
                    "capability_execution_id": str(
                        execution_id
                    ),
                    "capability_status": "blocked",
                },
            )

        if execution_status == "awaiting_customer_confirmation":
            if agent_run.capability_key == "orders.cancel":
                confirmation_text = (
                    self._build_order_cancel_confirmation_message(
                        language=self._get_response_language(
                            agent_run
                        ),
                        execution_input=resolved_execution_input,
                    )
                )
            elif agent_run.capability_key == "cart.clear":
                confirmation_text = (
                    self._build_cart_clear_confirmation_message(
                        language=self._get_response_language(
                            agent_run
                        ),
                        execution_input=resolved_execution_input,
                    )
                )
            elif agent_run.capability_key == "checkout.place":
                confirmation_text = (
                    f"Place this Cash on Delivery order for PKR {resolved_execution_input.get('expected_total_amount', 'as quoted')}? "
                    "Select Confirm to place it or Cancel to stop."
                )
            elif agent_run.capability_key == "addresses.add":
                confirmation_text = "Save this delivery address to your account? Select Confirm or Cancel."
            elif agent_run.capability_key == "tickets.create":
                confirmation_text = "Submit this support request? " + str(resolved_execution_input.get("subject", ""))
            elif agent_run.capability_key == "checkout.prepare":
                confirmation_text = (
                    self._build_checkout_confirmation_message(
                        language=self._get_response_language(
                            agent_run
                        ),
                        execution_input=resolved_execution_input,
                    )
                )
            else:
                confirmation_text = self._build_status_message(
                    language=self._get_response_language(
                        agent_run
                    ),
                    status="awaiting_customer_confirmation",
                )

            return await self._save_pending_notice(
                session,
                agent_run_id=agent_run.id,
                response_text=confirmation_text,
                message_type="confirmation_request",
                processing_status=(
                    "awaiting_customer_confirmation"
                ),
                execution_id=execution_id,
            )

        if execution_status == "awaiting_owner_approval":
            if execution_requester_type == "owner":
                return await self._save_pending_notice(
                    session,
                    agent_run_id=agent_run.id,
                    response_text=(
                        self._build_owner_self_confirmation_message(
                            language=self._get_response_language(
                                agent_run
                            ),
                            capability_key=(
                                stable_capability_key
                            ),
                            execution_input=(
                                resolved_execution_input
                            ),
                        )
                    ),
                    message_type="confirmation_request",
                    processing_status="awaiting_owner_approval",
                    execution_id=execution_id,
                )

            return await self._save_pending_notice(
                session,
                agent_run_id=agent_run.id,
                response_text=self._build_status_message(
                    language=self._get_response_language(
                        agent_run
                    ),
                    status="awaiting_owner_approval",
                ),
                message_type="approval_request",
                processing_status="awaiting_owner_approval",
                execution_id=execution_id,
            )

        if execution_status == "executing":
            return await self._mark_awaiting_workflow(
                session,
                agent_run_id=agent_run.id,
                processing_status=(
                    "awaiting_rag_and_tool"
                    if include_rag
                    else "awaiting_tool"
                ),
            )

        if execution_status == "cancelled":
            return await self._save_terminal_response(
                session,
                agent_run_id=agent_run.id,
                response_text=self._build_status_message(
                    language=self._get_response_language(
                        agent_run
                    ),
                    status="cancelled",
                ),
                message_type="text",
                processing_status="completed",
                generated_by="tool_workflow",
                extra_metadata={
                    "capability_execution_id": str(
                        execution_id
                    ),
                    "capability_status": "cancelled",
                },
            )

        if execution_status == "failed":
            (
                failure_text,
                customer_can_correct,
                failure_code,
            ) = self._build_action_failure_message(
                language=self._get_response_language(
                    agent_run
                ),
                capability_key=agent_run.capability_key,
                error_message=execution_error_message,
            )

            if agent_run.capability_key == "checkout.quote":
                failure_text = "Quote nahi mila. Cart aur coupon check karein. Retry Shipping likhein ya Cancel Checkout."
                customer_can_correct = True
            return await self._save_terminal_response(
                session,
                agent_run_id=agent_run.id,
                response_text=failure_text,
                message_type=(
                    "text"
                    if customer_can_correct
                    else "error"
                ),
                processing_status=(
                    "completed"
                    if customer_can_correct
                    else "failed"
                ),
                generated_by=(
                    "tool_input_clarification"
                    if customer_can_correct
                    else "tool_workflow"
                ),
                extra_metadata={
                    "capability_execution_id": str(
                        execution_id
                    ),
                    "capability_status": "failed",
                    "failure_code": failure_code,
                    "customer_can_correct": (
                        customer_can_correct
                    ),
                },
            )

        if execution_status == "succeeded":
            if include_rag:
                (
                    response_text,
                    rag_metadata,
                    generated_by,
                ) = await self._generate_rag_and_tool_reply(
                    session,
                    agent_run=agent_run,
                    tool_output=tool_output,
                )

                extra_metadata = {
                    "capability_execution_id": str(
                        execution_id
                    ),
                    "capability_status": "succeeded",
                    **rag_metadata,
                }

            elif agent_run.capability_key == "addresses.add":
                from sqlalchemy import select
                from app.models.conversation import Conversation
                from app.services.checkout_session import get_checkout
                from app.services.checkout_saved_addresses import prepare_choices, format_choices
                choices = prepare_choices({"addresses": [tool_output.get("address")]})
                response_text = "Address saved. Use Checkout to select a delivery address."
                locked = await session.scalar(select(Conversation).where(
                    Conversation.id == agent_run.conversation_id
                ).with_for_update().execution_options(populate_existing=True))
                if locked is not None:
                    metadata = dict(locked.conversation_metadata or {})
                    state = get_checkout(metadata)
                    if (choices and state and state.get("status") == "awaiting_confirmation"
                            and state.get("address_confirmed") is True
                            and all(str(tool_output["address"].get(k, "")).strip() == str(v).strip()
                                    for k, v in state.get("details", {}).items())):
                        metadata["in_chat_checkout_v1"] = dict(state, status="address_selection",
                            saved_addresses=choices, details={}, address_confirmed=False)
                        locked.conversation_metadata = metadata
                        await session.flush()
                        await session.commit()
                        response_text = "Address saved.\n" + format_choices(choices)
                generated_by = "address_saved_formatter"
                extra_metadata = {"capability_execution_id": str(execution_id), "capability_status": "succeeded"}

            elif agent_run.capability_key == "tickets.create" and (tool_output.get("ticket") or {}).get("ticket_number"):
                ticket = tool_output["ticket"]
                response_text = "Support ticket registered: " + str(ticket["ticket_number"]) + ". Open My Tickets to check updates."
                generated_by = "ticket_created_formatter"
                extra_metadata = {"capability_execution_id": str(execution_id), "capability_status": "succeeded"}

            elif agent_run.capability_key == "addresses.list":
                from sqlalchemy import select
                from app.models.conversation import Conversation
                from app.services.checkout_session import get_checkout
                from app.services.checkout_saved_addresses import (
                    prepare_choices,
                    format_choices,
                )

                locked = await session.scalar(
                    select(Conversation)
                    .where(
                        Conversation.id == agent_run.conversation_id
                    )
                    .with_for_update()
                )

                if locked is None:
                    raise AgentResponseValidationError(
                        "Checkout conversation not found."
                    )

                metadata = dict(
                    locked.conversation_metadata or {}
                )
                state = get_checkout(metadata)

                if (
                    state is not None
                    and state.get("status") == "loading_addresses"
                ):
                    choices = prepare_choices(tool_output)

                    next_state = dict(state)
                    next_state["saved_addresses"] = choices
                    next_state["status"] = "address_selection" if choices else "collecting"

                    metadata["in_chat_checkout_v1"] = next_state
                    locked.conversation_metadata = metadata
                    await session.flush()
                    await session.commit()

                    response_text = format_choices(choices) if choices else "Delivery ke liye apna full name bata dein."
                else:
                    response_text = await self._generate_tool_reply(
                        session,
                        agent_run=agent_run,
                        tool_output=tool_output,
                    )

                generated_by = "saved_address_formatter"
                extra_metadata = {
                    "capability_execution_id": str(execution_id),
                    "capability_status": "succeeded",
                }

            elif agent_run.capability_key == "shipping.methods":
                from sqlalchemy import select
                from app.models.conversation import Conversation
                from app.services.checkout_session import get_checkout

                locked = await session.scalar(
                    select(Conversation)
                    .where(
                        Conversation.id == agent_run.conversation_id
                    )
                    .with_for_update()
                )

                if locked is None:
                    raise AgentResponseValidationError(
                        "Checkout conversation missing."
                    )

                metadata = dict(
                    locked.conversation_metadata or {}
                )
                state = get_checkout(metadata)

                if state and state.get("status") == "address_selected":
                    address_id = state.get("selected_address_id")

                    if str(tool_output.get("address_id")) != str(address_id):
                        raise AgentResponseValidationError(
                            "Shipping address mismatch."
                        )

                    methods = [
                        {
                            "code": str(m["code"]),
                            "name": str(m["name"]),
                            "shipping_fee": str(m["shipping_fee"]),
                        }
                        for m in tool_output.get("methods", [])
                        if isinstance(m, dict)
                        and m.get("cod_available") is True
                        and m.get("code")
                        and m.get("name")
                        and m.get("shipping_fee") is not None
                    ]

                    next_state = dict(state)
                    next_state["shipping_methods"] = methods
                    next_state["status"] = "shipping_options"

                    metadata["in_chat_checkout_v1"] = next_state
                    locked.conversation_metadata = metadata
                    await session.flush()
                    await session.commit()

                    if methods:
                        lines = ["AVAILABLE COD SHIPPING METHODS", ""]
                        for i, m in enumerate(methods, 1):
                            lines.append(
                                f"{i}. {m['name']} — PKR {m['shipping_fee']}"
                            )
                        lines.append("")
                        lines.append(
                            "Shipping number bhejein, jaise 1. Coupon ke liye number ke saath apna code likhein (1 CODE)."
                        )
                        response_text = "\n".join(lines)
                    else:
                        response_text = (
                            "Is address par COD shipping available "
                            "nahi hai. Order place nahi hua."
                        )
                else:
                    response_text = (
                        "Shipping response mila, lekin active "
                        "checkout selection nahi mili."
                    )

                generated_by = "cod_shipping_formatter"
                extra_metadata = {
                    "capability_execution_id": str(execution_id),
                    "capability_status": "succeeded",
                }

            elif agent_run.capability_key == "checkout.quote":
                from sqlalchemy import select
                from decimal import Decimal, InvalidOperation
                from app.models.conversation import Conversation
                from app.services.checkout_session import get_checkout

                locked = await session.scalar(
                    select(Conversation)
                    .where(
                        Conversation.id == agent_run.conversation_id
                    )
                    .with_for_update()
                )

                if locked is None:
                    raise AgentResponseValidationError(
                        "Checkout conversation not found."
                    )

                metadata = dict(
                    locked.conversation_metadata or {}
                )
                state = get_checkout(metadata)

                if (
                    not state
                    or state.get("status") != "shipping_selected"
                ):
                    raise AgentResponseValidationError(
                        "Checkout shipping selection missing."
                    )

                if (
                    str(tool_output.get("address_id"))
                    != str(state.get("selected_address_id"))
                    or str(tool_output.get("shipping_method_code"))
                    != str(state.get("shipping_method_code"))
                    or tool_output.get("payment_method")
                    != "CASH_ON_DELIVERY"
                ):
                    raise AgentResponseValidationError(
                        "COD quote does not match selected checkout."
                    )

                try:
                    subtotal = Decimal(str(tool_output["subtotal"]))
                    shipping = Decimal(str(tool_output["shipping_fee"]))
                    total = Decimal(str(tool_output["total_amount"]))
                    discount = Decimal(str(tool_output.get("discount_amount", "0")))
                    code = str(tool_output.get("coupon_code", ""))
                    if (code != state.get("coupon_code", "") or not discount.is_finite()
                            or discount < 0 or total != max(subtotal + shipping - discount, Decimal(0))):
                        raise ValueError("Coupon or total mismatch")

                    if not all(
                        value.is_finite() and value >= 0
                        for value in (subtotal, shipping, total)
                    ):
                        raise ValueError("Invalid amount")

                except (
                    KeyError,
                    TypeError,
                    ValueError,
                    InvalidOperation,
                ) as exc:
                    raise AgentResponseValidationError(
                        "Invalid Django COD quote."
                    ) from exc

                next_state = dict(state)
                next_state["status"] = "quote_ready"
                next_state["quote"] = {
                    "coupon_code": code, "discount_amount": str(discount),
                    "subtotal": str(subtotal),
                    "shipping_fee": str(shipping),
                    "total_amount": str(total),
                    "payment_method": "CASH_ON_DELIVERY",
                    "address_snapshot": tool_output.get(
                        "address_snapshot"
                    ),
                    "items": tool_output.get("items", []),
                    "cart_id": tool_output.get("cart_id"),
                    "expected_lines": tool_output.get(
                        "expected_lines"
                    ),
                }

                metadata["in_chat_checkout_v1"] = next_state
                locked.conversation_metadata = metadata

                await session.flush()
                await session.commit()

                lines = [
                    "YOUR CASH ON DELIVERY ORDER",
                    "",
                ]

                for item in tool_output.get("items", []):
                    if isinstance(item, dict):
                        lines.append(
                            str(item.get("product_title", "Product"))
                            + " x"
                            + str(item.get("quantity", 1))
                        )

                lines.extend([
                    "",
                    f"Subtotal: PKR {subtotal}",
                    f"Delivery: PKR {shipping}",
                    *([f"Coupon {code}: -PKR {discount}"] if code else []),
                    f"TOTAL COD: PKR {total}",
                    "",
                    "Order abhi place nahi hua. "
                    "Coupon lagane ke liye Coupon CODE likhein, ya Remove Coupon. "
                    "Total check karke Confirm Order likhein aur phir final approval dein. "
                    "Rokne ke liye Cancel Checkout likhein.",
                ])

                response_text = "\n".join(lines)
                generated_by = "cod_quote_formatter"
                extra_metadata = {
                    "capability_execution_id": str(execution_id),
                    "capability_status": "succeeded",
                    "order_placed_by_agent": False,
                }

            elif agent_run.capability_key == "checkout.place":
                from sqlalchemy import select
                from app.models.conversation import Conversation
                from app.services.checkout_session import clear_checkout

                order_number = tool_output.get("order_number")
                order = tool_output.get("order") or {}

                if (
                    not isinstance(order_number, str)
                    or not order_number.strip()
                    or not isinstance(order, dict)
                ):
                    raise AgentResponseValidationError(
                        "Django did not return a valid order number."
                    )

                locked = await session.scalar(
                    select(Conversation)
                    .where(Conversation.id == agent_run.conversation_id)
                    .with_for_update()
                )

                if locked is not None:
                    locked.conversation_metadata = clear_checkout(
                        dict(locked.conversation_metadata or {})
                    )
                    await session.flush()

                status = order.get("status") or "Created"

                response_text = (
                    "ORDER PLACED SUCCESSFULLY!\\n\\n"
                    + "Order ID: " + order_number
                    + "\\nStatus: " + str(status)
                    + "\\nPayment: Cash on Delivery"
                    + "\\n\\nYour order is saved in Zarposh. Open My Orders to track it."
                )

                # Convert escaped line breaks into display line breaks.
                response_text = response_text.replace(
                    chr(92) + "n", chr(10)
                )

                generated_by = "cod_order_confirmation"
                extra_metadata = {
                    "capability_execution_id": str(execution_id),
                    "capability_status": "succeeded",
                    "order_placed_by_agent": True,
                    "order_number": order_number,
                }

            elif agent_run.capability_key == "checkout.prepare":
                response_text = self._build_checkout_response(
                    language=self._get_response_language(agent_run),
                    tool_output=tool_output,
                )
                generated_by = "checkout_formatter"
                extra_metadata = {
                    "capability_execution_id": str(execution_id),
                    "capability_status": "succeeded",
                    "checkout_ready": tool_output.get("checkout_ready") is True,
                    "handoff_type": tool_output.get("handoff_type"),
                    "payment_collected_by_agent": False,
                    "order_placed_by_agent": False,
                }

            elif agent_run.capability_key in {
                "cart.get",
                "cart.remove_item",
                "cart.update_quantity",
                "cart.clear",
            }:
                response_text = (
                    self._build_cart_response(
                        language=self._get_response_language(
                            agent_run
                        ),
                        capability_key=(
                            stable_capability_key
                        ),
                        tool_output=tool_output,
                    )
                )

                generated_by = "cart_formatter"

                extra_metadata = {
                    "capability_execution_id": str(
                        execution_id
                    ),
                    "capability_status": "succeeded",
                    "cart_line_count": (
                        self._count_cart_lines(
                            tool_output
                        )
                    ),
                    "cart_total_quantity": (
                        self._cart_total_quantity(
                            tool_output
                        )
                    ),
                }

            elif agent_run.capability_key == "orders.list":
                resolved_orders_purpose = (
                    orders_list_purpose
                    or "list"
                )

                response_text = (
                    self._build_orders_list_response(
                        language=self._get_response_language(
                            agent_run
                        ),
                        tool_output=tool_output,
                        purpose=resolved_orders_purpose,
                    )
                )

                generated_by = "orders_list_formatter"

                extra_metadata = {
                    "capability_execution_id": str(
                        execution_id
                    ),
                    "capability_status": "succeeded",
                    "order_query_purpose": (
                        resolved_orders_purpose
                    ),
                    "order_result_count": (
                        self._count_orders(
                            tool_output
                        )
                    ),
                }

                if (
                    resolved_orders_purpose
                    == "cancellation"
                ):
                    extra_metadata[
                        "order_candidate_count"
                    ] = (
                        self._count_order_candidates(
                            tool_output
                        )
                    )

            else:
                response_text = await self._generate_tool_reply(
                    session,
                    agent_run=agent_run,
                    tool_output=tool_output,
                )

                generated_by = "tool_result_llm"

                extra_metadata = {
                    "capability_execution_id": str(
                        execution_id
                    ),
                    "capability_status": "succeeded",
                }

            return await self._save_terminal_response(
                session,
                agent_run_id=agent_run.id,
                response_text=response_text,
                message_type="action_result",
                processing_status="completed",
                generated_by=generated_by,
                extra_metadata=extra_metadata,
            )

        raise AgentResponseValidationError(
            "The capability execution returned "
            f"an unsupported status: {execution_status}"
        )


    async def _persist_cart_context(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        tool_output: dict[str, Any],
    ) -> None:
        """Persist a verified cart reference for later cart actions."""

        cart_id = tool_output.get("cart_id")

        if not (
            isinstance(cart_id, str)
            and cart_id.strip()
        ):
            cart = tool_output.get("cart")

            if isinstance(cart, dict):
                cart_id = cart.get("id")

        if not (
            isinstance(cart_id, str)
            and cart_id.strip()
        ):
            return

        await session.rollback()

        conversation = await conversation_service.get(
            session,
            conversation_id,
        )

        metadata = dict(
            conversation.conversation_metadata or {}
        )

        metadata["cart_reference"] = cart_id.strip()

        conversation.conversation_metadata = metadata

        await session.commit()

    async def _persist_order_cancel_context(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        execution_id: UUID,
        tool_output: dict[str, Any],
    ) -> None:
        """
        Persist trusted order candidates returned by the connector.

        This backend-only context is used by later turns such as
        "2 wala", "#1006 wala", or a single-order confirmation.
        """

        orders = tool_output.get("orders")

        if not isinstance(
            orders,
            list,
        ):
            orders = []

        trusted_candidates: list[dict[str, Any]] = []

        for raw_order in orders[:25]:
            if not isinstance(
                raw_order,
                dict,
            ):
                continue

            if (
                raw_order.get("is_cancelled") is True
                or raw_order.get(
                    "potentially_cancellable"
                )
                is not True
            ):
                continue

            order_id = raw_order.get("order_id")
            order_name = raw_order.get("order_name")

            if not (
                isinstance(order_id, str)
                and order_id.strip()
            ):
                continue

            items = raw_order.get("items")

            if not isinstance(
                items,
                list,
            ):
                items = []

            safe_items: list[dict[str, Any]] = []

            for raw_item in items[:20]:
                if not isinstance(
                    raw_item,
                    dict,
                ):
                    continue

                safe_items.append(
                    {
                        "product_title": (
                            raw_item.get(
                                "product_title"
                            )
                        ),
                        "variant_title": (
                            raw_item.get(
                                "variant_title"
                            )
                        ),
                        "sku": raw_item.get("sku"),
                        "quantity": (
                            raw_item.get(
                                "quantity"
                            )
                        ),
                    }
                )

            trusted_candidates.append(
                {
                    "order_id": order_id.strip(),
                    "order_name": (
                        order_name.strip()
                        if isinstance(
                            order_name,
                            str,
                        )
                        and order_name.strip()
                        else None
                    ),
                    "created_at": raw_order.get(
                        "created_at"
                    ),
                    "financial_status": (
                        raw_order.get(
                            "financial_status"
                        )
                    ),
                    "fulfillment_status": (
                        raw_order.get(
                            "fulfillment_status"
                        )
                    ),
                    "total_amount": raw_order.get(
                        "total_amount"
                    ),
                    "currency": raw_order.get(
                        "currency"
                    ),
                    "item_count": raw_order.get(
                        "item_count"
                    ),
                    "items": safe_items,
                }
            )

        await session.rollback()

        conversation = await conversation_service.get(
            session,
            conversation_id,
        )

        metadata = dict(
            conversation.conversation_metadata or {}
        )

        metadata["order_cancel_context"] = {
            "source_execution_id": str(
                execution_id
            ),
            "candidate_count": len(
                trusted_candidates
            ),
            "single_candidate_order_id": (
                trusted_candidates[0]["order_id"]
                if len(trusted_candidates) == 1
                else None
            ),
            "orders": trusted_candidates,
        }

        conversation.conversation_metadata = metadata

        await session.commit()

    async def _clear_order_cancel_context(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
    ) -> None:
        """
        Clear stale cancellation candidates after a non-cancellation read.

        This prevents an earlier cancellation-selection context from
        affecting a later read-only order-status question.
        """

        await session.rollback()

        conversation = await conversation_service.get(
            session,
            conversation_id,
        )

        metadata = dict(
            conversation.conversation_metadata
            or {}
        )

        if (
            "order_cancel_context"
            not in metadata
        ):
            return

        metadata.pop(
            "order_cancel_context",
            None,
        )

        conversation.conversation_metadata = (
            metadata
        )

        await session.commit()

    @staticmethod
    def _resolve_orders_list_purpose(
        *,
        tool_output: dict[str, Any],
        arguments: dict[str, Any],
    ) -> str:
        """Resolve the validated purpose for an orders.list execution."""

        for source in (
            tool_output,
            arguments,
        ):
            raw_purpose = source.get(
                "purpose"
            )

            if not isinstance(
                raw_purpose,
                str,
            ):
                continue

            purpose = (
                raw_purpose.strip()
                .casefold()
            )

            if purpose in {
                "list",
                "status",
                "cancellation",
            }:
                return purpose

        return "list"

    @staticmethod
    def _count_orders(
        tool_output: dict[str, Any],
    ) -> int:
        """Count valid order rows returned by the connector."""

        orders = tool_output.get(
            "orders"
        )

        if not isinstance(
            orders,
            list,
        ):
            return 0

        return sum(
            1
            for order in orders
            if isinstance(
                order,
                dict,
            )
        )

    @staticmethod
    def _count_order_candidates(
        tool_output: dict[str, Any],
    ) -> int:
        """Count currently usable order-cancellation candidates."""

        orders = tool_output.get("orders")

        if not isinstance(
            orders,
            list,
        ):
            return 0

        return sum(
            1
            for order in orders
            if (
                isinstance(order, dict)
                and order.get("is_cancelled") is not True
                and order.get(
                    "potentially_cancellable"
                )
                is True
                and isinstance(
                    order.get("order_id"),
                    str,
                )
                and bool(
                    order.get(
                        "order_id"
                    ).strip()
                )
            )
        )

    @classmethod
    def _build_orders_list_response(
        cls,
        *,
        language: str,
        tool_output: dict[str, Any],
        purpose: str,
    ) -> str:
        """
        Build a deterministic customer-facing orders.list response.

        Order details come directly from connector output so the model
        cannot invent order numbers, totals, products, or live status.
        """

        if purpose == "status":
            return cls._build_orders_status_response(
                language=language,
                tool_output=tool_output,
            )

        if purpose == "list":
            return cls._build_orders_overview_response(
                language=language,
                tool_output=tool_output,
            )

        orders = tool_output.get("orders")

        if not isinstance(
            orders,
            list,
        ):
            orders = []

        candidates = [
            order
            for order in orders
            if (
                isinstance(order, dict)
                and order.get("is_cancelled") is not True
                and order.get(
                    "potentially_cancellable"
                )
                is True
            )
        ]

        if not candidates:
            if language in {
                "ur-Latn",
                "mixed",
            }:
                return (
                    "Aapka koi active order nahi mila jo "
                    "abhi cancellation ke liye select kiya ja sake."
                )

            if language == "ur":
                return (
                    "آپ کا کوئی فعال آرڈر نہیں ملا جسے اس وقت "
                    "منسوخی کے لیے منتخب کیا جا سکے۔"
                )

            return (
                "I could not find an active order that can "
                "currently be selected for cancellation."
            )

        if len(candidates) == 1:
            order = candidates[0]

            details = cls._build_order_detail_lines(
                order=order,
            )

            if language in {
                "ur-Latn",
                "mixed",
            }:
                return (
                    "Aapka ye active order mila hai:\n\n"
                    + "\n".join(details)
                    + "\n\nKya aap ye order cancel "
                    "karna chahte hain?"
                )

            if language == "ur":
                return (
                    "آپ کا یہ فعال آرڈر ملا ہے:\n\n"
                    + "\n".join(details)
                    + "\n\nکیا آپ یہ آرڈر منسوخ کرنا چاہتے ہیں؟"
                )

            return (
                "I found this active order:\n\n"
                + "\n".join(details)
                + "\n\nWould you like me to cancel this order?"
            )

        blocks: list[str] = []

        for index, order in enumerate(
            candidates[:10],
            start=1,
        ):
            order_name = cls._display_order_name(
                order
            )

            item_summary = (
                cls._build_compact_item_summary(
                    order
                )
            )

            money = cls._format_order_money(
                amount=order.get(
                    "total_amount"
                ),
                currency=order.get(
                    "currency"
                ),
            )

            fulfillment = (
                cls._display_status(
                    order.get(
                        "fulfillment_status"
                    )
                )
            )

            block_lines = [
                f"{index}. {order_name}",
                f"   Items: {item_summary}",
            ]

            if money:
                block_lines.append(
                    f"   Total: {money}"
                )

            if fulfillment:
                block_lines.append(
                    f"   Status: {fulfillment}"
                )

            blocks.append(
                "\n".join(
                    block_lines
                )
            )

        if language in {
            "ur-Latn",
            "mixed",
        }:
            return (
                f"Aapke {len(candidates)} active orders mile hain:\n\n"
                + "\n\n".join(blocks)
                + "\n\nIn mein se konsa order cancel "
                "karna hai? Aap `2 wala` ya order number "
                "bata sakte hain."
            )

        if language == "ur":
            return (
                f"آپ کے {len(candidates)} فعال آرڈرز ملے ہیں:\n\n"
                + "\n\n".join(blocks)
                + "\n\nان میں سے کون سا آرڈر منسوخ کرنا ہے؟ "
                "آپ نمبر یا آرڈر نمبر بتا سکتے ہیں۔"
            )

        return (
            f"I found {len(candidates)} active orders:\n\n"
            + "\n\n".join(blocks)
            + "\n\nWhich order would you like to cancel? "
            "You can reply with something like `2` or the "
            "order number."
        )

    @classmethod
    def _build_orders_status_response(
        cls,
        *,
        language: str,
        tool_output: dict[str, Any],
    ) -> str:
        """Build a deterministic live order-status response."""

        raw_orders = tool_output.get(
            "orders"
        )

        if not isinstance(
            raw_orders,
            list,
        ):
            raw_orders = []

        orders = [
            order
            for order in raw_orders
            if isinstance(
                order,
                dict,
            )
        ]

        exact_match = (
            tool_output.get(
                "exact_match"
            )
            is True
        )

        if not orders:
            if language in {
                "ur-Latn",
                "mixed",
            }:
                return (
                    "Aapka koi active order nahi mila. "
                    "Agar kisi specific order ka status chahiye "
                    "to order number, jaise #1004, bata dein."
                )

            if language == "ur":
                return (
                    "آپ کا کوئی فعال آرڈر نہیں ملا۔ "
                    "اگر کسی مخصوص آرڈر کا اسٹیٹس چاہیے تو "
                    "آرڈر نمبر، مثلاً #1004، بتائیں۔"
                )

            return (
                "I could not find an active order. "
                "If you want the status of a specific order, "
                "send its order number, for example #1004."
            )

        if len(orders) == 1:
            order = orders[0]

            details = (
                cls._build_order_detail_lines(
                    order=order,
                )
            )

            overall_status = (
                cls._derive_order_status(
                    order
                )
            )

            details.insert(
                1,
                f"Order Status: {overall_status}",
            )

            if language in {
                "ur-Latn",
                "mixed",
            }:
                intro = (
                    "Ye aapke order ka current status hai:"
                    if exact_match
                    else "Aapka current active order ye hai:"
                )

                return (
                    intro
                    + "\n\n"
                    + "\n".join(
                        details
                    )
                )

            if language == "ur":
                intro = (
                    "یہ آپ کے آرڈر کی موجودہ صورتحال ہے:"
                    if exact_match
                    else "آپ کا موجودہ فعال آرڈر یہ ہے:"
                )

                return (
                    intro
                    + "\n\n"
                    + "\n".join(
                        details
                    )
                )

            intro = (
                "Here is the current status of your order:"
                if exact_match
                else "Here is your current active order:"
            )

            return (
                intro
                + "\n\n"
                + "\n".join(
                    details
                )
            )

        blocks: list[str] = []

        for index, order in enumerate(
            orders[:10],
            start=1,
        ):
            block_lines = [
                (
                    f"{index}. "
                    f"{cls._display_order_name(order)}"
                ),
                (
                    "   Order Status: "
                    + cls._derive_order_status(
                        order
                    )
                ),
                (
                    "   Items: "
                    + cls._build_compact_item_summary(
                        order
                    )
                ),
            ]

            financial_status = (
                cls._display_status(
                    order.get(
                        "financial_status"
                    )
                )
            )

            if financial_status:
                block_lines.append(
                    "   Payment: "
                    + financial_status
                )

            fulfillment_status = (
                cls._display_status(
                    order.get(
                        "fulfillment_status"
                    )
                )
            )

            if fulfillment_status:
                block_lines.append(
                    "   Fulfillment: "
                    + fulfillment_status
                )

            blocks.append(
                "\n".join(
                    block_lines
                )
            )

        if language in {
            "ur-Latn",
            "mixed",
        }:
            return (
                f"Aapke {len(orders)} recent active orders "
                "ka current status ye hai:\n\n"
                + "\n\n".join(
                    blocks
                )
                + "\n\nKisi specific order ki full detail "
                "chahiye ho to uska order number bata dein."
            )

        if language == "ur":
            return (
                f"آپ کے {len(orders)} حالیہ فعال آرڈرز کی "
                "موجودہ صورتحال یہ ہے:\n\n"
                + "\n\n".join(
                    blocks
                )
                + "\n\nکسی مخصوص آرڈر کی مکمل تفصیل چاہیے "
                "تو اس کا آرڈر نمبر بتائیں۔"
            )

        return (
            f"Here is the current status of your "
            f"{len(orders)} recent active orders:\n\n"
            + "\n\n".join(
                blocks
            )
            + "\n\nSend an order number if you want "
            "the full details for one order."
        )

    @classmethod
    def _build_orders_overview_response(
        cls,
        *,
        language: str,
        tool_output: dict[str, Any],
    ) -> str:
        """Build a deterministic recent-orders overview."""

        raw_orders = tool_output.get(
            "orders"
        )

        if not isinstance(
            raw_orders,
            list,
        ):
            raw_orders = []

        orders = [
            order
            for order in raw_orders
            if isinstance(
                order,
                dict,
            )
        ]

        if not orders:
            if language in {
                "ur-Latn",
                "mixed",
            }:
                return (
                    "Aapka koi recent active order nahi mila."
                )

            if language == "ur":
                return (
                    "آپ کا کوئی حالیہ فعال آرڈر نہیں ملا۔"
                )

            return (
                "I could not find any recent active orders."
            )

        if len(orders) == 1:
            order = orders[0]

            details = (
                cls._build_order_detail_lines(
                    order=order,
                )
            )

            details.insert(
                1,
                (
                    "Order Status: "
                    + cls._derive_order_status(
                        order
                    )
                ),
            )

            if language in {
                "ur-Latn",
                "mixed",
            }:
                return (
                    "Aapka recent order ye hai:\n\n"
                    + "\n".join(
                        details
                    )
                )

            if language == "ur":
                return (
                    "آپ کا حالیہ آرڈر یہ ہے:\n\n"
                    + "\n".join(
                        details
                    )
                )

            return (
                "Here is your recent order:\n\n"
                + "\n".join(
                    details
                )
            )

        blocks: list[str] = []

        for index, order in enumerate(
            orders[:10],
            start=1,
        ):
            block_lines = [
                (
                    f"{index}. "
                    f"{cls._display_order_name(order)}"
                ),
                (
                    "   Items: "
                    + cls._build_compact_item_summary(
                        order
                    )
                ),
                (
                    "   Order Status: "
                    + cls._derive_order_status(
                        order
                    )
                ),
            ]

            money = cls._format_order_money(
                amount=order.get(
                    "total_amount"
                ),
                currency=order.get(
                    "currency"
                ),
            )

            if money:
                block_lines.append(
                    "   Total: "
                    + money
                )

            blocks.append(
                "\n".join(
                    block_lines
                )
            )

        if language in {
            "ur-Latn",
            "mixed",
        }:
            return (
                f"Aapke {len(orders)} recent active orders "
                "mile hain:\n\n"
                + "\n\n".join(
                    blocks
                )
                + "\n\nKisi order ki detail ya status chahiye "
                "ho to uska order number bata dein."
            )

        if language == "ur":
            return (
                f"آپ کے {len(orders)} حالیہ فعال آرڈرز ملے ہیں:\n\n"
                + "\n\n".join(
                    blocks
                )
                + "\n\nکسی آرڈر کی تفصیل یا اسٹیٹس چاہیے "
                "تو اس کا آرڈر نمبر بتائیں۔"
            )

        return (
            f"I found {len(orders)} recent active orders:\n\n"
            + "\n\n".join(
                blocks
            )
            + "\n\nSend an order number if you want "
            "its details or current status."
        )

    @classmethod
    def _derive_order_status(
        cls,
        order: dict[str, Any],
    ) -> str:
        """
        Derive a conservative customer-facing order state.

        Fulfilled is not treated as delivered because Shopify
        fulfillment alone does not prove final delivery.
        """

        if (
            order.get(
                "is_cancelled"
            )
            is True
            or order.get(
                "cancelled_at"
            )
            is not None
        ):
            return "Cancelled"

        fulfillment_status = (
            cls._display_status(
                order.get(
                    "fulfillment_status"
                )
            )
        )

        normalized_fulfillment = (
            fulfillment_status.casefold()
            if fulfillment_status
            else ""
        )

        if (
            normalized_fulfillment
            == "fulfilled"
        ):
            return "Fulfilled"

        if (
            "partially fulfilled"
            in normalized_fulfillment
        ):
            return "Partially Fulfilled"

        if (
            order.get(
                "closed"
            )
            is True
        ):
            return "Closed"

        if (
            normalized_fulfillment
            == "unfulfilled"
        ):
            return "In Process"

        if (
            order.get(
                "confirmed"
            )
            is True
        ):
            return "In Process"

        return "Open"

    @staticmethod
    def _cart_payload(
        tool_output: dict[str, Any],
    ) -> dict[str, Any]:
        """Return normalized cart data from a connector result."""

        cart = tool_output.get(
            "cart"
        )

        if isinstance(cart, dict):
            return cart

        return tool_output

    @classmethod
    def _count_cart_lines(
        cls,
        tool_output: dict[str, Any],
    ) -> int:
        """Return the number of normalized cart lines."""

        cart = cls._cart_payload(
            tool_output
        )

        lines = cart.get(
            "lines"
        )

        if not isinstance(lines, list):
            return 0

        return len(
            [
                line
                for line in lines
                if isinstance(line, dict)
            ]
        )

    @classmethod
    def _cart_total_quantity(
        cls,
        tool_output: dict[str, Any],
    ) -> int:
        """Return normalized total cart quantity."""

        cart = cls._cart_payload(
            tool_output
        )

        value = cart.get(
            "total_quantity"
        )

        if (
            isinstance(value, int)
            and not isinstance(value, bool)
            and value >= 0
        ):
            return value

        lines = cart.get(
            "lines"
        )

        if not isinstance(lines, list):
            return 0

        total = 0

        for line in lines:
            if not isinstance(line, dict):
                continue

            quantity = line.get(
                "quantity"
            )

            if (
                isinstance(quantity, int)
                and not isinstance(
                    quantity,
                    bool,
                )
                and quantity > 0
            ):
                total += quantity

        return total

    @staticmethod
    def _format_cart_money(
        *,
        amount: Any,
        currency: Any,
    ) -> str | None:
        """Format connector-provided cart money."""

        if amount is None:
            return None

        text = str(
            amount
        ).strip()

        if not text:
            return None

        try:
            text = (
                f"{float(text):,.2f}"
            )

        except (
            TypeError,
            ValueError,
        ):
            pass

        currency_text = (
            str(currency).strip().upper()
            if currency is not None
            else ""
        )

        if currency_text:
            return (
                f"{currency_text} {text}"
            )

        return text

    @classmethod
    def _build_cart_response(
        cls,
        *,
        language: str,
        capability_key: str,
        tool_output: dict[str, Any],
    ) -> str:
        """Build a deterministic customer-facing cart result."""

        cart = cls._cart_payload(
            tool_output
        )

        lines = cart.get(
            "lines"
        )

        if not isinstance(lines, list):
            lines = []

        total_quantity = (
            cls._cart_total_quantity(
                tool_output
            )
        )

        if capability_key == "cart.clear":
            prefix_map = {
                "en": "Your cart has been cleared.",
                "ur-Latn": "Aapka cart clear ho gaya hai.",
                "ur": "آپ کی کارٹ خالی کر دی گئی ہے۔",
                "mixed": "Aapka cart successfully clear ho gaya hai.",
            }

        elif capability_key == "cart.remove_item":
            prefix_map = {
                "en": "The item was removed from your cart.",
                "ur-Latn": "Item aapke cart se remove ho gaya hai.",
                "ur": "آئٹم آپ کی کارٹ سے ہٹا دیا گیا ہے۔",
                "mixed": "Item aapke cart se successfully remove ho gaya hai.",
            }

        elif capability_key == "cart.update_quantity":
            prefix_map = {
                "en": "The cart quantity was updated.",
                "ur-Latn": "Cart item ki quantity update ho gayi hai.",
                "ur": "کارٹ آئٹم کی مقدار اپ ڈیٹ ہو گئی ہے۔",
                "mixed": "Cart item ki quantity successfully update ho gayi hai.",
            }

        else:
            prefix_map = {
                "en": "Here is your current cart:",
                "ur-Latn": "Ye aapka current cart hai:",
                "ur": "یہ آپ کی موجودہ کارٹ ہے:",
                "mixed": "Ye aapka current cart summary hai:",
            }

        prefix = prefix_map.get(
            language,
            prefix_map["en"],
        )

        if not lines:
            empty_map = {
                "en": "Your cart is empty.",
                "ur-Latn": "Aapka cart empty hai.",
                "ur": "آپ کی کارٹ خالی ہے۔",
                "mixed": "Aapka cart currently empty hai.",
            }

            if capability_key == "cart.clear":
                return prefix

            return (
                prefix
                + "\n\n"
                + empty_map.get(
                    language,
                    empty_map["en"],
                )
            )

        detail_lines: list[str] = [
            prefix,
            "",
            "Items:",
        ]

        for index, line in enumerate(
            lines[:25],
            start=1,
        ):
            if not isinstance(line, dict):
                continue

            product_title = line.get(
                "product_title"
            )

            label = (
                product_title.strip()
                if (
                    isinstance(
                        product_title,
                        str,
                    )
                    and product_title.strip()
                )
                else "Item"
            )

            variant_title = line.get(
                "variant_title"
            )

            if (
                isinstance(
                    variant_title,
                    str,
                )
                and variant_title.strip()
            ):
                label += (
                    f" — {variant_title.strip()}"
                )

            quantity = line.get(
                "quantity"
            )

            if (
                isinstance(quantity, int)
                and not isinstance(
                    quantity,
                    bool,
                )
            ):
                label += (
                    f" × {quantity}"
                )

            line_money = cls._format_cart_money(
                amount=line.get(
                    "line_total"
                ),
                currency=line.get(
                    "currency"
                )
                or cart.get(
                    "currency"
                ),
            )

            if line_money:
                label += (
                    f" — {line_money}"
                )

            detail_lines.append(
                f"{index}. {label}"
            )

        detail_lines.append(
            f"Total Quantity: {total_quantity}"
        )

        total_money = cls._format_cart_money(
            amount=cart.get(
                "total_amount"
            ),
            currency=cart.get(
                "currency"
            ),
        )

        if total_money:
            detail_lines.append(
                f"Total: {total_money}"
            )

        return "\n".join(
            detail_lines
        )

    @classmethod
    def _build_cart_clear_confirmation_message(
        cls,
        *,
        language: str,
        execution_input: dict[str, Any],
    ) -> str:
        """Build a confirmation notice from a trusted cart snapshot."""

        items = execution_input.get(
            "resolved_items"
        )

        if not isinstance(items, list):
            items = []

        detail_lines: list[str] = []

        for item in items[:25]:
            if not isinstance(item, dict):
                continue

            title = item.get(
                "product_title"
            )

            label = (
                title.strip()
                if (
                    isinstance(title, str)
                    and title.strip()
                )
                else "Item"
            )

            variant = item.get(
                "variant_title"
            )

            if (
                isinstance(variant, str)
                and variant.strip()
            ):
                label += (
                    f" — {variant.strip()}"
                )

            quantity = item.get(
                "quantity"
            )

            if (
                isinstance(quantity, int)
                and not isinstance(
                    quantity,
                    bool,
                )
            ):
                label += (
                    f" × {quantity}"
                )

            detail_lines.append(
                f"• {label}"
            )

        if not detail_lines:
            detail_lines.append(
                "• Cart currently has no removable items"
            )

        if language in {
            "ur-Latn",
            "mixed",
        }:
            return (
                "Aap poora cart clear karne wale hain:\n\n"
                + "\n".join(detail_lines)
                + "\n\nKya cart clear karna confirm hai?"
            )

        if language == "ur":
            return (
                "آپ پوری کارٹ خالی کرنے والے ہیں:\n\n"
                + "\n".join(detail_lines)
                + "\n\nکیا کارٹ خالی کرنے کی تصدیق ہے؟"
            )

        return (
            "You are about to clear the entire cart:\n\n"
            + "\n".join(detail_lines)
            + "\n\nDo you confirm clearing the cart?"
        )

    @classmethod
    def _build_checkout_confirmation_message(
        cls,
        *,
        language: str,
        execution_input: dict[str, Any],
    ) -> str:
        """Build checkout confirmation from a trusted cart snapshot."""

        items = execution_input.get("resolved_items")
        if not isinstance(items, list):
            items = []

        detail_lines: list[str] = []
        for item in items[:25]:
            if not isinstance(item, dict):
                continue
            title = item.get("product_title")
            label = (
                title.strip()
                if isinstance(title, str) and title.strip()
                else "Item"
            )
            variant = item.get("variant_title")
            if isinstance(variant, str) and variant.strip():
                label += f" — {variant.strip()}"
            quantity = item.get("quantity")
            if isinstance(quantity, int) and not isinstance(quantity, bool):
                label += f" × {quantity}"
            detail_lines.append(f"• {label}")

        total_money = cls._format_cart_money(
            amount=execution_input.get("resolved_total_amount"),
            currency=execution_input.get("resolved_currency"),
        )
        if total_money:
            detail_lines.append(f"Total: {total_money}")

        details = "\n".join(detail_lines)

        if language in {"ur-Latn", "mixed"}:
            return (
                "Aap checkout par jane wale hain. Current cart summary:\n\n"
                + details
                + "\n\nConfirm karne par main aapko secure store checkout "
                "link dunga. Payment checkout page par store/payment "
                "provider handle karega. Kya proceed karna confirm hai?"
            )
        if language == "ur":
            return (
                "آپ چیک آؤٹ پر جانے والے ہیں۔ موجودہ کارٹ:\n\n"
                + details
                + "\n\nتصدیق کے بعد آپ کو محفوظ اسٹور چیک آؤٹ لنک دیا "
                "جائے گا۔ ادائیگی چیک آؤٹ صفحے پر ہوگی۔ کیا آگے بڑھنے "
                "کی تصدیق ہے؟"
            )
        return (
            "You are about to proceed to checkout. Current cart:\n\n"
            + details
            + "\n\nAfter confirmation, I will provide the secure store "
            "checkout link. Payment is completed on the store/payment-provider "
            "checkout page. Do you confirm proceeding?"
        )

    @classmethod
    def _build_checkout_response(
        cls,
        *,
        language: str,
        tool_output: dict[str, Any],
    ) -> str:
        """Build a deterministic hosted-checkout handoff response."""

        cart = cls._cart_payload(tool_output)
        checkout_url = tool_output.get("checkout_url")
        if not isinstance(checkout_url, str) or not checkout_url.strip():
            checkout_url = cart.get("checkout_url")

        if not isinstance(checkout_url, str) or not checkout_url.strip():
            if language in {"ur-Latn", "mixed"}:
                return (
                    "Checkout prepare ho gaya, lekin secure checkout link "
                    "return nahi hua. Please dobara try karein."
                )
            if language == "ur":
                return (
                    "چیک آؤٹ تیار ہو گیا، لیکن محفوظ چیک آؤٹ لنک واپس "
                    "نہیں ملا۔ دوبارہ کوشش کریں۔"
                )
            return (
                "Checkout was prepared, but the secure checkout link was "
                "not returned. Please try again."
            )

        checkout_url = checkout_url.strip()
        if language in {"ur-Latn", "mixed"}:
            return (
                "Checkout ready hai. Payment aur final order completion "
                "secure store checkout page par hogi:\n\n" + checkout_url
            )
        if language == "ur":
            return (
                "چیک آؤٹ تیار ہے۔ ادائیگی اور حتمی آرڈر محفوظ اسٹور "
                "چیک آؤٹ صفحے پر مکمل ہوگا:\n\n" + checkout_url
            )
        return (
            "Checkout is ready. Payment and final order completion happen "
            "on the secure store checkout page:\n\n" + checkout_url
        )

    @staticmethod
    def _build_no_active_cart_message(
        *,
        language: str,
    ) -> str:
        """Return a friendly message when no trusted cart exists."""

        messages = {
            "en": (
                "There is no active cart in this conversation yet. "
                "Add a product first and I can manage that cart."
            ),
            "ur-Latn": (
                "Is conversation mein abhi active cart nahi hai. "
                "Pehle koi product cart mein add karein, phir main "
                "cart manage kar sakta hoon."
            ),
            "ur": (
                "اس گفتگو میں ابھی کوئی فعال کارٹ موجود نہیں ہے۔ "
                "پہلے کوئی پروڈکٹ کارٹ میں شامل کریں، پھر میں کارٹ "
                "منیج کر سکتا ہوں۔"
            ),
            "mixed": (
                "Is conversation mein abhi active cart nahi hai. "
                "Pehle product add karein, phir main cart manage "
                "kar sakta hoon."
            ),
        }

        return messages.get(
            language,
            messages["en"],
        )


    @classmethod
    def _build_order_cancel_confirmation_message(
        cls,
        *,
        language: str,
        execution_input: dict[str, Any],
    ) -> str:
        """
        Build the final confirmation notice for one resolved order.

        The execution input already contains connector-resolved,
        ownership-verified order details.
        """

        order = {
            "order_name": execution_input.get(
                "resolved_order_name"
            )
            or execution_input.get(
                "order_reference"
            ),
            "created_at": execution_input.get(
                "resolved_created_at"
            ),
            "financial_status": execution_input.get(
                "resolved_financial_status"
            ),
            "fulfillment_status": execution_input.get(
                "resolved_fulfillment_status"
            ),
            "total_amount": execution_input.get(
                "resolved_total_amount"
            ),
            "currency": execution_input.get(
                "resolved_currency"
            ),
            "items": execution_input.get(
                "resolved_items"
            ),
        }

        details = cls._build_order_detail_lines(
            order=order,
        )

        if language in {
            "ur-Latn",
            "mixed",
        }:
            return (
                "Aap is order ko cancel karne wale hain:\n\n"
                + "\n".join(details)
                + "\n\nKya cancellation confirm hai?"
            )

        if language == "ur":
            return (
                "آپ یہ آرڈر منسوخ کرنے والے ہیں:\n\n"
                + "\n".join(details)
                + "\n\nکیا منسوخی کی تصدیق ہے؟"
            )

        return (
            "You are about to cancel this order:\n\n"
            + "\n".join(details)
            + "\n\nDo you confirm the cancellation?"
        )

    @classmethod
    def _build_order_detail_lines(
        cls,
        *,
        order: dict[str, Any],
    ) -> list[str]:
        """Build exact human-readable lines for one order."""

        lines = [
            cls._display_order_name(
                order
            )
        ]

        created_at = order.get(
            "created_at"
        )

        if isinstance(
            created_at,
            str,
        ) and created_at.strip():
            lines.append(
                "Order Date: "
                + cls._format_order_date(
                    created_at
                )
            )

        items = order.get("items")

        if isinstance(
            items,
            list,
        ) and items:
            lines.append("Items:")

            for item in items[:10]:
                if not isinstance(
                    item,
                    dict,
                ):
                    continue

                product_title = item.get(
                    "product_title"
                )

                if not (
                    isinstance(
                        product_title,
                        str,
                    )
                    and product_title.strip()
                ):
                    product_title = "Item"

                variant_title = item.get(
                    "variant_title"
                )

                quantity = item.get(
                    "quantity"
                )

                item_text = (
                    f"• {product_title.strip()}"
                )

                if (
                    isinstance(
                        variant_title,
                        str,
                    )
                    and variant_title.strip()
                ):
                    item_text += (
                        f" — {variant_title.strip()}"
                    )

                if (
                    isinstance(
                        quantity,
                        int,
                    )
                    and not isinstance(
                        quantity,
                        bool,
                    )
                ):
                    item_text += (
                        f" × {quantity}"
                    )

                lines.append(
                    item_text
                )

        money = cls._format_order_money(
            amount=order.get(
                "total_amount"
            ),
            currency=order.get(
                "currency"
            ),
        )

        if money:
            lines.append(
                f"Total: {money}"
            )

        financial_status = (
            cls._display_status(
                order.get(
                    "financial_status"
                )
            )
        )

        if financial_status:
            lines.append(
                f"Payment: {financial_status}"
            )

        fulfillment_status = (
            cls._display_status(
                order.get(
                    "fulfillment_status"
                )
            )
        )

        if fulfillment_status:
            lines.append(
                f"Fulfillment: {fulfillment_status}"
            )

        return lines

    @staticmethod
    def _display_order_name(
        order: dict[str, Any],
    ) -> str:
        """Return a safe customer-facing order name."""

        order_name = order.get(
            "order_name"
        )

        if (
            isinstance(
                order_name,
                str,
            )
            and order_name.strip()
        ):
            normalized_name = (
                order_name.strip()
            )

            if normalized_name.startswith(
                "#"
            ):
                return (
                    f"Order {normalized_name}"
                )

            return (
                f"Order #{normalized_name}"
            )

        return "Order"

    @staticmethod
    def _build_compact_item_summary(
        order: dict[str, Any],
    ) -> str:
        """Build a short product summary for a multi-order list."""

        items = order.get("items")

        if not isinstance(
            items,
            list,
        ):
            return "Order items"

        names: list[str] = []

        for item in items[:3]:
            if not isinstance(
                item,
                dict,
            ):
                continue

            product_title = item.get(
                "product_title"
            )

            if not (
                isinstance(
                    product_title,
                    str,
                )
                and product_title.strip()
            ):
                continue

            quantity = item.get(
                "quantity"
            )

            label = product_title.strip()

            if (
                isinstance(
                    quantity,
                    int,
                )
                and not isinstance(
                    quantity,
                    bool,
                )
                and quantity > 1
            ):
                label += (
                    f" × {quantity}"
                )

            names.append(label)

        if not names:
            return "Order items"

        total_items = len(
            [
                item
                for item in items
                if isinstance(
                    item,
                    dict,
                )
            ]
        )

        summary = ", ".join(names)

        if total_items > len(names):
            summary += (
                f" + {total_items - len(names)} more"
            )

        return summary

    @staticmethod
    def _format_order_money(
        *,
        amount: Any,
        currency: Any,
    ) -> str | None:
        """Format a connector-provided order total."""

        if amount is None:
            return None

        amount_text = str(
            amount
        ).strip()

        if not amount_text:
            return None

        currency_text = (
            str(currency).strip().upper()
            if currency is not None
            else ""
        )

        try:
            numeric_amount = float(
                amount_text
            )

            amount_text = (
                f"{numeric_amount:,.2f}"
            )

        except (
            TypeError,
            ValueError,
        ):
            pass

        if currency_text:
            return (
                f"{currency_text} {amount_text}"
            )

        return amount_text

    @staticmethod
    def _display_status(
        value: Any,
    ) -> str | None:
        """Convert API enum-like status into readable text."""

        if not (
            isinstance(
                value,
                str,
            )
            and value.strip()
        ):
            return None

        return (
            value.strip()
            .replace("_", " ")
            .title()
        )

    @staticmethod
    def _format_order_date(
        value: str,
    ) -> str:
        """Format ISO-style order dates without changing timezone."""

        normalized = value.strip()

        if "T" in normalized:
            return normalized.split(
                "T",
                1,
            )[0]

        return normalized


    async def _generate_general_reply(
        self,
        session: AsyncSession,
        *,
        agent_run: AgentRun,
    ) -> str:
        """Generate a general reply using conversation history."""

        source_message = (
            await conversation_message_repository.get_by_id(
                session,
                agent_run.source_message_id,
            )
        )

        if source_message is None:
            raise AgentResponseValidationError(
                "The source message was not found."
            )

        history = await self._load_conversation_history(
            session,
            agent_run=agent_run,
        )

        return await generate_general_response(
            latest_message=source_message.content,
            history=history,
            response_language=self._get_response_language(
                agent_run
            ),
        )

    async def _generate_tool_reply(
        self,
        session: AsyncSession,
        *,
        agent_run: AgentRun,
        tool_output: dict[str, Any],
    ) -> str:
        """Generate a customer-facing reply from tool output."""

        source_message = (
            await conversation_message_repository.get_by_id(
                session,
                agent_run.source_message_id,
            )
        )

        if source_message is None:
            raise AgentResponseValidationError(
                "The source message was not found."
            )

        history = await self._load_conversation_history(
            session,
            agent_run=agent_run,
        )

        try:
            return await generate_tool_response(
                latest_message=source_message.content,
                history=history,
                response_language=self._get_response_language(
                    agent_run
                ),
                capability_key=(
                    agent_run.capability_key or "unknown"
                ),
                tool_output=tool_output,
            )

        except AgentResponseGenerationError:
            logger.exception(
                "Tool-result response generation failed "
                "for agent run %s. Using fallback response.",
                agent_run.id,
            )

            return self._build_tool_success_fallback(
                language=self._get_response_language(
                    agent_run
                ),
                tool_output=tool_output,
            )

    async def _generate_rag_and_tool_reply(
        self,
        session: AsyncSession,
        *,
        agent_run: AgentRun,
        tool_output: dict[str, Any],
    ) -> tuple[str, dict[str, Any], str]:
        """Generate one response from a tool result and RAG context."""

        source_message = (
            await conversation_message_repository.get_by_id(
                session,
                agent_run.source_message_id,
            )
        )

        if source_message is None:
            raise AgentResponseValidationError(
                "The source message was not found."
            )

        history = await self._load_conversation_history(
            session,
            agent_run=agent_run,
        )

        query = self._resolve_rag_query(
            agent_run=agent_run,
            source_message_content=source_message.content,
        )

        result = await run_rag_and_tool_pipeline(
            session,
            organization_id=agent_run.organization_id,
            connected_system_id=agent_run.connected_system_id,
            query=query,
            latest_message=source_message.content,
            history=history,
            response_language=self._get_response_language(
                agent_run
            ),
            capability_key=(
                agent_run.capability_key or "unknown"
            ),
            tool_output=tool_output,
        )

        rag_metadata = self._build_rag_metadata(
            result
        )

        agent_run = await self._record_rag_state(
            session,
            agent_run_id=agent_run.id,
            rag_metadata=rag_metadata,
        )

        if result.answer is not None:
            return (
                result.answer,
                rag_metadata,
                "rag_tool_result_llm",
            )

        tool_response = (
            await self._build_tool_response_for_rag_fallback(
                session,
                agent_run=agent_run,
                tool_output=tool_output,
            )
        )

        no_context_message = (
            self._build_no_context_message(
                language=(
                    self._get_response_language(
                        agent_run
                    )
                )
            )
        )

        return (
            (
                tool_response.strip()
                + "\n\n"
                + no_context_message.strip()
            ),
            rag_metadata,
            "tool_result_with_rag_no_context",
        )

    async def _build_tool_response_for_rag_fallback(
        self,
        session: AsyncSession,
        *,
        agent_run: AgentRun,
        tool_output: dict[str, Any],
    ) -> str:
        """
        Preserve a correct live-tool result when combined RAG finds no context.

        Known commerce reads/actions use deterministic formatters so a failed
        knowledge lookup cannot cause the live result to be lost or invented.
        """

        capability_key = (
            agent_run.capability_key
            or ""
        )

        language = (
            self._get_response_language(
                agent_run
            )
        )

        if capability_key == "checkout.prepare":
            return self._build_checkout_response(
                language=language,
                tool_output=tool_output,
            )

        if capability_key in {
            "cart.get",
            "cart.remove_item",
            "cart.update_quantity",
            "cart.clear",
        }:
            return self._build_cart_response(
                language=language,
                capability_key=capability_key,
                tool_output=tool_output,
            )

        if capability_key == "orders.list":
            purpose = (
                self._resolve_orders_list_purpose(
                    tool_output=tool_output,
                    arguments=dict(
                        agent_run.arguments
                        or {}
                    ),
                )
            )

            return self._build_orders_list_response(
                language=language,
                tool_output=tool_output,
                purpose=purpose,
            )

        return await self._generate_tool_reply(
            session,
            agent_run=agent_run,
            tool_output=tool_output,
        )

    async def _load_conversation_history(
        self,
        session: AsyncSession,
        *,
        agent_run: AgentRun,
    ) -> list[dict[str, str]]:
        """Load recent history excluding the current source message."""

        history_limit = max(
            1,
            settings.agent_max_history_messages,
        )

        recent_messages = (
            await conversation_message_repository
            .list_recent_by_conversation(
                session,
                conversation_id=agent_run.conversation_id,
                limit=history_limit + 1,
            )
        )

        return [
            {
                "role": message.sender_type,
                "content": message.content,
            }
            for message in recent_messages
            if message.id != agent_run.source_message_id
        ][-history_limit:]

    async def _record_tool_state(
        self,
        session: AsyncSession,
        *,
        agent_run_id: UUID,
        execution_id: UUID,
        execution_status: str,
        access_decision: str,
        execution_mode: str,
    ) -> AgentRun:
        """Save the latest capability execution state."""

        await session.rollback()

        agent_run = await agent_run_repository.get_by_id(
            session,
            agent_run_id,
        )

        if agent_run is None:
            raise AgentRunNotFoundError(
                "Agent run was not found."
            )

        agent_run.capability_execution_id = execution_id

        agent_run.run_metadata = {
            **(agent_run.run_metadata or {}),
            "capability_execution_id": str(
                execution_id
            ),
            "capability_execution_status": execution_status,
            "capability_access_decision": access_decision,
            "capability_execution_mode": execution_mode,
        }

        await session.commit()
        await session.refresh(agent_run)

        return agent_run

    async def _record_rag_state(
        self,
        session: AsyncSession,
        *,
        agent_run_id: UUID,
        rag_metadata: dict[str, Any],
    ) -> AgentRun:
        """Save retrieval metadata without storing chunk contents."""

        await session.rollback()

        agent_run = await agent_run_repository.get_by_id(
            session,
            agent_run_id,
        )

        if agent_run is None:
            raise AgentRunNotFoundError(
                "Agent run was not found."
            )

        agent_run.run_metadata = {
            **(agent_run.run_metadata or {}),
            **rag_metadata,
        }

        await session.commit()
        await session.refresh(agent_run)

        return agent_run

    async def _save_pending_notice(
        self,
        session: AsyncSession,
        *,
        agent_run_id: UUID,
        response_text: str,
        message_type: str,
        processing_status: str,
        execution_id: UUID,
    ) -> AgentRun:
        """Save one non-terminal confirmation or approval notice."""

        await session.rollback()

        agent_run = await agent_run_repository.get_by_id(
            session,
            agent_run_id,
        )

        if agent_run is None:
            raise AgentRunNotFoundError(
                "Agent run was not found."
            )

        existing_notice_status = (
            agent_run.run_metadata or {}
        ).get(
            "pending_notice_status"
        )

        existing_notice_id = (
            agent_run.run_metadata or {}
        ).get(
            "pending_notice_message_id"
        )

        if (
            existing_notice_status == processing_status
            and existing_notice_id
        ):
            agent_run.processing_status = processing_status

            await session.commit()
            await session.refresh(agent_run)

            return agent_run

        conversation = await conversation_service.get(
            session,
            agent_run.conversation_id,
        )

        assistant_message = (
            await conversation_message_repository.create(
                session,
                conversation_id=conversation.id,
                sender_type="assistant",
                message_type=message_type,
                content=response_text.strip(),
                language_code=self._normalize_language_code(
                    self._get_response_language(agent_run)
                ),
                normalized_text=None,
                message_metadata={
                    "agent_run_id": str(agent_run.id),
                    "agent_route": agent_run.route,
                    "capability_key": agent_run.capability_key,
                    "capability_execution_id": str(
                        execution_id
                    ),
                    "generated_by": "tool_workflow",
                },
            )
        )

        now = datetime.now(UTC)

        conversation.last_message_at = now
        agent_run.processing_status = processing_status
        agent_run.processing_error_message = None

        agent_run.run_metadata = {
            **(agent_run.run_metadata or {}),
            "pending_notice_status": processing_status,
            "pending_notice_message_id": str(
                assistant_message.id
            ),
        }

        await session.commit()
        await session.refresh(agent_run)

        return agent_run

    async def _save_terminal_response(
        self,
        session: AsyncSession,
        *,
        agent_run_id: UUID,
        response_text: str,
        message_type: str,
        processing_status: str,
        generated_by: str,
        extra_metadata: dict[str, Any] | None = None,
    ) -> AgentRun:
        """Save the final assistant response for an agent run."""

        await session.rollback()

        agent_run = await agent_run_repository.get_by_id(
            session,
            agent_run_id,
        )

        if agent_run is None:
            raise AgentRunNotFoundError(
                "Agent run was not found."
            )

        if agent_run.response_message_id is not None:
            agent_run.processing_status = processing_status

            await session.commit()
            await session.refresh(agent_run)

            return agent_run

        conversation = await conversation_service.get(
            session,
            agent_run.conversation_id,
        )

        message_metadata = {
            "agent_run_id": str(agent_run.id),
            "agent_route": agent_run.route,
            "generated_by": generated_by,
        }

        if agent_run.capability_key is not None:
            message_metadata["capability_key"] = (
                agent_run.capability_key
            )

        if extra_metadata:
            message_metadata.update(extra_metadata)

        assistant_message = (
            await conversation_message_repository.create(
                session,
                conversation_id=conversation.id,
                sender_type="assistant",
                message_type=message_type,
                content=response_text.strip(),
                language_code=self._normalize_language_code(
                    self._get_response_language(agent_run)
                ),
                normalized_text=None,
                message_metadata=message_metadata,
            )
        )

        now = datetime.now(UTC)

        conversation.last_message_at = now

        agent_run.response_message_id = assistant_message.id
        agent_run.processing_status = processing_status
        agent_run.processing_error_message = (
            None
            if processing_status
            in {"completed", "blocked"}
            else agent_run.processing_error_message
        )
        agent_run.processed_at = now

        terminal_metadata = dict(
            agent_run.run_metadata
            or {}
        )

        terminal_metadata.pop(
            "pending_notice_status",
            None,
        )
        terminal_metadata.pop(
            "pending_notice_message_id",
            None,
        )

        terminal_metadata.update(
            {
                "response_message_id": str(
                    assistant_message.id
                ),
                "terminal_processing_status": processing_status,
            }
        )

        agent_run.run_metadata = terminal_metadata

        await session.commit()
        await session.refresh(agent_run)

        return agent_run

    async def _mark_awaiting_workflow(
        self,
        session: AsyncSession,
        *,
        agent_run_id: UUID,
        processing_status: str,
    ) -> AgentRun:
        """Mark an agent run as waiting for another workflow."""

        await session.rollback()

        agent_run = await agent_run_repository.get_by_id(
            session,
            agent_run_id,
        )

        if agent_run is None:
            raise AgentRunNotFoundError(
                "Agent run was not found."
            )

        agent_run.processing_status = processing_status
        agent_run.processing_error_message = None

        await session.commit()
        await session.refresh(agent_run)

        return agent_run

    async def _mark_failed(
        self,
        session: AsyncSession,
        *,
        agent_run_id: UUID,
        error_message: str,
    ) -> None:
        """Mark response processing as failed."""

        await session.rollback()

        failed_run = await agent_run_repository.get_by_id(
            session,
            agent_run_id,
        )

        if failed_run is None:
            return

        failed_run.processing_status = "failed"
        failed_run.processing_error_message = error_message
        failed_run.processed_at = datetime.now(UTC)

        await session.commit()

    @staticmethod
    def _build_rag_metadata(
        result: RAGPipelineResult,
    ) -> dict[str, Any]:
        """Build safe retrieval metadata for audit and messages."""

        document_ids = list(
            dict.fromkeys(
                str(match.document_id)
                for match in result.matches
            )
        )

        return {
            "rag_query": result.query,
            "rag_match_count": len(result.matches),
            "rag_chunk_ids": [
                str(match.chunk_id)
                for match in result.matches
            ],
            "rag_document_ids": document_ids,
            "rag_similarity_scores": [
                round(match.similarity_score, 6)
                for match in result.matches
            ],
            "rag_context_found": bool(
                result.matches
            ),
        }

    @staticmethod
    def _resolve_rag_query(
        *,
        agent_run: AgentRun,
        source_message_content: str,
    ) -> str:
        """Resolve the normalized query used for retrieval."""

        normalized_request = (
            agent_run.normalized_user_request or ""
        ).strip()

        if normalized_request:
            return normalized_request

        source_query = source_message_content.strip()

        if not source_query:
            raise RAGValidationError(
                "The knowledge query cannot be empty."
            )

        return source_query

    @staticmethod
    def _resolve_requester_id(
        *,
        source_message_metadata: dict[str, Any],
        external_customer_id: str | None,
        requested_by_type: str,
    ) -> str | None:
        """
        Resolve a trusted audit identifier for the requester.

        Customer identity is taken only from the conversation's
        verified external_customer_id. Customer-supplied message
        metadata is never allowed to override that identity.
        """

        if requested_by_type == "customer":
            if (
                isinstance(
                    external_customer_id,
                    str,
                )
                and external_customer_id.strip()
            ):
                return external_customer_id.strip()

            return None

        if requested_by_type == "owner":
            owner_metadata_candidates = (
                "owner_id",
                "user_id",
                "sender_id",
            )

            for key in owner_metadata_candidates:
                value = (
                    source_message_metadata.get(
                        key
                    )
                )

                if (
                    isinstance(
                        value,
                        str,
                    )
                    and value.strip()
                ):
                    return value.strip()

        return None


    @staticmethod
    def _get_response_language(
        agent_run: AgentRun,
    ) -> str:
        """Return the selected customer-response language."""

        return (
            agent_run.response_language
            or agent_run.detected_language
            or "en"
        )

    @staticmethod
    def _normalize_language_code(
        language: str,
    ) -> str | None:
        """Convert unknown language into a nullable database value."""

        if language == "unknown":
            return None

        return language

    @staticmethod
    def _build_no_context_message(
        *,
        language: str,
    ) -> str:
        """Build a safe reply when no relevant knowledge was found."""

        messages = {
            "en": (
                "I could not find enough verified business "
                "information to answer that confidently. "
                "Please share more details or contact support."
            ),
            "ur-Latn": (
                "Mujhe verified business knowledge mein "
                "is sawal ka kafi jawab nahi mila. "
                "Mazeed detail dein ya support se rabta karein."
            ),
            "ur": (
                "مجھے تصدیق شدہ کاروباری معلومات میں اس سوال "
                "کا کافی جواب نہیں ملا۔ مزید تفصیل دیں یا "
                "سپورٹ سے رابطہ کریں۔"
            ),
            "mixed": (
                "Verified business knowledge mein is sawal "
                "ka enough answer nahi mila. Please more "
                "details share karein ya support se contact karein."
            ),
        }

        return messages.get(
            language,
            messages["en"],
        )

    @staticmethod
    def _localized_action_message(
        *,
        language: str,
        messages: dict[str, str],
    ) -> str:
        """Return one localized action-processing message."""

        return messages.get(
            language,
            messages["en"],
        )

    @classmethod
    def _build_action_failure_message(
        cls,
        *,
        language: str,
        capability_key: str | None,
        error_message: str | None,
    ) -> tuple[str, bool, str]:
        """Turn safe input failures into useful customer clarification."""

        normalized_error = (
            error_message or ""
        ).casefold()

        if (
            capability_key
            in {
                "orders.list",
                "orders.cancel",
            }
            and (
                "no matching order was found"
                in normalized_error
                or "order was not found"
                in normalized_error
                or "order no longer exists"
                in normalized_error
            )
        ):
            return (
                cls._localized_action_message(
                    language=language,
                    messages={
                        "en": (
                            "I could not find that order for your "
                            "verified customer account. Please check "
                            "the order number and try again."
                        ),
                        "ur-Latn": (
                            "Ye order aapke verified customer account "
                            "mein nahi mila. Order number check karke "
                            "dobara try karein."
                        ),
                        "ur": (
                            "یہ آرڈر آپ کے تصدیق شدہ کسٹمر اکاؤنٹ میں "
                            "نہیں ملا۔ آرڈر نمبر چیک کرکے دوبارہ کوشش کریں۔"
                        ),
                        "mixed": (
                            "Ye order aapke verified customer account "
                            "mein nahi mila. Please order number check "
                            "karke dobara try karein."
                        ),
                    },
                ),
                True,
                "order_not_found",
            )

        if (
            capability_key
            in {
                "orders.list",
                "orders.cancel",
            }
            and "more than one order matched"
            in normalized_error
        ):
            return (
                cls._localized_action_message(
                    language=language,
                    messages={
                        "en": (
                            "More than one order matched that reference. "
                            "Please provide the exact order number."
                        ),
                        "ur-Latn": (
                            "Is reference se ek se zyada orders match "
                            "hue hain. Exact order number batayein."
                        ),
                        "ur": (
                            "اس ریفرنس سے ایک سے زیادہ آرڈرز میچ ہوئے ہیں۔ "
                            "درست آرڈر نمبر بتائیں۔"
                        ),
                        "mixed": (
                            "Multiple orders match hue hain. Please "
                            "exact order number share karein."
                        ),
                    },
                ),
                True,
                "exact_order_reference_required",
            )

        if (
            "multiple shopify variants" in normalized_error
            or "multiple variants" in normalized_error
            or "exact size" in normalized_error
            or "exact variant" in normalized_error
        ):
            return (
                cls._localized_action_message(
                    language=language,
                    messages={
                        "en": (
                            "This product has multiple variants. "
                            "Please specify the size, color, SKU, "
                            "or exact variant."
                        ),
                        "ur-Latn": (
                            "Is product ke multiple variants hain. "
                            "Size, color, SKU ya exact variant batayein."
                        ),
                        "ur": (
                            "اس پروڈکٹ کے متعدد ویریئنٹس ہیں۔ "
                            "سائز، رنگ، SKU یا درست ویریئنٹ بتائیں۔"
                        ),
                        "mixed": (
                            "Is product ke multiple variants hain. "
                            "Please size, color, SKU ya exact variant "
                            "share karein."
                        ),
                    },
                ),
                True,
                "variant_selection_required",
            )

        if (
            "multiple shopify products" in normalized_error
            or "multiple products matched" in normalized_error
        ):
            return (
                cls._localized_action_message(
                    language=language,
                    messages={
                        "en": (
                            "More than one product matched. Please "
                            "provide the exact product title, handle, "
                            "SKU, size, or color."
                        ),
                        "ur-Latn": (
                            "Ek se zyada products match hue hain. "
                            "Exact product name, handle, SKU, size "
                            "ya color batayein."
                        ),
                        "ur": (
                            "ایک سے زیادہ پروڈکٹس میچ ہوئے ہیں۔ "
                            "درست پروڈکٹ نام، ہینڈل، SKU، سائز یا رنگ بتائیں۔"
                        ),
                        "mixed": (
                            "Multiple products match hue hain. Exact "
                            "product name, handle, SKU, size ya color "
                            "share karein."
                        ),
                    },
                ),
                True,
                "product_selection_required",
            )

        if (
            "no shopify product matched" in normalized_error
            or "product was not found" in normalized_error
            or "variant was not found" in normalized_error
            or "requested shopify variant was not found"
            in normalized_error
        ):
            return (
                cls._localized_action_message(
                    language=language,
                    messages={
                        "en": (
                            "I could not find that product or variant. "
                            "Please check the product name, SKU, size, "
                            "or color and try again."
                        ),
                        "ur-Latn": (
                            "Ye product ya variant nahi mila. Product "
                            "name, SKU, size ya color check karke "
                            "dobara batayein."
                        ),
                        "ur": (
                            "یہ پروڈکٹ یا ویریئنٹ نہیں ملا۔ پروڈکٹ نام، "
                            "SKU، سائز یا رنگ چیک کرکے دوبارہ بتائیں۔"
                        ),
                        "mixed": (
                            "Product ya variant nahi mila. Please "
                            "product name, SKU, size ya color verify "
                            "karke try karein."
                        ),
                    },
                ),
                True,
                "catalogue_item_not_found",
            )

        if (
            "no usable variant" in normalized_error
            or "has no usable variant" in normalized_error
        ):
            return (
                cls._localized_action_message(
                    language=language,
                    messages={
                        "en": (
                            "This product does not currently have a "
                            "usable purchasable variant."
                        ),
                        "ur-Latn": (
                            "Is product ka abhi koi usable purchasable "
                            "variant available nahi hai."
                        ),
                        "ur": (
                            "اس پروڈکٹ کا فی الحال کوئی قابل استعمال "
                            "خریداری ویریئنٹ دستیاب نہیں ہے۔"
                        ),
                        "mixed": (
                            "Is product ka usable purchasable variant "
                            "currently available nahi hai."
                        ),
                    },
                ),
                False,
                "no_usable_variant",
            )

        if (
            "requested_quantity" in normalized_error
            or "quantity must" in normalized_error
            or "requested quantity exceeds" in normalized_error
        ):
            return (
                cls._localized_action_message(
                    language=language,
                    messages={
                        "en": (
                            "Please provide a valid positive quantity "
                            "within the store's allowed limit."
                        ),
                        "ur-Latn": (
                            "Valid positive quantity batayein jo store "
                            "ki allowed limit ke andar ho."
                        ),
                        "ur": (
                            "درست مثبت مقدار بتائیں جو اسٹور کی اجازت "
                            "شدہ حد کے اندر ہو۔"
                        ),
                        "mixed": (
                            "Please valid positive quantity dein jo "
                            "store limit ke andar ho."
                        ),
                    },
                ),
                True,
                "invalid_quantity",
            )

        if "cart_id" in normalized_error:
            return (
                cls._localized_action_message(
                    language=language,
                    messages={
                        "en": (
                            "A valid active cart is required before "
                            "this item can be added."
                        ),
                        "ur-Latn": (
                            "Item add karne se pehle valid active cart "
                            "required hai."
                        ),
                        "ur": (
                            "آئٹم شامل کرنے سے پہلے ایک درست فعال کارٹ "
                            "ضروری ہے۔"
                        ),
                        "mixed": (
                            "Item add karne se pehle valid active cart "
                            "required hai."
                        ),
                    },
                ),
                True,
                "cart_required",
            )

        if "item_id" in normalized_error and capability_key in {
            "inventory.check",
            "cart.add_item",
        }:
            return (
                cls._localized_action_message(
                    language=language,
                    messages={
                        "en": (
                            "Please provide the product name, SKU, "
                            "size, or color. A product ID is not required."
                        ),
                        "ur-Latn": (
                            "Product name, SKU, size ya color batayein. "
                            "Product ID dena zaroori nahi hai."
                        ),
                        "ur": (
                            "پروڈکٹ نام، SKU، سائز یا رنگ بتائیں۔ "
                            "پروڈکٹ ID دینا ضروری نہیں ہے۔"
                        ),
                        "mixed": (
                            "Product name, SKU, size ya color share "
                            "karein. Product ID required nahi hai."
                        ),
                    },
                ),
                True,
                "item_reference_required",
            )

        return (
            cls._build_status_message(
                language=language,
                status="failed",
            ),
            False,
            "action_failed",
        )


    @classmethod
    def _build_owner_self_confirmation_message(
        cls,
        *,
        language: str,
        capability_key: str | None,
        execution_input: dict[str, Any],
    ) -> str:
        """Build a clear owner self-confirmation prompt."""

        if capability_key == "inventory.update":
            product_label = (
                execution_input.get(
                    "resolved_product_title"
                )
                or execution_input.get(
                    "product_query"
                )
                or execution_input.get(
                    "item_id"
                )
                or "the selected product"
            )

            variant_label = execution_input.get(
                "resolved_variant_title"
            )

            if (
                isinstance(
                    variant_label,
                    str,
                )
                and variant_label.strip()
            ):
                product_label = (
                    f"{product_label} "
                    f"({variant_label.strip()})"
                )

            quantity = execution_input.get(
                "quantity"
            )

            return cls._localized_action_message(
                language=language,
                messages={
                    "en": (
                        f"You're about to set the stock of "
                        f"{product_label} to {quantity}. "
                        "Do you want to confirm this inventory update?"
                    ),
                    "ur-Latn": (
                        f"Aap {product_label} ka stock {quantity} "
                        "set karne wale hain. Kya aap is inventory "
                        "update ko confirm karna chahte hain?"
                    ),
                    "ur": (
                        f"آپ {product_label} کا اسٹاک {quantity} "
                        "مقرر کرنے والے ہیں۔ کیا آپ اس انوینٹری "
                        "اپ ڈیٹ کی تصدیق کرنا چاہتے ہیں؟"
                    ),
                    "mixed": (
                        f"You are about to set {product_label} stock "
                        f"to {quantity}. Kya aap confirm karna "
                        "chahte hain?"
                    ),
                },
            )

        return cls._localized_action_message(
            language=language,
            messages={
                "en": (
                    "This is a protected owner action. "
                    "Do you want to confirm and continue?"
                ),
                "ur-Latn": (
                    "Ye protected owner action hai. "
                    "Kya aap confirm karke continue karna chahte hain?"
                ),
                "ur": (
                    "یہ ایک محفوظ مالک کی کارروائی ہے۔ "
                    "کیا آپ تصدیق کرکے جاری رکھنا چاہتے ہیں؟"
                ),
                "mixed": (
                    "Ye protected owner action hai. "
                    "Do you want to confirm and continue?"
                ),
            },
        )

    @staticmethod
    def _build_status_message(
        *,
        language: str,
        status: str,
    ) -> str:
        """Build a localized workflow-status message."""

        messages = {
            "blocked": {
                "en": (
                    "This action is currently unavailable "
                    "for the connected store."
                ),
                "ur-Latn": (
                    "Ye action connected store ke liye "
                    "abhi available nahi hai."
                ),
                "ur": (
                    "یہ کارروائی منسلک اسٹور کے لیے "
                    "اس وقت دستیاب نہیں ہے۔"
                ),
                "mixed": (
                    "Ye action connected store ke liye "
                    "currently available nahi hai."
                ),
            },
            "awaiting_customer_confirmation": {
                "en": (
                    "Please confirm whether you want me "
                    "to continue with this action."
                ),
                "ur-Latn": (
                    "Is action ko continue karne ke liye "
                    "apni confirmation dein."
                ),
                "ur": (
                    "اس کارروائی کو جاری رکھنے کے لیے "
                    "اپنی تصدیق دیں۔"
                ),
                "mixed": (
                    "Is action ko continue karne ke liye "
                    "please confirm karein."
                ),
            },
            "awaiting_owner_approval": {
                "en": (
                    "Your request has been sent "
                    "for owner approval."
                ),
                "ur-Latn": (
                    "Aapki request owner approval ke liye "
                    "bhej di gayi hai."
                ),
                "ur": (
                    "آپ کی درخواست مالک کی منظوری کے لیے "
                    "بھیج دی گئی ہے۔"
                ),
                "mixed": (
                    "Aapki request owner approval ke liye "
                    "send kar di gayi hai."
                ),
            },
            "failed": {
                "en": (
                    "The requested action could not "
                    "be completed right now."
                ),
                "ur-Latn": (
                    "Requested action abhi complete "
                    "nahi ho saka."
                ),
                "ur": (
                    "درخواست کردہ کارروائی اس وقت "
                    "مکمل نہیں ہو سکی۔"
                ),
                "mixed": (
                    "Requested action currently "
                    "complete nahi ho saka."
                ),
            },
            "cancelled": {
                "en": "The requested action was cancelled.",
                "ur-Latn": (
                    "Requested action cancel kar diya gaya hai."
                ),
                "ur": "درخواست کردہ کارروائی منسوخ کر دی گئی ہے۔",
                "mixed": (
                    "Requested action cancel kar diya gaya hai."
                ),
            },
        }

        status_messages = messages.get(
            status,
            messages["failed"],
        )

        return status_messages.get(
            language,
            status_messages["en"],
        )

    @staticmethod
    def _build_tool_success_fallback(
        *,
        language: str,
        tool_output: dict[str, Any],
    ) -> str:
        """Build a fallback response when LLM generation fails."""

        result_message = tool_output.get("message")

        if isinstance(result_message, str):
            normalized_message = result_message.strip()

            if normalized_message:
                return normalized_message[:20000]

        fallback_messages = {
            "en": "The requested action was completed successfully.",
            "ur-Latn": (
                "Requested action successfully complete ho gaya hai."
            ),
            "ur": "درخواست کردہ کارروائی کامیابی سے مکمل ہو گئی ہے۔",
            "mixed": (
                "Requested action successfully complete ho gaya hai."
            ),
        }

        return fallback_messages.get(
            language,
            fallback_messages["en"],
        )


agent_response_service = AgentResponseService()