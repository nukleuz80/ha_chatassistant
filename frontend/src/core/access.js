import { safeGetStorage, safeSetStorage } from './storage.js';

// Areas a user may use in ChatAssistant. Home Assistant enforces them, here they
// only decide what is shown. Remembered, so that nothing blocked flashes up
// while the page loads. null = no restriction, undefined = not known yet.
export const caAccess = {
  areas: new Map(),
  key: (user) => `chatassistant_areas_${user.id}`,
  get(hass) {
    const user = hass?.user;
    if (!user?.id || user.is_admin) return null;
    if (this.areas.has(user.id)) return this.areas.get(user.id);
    try {
      const saved = JSON.parse(safeGetStorage(this.key(user), ''));
      return saved === null || Array.isArray(saved) ? saved : undefined;
    } catch {
      return undefined;
    }
  },
  /** Returns true if something changed. */
  set(hass, areas) {
    const user = hass?.user;
    if (!user?.id || user.is_admin) return false;
    const next = Array.isArray(areas) ? areas : null;
    const changed = JSON.stringify(this.get(hass)) !== JSON.stringify(next);
    this.areas.set(user.id, next);
    if (changed) safeSetStorage(this.key(user), JSON.stringify(next));
    return changed;
  },
};

export function caMay(hass, ...areas) {
  const allowed = caAccess.get(hass);
  return allowed === null || (Array.isArray(allowed) && areas.some((area) => allowed.includes(area)));
}

