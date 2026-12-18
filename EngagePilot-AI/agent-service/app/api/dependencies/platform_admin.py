"""Guard global platform registry mutations with administrator access."""
from fastapi import HTTPException, status
from app.models.user import User


def require_platform_admin(current_user: User) -> None:
    if not current_user.is_active or not current_user.is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Only a platform administrator can change global registry definitions.',
        )
