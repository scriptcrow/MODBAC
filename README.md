# 🌡️ MODBAC – Service Tool

![MODBAC Hauptansicht](Modbac.ico)

**Echtzeit-Visualisierung, Datenlogging & Trend-Analyse für Modbus (RTU/TCP) und BACnet (IP/UDP & MBS HTTPS Gateway).**

> **Version:** 2027.01  

---

## 📋 Inhaltsverzeichnis

1. [Überblick & Features](#-überblick--features)
2. [Unterstützte Betriebsmodi](#-unterstützte-betriebsmodi)
3. [Systemvoraussetzungen & Installation](#-systemvoraussetzungen--installation)
4. [Konfigurationsdateien (CSV)](#-konfigurationsdateien-csv)
   - [Modbus Konfiguration (`config.csv`)](#1-modbus-konfiguration-configcsv)
   - [BACnet Konfiguration (`config.csv`)](#2-bacnet-konfiguration-configcsv)
5. [Bedienung & Benutzeroberfläche](#-bedienung--benutzeroberfläche)
6. [Logging & Trend-Export](#-logging--trend-export)
7. [Build / Kompilierung (EXE)](#-build--kompilierung-exe)
8. [Lizenz & Nutzungshinweise](#-lizenz--nutzungshinweise)

---

## 🚀 Überblick & Features

**MODBAC** ist ein spezialisiertes Diagnose- und Visualisierungswerkzeug auf Basis von **Python** und **PyQt6**. Es ermöglicht Servicetechnikern das Auslesen, Überwachen, Beschreiben und Protokollieren von Anlagendaten über gängige Gebäudeautomations-Protokolle hinweg.

* **Multi-Protokoll-Support:** Nahtlose Unterstützung für **Modbus TCP**, **Modbus RTU** (seriell), **BACnet/IP (UDP)** sowie **MBS Universal Gateways (HTTPS-API)**.
* **Multi-Unit-Fähigkeit:** Gleichzeitige Überwachung mehrerer Geräte/Slaves in übersichtlichen, separaten Tabs sowie einer zentralen Gesamtübersicht (*Übersicht*).
* **Interaktive Live-Charts:**
  * Automatisch skalierende analoge Liniendiagramme (2-spaltig angeordnet).
  * Digitale Stufendiagramme (`0`/`1`) und kompakte LED-Statusanzeigen (inkl. automatischer Alarm-Erkennung bei Schlüsselwörtern wie *Alarm*, *Fehler* oder *Failure*).
  * **Hover-Tooltips** mit exaktem Zeitstempel und Messwert.
  * **Zoom-Fenster** per Doppelklick auf jedes beliebige Diagramm (inklusive Live-Aktualisierung).
* **Schreibzugriff (`rw`):** Direktes Setzen von Sollwerten und Schaltbefehlen aus der *Übersicht*-Tabelle heraus (bei BACnet sicher über **Priority 16**).
* **Datenpunkt-Scanner (DP Scan):** Modbus-/BACnet-Datenpunkte scannen, direkt aus der Modus-Auswahl.
* **Robuste Kommunikation:** Einstellbare Timeouts und Wiederholungen; bei Lesefehlern bleibt in den Modbus- und BACnet-UDP-Modi der letzte gültige Wert erhalten.
* **Automatisches Datenlogging:** Kontinuierliche Aufzeichnung aller Messwerte in Zeitstempel-basierte Trend-CSVs sowie vollständige Terminal-Logs.

---

## 🔌 Unterstützte Betriebsmodi

Beim Programmstart steht eine Auswahl aus vier Betriebsmodi und dem Datenpunkt-Scanner zur Verfügung:

| Modus | Protokoll / Schnittstelle | Beschreibung |
| :--- | :--- | :--- |
| **Modbus Live** | Modbus TCP & Modbus RTU | Echtzeit-Polling über Netzwerk (IP) oder serielle Schnittstelle (COM-Port). |
| **BACnet Live – UDP** | BACnet/IP (`BAC0` / `bacpypes3`) | Direkter Unicast-Zugriff auf BACnet-Geräte über UDP (Standardport `47808`), umgeht Firewall-Probleme bei Who-Is/I-Am-Broadcasts. |
| **BACnet Live – MBS** | MBS Gateway HTTPS-API | Abfrage von BACnet-Datenpunkten über die Web-API (`wwwugw.cgi`) eines MBS Gateways (kein UDP-Port nötig; unterstützt Session-ID oder Auto-Login). |
| **Trend CSV** | Offline-Auswertung | Lädt bereits aufgezeichnete `trend_*.csv`-Dateien zur nachträglichen Analyse und Visualisierung. |
| **DP Scan** | Modbus / BACnet | Öffnet den Datenpunkt-Scanner (Modul `dpscan`), ohne Konfigurationsdatei. Nach dem Schließen erscheint wieder die Modus-Auswahl. |

---

## 💻 Systemvoraussetzungen & Installation

### Voraussetzungen

* **Python:** Version **3.13** (getestet mit `3.13.09`).

### Abhängigkeiten installieren

```bash
pip install BAC0 bacpypes3 matplotlib numpy pandas plotly pymodbus pyparsing PyQt6 pyserial requests urllib3 ifaddr
```

Für den DP Scan muss das Modul `dpscan` neben `modbac.py` liegen.

### Programm starten

```bash
python modbac.py
```

---

## 📄 Konfigurationsdateien (CSV)

Die Datenpunkte werden über **Semikolon-getrennte (`;`) CSV-Dateien** definiert (unterstützte Encodings: `UTF-8`, `CP1252`, `Latin-1`, `ISO-8859-1`).

### 1. Modbus Konfiguration (`config.csv`)

Beispielstruktur für Modbus TCP und RTU:

```csv
unitname;ip;com;slaveID;address;register;typ;description;min;max;unit;factor;bms-access;float_endian
Anlage_1;192.168.1.10;;1;100;holding;int16;Zulufttemperatur;0;50;°C;0.1;r;big
Anlage_1;192.168.1.10;;1;102;holding;float;Sollwert Temperatur;15;30;°C;1;rw;big
Anlage_2;;COM3;2;10;coil;digital;Sammelstörung;0;1;;1;r;
```

| Spalte | Beschreibung |
| :--- | :--- |
| `unitname` | Anzeigename des Geräts (bildet einen eigenen Tab). |
| `ip` / `com` | Entweder IP-Adresse für **Modbus TCP** oder COM-Port (z. B. `COM3`) für **Modbus RTU**. |
| `slaveID` | Modbus Unit-/Slave-ID (Standard: `1`). |
| `address` | Register- bzw. Coil-Adresse (0-basiert). |
| `register` | Registertyp: `holding` (FC03/06/16), `input` (FC04), `coil` (FC01/05), `discrete` / `status` (FC02). |
| `typ` | Datentyp: `uint16`, `int16`, `float` / `float32`, `digital` / `bit` (bei Registern wird jeder Wert ungleich `0` als `1` angezeigt). |
| `description` | Klartext-Bezeichnung des Datenpunkts. |
| `min` / `max` | Skalierungsgrenzen für Y-Achse und Eingabefelder. |
| `unit` | Physikalische Einheit (z. B. `°C`, `%`, `bar`). |
| `factor` | Multiplikator beim Lesen (z. B. `0.1` wandelt Rohwert `235` in `23.5` um) und Divisor beim Schreiben. Wirkt nicht auf `float` und `digital`. |
| `bms-access` | `r` = Nur Lesen, `rw` = Lesen & Schreiben (aktiviert Eingabefeld im Übersicht-Tab). |
| `float_endian` | Optional für 32-Bit Floats (Lesen und Schreiben): `big` (AB CD, Standard) oder `little` (Word-Swap CD AB). |

---

### 2. BACnet Konfiguration (`config.csv`)

Beispielstruktur für BACnet/IP (UDP) und MBS Gateway:

```csv
unitname;ip;port;device Instance;address;register;typ;description;min;max;unit;factor;bms-access;local_ip
Kaltwassersatz_1;192.168.1.50;47808;1001;1040;;AI;Vorlauftemperatur;0;40;°C;1;r;
Kaltwassersatz_1;192.168.1.50;47808;1001;2001;;AV;Sollwert Vorlauf;5;20;°C;1;rw;
Kaltwassersatz_1;192.168.1.50;47808;1001;3005;;BI;Alarm Verdichter;0;1;;1;r;
```

| Spalte | Beschreibung |
| :--- | :--- |
| `unitname` | Anzeigename des BACnet-Geräts. |
| `ip` | Ziel-IP-Adresse des BACnet-Controllers bzw. MBS Gateways. |
| `port` | BACnet UDP-Port (Standard: `47808` / `0xBAC0`). |
| `device Instance` | Eindeutige BACnet Device Instance ID des Geräts. |
| `address` | Objekt-Instanznummer (Object Identifier) des Datenpunkts. |
| `typ` | BACnet-Objekttyp: `AI`, `AO`, `AV` (Analog) oder `BI`, `BO`, `BV` (Binär). |
| `factor` | Skalierungsfaktor (`Anzeigewert = Rohwert × factor`, analoge Objekte). Wird im MBS-Modus nicht angewendet. |
| `bms-access` | `r` = Nur Lesen, `rw` = Schreiben erlaubt (nur für `AO`, `AV`, `BO`, `BV` mit Priority `16`). |
| `local_ip` | *(Optional)* Erzwingt eine bestimmte lokale Netzwerkschnittstelle für `BAC0`. |

---

## 🖥️ Bedienung & Benutzeroberfläche

1. **Modus & Dateien wählen:** Über den Assistenten den gewünschten Betriebsmodus, die Konfigurationsdatei (`*.csv`), das Abfrage-Intervall (`1–60 s`) sowie das Anzeige-Zeitfenster (`15 Min` bis `Unbegrenzt`) festlegen. Zusätzlich einstellbar:
   * **Modbus:** serielle RTU-Parameter, TCP-Timeout (Standard `5 s`), Wiederholungen bei Lesefehler (Standard `2`, TCP und RTU).
   * **BACnet UDP:** Timeout (Standard `5 s`) und Wiederholungen (Standard `2`). Nach 3 Timeouts werden die restlichen Punkte der Anlage im laufenden Zyklus übersprungen.
2. **Geräte-Tabs:**
   * **Oben:** Kompakte LED-Übersicht aller digitalen Signale (Grün = `1`/Aktiv, Gelb = `0`/Inaktiv, Rot = Aktiver Alarm).
   * **Unten:** 3-spaltige Ansicht mit digitalen Stufendiagrammen (links) und analogen Trendverläufen (Mitte & Rechts). Trennlinien sind per Maus verschiebbar.
   * **Doppelklick auf einen Chart:** Öffnet ein separates, skalierbares **Zoom-Fenster** mit Live-Aktualisierung.
3. **Übersicht-Tab:** Tabellarische Live-Ansicht aller Datenpunkte über sämtliche Geräte hinweg inklusive direkter Sollwert-Eingabe (`✏️`) für `rw`-Datenpunkte.
4. **Reset / Neu laden:** Trennt alle aktiven Verbindungen sauber und kehrt ohne Neustart der Anwendung zur Modus-Auswahl zurück.
5. **Beenden:** Trennt nach einer Sicherheitsabfrage alle Verbindungen und schließt das Programm.


![MODBAC Benutzeroberfläche1](IMG_20261213_155324.jpg)
![MODBAC Benutzeroberfläche2](IMG_20261213_154539.jpg)
![MODBAC Benutzeroberfläche3](IMG_20261213_154445.jpg)


---

## 📝 Logging & Trend-Export

* **Messwert-Trends:** Im Live-Modus wird automatisch im Verzeichnis der Konfigurationsdatei eine Datei nach dem Schema `trend_<Units>_<YYYYMMDD_HHMMSS>.csv` angelegt. Diese kann jederzeit im Modus **Trend CSV** wieder geladen werden.
* **System- & Fehler-Logs:** Sämtliche Konsolenausgaben, Verbindungsstatus und eventuelle Absturzberichte (`faulthandler`) werden automatisch mit Zeitstempel im Unterordner `Log/LOG_<YYYY-MM-DD_HH-MM-SS>.txt` gespeichert. Logs, die älter als **28 Tage** sind, werden beim Programmstart automatisch bereinigt.

---

## 📦 Build / Kompilierung (EXE)

Für die Auslieferung als eigenständige Windows-Anwendung können **PyInstaller** oder **Nuitka** verwendet werden:

### Mit PyInstaller
```bash
pyinstaller --clean --onedir --console --name Modbac --icon=Modbac.ico --version-file=version.txt --collect-all BAC0 --collect-all bacpypes3 --collect-all ifaddr --add-data "Modbac.ico;." --distpath dist modbac.py
```

### Mit Nuitka
```bash
python -m nuitka --standalone --enable-plugin=pyqt6 --include-data-files=Modbac.ico=Modbac.ico --windows-icon-from-ico=Icon.ico --windows-company-name="Scriptcrow" --windows-product-name="Modbac" --windows-file-version=2.7.0.1 --windows-product-version=2.7.0.1 --windows-file-description="Modbus/BACnet Monitoring Tool" --include-package=BAC0 --include-package-data=BAC0 --include-package=bacpypes3 --include-package-data=bacpypes3 --include-package=ifaddr --windows-console-mode=force --output-filename=Modbac.exe --output-dir=dist modbac.py
```

---

## ⚠️ Lizenz & Nutzungshinweise

* Dieses Werkzeug ist ausschließlich für den Service- und Diagnoseeinsatz bestimmt.
* Eine offene kommerzielle Nutzung mit ISO27001 Zertifizierung ist erlaubt.
* **Eine Weiterverwendung oder der kommerzielle Weiterverkauf als geschlossene Software ist ausgeschlossen.**