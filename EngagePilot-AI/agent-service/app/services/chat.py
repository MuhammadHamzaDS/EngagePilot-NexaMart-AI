from dataclasses import dataclass
import re
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_run import AgentRun
from app.models.conversation_message import ConversationMessage
from app.repositories.agent_run import (
    agent_run_repository,
)
from app.repositories.conversation_message import (
    conversation_message_repository,
)
from app.schemas.agent_run import AgentRunCreate
from app.schemas.chat import ConversationChatRequest
from app.schemas.conversation import ConversationMessageCreate
from app.services.agent_response import (
    agent_response_service,
)
from app.services.agent_run import (
    agent_run_service,
)
from app.services.capability_execution import (
    capability_execution_service,
)
from app.services.conversation import (
    conversation_service,
)
from app.services.confirmation_intent import (
    confirmation_intent_service,
)


@dataclass(frozen=True)
class ConversationChatResult:
    """Internal result of one unified conversation turn."""

    user_message: ConversationMessage
    assistant_message: ConversationMessage | None
    agent_run: AgentRun


@dataclass(frozen=True)
class PendingCustomerConfirmation:
    """Stable identifiers for one resumable customer action."""

    agent_run_id: UUID
    execution_id: UUID
    capability_key: str | None
    interpretation_source: str
    interpretation_confidence: float



@dataclass(frozen=True)
class PendingOwnerSelfConfirmation:
    """Stable identifiers for one resumable owner self-confirmation."""

    agent_run_id: UUID
    execution_id: UUID
    capability_key: str | None


