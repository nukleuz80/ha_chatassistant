"""Ready-made door sentences. They need neither a microphone nor an AI."""

from __future__ import annotations

# Spoken by the door on its own; everything else is offered as a button.
NOTICE = "notice"
AGAIN = "again"
CHOICES = ("leave", "coming", "wait", "neighbour", "tomorrow", "thanks")

PHRASES: dict[str, dict[str, str]] = {
    "de": {
        NOTICE: "Dieses Gespräch wird automatisch übersetzt. Bitte sprechen Sie jetzt.",
        AGAIN: "Das habe ich nicht verstanden. Bitte wiederholen Sie es.",
        "leave": "Bitte legen Sie das Paket vor die Tür.",
        "coming": "Ich komme gleich.",
        "wait": "Bitte warten Sie einen Moment.",
        "neighbour": "Bitte geben Sie das Paket beim Nachbarn ab.",
        "tomorrow": "Bitte kommen Sie morgen wieder.",
        "thanks": "Vielen Dank. Auf Wiedersehen.",
    },
    "en": {
        NOTICE: "This conversation is translated automatically. Please speak now.",
        AGAIN: "I did not understand that. Please say it again.",
        "leave": "Please leave the parcel at the door.",
        "coming": "I’ll be right there.",
        "wait": "Please wait a moment.",
        "neighbour": "Please leave the parcel with a neighbour.",
        "tomorrow": "Please come back tomorrow.",
        "thanks": "Thank you very much. Goodbye.",
    },
    "pl": {
        NOTICE: "Ta rozmowa jest tłumaczona automatycznie. Proszę teraz mówić.",
        AGAIN: "Nie zrozumiano. Proszę powtórzyć.",
        "leave": "Proszę zostawić paczkę pod drzwiami.",
        "coming": "Zaraz przyjdę.",
        "wait": "Proszę chwilę poczekać.",
        "neighbour": "Proszę zostawić paczkę u sąsiada.",
        "tomorrow": "Proszę przyjść jutro.",
        "thanks": "Dziękuję bardzo. Do widzenia.",
    },
    "tr": {
        NOTICE: "Bu konuşma otomatik olarak çevriliyor. Lütfen şimdi konuşun.",
        AGAIN: "Anlaşılmadı. Lütfen tekrar söyleyin.",
        "leave": "Lütfen paketi kapının önüne bırakın.",
        "coming": "Hemen geliyorum.",
        "wait": "Lütfen biraz bekleyin.",
        "neighbour": "Lütfen paketi komşuya bırakın.",
        "tomorrow": "Lütfen yarın tekrar gelin.",
        "thanks": "Çok teşekkür ederim. Hoşça kalın.",
    },
    "ro": {
        NOTICE: "Această conversație este tradusă automat. Vă rugăm să vorbiți acum.",
        AGAIN: "Nu am înțeles. Vă rugăm să repetați.",
        "leave": "Vă rog să lăsați coletul la ușă.",
        "coming": "Vin imediat.",
        "wait": "Vă rog să așteptați un moment.",
        "neighbour": "Vă rog să lăsați coletul la vecin.",
        "tomorrow": "Vă rog să reveniți mâine.",
        "thanks": "Vă mulțumesc mult. La revedere.",
    },
    "uk": {
        NOTICE: "Ця розмова перекладається автоматично. Будь ласка, говоріть зараз.",
        AGAIN: "Не вдалося зрозуміти. Будь ласка, повторіть.",
        "leave": "Будь ласка, залиште посилку біля дверей.",
        "coming": "Я зараз підійду.",
        "wait": "Будь ласка, зачекайте хвилинку.",
        "neighbour": "Будь ласка, залиште посилку в сусідів.",
        "tomorrow": "Будь ласка, приходьте завтра.",
        "thanks": "Дуже дякую. До побачення.",
    },
    "ru": {
        NOTICE: "Этот разговор переводится автоматически. Пожалуйста, говорите.",
        AGAIN: "Не удалось понять. Пожалуйста, повторите.",
        "leave": "Пожалуйста, оставьте посылку у двери.",
        "coming": "Я сейчас подойду.",
        "wait": "Пожалуйста, подождите минуту.",
        "neighbour": "Пожалуйста, оставьте посылку у соседей.",
        "tomorrow": "Пожалуйста, приходите завтра.",
        "thanks": "Большое спасибо. До свидания.",
    },
}
