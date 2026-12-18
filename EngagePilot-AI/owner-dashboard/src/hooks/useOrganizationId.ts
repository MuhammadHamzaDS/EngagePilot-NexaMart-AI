import { useMemo } from "react";

import { useAuth } from "../auth/useAuth";
import { env } from "../config/env";

export function useOrganizationId(): string | null {
  const { memberships } = useAuth();

  return useMemo(() => {
    const configuredOrganizationId =
      env.defaultOrganizationId.trim();

    if (configuredOrganizationId) {
      return configuredOrganizationId;
    }

    const activeMembership = memberships.find(
      (membership) => membership.is_active,
    );

    return activeMembership?.organization_id ?? null;
  }, [memberships]);
}
