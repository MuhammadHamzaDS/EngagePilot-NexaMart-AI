from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_database_session
from app.schemas.agent_run import (
    AgentRunCreate,
    AgentRunRead,
)
from app.services.agent_response import (
    AgentResponseConflictError,
    AgentResponseProcessingError,
    AgentResponseValidationError,
    agent_response_service,
)
from app.services.agent_run import (
    AgentRunMessageNotFoundError,
    AgentRunNotFoundError,
    AgentRunProcessingError,
    AgentRunValidationError,
    agent_run_service,
)
from app.services.conversation import (
    ConversationNotFoundError,
)


router = APIRouter(
    tags=["Agent Runs"],
)


@router.post(
    "/conversations/{conversation_id}/agent-runs/",
    response_model=AgentRunRead,
    status_code=status.HTTP_201_CREATED,
    summary="Route a conversation message",
)
async def create_agent_run(
    conversation_id: UUID,
    payload: AgentRunCreate,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> AgentRunRead:
    """Route a saved conversation message through the agent."""

    try:
        agent_run = await agent_run_service.create(
            session,
            conversation_id=conversation_id,
            payload=payload,
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except AgentRunMessageNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except AgentRunValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except AgentRunProcessingError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return AgentRunRead.model_validate(
        agent_run
    )


@router.get(
    "/agent-runs/{agent_run_id}/",
    response_model=AgentRunRead,
    summary="Get an agent run",
)
async def get_agent_run(
    agent_run_id: UUID,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> AgentRunRead:
    """Return one saved agent run."""

    try:
        agent_run = await agent_run_service.get(
            session,
            agent_run_id,
        )

    except AgentRunNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return AgentRunRead.model_validate(
        agent_run
    )


@router.post(
    "/agent-runs/{agent_run_id}/process/",
    response_model=AgentRunRead,
    summary="Process or resume a routed agent run",
)
async def process_agent_run(
    agent_run_id: UUID,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> AgentRunRead:
    """
    Process or resume a routed agent run.

    General, clarification, RAG, tool and combined RAG/tool routes are
    processed through the configured workflow. Confirmation and approval
    flows can be resumed after their external decision is recorded.
    """

    try:
        agent_run = await agent_response_service.process(
            session,
            agent_run_id=agent_run_id,
        )

    except AgentRunNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except AgentResponseValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except AgentResponseConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except AgentResponseProcessingError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    return AgentRunRead.model_validate(
        agent_run
    )
