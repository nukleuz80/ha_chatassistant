export function caGlobalFrontendHass() {
  const root = document && document.querySelector
    ? document.querySelector('home-assistant')
    : null;
  return root && root.hass ? root.hass : null;
}

