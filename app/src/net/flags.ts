/** Public behavior switches only. No credentials are configured here. */
export const networkFlags = {
  pathManager: __PATH_MANAGER__,
  legacyBatching: __LEGACY_RELAY_BATCHING__,
  rollbackSmoothing: __ROLLBACK_SMOOTHING__,
  descendantInterpolation: __DESCENDANT_INTERPOLATION__,
};

/** Local Play -> Solo + AI, and the name of the brain its bot plays with. */
export const soloAI = { enabled: __SOLO_AI__, policy: __SOLO_AI_POLICY__ };
