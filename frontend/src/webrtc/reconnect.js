// Network switch (Wi-Fi <-> mobile): renegotiate instead of hanging up and
// end the call only when nothing works for this long (v2.59.0)
export const CA_RECONNECT_MS = 30000;
export const CA_RESTART_RETRY_MS = 7000;
