# Studiendashboard / Studydashboard

CLI-Anwendung für Studierende, um den Studienfortschritt zu verfolgen, inklusive ECTS-Fortschritt, Notendurchschnitt, Fristen und Risikoeinschätzung. Entwickelt als Projekt im Modul *Objektorientierte und funktionale Programmierung mit Python*.

**GitHub:** https://github.com/NicoLoyLife/studydashboard

## Voraussetzungen

- Python 3.10 oder höher
- Keine externen Pakete erforderlich (nur Python-Standardbibliothek)

## Start

Alle Befehle aus dem Projektverzeichnis ausführen:

```bash
python main.py
```

Beim ersten Start wird automatisch ein Onboarding-Prozess gestartet, der die Studierendendaten erfasst.

## Testdaten

Zum Ausprobieren können anonymisierte Testdaten geladen werden:

```bash
python setup_testdata.py mock    # Testdaten einfügen
python setup_testdata.py clear   # Benutzerdaten zurücksetzen (löst beim nächsten Start das Onboarding aus)
```

## Tests

```bash
pip install pytest               # einmalig installieren
python -m pytest                 # alle Tests ausführen
python -m pytest --cov           # Tests mit Coverage-Report
```

## Architektur

Das Projekt folgt einer geschichteten Clean Architecture mit strikter Trennung der Verantwortlichkeiten:

```
UI (src/ui/)  ->  Services (src/services/)  ->  Entities (src/entities/)
                      ↕                            ↕
                 DTOs (src/dto/)           Persistence (src/persistence/)
```

### Schichten

| Schicht | Verzeichnis | Beschreibung |
|---------|-------------|--------------|
| **Entities** | `src/entities/` | Reine Dataclasses. Domänenobjekte wie `Student`, `Enrollment`, `Course`, `Assessment` u.a. Keine Geschäftslogik. |
| **Services** | `src/services/` | Zustandslose Geschäftslogik. Jeder Service verantwortet ein Fachgebiet (Noten, Fortschritt, Fristen, Voraussetzungen, Kursstatus, Dashboard-Orchestrierung). |
| **DTOs** | `src/dto/` | Wertobjekte für den schichtübergreifenden Datentransfer. Zentrales Ausgabemodell ist `DashboardSnapshot`. |
| **Persistence** | `src/persistence/` | JSON-basierte Speicherung mit Entity-Caching. Zwei-Verzeichnis-Strategie: `data/reference/` (statische Referenzdaten, read-only) und `data/user/` (dynamische Benutzerdaten, read/write). |
| **UI** | `src/ui/` | CLI-Menü, Dashboard-Renderer (viergeteiltes Layout), Kursverwaltung und Onboarding. |

### Services im Detail

| Service | Aufgabe |
|---------|---------|
| `GradeService` | ECTS-gewichteter Notendurchschnitt, Notenstatus-Bewertung |
| `ProgressService` | ECTS-Fortschritt, 90-Tage-Rolling-Risikoeinschätzung |
| `DeadlineService` | Fristberechnung basierend auf verbleibenden ECTS und verfügbaren Tagen |
| `PrerequisiteService` | Voraussetzungsprüfung (verschachtelte AND/OR-Syntax) |
| `CourseStatusService` | Status-Übergänge und -Validierung (Zustandsmaschine) |
| `DashboardService` | Orchestriert alle Services und erzeugt den `DashboardSnapshot` |

## Projektstruktur

```
studydashboard/
├── main.py                  # Einstiegspunkt
├── setup_testdata.py        # Testdaten-Setup
├── src/
│   ├── entities/            # Domänenobjekte (Dataclasses)
│   ├── services/            # Geschäftslogik
│   ├── dto/                 # Datenübertragungsobjekte
│   ├── persistence/         # JSON-Speicherung
│   └── ui/                  # CLI und Renderer
├── data/
│   ├── reference/           # Statische Referenzdaten (Studiengang, Kurskatalog, Wahlpflichtfächer)
│   └── user/                # Dynamische Benutzerdaten (Profil, Einschreibung)
└── tests/                   # Unit-Tests
```

## Weitere Dokumentation

- `INSTALLATIONSANLEITUNG.md` – Installationsanleitung