class ConversationChatService:
    """Orchestrate message creation, routing and response processing."""

    @staticmethod
    def _normalize_confirmation_text(
        value: str,
    ) -> str:
        """Normalize a short human confirmation reply."""

        normalized = " ".join(
            value.strip().casefold().split()
        )

        normalized = re.sub(
            r"[^a-z0-9]+",
            " ",
            normalized,
        )

        tokens = normalized.split()

        roman_urdu_aliases = {
            "ha": "haan",
            "han": "haan",
            "hn": "haan",
            "hy": "hai",
        }

        normalized_tokens = [
            roman_urdu_aliases.get(
                token,
                token,
            )
            for token in tokens
        ]

        return " ".join(
            normalized_tokens
        )

    @classmethod
    def _is_deterministic_customer_confirmation_reply(
        cls,
        *,
        content: str,
        capability_key: str | None,
    ) -> bool:
        """
        Detect a small set of unquestionably affirmative replies.

        This is the fast path. Replies outside this set are interpreted
        by the semantic classifier, but the model never receives authority
        to select or execute an action.
        """

        normalized = (
            cls._normalize_confirmation_text(
                content
            )
        )

        generic_confirmations = {
            "yes",
            "yes confirm",
            "yes confirmed",
            "yes proceed",
            "confirm",
            "confirmed",
            "confirm hai",
            "proceed",
            "go ahead",
            "ok",
            "okay",
            "ok confirm",
            "okay confirm",
            "haan",
            "han",
            "haan confirm",
            "han confirm",
            "haan confirm hai",
            "han confirm hai",
            "haan proceed",
            "han proceed",
            "ji",
            "jee",
            "ji confirm",
            "jee confirm",
            "g",
            "kar do",
            "kardo",
            "kr do",
            "krdo",
            "haan kar do",
            "han kar do",
        }

        if normalized in generic_confirmations:
            return True

        if capability_key == "orders.cancel":
            order_cancel_confirmations = {
                "cancel it",
                "cancel this order",
                "cancel the order",
                "cancel kar do",
                "cancel kardo",
                "cancel kr do",
                "cancel krdo",
                "yes cancel it",
                "yes cancel this order",
                "haan cancel kar do",
                "haan ye order cancel kar do",
                "haan is order ko cancel kar do",
                "ye order cancel kar do",
                "is order ko cancel kar do",
            }

            return (
                normalized
                in order_cancel_confirmations
            )

        if capability_key == "cart.clear":
            cart_clear_confirmations = {
                "clear it",
                "clear the cart",
                "clear my cart",
                "yes clear it",
                "yes clear the cart",
                "yes clear my cart",
                "haan clear it",
                "haan clear kar do",
                "haan cart clear kar do",
                "haan mera cart clear kar do",
                "cart clear kar do",
                "mera cart clear kar do",
            }

            return (
                normalized
                in cart_clear_confirmations
            )

        return False

    async def _interpret_customer_confirmation_reply(
        self,
        *,
        content: str,
        capability_key: str | None,
    ) -> tuple[bool, str, float]:
        """Resolve confirmation through deterministic + semantic layers."""

        if self._is_deterministic_customer_confirmation_reply(
            content=content,
            capability_key=capability_key,
        ):
            return (
                True,
                "deterministic",
                1.0,
            )

        decision = await confirmation_intent_service.classify(
            content=content,
            capability_key=capability_key,
        )

        if not confirmation_intent_service.is_safe_confirmation(
            decision
        ):
            return (
                False,
                "llm",
                decision.confidence,
            )

        return (
            True,
            "llm",
            decision.confidence,
        )


    @classmethod
    def _is_deterministic_owner_confirmation_reply(
        cls,
        *,
        content: str,
    ) -> bool:
        """Accept only explicit owner confirmations for high-risk actions."""

        normalized = cls._normalize_confirmation_text(
            content
        )

        confirmations = {
            "yes confirm",
            "yes confirmed",
            "confirm",
            "confirmed",
            "confirm it",
            "confirm this",
            "yes proceed",
            "proceed",
            "proceed with it",
            "approve",
            "approved",
            "approve it",
            "yes approve",
            "haan confirm",
            "han confirm",
            "haan proceed",
            "han proceed",
            "haan approve",
            "han approve",
            "confirm kar do",
            "confirm kardo",
            "confirm kr do",
            "confirm krdo",
            "approve kar do",
            "approve kardo",
            "approve kr do",
            "approve krdo",
        }

        return normalized in confirmations

    @staticmethod
    def _owner_self_confirmation_identity_matches(
        *,
        conversation_metadata: dict,
        execution_requester_type: str,
        execution_mode: str,
    ) -> bool:
        """
        Bind owner self-confirmation to an owner-designated conversation.

        Conversation metadata is an application-level guard only. Production
        authentication must still verify that the HTTP caller is an owner of
        the same organization.
        """

        if execution_requester_type != "owner":
            return False

        if execution_mode != "owner_approval":
            return False

        actor_type = str(
            conversation_metadata.get(
                "actor_type"
            )
            or ""
        ).strip().casefold()

        return actor_type == "owner"

    async def _resolve_pending_owner_self_confirmation(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        sender_type: str,
        content: str,
        conversation_metadata: dict,
    ) -> PendingOwnerSelfConfirmation | None:
        """Resolve an explicit owner confirmation against one pending run."""

        if sender_type != "owner":
            return None

        if not self._is_deterministic_owner_confirmation_reply(
            content=content
        ):
            return None

        pending_run = (
            await agent_run_repository
            .get_single_pending_owner_self_confirmation(
                session,
                conversation_id=conversation_id,
            )
        )

        if pending_run is None:
            return None

        execution_id = (
            pending_run.capability_execution_id
        )

        if execution_id is None:
            return None

        execution = (
            await capability_execution_service.get(
                session,
                execution_id,
            )
        )

        if execution.status not in {
            "awaiting_owner_approval",
            "ready",
        }:
            return None

        if not self._owner_self_confirmation_identity_matches(
            conversation_metadata=conversation_metadata,
            execution_requester_type=(
                execution.requested_by_type
            ),
            execution_mode=(
                execution.execution_mode
            ),
        ):
            return None

        return PendingOwnerSelfConfirmation(
            agent_run_id=pending_run.id,
            execution_id=execution_id,
            capability_key=pending_run.capability_key,
        )

    @staticmethod
    def _customer_identity_matches(
        *,
        conversation_customer_id: str | None,
        execution_requester_type: str,
        execution_requester_id: str | None,
    ) -> bool:
        """
        Ensure the pending action still belongs to this customer.

        If either side carries an identity, both values must exist and
        match. This prevents a confirmation message from crossing
        customer boundaries inside an incorrectly reused conversation.
        """

        if execution_requester_type != "customer":
            return False

        conversation_identity = (
            str(
                conversation_customer_id
                or ""
            )
            .strip()
        )

        execution_identity = (
            str(
                execution_requester_id
                or ""
            )
            .strip()
        )

        if (
            conversation_identity
            or execution_identity
        ):
            return (
                bool(
                    conversation_identity
                )
                and bool(
                    execution_identity
                )
                and conversation_identity
                == execution_identity
            )

        return True

    async def _resolve_pending_customer_confirmation(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        sender_type: str,
        content: str,
        conversation_customer_id: str | None,
    ) -> PendingCustomerConfirmation | None:
        """Resolve a clear reply against the latest pending action."""

        if sender_type != "customer":
            return None

        pending_run = (
            await agent_run_repository
            .get_single_pending_customer_confirmation(
                session,
                conversation_id=conversation_id,
            )
        )

        if pending_run is None:
            return None

        pending_run_id = pending_run.id
        execution_id = (
            pending_run.capability_execution_id
        )
        capability_key = (
            pending_run.capability_key
        )

        if execution_id is None:
            return None

        (
            is_confirmation,
            interpretation_source,
            interpretation_confidence,
        ) = await self._interpret_customer_confirmation_reply(
            content=content,
            capability_key=capability_key,
        )

        if not is_confirmation:
            return None

        execution = (
            await capability_execution_service.get(
                session,
                execution_id,
            )
        )

        execution_status = (
            execution.status
        )
        execution_requester_type = (
            execution.requested_by_type
        )
        execution_requester_id = (
            execution.requested_by_id
        )

        if execution_status not in {
            "awaiting_customer_confirmation",
            "ready",
        }:
            return None

        if not self._customer_identity_matches(
            conversation_customer_id=(
                conversation_customer_id
            ),
            execution_requester_type=(
                execution_requester_type
            ),
            execution_requester_id=(
                execution_requester_id
            ),
        ):
            return None

        return PendingCustomerConfirmation(
            agent_run_id=pending_run_id,
            execution_id=execution_id,
            capability_key=capability_key,
            interpretation_source=(
                interpretation_source
            ),
            interpretation_confidence=(
                interpretation_confidence
            ),
        )

    async def send_message(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
        payload: ConversationChatRequest,
    ) -> ConversationChatResult:
        """Run one complete customer or owner conversation turn."""

        # Resolve the conversation before creating the message so a
        # pending confirmation can be checked against trusted identity.
        conversation = await conversation_service.get(
            session,
            conversation_id,
        )

        conversation_customer_id = (
            str(
                conversation.external_customer_id
                or ""
            ).strip()
            or None
        )

        conversation_metadata = dict(
            conversation.conversation_metadata
            or {}
        )

        pending_confirmation = (
            await self._resolve_pending_customer_confirmation(
                session,
                conversation_id=conversation_id,
                sender_type=payload.sender_type,
                content=payload.content,
                conversation_customer_id=(
                    conversation_customer_id
                ),
            )
        )

        pending_owner_confirmation = (
            await self._resolve_pending_owner_self_confirmation(
                session,
                conversation_id=conversation_id,
                sender_type=payload.sender_type,
                content=payload.content,
                conversation_metadata=(
                    conversation_metadata
                ),
            )
        )

        message_metadata = {
            **payload.message_metadata,
            "submitted_via": "unified_chat_api",
        }

        if pending_confirmation is not None:
            message_metadata.update(
                {
                    "confirmation_action": (
                        "confirm"
                    ),
                    "resumed_agent_run_id": str(
                        pending_confirmation.agent_run_id
                    ),
                    "capability_execution_id": str(
                        pending_confirmation.execution_id
                    ),
                    "capability_key": (
                        pending_confirmation.capability_key
                    ),
                    "confirmation_interpretation_source": (
                        pending_confirmation.interpretation_source
                    ),
                    "confirmation_confidence": (
                        pending_confirmation.interpretation_confidence
                    ),
                }
            )

        if pending_owner_confirmation is not None:
            message_metadata.update(
                {
                    "confirmation_action": "confirm",
                    "confirmation_scope": "owner_self",
                    "resumed_agent_run_id": str(
                        pending_owner_confirmation.agent_run_id
                    ),
                    "capability_execution_id": str(
                        pending_owner_confirmation.execution_id
                    ),
                    "capability_key": (
                        pending_owner_confirmation.capability_key
                    ),
                    "confirmation_interpretation_source": (
                        "deterministic"
                    ),
                    "confirmation_confidence": 1.0,
                }
            )

        created_user_message = (
            await conversation_service.create_message(
                session,
                conversation_id=conversation_id,
                payload=ConversationMessageCreate(
                    sender_type=payload.sender_type,
                    message_type="text",
                    content=payload.content,
                    language_code=payload.language_code,
                    message_metadata=(
                        message_metadata
                    ),
                ),
            )
        )

        # Store plain UUIDs before later service commits can expire ORM
        # objects in this AsyncSession.
        user_message_id = (
            created_user_message.id
        )

        if pending_confirmation is not None:
            await capability_execution_service.confirm(
                session,
                pending_confirmation.execution_id,
            )

            agent_run = (
                await agent_response_service.process(
                    session,
                    agent_run_id=(
                        pending_confirmation.agent_run_id
                    ),
                )
            )

        elif pending_owner_confirmation is not None:
            await capability_execution_service.approve(
                session,
                pending_owner_confirmation.execution_id,
            )

            agent_run = (
                await agent_response_service.process(
                    session,
                    agent_run_id=(
                        pending_owner_confirmation.agent_run_id
                    ),
                )
            )

        else:
            agent_run = await agent_run_service.create(
                session,
                conversation_id=conversation_id,
                payload=AgentRunCreate(
                    message_id=user_message_id,
                ),
            )

            stable_agent_run_id = (
                agent_run.id
            )

            agent_run = (
                await agent_response_service.process(
                    session,
                    agent_run_id=stable_agent_run_id,
                )
            )

        # Routing, confirmation and response processing perform commits.
        # Reload the current customer message before serialization.
        user_message = (
            await conversation_message_repository.get_by_id(
                session,
                user_message_id,
            )
        )

        if user_message is None:
            raise RuntimeError(
                "The saved conversation message could not be reloaded."
            )

        assistant_message = await self._resolve_agent_message(
            session,
            agent_run=agent_run,
        )

        return ConversationChatResult(
            user_message=user_message,
            assistant_message=assistant_message,
            agent_run=agent_run,
        )

    async def _resolve_agent_message(
        self,
        session: AsyncSession,
        *,
        agent_run: AgentRun,
    ) -> ConversationMessage | None:
        """Resolve a final response or pending workflow notice."""

        message_id = (
            agent_run.response_message_id
        )

        if message_id is None:
            run_metadata = (
                agent_run.run_metadata
                or {}
            )

            pending_message_id = (
                run_metadata.get(
                    "pending_notice_message_id"
                )
            )

            if pending_message_id is not None:
                try:
                    message_id = UUID(
                        str(
                            pending_message_id
                        )
                    )
                except ValueError:
                    message_id = None

        if message_id is None:
            return None

        return await conversation_message_repository.get_by_id(
            session,
            message_id,
        )


conversation_chat_service = ConversationChatService()