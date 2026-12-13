"""Konstanten für die Yuvomi-Integration."""

DOMAIN = "yuvomi"
SCAN_INTERVAL_SECONDS = 60

# Erledigte Hauptaufgaben bleiben so viele Tage in der HA-Liste sichtbar
# (gemessen an updated_at). None = alle erledigten Aufgaben anzeigen.
DONE_VISIBLE_DAYS: int | None = 7

# Trenner zwischen Haupt- und Unteraufgabe im angezeigten Titel
SUBTASK_SEP = " › "
