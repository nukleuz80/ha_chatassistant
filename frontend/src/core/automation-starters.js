import { caK, caTable } from './i18n.js';

export const CA_AUTOMATION_GROUPS = caTable({
  calls: { label: caK('Anrufe & Stationen'), icon: 'mdi:phone' },
  phone: { label: caK('Festnetz'), icon: 'mdi:phone-classic' },
  doorbell: { label: caK('Türklingel & Tür'), icon: 'mdi:doorbell-video' },
  ai: { label: caK('KI & Protokolle'), icon: 'mdi:text-box-search-outline' },
  xplora: { label: 'Xplora', icon: 'mdi:watch' },
  other: { label: caK('Weitere ChatAssistant-Regeln'), icon: 'mdi:robot-outline' },
});
export const CA_AUTOMATION_STARTERS = caTable([
  { id: 'call_incoming', name: caK('Eingehender ChatAssistant-Anruf'), description: caK('Reagiert auf Einzel- und Rundrufe in deinem Zuhause.'), icon: 'mdi:phone-incoming-outline' },
  { id: 'call_ended', name: caK('ChatAssistant-Anruf beendet'), description: caK('Startet nach dem Ende eines angenommenen oder abgelehnten Anrufs.'), icon: 'mdi:phone-hangup-outline' },
  { id: 'phone_incoming', name: caK('Festnetz klingelt'), description: caK('Reagiert auf eingehende FRITZ!Box- oder SIP-Telefonate.'), icon: 'mdi:phone-classic' },
  { id: 'phone_missed', name: caK('Festnetz-Anruf verpasst'), description: caK('Reagiert nur auf tatsächlich verpasste Festnetz-Anrufe.'), icon: 'mdi:phone-missed-outline' },
  { id: 'phone_connection', name: caK('Festnetz-Verbindung gestört'), description: caK('Reagiert beim Verlust und Wiederherstellen der Telefonleitung.'), icon: 'mdi:phone-alert-outline' },
  { id: 'ai_summary', name: caK('KI-Zusammenfassung bereit'), description: caK('Nutzt eine neue, fertige ChatAssistant-Zusammenfassung.'), icon: 'mdi:text-box-search-outline' },
  { id: 'transcript_saved', name: caK('Gesprächsprotokoll gespeichert'), description: caK('Startet nach dem sicheren Speichern eines Protokolls.'), icon: 'mdi:file-document-check-outline' },
  { id: 'doorbell_ring', name: caK('ChatAssistant-Türklingel klingelt'), description: caK('Reagiert auf jedes konfigurierte Türklingelprofil oder ein Profil.'), icon: 'mdi:doorbell-video' },
  { id: 'door_unlock', name: caK('Telegram-Türöffnung angefordert'), description: caK('Reagiert auf den bereits absendergeprüften /ca_door-Impuls.'), icon: 'mdi:door-open' },
  { id: 'xplora_sos', name: caK('Xplora-SOS'), description: caK('Reagiert auf einen SOS-Alarm der Uhr.'), icon: 'mdi:alarm-light-outline', group: 'xplora' },
  { id: 'xplora_missed_call', name: caK('Xplora-Anruf verpasst'), description: caK('Reagiert auf einen verpassten Anruf der Uhr.'), icon: 'mdi:phone-missed-outline', group: 'xplora' },
  { id: 'xplora_low_power', name: caK('Xplora-Akku schwach'), description: caK('Reagiert auf die Akkuwarnung von Xplora.'), icon: 'mdi:battery-alert-variant-outline', group: 'xplora' },
  { id: 'xplora_power_off', name: caK('Xplora-Uhr ausgeschaltet'), description: caK('Reagiert, wenn die Uhr das Ausschalten meldet.'), icon: 'mdi:power', group: 'xplora' },
  { id: 'blank', name: caK('Leere ChatAssistant-Automation'), description: caK('Öffnet eine leere native Automation im ChatAssistant-Kontext.'), icon: 'mdi:robot-outline' },
]);
