#!/usr/bin/env python3

Version = "Monitoring Tool MODBUS RTU/TCP & BACNET IP Version 2027.01"

#Get-ChildItem C:\modbac2026.08 -Recurse | Unblock-File


#pyinstaller --clean --onedir --console --icon=Modbac.ico --collect-all BAC0 --collect-all bacpypes3 --collect-all ifaddr --add-data "Modbac.ico;."  modbac.py

#pyinstaller --clean --onedir --console --name Modbac --icon=Modbac.ico --version-file=version.txt --collect-all BAC0 --collect-all bacpypes3 --collect-all ifaddr --add-data "Modbac.ico;." --distpath dist modbac.py

#pip install nuitka --break-system-packages
#pip install numpy pandas bacpypes bac0 pymodbus pyserial seaborn plotly fastapi uvicorn python-dotenv influxdb-client matplotlib PyQt6 pillow pyinstaller requests ifaddr nuitka

#python -m nuitka --onefile --onefile-tempdir-spec="{PROGRAM_DIR}/cache" --enable-plugin=pyqt6 --include-data-files=Modbac.ico=Modbac.ico --windows-icon-from-ico=Icon.ico --include-package=BAC0 --include-package-data=BAC0 --include-package=bacpypes3 --include-package-data=bacpypes3 --include-package=ifaddr --windows-console-mode=force modbac.py


#python -m nuitka --standalone --enable-plugin=pyqt6 --include-data-files=Modbac.ico=Modbac.ico --windows-icon-from-ico=Icon.ico --windows-company-name="Scriptcrow" --windows-product-name="Modbac" --windows-file-version=2.6.1.2 --windows-product-version=2.6.1.2 --windows-file-description="Modbus/BACnet Monitoring Tool" --include-package=BAC0 --include-package-data=BAC0 --include-package=bacpypes3 --include-package-data=bacpypes3 --include-package=ifaddr --windows-console-mode=force --output-filename=Modbac.exe --output-dir=dist modbac.py

# ── LOG-Datei: gesamte Terminal-Ausgabe zusätzlich mit Zeitstempel mitschreiben ──
import sys
import os
import re
import tempfile
import threading
import faulthandler
import time
from datetime import datetime as _datetime


class _LogSink:
    """Schreibt Terminal-Ausgabe zeilenweise mit Zeitstempel in LOG_<Zeitstempel>.txt."""
    _ANSI = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]')

    def __init__(self):
        self.lock = threading.RLock()
        self.at_line_start = True
        self.path = None
        self.file = None
        self.log_dir = None
        if getattr(sys, 'frozen', False):
            base = os.path.dirname(sys.executable)
        else:
            base = os.path.dirname(os.path.abspath(__file__))
        stamp = _datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        for folder in (base, os.getcwd(), tempfile.gettempdir()):
            try:
                log_dir = os.path.join(folder, 'Log')
                os.makedirs(log_dir, exist_ok=True)
                path = os.path.join(log_dir, f'LOG_{stamp}.txt')
                self.file = open(path, 'a', encoding='utf-8', errors='replace', buffering=1)
                self.path = path
                self.log_dir = log_dir
                break
            except OSError:
                continue
        # Alte LOG-Dateien aufräumen (Log-Ordner + evtl. Altbestand direkt neben dem Programm)
        if self.log_dir:
            self._cleanup_old_logs(self.log_dir, max_age_days=28)
        self._cleanup_old_logs(base, max_age_days=28)

    @staticmethod
    def _cleanup_old_logs(folder, max_age_days=28):
        """Löscht LOG_YYYY-MM-DD_HH-MM-SS.txt-Dateien, die älter als max_age_days (4 Wochen) sind."""
        pattern = re.compile(r'^LOG_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.txt$')
        cutoff = time.time() - max_age_days * 86400
        try:
            names = os.listdir(folder)
        except OSError:
            return
        for name in names:
            if not pattern.match(name):
                continue
            full = os.path.join(folder, name)
            try:
                if os.path.isfile(full) and os.path.getmtime(full) < cutoff:
                    os.remove(full)
            except OSError:
                pass  # Datei in Benutzung o. ä. -> einfach überspringen

    def write(self, text):
        if not self.file or not text:
            return
        try:
            with self.lock:
                text = self._ANSI.sub('', text).replace('\r\n', '\n').replace('\r', '')
                out = []
                for chunk in text.splitlines(keepends=True):
                    if self.at_line_start:
                        out.append(_datetime.now().strftime('[%Y-%m-%d %H:%M:%S] '))
                    out.append(chunk)
                    self.at_line_start = chunk.endswith('\n')
                self.file.write(''.join(out))
        except Exception:
            pass


class _TeeStream:
    """Ersetzt sys.stdout/sys.stderr: Ausgabe geht ans Terminal UND in die LOG-Datei."""
    def __init__(self, original, sink):
        self._orig = original
        self._sink = sink

    def write(self, text):
        if self._orig is not None:
            try:
                self._orig.write(text)
            except UnicodeEncodeError:
                try:
                    self._orig.write(text.encode('ascii', 'replace').decode('ascii'))
                except Exception:
                    pass
            except Exception:
                pass
        self._sink.write(text)
        return len(text)

    def flush(self):
        try:
            if self._orig is not None:
                self._orig.flush()
        except Exception:
            pass

    def isatty(self):
        try:
            return bool(self._orig is not None and self._orig.isatty())
        except Exception:
            return False

    def __getattr__(self, name):
        return getattr(self._orig, name)


_LOG_SINK = _LogSink()
if _LOG_SINK.file:
    sys.stdout = _TeeStream(sys.stdout, _LOG_SINK)
    sys.stderr = _TeeStream(sys.stderr, _LOG_SINK)
    try:
        # harte Abstürze (z.B. in Qt/nativen Modulen) landen ebenfalls in der LOG-Datei
        faulthandler.enable(file=_LOG_SINK.file, all_threads=True)
    except Exception:
        pass
    #print(f"📝 LOG-Datei: {_LOG_SINK.path}")
    #print(f"   Python {sys.version.split()[0]} | {sys.platform} | {os.path.abspath(sys.argv[0]) if sys.argv else ''}")

    import atexit as _atexit
    _atexit.register(lambda: print("⏹  Programmende (LOG geschlossen)"))




# Begrüßung und Programm Start
ascii_art = r"""
    ███╗   ███╗ ██████╗ ██████╗ ██████╗  █████╗  ██████╗
    ████╗ ████║██╔═══██╗██╔══██╗██╔══██╗██╔══██╗██╔════╝
    ██╔████╔██║██║   ██║██║  ██║██████╔╝███████║██║     
    ██║╚██╔╝██║██║   ██║██║  ██║██╔══██╗██╔══██║██║     
    ██║ ╚═╝ ██║╚██████╔╝██████╔╝██████╔╝██║  ██║╚██████╗
    ╚═╝     ╚═╝ ╚═════╝ ╚═════╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝
    """


print(f"\033[1;31;40m  {ascii_art}")

print(f"\033[1;33;40m {Version}")
#print("\033[1;32;40m[INFO] \033[1;34;40m  [https://github.com/scriptcrow/MODBAC] ")
print("""\033[1;32;40m[INFO] \033[1;34;40m OpenSource  GENERAL PUBLIC LICENSE Version 3""")


print("""

\033[1;32;40m[ OK ] \033[1;37;40m Module geladen
\033[1;32;40m[ OK ] \033[1;37;40m [ BAC0 | bacpypes | ipaddress | matplotlib | numpy | pandas 
    plotly | pymodbus | pyparsing | PyQt6 | pyserial | requests ]\n\033[0m""")


print("""\033[1;32;40m[INFO] \033[1;37;41m Alle Status und Fehlermeldungen werden im Terminal ausgegeben und in LOG-Datei gespeichert. \033[0m""")
print(f"\033[1;36;40m📝 LOG-Datei: {_LOG_SINK.path} \033[0m\n")


#-------""" ladebalken im Terminal"""
import shutil

os.system("")  # ANSI unter Windows aktivieren
GRUEN, CYAN, GELB, GRAU, RESET = "\033[32m", "\033[36m", "\033[33m", "\033[90m", "\033[0m"

def track(iterable, description="", width=30, total=None):
    if total is None:
        iterable = list(iterable)
        total = len(iterable)
    start = time.time()
    tty = sys.stdout.isatty()
    last = None

    for i, item in enumerate(iterable, 1):
        yield item
        if not tty:
            continue

        cols = shutil.get_terminal_size().columns
        eta = (time.time() - start) / i * (total - i)
        text = f"{description} "
        info = f" {i / total:4.0%} {i}/{total} ETA {eta:4.1f}s"

        # Balken so schmal machen, dass alles in eine Zeile passt
        bar_w = min(width, cols - len(text) - len(info) - 1)
        if bar_w < 5:                      # Beschreibung kürzen, falls nötig
            text = text[: max(0, cols - len(info) - 7)] + " "
            bar_w = 5
        done = int(bar_w * i / total)

        # nur neu zeichnen, wenn sich etwas ändert
        state = (done, int(eta), i)
        if state == last and i != total:
            continue
        last = state

        farbe = GRUEN if i == total else CYAN
        sys.stdout.write(
            f"\r\033[K{text}{farbe}{'█' * done}{GRAU}{'░' * (bar_w - done)}{RESET}"
            f"{GELB}{info[:6]}{RESET}{info[6:]}"
        )
        sys.stdout.flush()

    if tty:
        sys.stdout.write("\n")

for step in track(range(10), description="MODBAC wird gestartet..."):
    time.sleep(0.5)


#import sys
#import os
import csv
import threading
import time
import logging
import requests
import urllib3





# ── BAC0 Logging-Spam unterdrücken (vor BAC0-Import!) ────────────────────────
logging.getLogger('BAC0').setLevel(logging.ERROR)
logging.getLogger('bac0').setLevel(logging.ERROR)
logging.getLogger('bacpypes3').setLevel(logging.ERROR)
logging.getLogger('asyncio').setLevel(logging.ERROR)

# ── Windows-Fix: SO_REUSEPORT nicht unterstützt → bacpypes3 patchen ──────────
if sys.platform == 'win32':
    import asyncio as _asyncio
    _OrigProactor = getattr(_asyncio, 'ProactorEventLoop', None)
    if _OrigProactor:
        _orig_cdp = _OrigProactor.create_datagram_endpoint
        async def _win_cdp(self, protocol_factory, **kwargs):
            kwargs.pop('reuse_port', None)   # Windows kennt SO_REUSEPORT nicht
            return await _orig_cdp(self, protocol_factory, **kwargs)
        _OrigProactor.create_datagram_endpoint = _win_cdp
        #print("✅ Windows reuse_port Patch angewendet.\n\n >>>INFO--Unter Linux/macOS erlaubt die Option reuse_port=True (Socket-Option SO_REUSEPORT), dass mehrere Prozesse denselben UDP-Port gleichzeitig anbinden. Windows unterstützt SO_REUSEPORT jedoch nicht. ")

import BAC0
from datetime import datetime
from collections import deque
from pathlib import Path
import pandas as pd
import numpy as np
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QTabWidget, QLabel, QTreeWidget, 
                            QTreeWidgetItem, QDialog, QPushButton, QDialogButtonBox,
                            QMessageBox, QTableWidget, QTableWidgetItem, QHeaderView,
                            QGridLayout, QScrollArea, QSpinBox, QDoubleSpinBox,
                            QProgressBar, QSizePolicy, QFormLayout, QComboBox, QSplitter)
from PyQt6.QtCore import Qt, pyqtSignal, QThread, QTimer, QEventLoop
from PyQt6.QtGui import QColor, QFont, QIcon
from PyQt6.QtWidgets import QFileDialog
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from matplotlib.animation import FuncAnimation
from pymodbus.client import ModbusTcpClient, ModbusSerialClient
from pymodbus.exceptions import ModbusException



logging.basicConfig(level=logging.ERROR)

# Alle BAC0 / bacpypes3 Logger explizit auf ERROR setzen
for _log_name in ('BAC0', 'bac0', 'bacpypes3', 'bacpypes', 'asyncio',
                  'BAC0.core', 'BAC0.scripts', 'BAC0.tasks',
                  'bacpypes3.ipv4', 'bacpypes3.comm'):
    logging.getLogger(_log_name).setLevel(logging.ERROR)

# ── BACnet Konfiguration ─────────────────────────────────────────────────────
BACNET_OBJ_TYPE_MAP = {
    'AI': 'analogInput',
    'AO': 'analogOutput',
    'AV': 'analogValue',
    'BI': 'binaryInput',
    'BO': 'binaryOutput',
    'BV': 'binaryValue',
}
BACNET_DIGITAL_TYPES  = {'BI', 'BO', 'BV'}
MODBUS_DIGITAL_TYPES  = {'digital', 'bit'}   # Modbus-Typ-Spalte: 'digital' oder 'bit' (case-insensitive)
HISTORY_MAX_RECORDS_PER_UNIT = 100000         # Begrenzung der Live-Historie je Unit (Speicherleck-Schutz)


def _point_float_endian(point):
    """float_endian tolerant aus einer CSV-Zeile lesen (Gross-/Kleinschreibung, Leerzeichen, '_' egal)."""
    for k, v in point.items():
        if isinstance(k, str) and k.lower().replace(' ', '').replace('_', '') == 'floatendian':
            if isinstance(v, str) and v.strip():
                return v.strip().lower()
            return 'big'
    return 'big'


def _regs_to_float(r0, r1, endian='big'):
    """Zwei Modbus-Register -> float32. Gleiche Logik wie beim Schreiben:
    big = '>' (AB CD), alles andere = '<' (Word-Swap CD AB)."""
    import struct as _st
    fmt = '>' if endian == 'big' else '<'
    return _st.unpack(f'{fmt}f', _st.pack(f'{fmt}HH', r0, r1))[0]
BACNET_WRITABLE_TYPES = {'AO', 'AV', 'BO', 'BV'}


def check_udp_port(port):
    """Prüft ob ein UDP-Port lokal gebunden werden kann"""
    import socket as _sock  # Lokaler Import
    try:
        sock = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        
        
        sock.setsockopt(_sock.SOL_SOCKET, _sock.SO_REUSEADDR, 1)
        sock.settimeout(2)
        sock.bind(('', port))
        sock.close()
        return True, None
    except OSError as e:
        return False, str(e)


class ModeSelectionDialog(QDialog):
    """Dialog zur Auswahl zwischen Live-Daten oder Trend CSV"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Modbus / BACnet Visualisierung - Modus Auswahl")
        self.setGeometry(100, 100, 540, 440)
        self.selected_mode = None
        
        layout = QVBoxLayout()
        
        title = QLabel("Wähle einen Modus:")
        title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        layout.addWidget(title)
        
        info_label = QLabel(
            "Modbus Live:        Echtzeit-Verbindung zu Modbus TCP / RTU Geräten\n"
            "BACnet Live UDP:    Echtzeit-Verbindung zu BACnet IP Geräten (UDP/BAC0)\n"
            "BACnet Live MBS:    BACnet über MBS Gateway HTTPS-API (kein UDP nötig)\n"
            "Trend CSV:          Historische Daten aus gespeicherter CSV-Datei laden\n"
            "DP Scan:            Modbus / BACnet Datenpunkte scannen"
        )
        info_label.setStyleSheet("background-color: #F5F5F5; color: #000000; font-size: 11px; padding: 6px;")
        layout.addWidget(info_label)
        
        self.btn_live = QPushButton("Modbus Live Visualisierung")
        self.btn_live.setStyleSheet("background-color: #038632; color: white; font-size: 14px; padding: 15px; border-radius: 5px; font-weight: bold;")
        self.btn_live.clicked.connect(self.select_live)
        layout.addWidget(self.btn_live)

        self.btn_bacnet = QPushButton("BACnet Live  –  UDP  (BAC0)")
        self.btn_bacnet.setStyleSheet("background-color: #CB06B7; color: white; font-size: 14px; padding: 15px; border-radius: 5px; font-weight: bold;")
        self.btn_bacnet.clicked.connect(self.select_bacnet)
        layout.addWidget(self.btn_bacnet)

        self.btn_bacnet_mbs = QPushButton("BACnet Live  –  MBS Gateway HTTPS")
        self.btn_bacnet_mbs.setStyleSheet("background-color: #FD5910; color: white; font-size: 14px; padding: 15px; border-radius: 5px; font-weight: bold;")
        self.btn_bacnet_mbs.clicked.connect(self.select_bacnet_mbs)
        layout.addWidget(self.btn_bacnet_mbs)

        self.btn_trend = QPushButton("📊 Visualisierung aus Trend CSV")
        self.btn_trend.setStyleSheet("background-color: #2F10FD; color: white; font-size: 14px; padding: 15px; border-radius: 5px; font-weight: bold;")
        self.btn_trend.clicked.connect(self.select_trend)
        layout.addWidget(self.btn_trend)

        self.btn_modscan = QPushButton("🔍 DP Scan  –  Datenpunkt-Scanner")
        self.btn_modscan.setStyleSheet("background-color: #E2F605; color: black; font-size: 14px; padding: 15px; border-radius: 5px; font-weight: bold;")
        self.btn_modscan.clicked.connect(self.select_modscan)
        layout.addWidget(self.btn_modscan)
        
        layout.addStretch()
        self.setLayout(layout)
    
    def select_live(self):
        self.selected_mode = "live"
        self.accept()

    def select_bacnet(self):
        self.selected_mode = "bacnet_live"
        self.accept()

    def select_bacnet_mbs(self):
        self.selected_mode = "bacnet_mbs"
        self.accept()

    def select_trend(self):
        self.selected_mode = "trend"
        self.accept()

    def select_modscan(self):
        self.selected_mode = "dpscan"
        self.accept()



class PollIntervalDialog(QDialog):
    """Dialog zur Eingabe des Poll-Intervalls und (optional) der seriellen RTU-Einstellungen"""

    # Auswahl für das Anzeige-Zeitfenster der Trend-Charts (Minuten, None = alles)
    DISPLAY_WINDOWS = [
        ("15 Minuten", 15), ("30 Minuten", 30), ("60 Minuten", 60),
        ("120 Minuten", 120), ("240 Minuten (4h)", 240),
        ("360 Minuten (6h)", 360), ("480 Minuten (8h)", 480),
        ("720 Minuten (12h)", 720), ("Alle (unbegrenzt)", None),
    ]
    # Alle gängigen Modbus-RTU-Baudraten
    BAUDRATES = [1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200]
    # pyserial-Paritäten: None, Even, Odd, Mark, Space
    PARITIES = [('N – None', 'N'), ('E – Even', 'E'), ('O – Odd', 'O'),
                ('M – Mark', 'M'), ('S – Space', 'S')]
    BYTESIZES = [5, 6, 7, 8]
    STOPBITS = [1, 1.5, 2]

    def __init__(self, parent=None, show_serial_settings=False, show_poll_interval=True,
                 show_bacnet_settings=False):
        super().__init__(parent)
        self.setWindowTitle("Poll-Intervall" if show_poll_interval else "Anzeige-Zeitfenster")
        self.show_serial_settings = show_serial_settings
        self.show_poll_interval = show_poll_interval
        self.show_bacnet_settings = show_bacnet_settings
        base_height = 200 if not show_serial_settings else 530
        if not show_poll_interval:
            base_height -= 70
        if show_bacnet_settings:
            base_height += 120
        self.setGeometry(100, 100, 400, base_height)
        self.interval = 5
        #self.setStyleSheet("background-color: #A2A2A2; color: #000000;") #dunkleres grau, schwarze schrift

        layout = QVBoxLayout()

        # ── Anzeige-Zeitfenster (erste Zeile, Standard 120 Minuten) ────────
        window_label = QLabel("Anzeige-Zeitfenster der Trend-Charts:")
        window_label.setFont(QFont("Arial", 11))
        layout.addWidget(window_label)

        self.display_window_combo = QComboBox()
        for label_txt, minutes in self.DISPLAY_WINDOWS:
            self.display_window_combo.addItem(label_txt, minutes)
        # Standard: 120 Minuten
        default_index = next(i for i, (_, m) in enumerate(self.DISPLAY_WINDOWS) if m == 120)
        self.display_window_combo.setCurrentIndex(default_index)
        layout.addWidget(self.display_window_combo)

        self.spinbox = QSpinBox()
        self.spinbox.setMinimum(1)
        self.spinbox.setMaximum(60)
        self.spinbox.setValue(5)
        self.spinbox.setSuffix(" Sekunden")

        if show_poll_interval:
            label = QLabel("Gib das Abfrage-Intervall in Sekunden ein:")
            label.setFont(QFont("Arial", 11))
            layout.addWidget(label)
            layout.addWidget(self.spinbox)

        if show_serial_settings:
            serial_label = QLabel("Serielle Verbindungseinstellungen (RTU):")
            serial_label.setFont(QFont("Arial", 11, QFont.Weight.Bold))
            layout.addWidget(serial_label)

            form = QFormLayout()

            # Baudrate – Standard: 9600
            self.baudrate_combo = QComboBox()
            for rate in self.BAUDRATES:
                self.baudrate_combo.addItem(str(rate), rate)
            self.baudrate_combo.setCurrentIndex(self.BAUDRATES.index(9600))
            form.addRow("Baudrate:", self.baudrate_combo)

            # Datenbits – Standard: 8
            self.bytesize_combo = QComboBox()
            for size in self.BYTESIZES:
                self.bytesize_combo.addItem(str(size), size)
            self.bytesize_combo.setCurrentIndex(self.BYTESIZES.index(8))
            form.addRow("Datenbits:", self.bytesize_combo)

            # Parität – Standard: 'N'
            self.parity_combo = QComboBox()
            for label_txt, code in self.PARITIES:
                self.parity_combo.addItem(label_txt, code)
            self.parity_combo.setCurrentIndex(0)  # 'N'
            form.addRow("Parität:", self.parity_combo)

            # Stopbits – Standard: 1
            self.stopbits_combo = QComboBox()
            for sb in self.STOPBITS:
                self.stopbits_combo.addItem(str(sb), sb)
            self.stopbits_combo.setCurrentIndex(self.STOPBITS.index(1))
            form.addRow("Stopbits:", self.stopbits_combo)

            # Timeout – Standard: 2 Sekunden
            self.timeout_spinbox = QDoubleSpinBox()
            self.timeout_spinbox.setMinimum(0.1)
            self.timeout_spinbox.setMaximum(60.0)
            self.timeout_spinbox.setSingleStep(0.5)
            self.timeout_spinbox.setValue(2.0)
            self.timeout_spinbox.setSuffix(" Sekunden")
            form.addRow("Timeout:", self.timeout_spinbox)

            layout.addLayout(form)

            # ── TCP-Einstellungen (Gateway / Gerät per Modbus TCP) ──────────
            tcp_label = QLabel("TCP-Verbindungseinstellungen:")
            tcp_label.setFont(QFont("Arial", 11, QFont.Weight.Bold))
            layout.addWidget(tcp_label)

            tcp_form = QFormLayout()

            # TCP-Timeout – Standard: 5 Sekunden (pymodbus-Standard wäre 3)
            self.tcp_timeout_spinbox = QDoubleSpinBox()
            self.tcp_timeout_spinbox.setMinimum(0.5)
            self.tcp_timeout_spinbox.setMaximum(60.0)
            self.tcp_timeout_spinbox.setSingleStep(0.5)
            self.tcp_timeout_spinbox.setValue(5.0)
            self.tcp_timeout_spinbox.setSuffix(" Sekunden")
            tcp_form.addRow("TCP-Timeout:", self.tcp_timeout_spinbox)

            # Wiederholungen bei Lesefehler (gilt für TCP und RTU) – Standard: 2
            self.read_retries_spinbox = QSpinBox()
            self.read_retries_spinbox.setMinimum(0)
            self.read_retries_spinbox.setMaximum(10)
            self.read_retries_spinbox.setValue(2)
            tcp_form.addRow("Wiederholungen bei Lesefehler:", self.read_retries_spinbox)

            layout.addLayout(tcp_form)

        if show_bacnet_settings:
            bac_label = QLabel("BACnet-Verbindungseinstellungen:")
            bac_label.setFont(QFont("Arial", 11, QFont.Weight.Bold))
            layout.addWidget(bac_label)

            bac_form = QFormLayout()

            # Timeout pro Abfrage – Standard: 5 Sekunden
            self.bacnet_timeout_spinbox = QDoubleSpinBox()
            self.bacnet_timeout_spinbox.setMinimum(1.0)
            self.bacnet_timeout_spinbox.setMaximum(60.0)
            self.bacnet_timeout_spinbox.setSingleStep(0.5)
            self.bacnet_timeout_spinbox.setValue(5.0)
            self.bacnet_timeout_spinbox.setSuffix(" Sekunden")
            bac_form.addRow("BACnet-Timeout:", self.bacnet_timeout_spinbox)

            # Wiederholungen pro Abfrage – Standard: 2
            self.bacnet_retries_spinbox = QSpinBox()
            self.bacnet_retries_spinbox.setMinimum(0)
            self.bacnet_retries_spinbox.setMaximum(10)
            self.bacnet_retries_spinbox.setValue(2)
            bac_form.addRow("Wiederholungen bei Lesefehler:", self.bacnet_retries_spinbox)

            layout.addLayout(bac_form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | 
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
        self.setLayout(layout)
    
    def get_interval(self):
        return self.spinbox.value()

    def get_display_window(self):
        """Liefert das gewählte Anzeige-Zeitfenster in Minuten, oder None für 'Alle'."""
        return self.display_window_combo.currentData()

    def get_bacnet_settings(self):
        """Liefert Timeout (s pro Abfrage) und Wiederholungen für BACnet als dict."""
        if not self.show_bacnet_settings:
            return {'timeout': 5.0, 'retries': 2}
        return {
            'timeout': self.bacnet_timeout_spinbox.value(),
            'retries': self.bacnet_retries_spinbox.value(),
        }

    def get_serial_settings(self):
        """Liefert die gewählten seriellen RTU-Einstellungen als dict.
        Wenn der Dialog ohne show_serial_settings=True erzeugt wurde,
        werden die Standardwerte zurückgegeben."""
        if not self.show_serial_settings:
            return {
                'baudrate': 9600,
                'stopbits': 1,
                'bytesize': 8,
                'parity': 'N',
                'timeout': 2,
                'tcp_timeout': 5.0,
                'tcp_retries': 2,
            }
        return {
            'baudrate': self.baudrate_combo.currentData(),
            'stopbits': self.stopbits_combo.currentData(),
            'bytesize': self.bytesize_combo.currentData(),
            'parity': self.parity_combo.currentData(),
            'timeout': self.timeout_spinbox.value(),
            'tcp_timeout': self.tcp_timeout_spinbox.value(),
            'tcp_retries': self.read_retries_spinbox.value(),
        }

class FileSelectionDialog(QDialog):
    """Dialog zur Auswahl von Dateien über einen Baum"""
    def __init__(self, parent=None, file_extension="csv", title="Datei auswählen"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setGeometry(100, 100, 600, 500)
        #self.setStyleSheet("background-color: #A2A2A2; color: #000000;")
        self.selected_file = None
        
        layout = QVBoxLayout()
        
        label = QLabel(f"Wähle eine {file_extension.upper()} Datei:")
        label.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        layout.addWidget(label)
        
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Dateiname"])
        self.tree.itemDoubleClicked.connect(self.on_item_selected)
        layout.addWidget(self.tree)
        
        self.populate_tree(Path.cwd(), file_extension)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | 
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
        self.setLayout(layout)
    
    def populate_tree(self, root_path, file_extension):
        """Füllt den Baum mit Dateien"""
        self.file_items = {}
        # FIX: Validierung des root_path
        root = Path(root_path)
        if not root.exists():
            print(f"❌ Verzeichnis existiert nicht: {root_path}")
            QTreeWidgetItem(self.tree, ["❌ Fehler: Pfad nicht gefunden!"])
            return
        if not root.is_dir():
            print(f"❌ Kein Verzeichnis: {root_path}")
            QTreeWidgetItem(self.tree, ["❌ Fehler: Kein Verzeichnis!"])
            return
        try:
            self.add_directory_to_tree(self.tree, root, file_extension)
        except Exception as e:
            print(f"❌ Fehler beim Auffüllen des Baums: {e}")
    
    def add_directory_to_tree(self, parent, path, file_extension):
        """Rekursiv Verzeichnisse und Dateien hinzufügen"""
        try:
            for item in sorted(path.iterdir()):
                if item.is_dir() and not item.name.startswith('.'):
                    folder_item = QTreeWidgetItem(parent, [f"📁 {item.name}"])
                    self.add_directory_to_tree(folder_item, item, file_extension)
                elif item.is_file() and item.suffix.lower() == f".{file_extension}":
                    file_item = QTreeWidgetItem(parent, [f"📄 {item.name}"])
                    self.file_items[id(file_item)] = str(item)
                    file_item.setData(0, Qt.ItemDataRole.UserRole, str(item))
        except PermissionError:
            pass
    
    def on_item_selected(self, item, column):
        """Wird aufgerufen, wenn eine Datei doppelgeklickt wird"""
        file_path = item.data(0, Qt.ItemDataRole.UserRole)
        if file_path and os.path.isfile(file_path):
            self.selected_file = file_path
            self.accept()

    def accept(self):
        """Wird aufgerufen wenn OK gedrückt wird – nutzt markiertes Element"""
        if not self.selected_file:
            current = self.tree.currentItem()
            if current:
                file_path = current.data(0, Qt.ItemDataRole.UserRole)
                if file_path and os.path.isfile(file_path):
                    self.selected_file = file_path
        super().accept()

    def get_selected_file(self):
        return self.selected_file

class ModbusConfig:
    """Klasse zum Parsen der Modbus-Konfiguration"""
    def __init__(self, csv_path):
        self.csv_path = csv_path
        self.data = []
        self.load_config()
    
    def load_config(self):
        """Lädt die CSV-Konfiguration - versucht verschiedene Encodings"""
        encodings = ['utf-8', 'cp1252', 'latin-1', 'iso-8859-1']
        for encoding in encodings:
            try:
                with open(self.csv_path, 'r', encoding=encoding) as f:
                    reader = csv.DictReader(f, delimiter=';')
                    self.data = list(reader)
                print(f"✅ Konfiguration geladen: {len(self.data)} Datenpunkte (Encoding: {encoding})")
                return
            except UnicodeDecodeError:
                continue
            except Exception as e:
                print(f"❌ Fehler beim Laden der Konfiguration: {e}")
                return
        print("❌ Konnte CSV mit keinem Encoding lesen!")
    
    def get_units(self):
        """Gibt alle Unit-Namen mit bereinigten Werten.
        Gruppiert nach (unitname, slaveID) – bei mehreren Slave-IDs pro
        Unitname erhält jede eine eigene Einheit mit Suffix '(ID:X)'."""
        # Erster Durchlauf: alle (unitname, slaveID)-Paare sammeln
        raw_entries = []
        for row in self.data:
            cleaned = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
            unit_name = cleaned.get('unitname', '')
            if not unit_name:
                continue
            raw_entries.append(cleaned)

        # Welche unitnames haben mehr als eine slaveID?
        from collections import defaultdict
        slave_ids_per_unit = defaultdict(set)
        for entry in raw_entries:
            slave_ids_per_unit[entry.get('unitname', '')].add(entry.get('slaveID', '1'))

        units = {}
        for cleaned in raw_entries:
            unit_name = cleaned.get('unitname', '')
            slave_id  = cleaned.get('slaveID', '1')

            # Schlüssel: mit ID-Suffix wenn mehrere Slave-IDs für diesen Unitnamen
            if len(slave_ids_per_unit[unit_name]) > 1:
                key = f"{unit_name} (ID:{slave_id})"
            else:
                key = unit_name

            if key not in units:
                units[key] = {
                    'ip':       cleaned.get('ip', ''),
                    'com':      cleaned.get('com', ''),
                    'slave_id': slave_id,
                    'protocol': 'modbus',
                    'datapoints': []
                }
            units[key]['datapoints'].append(cleaned)
        return units

def _interruptible_sleep(owner, seconds):
    """Schlaeft in 100-ms-Schritten und bricht ab, sobald owner.running False wird.
    Damit reagiert ein Reader-Thread sofort auf stop() (wichtig fuer Reset)."""
    end = time.monotonic() + float(seconds)
    while getattr(owner, 'running', False) and time.monotonic() < end:
        time.sleep(0.1)



class _LockedClient:
    """Serialisiert alle Aufrufe auf einen pymodbus-Client.
    Reader-Thread (Lesen) und Schreibzugriffe aus der GUI nutzen denselben Client –
    pymodbus-Clients sind nicht thread-sicher, daher ein Lock pro Aufruf."""
    def __init__(self, client):
        object.__setattr__(self, '_client', client)
        object.__setattr__(self, '_lock', threading.RLock())

    def __getattr__(self, name):
        attr = getattr(object.__getattribute__(self, '_client'), name)
        if callable(attr):
            lock = object.__getattribute__(self, '_lock')
            def _locked(*args, **kwargs):
                with lock:
                    return attr(*args, **kwargs)
            return _locked
        return attr

    def __setattr__(self, name, value):
        setattr(object.__getattribute__(self, '_client'), name, value)


class ModbusReader(QThread):
    """Thread zum Auslesen von Modbus-Daten"""
    data_updated = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)
    
    def __init__(self, config, poll_interval, serial_settings=None):
        super().__init__()
        self.config = config
        self.poll_interval = poll_interval
        # Standardwerte, falls keine (oder unvollständige) Einstellungen übergeben wurden
        self.serial_settings = {
            'baudrate': 9600,
            'stopbits': 1,
            'bytesize': 8,
            'parity': 'N',
            'timeout': 2,
            'tcp_timeout': 5.0,
            'tcp_retries': 2,
        }
        if serial_settings:
            self.serial_settings.update(serial_settings)
        # Wiederholungen pro Abfrage (überschreibt die Klassenvorgabe READ_RETRIES)
        self.READ_RETRIES = int(self.serial_settings['tcp_retries'])
        self.running = True
        self.clients = {}          # {(type, address): client_info}
        self.unit_mapping = {}     # {unit_name: (client_key, device_id)}
        self._last_good = {}       # {(unit, description): letzter gültiger Rohwert}
        self._read_failed = False
        self._last_err = None
        self.initialize_clients()
    
    def initialize_clients(self):
        """Initialisiert Modbus-Clients – ein Client pro COM-Port oder IP"""
        units = self.config.get_units()
        
        # Gruppiere Units nach COM-Port oder IP
        grouped = {}
        for unit_name, unit_info in units.items():
            try:
                slave_id = int(float(unit_info.get('slave_id', 1) or 1))
            except (TypeError, ValueError):
                print(f"⚠️ Ungültige slaveID '{unit_info.get('slave_id')}' bei '{unit_name}' → verwende 1")
                slave_id = 1
            if unit_info.get('ip'):
                key = ('tcp', unit_info['ip'])
            elif unit_info.get('com'):
                key = ('rtu', unit_info['com'])
            else:
                continue
            if key not in grouped:
                grouped[key] = []
            grouped[key].append((unit_name, unit_info, slave_id))
        
        # Erstelle einen Client pro Port/IP
        for (conn_type, address), units_list in grouped.items():
            try:
                if conn_type == 'tcp':
                    print(f"📡 Initialisiere TCP Client für {address} "
                          f"(Timeout {self.serial_settings['tcp_timeout']} s, "
                          f"Wiederholungen {self.READ_RETRIES})")
                    # Timeout einstellbar; pymodbus-interne Wiederholungen auf 1 begrenzt,
                    # damit sich die Wartezeit mit READ_RETRIES nicht vervielfacht.
                    client = ModbusTcpClient(
                        host=address,
                        timeout=self.serial_settings['tcp_timeout'],
                        retries=1
                    )
                    client_key = ('tcp', address)
                else:  # RTU
                    print(f"📡 Initialisiere RTU Client für {address}")
                    client = ModbusSerialClient(
                        port=address,
                        baudrate=self.serial_settings['baudrate'],
                        stopbits=self.serial_settings['stopbits'],
                        bytesize=self.serial_settings['bytesize'],
                        parity=self.serial_settings['parity'],
                        timeout=self.serial_settings['timeout']
                    )
                    client_key = ('rtu', address)
                
                self.clients[client_key] = {
                    'type': conn_type,
                    'client': _LockedClient(client),
                    'address': address
                }
                
                # Registriere alle Units für diesen Client
                for unit_name, unit_info, slave_id in units_list:
                    self.unit_mapping[unit_name] = (client_key, slave_id)
                    print(f"  ✓ Unit '{unit_name}' → Client({address}) Device-ID={slave_id}")
                    
            except Exception as e:
                print(f"❌ Fehler beim Erstellen des Clients für {address}: {e}")
                import traceback
                traceback.print_exc()
    
    # ── Lesen mit Wiederholung (Gateways antworten sporadisch mit Fehler/Busy) ──
    READ_RETRIES     = 2      # zusätzliche Versuche pro Datenpunkt
    READ_RETRY_DELAY = 0.2    # Sekunden zwischen den Versuchen
    READ_GAP         = 0.0    # Pause (s) vor jeder Abfrage; z.B. 0.03 falls das Gateway überlastet ist

    def _rd(self, client, fname, **kw):
        """Führt einen Modbus-Lesebefehl aus und wiederholt ihn bei Fehlern.
        Exception-Code 1/2/3 (Illegal Function/Address/Value) ist endgültig → keine Wiederholung.
        Setzt self._read_failed / self._last_err für die Auswertung in run()."""
        if self.READ_GAP:
            time.sleep(self.READ_GAP)
        res = None
        err = None
        for attempt in range(self.READ_RETRIES + 1):
            try:
                res = getattr(client, fname)(**kw)
                if res is not None and not (hasattr(res, 'isError') and res.isError()):
                    self._read_failed = False
                    self._last_err = None
                    return res
                code = getattr(res, 'exception_code', None)
                err = f"Exception-Code {code}" if code is not None else f"keine/ungültige Antwort ({res!r})"
                if code in (1, 2, 3):
                    break
            except Exception as ex:
                res = None
                err = f"{type(ex).__name__}: {ex}"
            if attempt < self.READ_RETRIES and self.running:
                _interruptible_sleep(self, self.READ_RETRY_DELAY)
        self._read_failed = True
        self._last_err = err
        return res

    def run(self):
        """Liest kontinuierlich Daten aus"""
        print("🟢 ModbusReader Thread gestartet")
        first_run = True
        
        while self.running:
            try:
                data = {}
                units = self.config.get_units()
                
                for unit_name, unit_info in units.items():
                    if unit_name not in self.unit_mapping:
                        if first_run:
                            print(f"⚠️  Kein Mapping für {unit_name}")
                        continue
                    
                    client_key, device_id = self.unit_mapping[unit_name]
                    
                    if client_key not in self.clients:
                        if first_run:
                            print(f"⚠️  Kein Client für {client_key}")
                        continue
                    
                    client_info = self.clients[client_key]
                    client = client_info['client']
                    
                    try:
                        if not client.connect():
                            if first_run:
                                print(f"❌ Verbindung zu {unit_name} ({client_info['address']}) fehlgeschlagen")
                            self.error_occurred.emit(f"⚠️ Verbindung zu {unit_name} ({client_info['address']}) fehlgeschlagen")
                            continue
                        
                        if first_run:
                            print(f"✅ Verbindung zu {unit_name} ({client_info['address']}) Device-ID={device_id} erfolgreich")
                        
                        unit_data = {}
                        for point in unit_info['datapoints']:
                            # Vorbelegen, damit der except-Handler nie auf undefinierte Namen zugreift
                            address = point.get('address', 0)
                            description = point.get('description') or f'Point_{address}'
                            try:
                                address = int(point.get('address', 0))
                                register_type = point.get('register', 'holding').lower()
                                # "status" ist Alias für "discrete"
                                if register_type == 'status':
                                    register_type = 'discrete'
                                data_type = point.get('typ', 'uint16').lower()
                                description = point.get('description', f'Point_{address}')
                                
                                value = 0
                                self._read_failed = False
                                
                                # Modbus Register auslesen – device_id wird bei JEDEM Call übergeben
                                try:
                                    import struct
                                    is_float  = data_type in ('float', 'float32', 'ieee754', 'analog_float')
                                    is_int16  = data_type == 'int16'
                                    count = 2 if is_float else 1

                                    def decode_register(raw_reg):
                                        if is_int16:
                                            return int(struct.unpack('>h', struct.pack('>H', raw_reg))[0])
                                        return int(raw_reg)

                                    if register_type == 'coil':
                                        # FC01: Coil lesen
                                        result = self._rd(client, 'read_coils', address=address, count=1, device_id=device_id)
                                        if result is None or (hasattr(result, 'isError') and result.isError()):
                                            # Fallback FC02: Discrete Input
                                            result = self._rd(client, 'read_discrete_inputs', address=address, count=1, device_id=device_id)
                                            if result is None or (hasattr(result, 'isError') and result.isError()):
                                                value = 0
                                            elif hasattr(result, 'bits') and len(result.bits) > 0:
                                                value = int(result.bits[0])
                                                if first_run:
                                                    print(f"  ✓ {description} @{address}: {value} (als Discrete Input)")
                                            else:
                                                value = 0
                                        elif hasattr(result, 'bits') and len(result.bits) > 0:
                                            value = int(result.bits[0])
                                        else:
                                            value = 0

                                    elif register_type == 'discrete':
                                        # FC02: Discrete Input (digital, 1-bit, read-only)
                                        result = self._rd(client, 'read_discrete_inputs', address=address, count=1, device_id=device_id)
                                        if result is None or (hasattr(result, 'isError') and result.isError()):
                                            value = 0
                                        elif hasattr(result, 'bits') and len(result.bits) > 0:
                                            value = int(result.bits[0])
                                        else:
                                            value = 0

                                    elif register_type == 'input':
                                        # FC04: Input Register (analog 16-bit, read-only)
                                        result = self._rd(client, 'read_input_registers', address=address, count=count, device_id=device_id)
                                        if result is None or (hasattr(result, 'isError') and result.isError()):
                                            value = 0
                                        elif hasattr(result, 'registers') and len(result.registers) >= count:
                                            if is_float:
                                                # FIX: Bessere Float-Fehlerbehandlung
                                                try:
                                                    if len(result.registers) < 2:
                                                        if first_run:
                                                            print(f"  ⚠️  Float '{description}' benötigt 2 Register, erhalten: {len(result.registers)}")
                                                        value = 0.0
                                                    else:
                                                        raw_float = _regs_to_float(result.registers[0], result.registers[1],
                                                                                   _point_float_endian(point))
                                                        if not (-1e6 < raw_float < 1e6):
                                                            if first_run:
                                                                print(f"  ⚠️  Float {raw_float} außerhalb [-1e6, 1e6] → 0.0")
                                                            value = 0.0
                                                        else:
                                                            value = round(raw_float, 2)
                                                except struct.error as se:
                                                    if first_run:
                                                        print(f"  ⚠️  Struct-Fehler '{description}': {se}")
                                                    value = 0.0
                                                except Exception as e:
                                                    if first_run:
                                                        print(f"  ⚠️  Float-Fehler '{description}': {e}")
                                                    value = 0.0
                                            else:
                                                value = decode_register(result.registers[0])
                                        else:
                                            value = 0

                                    else:  # holding (FC03, read+write)
                                        result = self._rd(client, 'read_holding_registers', address=address, count=count, device_id=device_id)
                                        if result is None or (hasattr(result, 'isError') and result.isError()):
                                            value = 0
                                        elif hasattr(result, 'registers') and len(result.registers) >= count:
                                            if is_float:
                                                try:
                                                    value = round(_regs_to_float(result.registers[0], result.registers[1],
                                                                                 _point_float_endian(point)), 2)
                                                    if not (-1e6 < value < 1e6):
                                                        value = 0.0
                                                except Exception:
                                                    value = 0.0
                                            else:
                                                value = decode_register(result.registers[0])
                                        else:
                                            print(f"  ⚠️ Leere Antwort Holding Reg {address}")
                                            value = 0

                                except Exception as read_error:
                                    print(f"  ⚠️ Fehler beim Lesen von {description}: {read_error}")
                                    value = 0
                                    self._read_failed = True
                                    self._last_err = f"{type(read_error).__name__}: {read_error}"

                                # Lesefehler → letzten gültigen Rohwert halten statt 0 einzutragen
                                read_failed = self._read_failed
                                lg_key = (unit_name, description)
                                if read_failed:
                                    if lg_key in self._last_good:
                                        value = self._last_good[lg_key]
                                        hold_txt = "letzter Wert gehalten"
                                    else:
                                        hold_txt = "kein Vorwert → 0"
                                    print(f"  ⚠️ {datetime.now():%H:%M:%S} Lesefehler '{unit_name}' / '{description}' "
                                          f"(Adr {address}, {register_type}, Dev-ID {device_id}): {self._last_err} → {hold_txt}")
                                else:
                                    self._last_good[lg_key] = value

                                # Digital-Typ: Rohwert auf 0/1 begrenzen
                                # (z.B. input-Register mit typ=digital gibt uint16 zurück)
                                if data_type in MODBUS_DIGITAL_TYPES:
                                    value = 1 if value else 0

                                # Bereich-Skalierung Faktor Berechnung: Wert * Bereich
                                # 10000 → 4 Stelle  | 1000 → 3 | 100 → 2 | 10 → 1
                                # 1     → keine Verschiebung
                                # 0,1   → 1 Stelle      | 0,01 → 2 Stellen 
                                if not (data_type in MODBUS_DIGITAL_TYPES or is_float):
                                    import math as _math
                                    try:
                                        bereich_str = str(point.get('factor', '1')).strip().replace(',', '.') or '1'
                                        bereich_val = float(bereich_str)
                                    except (ValueError, AttributeError):
                                        bereich_val = 1.0
                                    if bereich_val != 0 and bereich_val != 1.0:
                                        # FIX: Korrekte Dezimalstellenberechnung für Faktoren < 1 und >= 1
                                        abs_bereich = abs(bereich_val)
                                        # Faktor >= 1 → Komma nach rechts → ganzzahlig → 0 Dezimalstellen
                                        # Faktor <  1 → Komma nach links  → -floor(log10) Dezimalstellen
                                        decimals = 0 if abs_bereich >= 1.0 else max(1, -_math.floor(_math.log10(abs_bereich)))
                                        value = round(value * bereich_val, decimals)
                                        if first_run and bereich_val != 1.0:
                                            print(f"  🔧 Skalierung {point.get('description', 'Point')}: ×{bereich_val} ({decimals} DS)")
                                
                                # Sichere Konvertierung von CSV-Werten
                                try:
                                    min_val = float(point.get('min', 0) or 0)
                                except (ValueError, TypeError):
                                    min_val = 0.0
                                
                                try:
                                    max_val = float(point.get('max', 100) or 100)
                                except (ValueError, TypeError):
                                    max_val = 100.0
                                
                                unit_data[description] = {
                                    'value': value,
                                    'address': address,
                                    'type': data_type,
                                    'description': description,
                                    'min': min_val,
                                    'max': max_val,
                                    'unit': point.get('unit', ''),
                                    'factor': point.get('factor', '1'),
                                    'register': register_type,
                                    'stale': read_failed
                                }
                                
                                if first_run:
                                    print(f"  ✓ {description} (Device-ID={device_id}, Adr: {address}) = {value}")
                                    
                            except Exception as e:
                                if first_run:
                                    print(f"  ⚠️ Fehler beim Lesen von {description}: {e}")
                        
                        if first_run:
                            successful = sum(1 for v in unit_data.values() if v['value'] != 0)
                            total = len(unit_data)
                            print(f"  ✅ {unit_name}: {successful}/{total} Datenpunkte erfolgreich gelesen")
                        
                        data[unit_name] = unit_data
                        
                        
                    except Exception as e:
                        if first_run:
                            print(f"❌ Fehler bei {unit_name}: {str(e)}")
                
                if data:
                    self.data_updated.emit(data)
                    first_run = False
                
                _interruptible_sleep(self, self.poll_interval)
                
            except Exception as e:
                print(f"❌ Thread-Fehler: {str(e)}")
                _interruptible_sleep(self, self.poll_interval)
    
    def write_register(self, unit_name, address, register_type, typ, value, bereich='1', float_endian='big'):
        """Schreibt einen Wert auf ein Modbus-Register (nur für rw-Datenpunkte)
           FC05 → Coil (digital)
           FC16 → Holding Float (2 Register)
           FC06 → Holding int16/uint16 (1 Register)
           bereich: Skalierungsfaktor – Anzeige-Wert ÷ bereich = Rohregister-Wert
        """
        if unit_name not in self.unit_mapping:
            print(f"⚠️ Kein Mapping für {unit_name}")
            return False
        
        client_key, device_id = self.unit_mapping[unit_name]
        
        if client_key not in self.clients:
            print(f"⚠️ Kein Client für {client_key}")
            return False
        
        client = self.clients[client_key]['client']
        try:
            if not client.connect():
                print(f"⚠️ Verbindung zu {unit_name} nicht möglich")
                return False
            import struct
            is_float = typ in ('float', 'float32', 'ieee754', 'analog_float')
            is_int16 = typ == 'int16'

            # Bereich-Rückskalierung: Anzeige-Wert ÷ bereich = Rohregister-Wert
            # (Umkehrung der Lese-Skalierung: raw × bereich → Anzeige)
            if not (is_float or register_type == 'coil'):
                try:
                    bereich_f = float(str(bereich).strip().replace(',', '.') or '1')
                except (ValueError, AttributeError):
                    bereich_f = 1.0
                if bereich_f != 0 and bereich_f != 1.0:
                    value = value / bereich_f
                    print(f"  ↩️  Bereich-Rückskalierung: ÷{bereich_f} → Rohwert={value}")

            if register_type == 'coil':
                # FC05: Write Single Coil
                result = client.write_coil(address=address, value=bool(int(value)), device_id=device_id)
                print(f"  FC05 Coil  Adr:{address} = {bool(int(value))}")
            elif is_float:
                # FC16 mit Endianness-Unterstützung (float_endian per Parameter übergeben)
                endian_char = '>' if float_endian.strip().lower() == 'big' else '<'
                try:
                    raw  = struct.pack(f'{endian_char}f', float(value))
                    regs = list(struct.unpack(f'{endian_char}HH', raw))
                except struct.error as se:
                    print(f"  ❌ Float-Pack-Fehler Adr:{address}: {se}")
                    return False
                result = client.write_registers(address=address, values=regs, device_id=device_id)
                print(f"  FC16 Float Adr:{address} = {value} → regs:{regs} (endian: {float_endian})")
            elif is_int16:
                # FC06: Write Single Register – int16 als uint16 verpackt
                raw_val = int(struct.unpack('>H', struct.pack('>h', int(round(value))))[0])
                result = client.write_register(address=address, value=raw_val, device_id=device_id)
                print(f"  FC06 int16 Adr:{address} = {value} → raw:{raw_val}")
            else:
                # FC06: Write Single Register – uint16
                result = client.write_register(address=address, value=int(round(value)), device_id=device_id)
                print(f"  FC06 uint16 Adr:{address} = {int(round(value))}")

            if result is None or (hasattr(result, 'isError') and result.isError()):
                print(f"⚠️ Schreiben fehlgeschlagen: {unit_name} Adr:{address}")
                return False
            print(f"✅ Geschrieben: {unit_name} Adr:{address} = {value}")
            return True
        except Exception as e:
            print(f"⚠️ Schreibfehler {unit_name} Adr:{address}: {e}")
            import traceback
            traceback.print_exc()
            return False

    def stop(self):
        """Stoppt den Thread"""
        print("🟢 ModbusReader Thread wird gestoppt")
        self.running = False
        for client_info in self.clients.values():
            try:
                client_info['client'].close()
            except Exception:
                pass


# ════════════════════════════════════════════════════════════════════════════
#  BACnet IP – Konfiguration
# ════════════════════════════════════════════════════════════════════════════

class BACnetConfig:
    """Parst die BACnet-Konfigurationsdatei.

    CSV-Spalten:
        unitname ; ip ; port ; device Instance ; address ; register ;
        typ ; description ; min ; max ; unit ; factor ; bms-access

    Hinweise:
        - port:            47808 (bac0) oder 47809 (bac1)
        - device Instance: BACnet Device Instance zur Geräteidentifikation
        - address:         Object Identifier (Datenpunkt-Adresse)
        - register:        Leer – wird für BACnet nicht benötigt
        - typ:             AI / AO / AV / BI / BO / BV
        - factor:          Skalierungsfaktor (Multiplikator: displayed = raw × factor)
        - bms-access:      r  = nur lesen,  rw = lesen + schreiben
    """

    def __init__(self, csv_path):
        self.csv_path = csv_path
        self.data = []
        self.load_config()

    def load_config(self):
        encodings = ['utf-8', 'cp1252', 'latin-1', 'iso-8859-1']
        for encoding in encodings:
            try:
                with open(self.csv_path, 'r', encoding=encoding) as f:
                    reader = csv.DictReader(f, delimiter=';')
                    self.data = list(reader)
                print(f"✅ BACnet-Konfiguration geladen: {len(self.data)} Datenpunkte (Encoding: {encoding})")
                return
            except UnicodeDecodeError:
                continue
            except Exception as e:
                print(f"❌ Fehler beim Laden der BACnet-Konfiguration: {e}")
                return
        print("❌ Konnte BACnet CSV mit keinem Encoding lesen!")

    def get_units(self):
        """Gibt alle Units zurück – gruppiert nach (unitname, device_instance)."""
        from collections import defaultdict

        raw_entries = []
        for row in self.data:
            cleaned = {k.strip(): (v.strip() if isinstance(v, str) else v)
                       for k, v in row.items() if k}
            unit_name = cleaned.get('unitname', '')
            if not unit_name:
                continue
            raw_entries.append(cleaned)

        # Spaltenname tolerant (case-insensitive, Leerzeichen, Unterstriche)
        def _get_dev_instance(entry):
            # FIX: Device Instance als String-Ganzzahl
            for key in entry:
                normalized = key.lower().replace(' ', '').replace('_', '')
                if normalized == 'deviceinstance':
                    val = entry[key]
                    try:
                        # Akzeptiert "123", "123.0", auch mit Leerzeichen
                        return str(int(float(val)))
                    except (ValueError, TypeError):
                        print(f"  ⚠️  Ungültige Device Instance '{val}' → verwende '1'")
                        return '1'
            return '1'

        device_instances_per_unit = defaultdict(set)
        for entry in raw_entries:
            device_instances_per_unit[entry.get('unitname', '')].add(
                _get_dev_instance(entry))

        units = {}
        for cleaned in raw_entries:
            unit_name = cleaned.get('unitname', '')
            device_instance = _get_dev_instance(cleaned)

            if len(device_instances_per_unit[unit_name]) > 1:
                key = f"{unit_name} (ID:{device_instance})"
            else:
                key = unit_name

            if key not in units:
                try:
                    port_val = int(cleaned.get('port', '47808') or '47808')
                except (ValueError, TypeError):
                    port_val = 47808

                # Spaltenname tolerant: 'local_ip', 'local ip', 'localip', 'Local_IP' …
                def _get_local_ip(entry):
                    for k in entry:
                        if k.lower().replace(' ', '').replace('_', '') == 'localip':
                            return entry[k].strip() if isinstance(entry[k], str) else ''
                    return ''

                units[key] = {
                    'ip':              cleaned.get('ip', ''),
                    'port':            port_val,
                    'device_instance': device_instance,
                    'local_ip':        _get_local_ip(cleaned),
                    'com':             '',      # Kompatibilität mit UI
                    'slave_id':        device_instance,
                    'protocol':        'bacnet',
                    'datapoints':      []
                }
            units[key]['datapoints'].append(cleaned)
        return units


# ════════════════════════════════════════════════════════════════════════════
#  BACnet IP – Reader-Thread
# ════════════════════════════════════════════════════════════════════════════

# ── Direkter bacpypes3-Zugriff (ohne Who-Is/I-Am-Discovery von BAC0) ─────────
# Grund: BAC0.read() macht vor jedem Read ein Who-Is/I-Am. Die I-Am-Antwort
# kommt oft als Broadcast und wird von der Windows-Firewall (ohne Admin-Regel)
# verworfen → "Trouble with Iam... = []". read_property() ist reiner Unicast.
def _get_b3_app(bac0_app):
    """Findet das darunterliegende bacpypes3-Application-Objekt in der BAC0-Instanz."""
    cands = []
    ta = getattr(bac0_app, 'this_application', None)
    if ta is not None:
        cands.append(getattr(ta, 'app', None))
        cands.append(ta)
    cands.append(bac0_app)
    for c in cands:
        if c is not None and hasattr(c, 'read_property'):
            return c
    global _B3_DIAG_PRINTED
    if not _B3_DIAG_PRINTED:
        _B3_DIAG_PRINTED = True
        print("❌ bacpypes3-Application nicht gefunden. Verfügbare Attribute:")
        print("   BAC0-App :", [a for a in dir(bac0_app) if not a.startswith('__')][:80])
        if ta is not None:
            print("   this_application:", [a for a in dir(ta) if not a.startswith('__')][:80])
    return None


_B3_DIAG_PRINTED = False


async def _b3_read_present_value(bac0_app, addr, obj_type, obj_id, timeout=5.0):
    import asyncio
    from bacpypes3.pdu import Address
    from bacpypes3.primitivedata import ObjectIdentifier
    b3 = _get_b3_app(bac0_app)
    if b3 is None:
        raise RuntimeError("bacpypes3-Application in BAC0 nicht gefunden")
    return await asyncio.wait_for(
        b3.read_property(Address(addr), ObjectIdentifier(f"{obj_type},{obj_id}"), "present-value"),
        timeout=timeout)


# Typ-Familien: gleiche Objekt-ID kann in einem anderen Typ existieren
_B3_TYPE_FAMILIES = {
    'AI': ('AI', 'AV', 'AO'), 'AV': ('AI', 'AV', 'AO'), 'AO': ('AI', 'AV', 'AO'),
    'BI': ('BI', 'BV', 'BO'), 'BV': ('BI', 'BV', 'BO'), 'BO': ('BI', 'BV', 'BO'),
}


def _is_unknown_object_error(ex):
    """True, wenn das Gerät mit 'unknown-object' geantwortet hat."""
    return 'unknown-object' in f"{type(ex).__name__} {ex}".lower()


async def _b3_probe_actual_type(bac0_app, addr, csv_typ, obj_id, timeout=2.0):
    """Sucht bei 'unknown-object', unter welchem Typ die ID im Gerät wirklich existiert.
    Gibt Kurzbezeichnung (z.B. 'AI') oder None zurück."""
    for cand in _B3_TYPE_FAMILIES.get(csv_typ, ()):
        if cand == csv_typ:
            continue
        try:
            await _b3_read_present_value(bac0_app, addr, BACNET_OBJ_TYPE_MAP[cand],
                                         obj_id, timeout=timeout)
            return cand
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as probe_ex:
            if _is_unknown_object_error(probe_ex):
                continue
            continue
    return None


async def _b3_write_present_value(bac0_app, addr, obj_type, obj_id, value, priority=16, timeout=5.0):
    import asyncio
    from bacpypes3.pdu import Address
    from bacpypes3.primitivedata import ObjectIdentifier
    b3 = _get_b3_app(bac0_app)
    if b3 is None:
        raise RuntimeError("bacpypes3-Application in BAC0 nicht gefunden")
    return await asyncio.wait_for(
        b3.write_property(Address(addr), ObjectIdentifier(f"{obj_type},{obj_id}"),
                          "present-value", value, priority=priority),
        timeout=timeout)


class _BacnetSkipRead(Exception):
    """Intern: Gerät antwortet nicht mehr – Punkt in diesem Zyklus nicht abfragen."""


class BACnetReader(QThread):
    """Liest BACnet-IP-Datenpunkte über BAC0 und gibt sie als Signal aus.

    BAC0 2025.x ist vollständig asynchron – BAC0.lite() ruft intern
    asyncio.create_task() auf und benötigt eine *laufende* Event Loop.
    Lösung: run() erstellt eine eigene asyncio-Loop für diesen Thread.

    Skalierung:
        displayed_value = raw_value × factor
        (Umkehrung beim Schreiben: raw_write = displayed / factor)

    Schreibzugriff:
        Priority Array 16 – verhindert Blockierung der GLT bei Verbindungsabbruch.
    """
    data_updated   = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self, config, poll_interval, bacnet_settings=None):
        super().__init__()
        self.config        = config
        self.poll_interval = poll_interval
        bs = {'timeout': 5.0, 'retries': 2}
        if bacnet_settings:
            bs.update(bacnet_settings)
        self.bacnet_timeout = float(bs['timeout'])   # Sekunden pro Versuch
        self.read_retries   = int(bs['retries'])     # zusätzliche Versuche pro Punkt
        self._last_good     = {}   # {(unit, description): letzter gültiger Anzeigewert}
        self.running       = True
        self.bacnet_apps   = {}   # {port: BAC0.lite-App}
        self.unit_mapping  = {}   # {unit_name: (ip, port, device_instance)}
        self._init_ok      = False
        self._init_error   = ''
        self._loop         = None  # asyncio-Loop dieses Threads
        self._pre_check()          # Import + Mapping + UDP – kein BAC0.lite() hier

    async def _read_retry(self, app, addr, obj_type, obj_id):
        """ReadProperty mit einstellbarem Timeout und Wiederholungen.
        'unknown-object' ist endgültig (falscher Typ/ID) → keine Wiederholung."""
        import asyncio
        last_ex = None
        for attempt in range(self.read_retries + 1):
            try:
                return await _b3_read_present_value(app, addr, obj_type, obj_id,
                                                    timeout=self.bacnet_timeout)
            except (KeyboardInterrupt, SystemExit, asyncio.CancelledError):
                raise
            except BaseException as ex:
                last_ex = ex
                if _is_unknown_object_error(ex):
                    raise
                if attempt < self.read_retries and self.running:
                    await asyncio.sleep(0.2)
        raise last_ex

    # ── Vor-Prüfung (synchron, im Haupt-Thread) ──────────────────────────────
    def _pre_check(self):
        """Import-Check, Unit-Mapping und UDP-Prüfung – ohne BAC0.lite().
        BAC0.lite() selbst wird erst in run() mit laufender Event Loop gestartet."""
        try:
            import BAC0  # noqa: F401
        except ImportError:
            self._init_error = (
                "BACnet-Konfiguration prüfen"
            )
            print(f"❌ {self._init_error}")
            return

        units = self.config.get_units()
        if not units:
            self._init_error = "BACnet-Konfiguration enthält keine Units."
            print(f"❌ {self._init_error}")
            return

        # Unit-Mapping aufbauen + benötigte Ports sammeln
        ports_used = set()
        for unit_name, unit_info in units.items():
            ip   = unit_info.get('ip', '').strip()
            port = int(unit_info.get('port', 47808))
            dev  = unit_info.get('device_instance', '1')
            ports_used.add(port)
            self.unit_mapping[unit_name] = (ip, port, dev)
            print(f"  ✓ BACnet Unit '{unit_name}' → {ip}:{port}  DevInst={dev}")

        # UDP-Verfügbarkeit prüfen
        for port in sorted(ports_used):
            ok, err = check_udp_port(port)
            if not ok:
                self._init_error = (
                    f"UDP-Port {port} kann nicht gebunden werden: {err}\n"
                    "Mögliche Ursachen: Firewall, anderes Programm belegt den Port, "
                    "oder fehlende Rechte."
                )
                print(f"❌ UDP-Check Port {port}: {self._init_error}")
                return
            print(f"✅ UDP-Port {port} verfügbar")

        self._init_ok   = True   # Vor-Prüfung bestanden – BAC0.lite() folgt in run()
        self._ports_used = ports_used

    # ── Lokale IP ermitteln ───────────────────────────────────────────────────
    def _detect_local_ip(self):
        """Ermittelt die lokale IP-Adresse die zur Ziel-IP passt.

        Strategie:
        1. Falls in der Config eine 'local_ip' Spalte gesetzt ist → direkt verwenden
        2. Automatisch: socket.connect() auf die erste Ziel-IP → OS wählt Interface
        3. Fallback: alle nicht-loopback IPv4-Adressen auflisten
        """
        import socket

        # 1. Explizit aus Config (optionale Spalte 'local_ip')
        units = self.config.get_units()
        for unit_info in units.values():
            lip = unit_info.get('local_ip', '').strip()
            if lip:
                print(f"  ✓ Lokale IP aus Config: {lip}")
                return lip

        # 2. Automatisch via UDP-Trick: OS wählt passendes Interface
        target_ips = [
            info.get('ip', '').strip()
            for info in units.values()
            if info.get('ip', '').strip()
        ]
        for target_ip in target_ips:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect((target_ip, 47808))
                local_ip = s.getsockname()[0]
                s.close()
                if local_ip and not local_ip.startswith('127.'):
                    print(f"  ✓ Lokale IP auto-erkannt (→ {target_ip}): {local_ip}")
                    return local_ip
            except Exception:
                pass

        # 3. Fallback: erstes nicht-loopback Interface
        try:
            hostname = socket.gethostname()
            for addr in socket.getaddrinfo(hostname, None, socket.AF_INET):
                ip = addr[4][0]
                if not ip.startswith('127.'):
                    print(f"  ✓ Lokale IP Fallback: {ip}")
                    return ip
        except Exception:
            pass

        return None

    # ── Thread-Einstiegspunkt ─────────────────────────────────────────────────
    def run(self):
        """Startet eine eigene asyncio-Event-Loop für diesen Thread."""
        if not self._init_ok:
            self.error_occurred.emit(f"BACnet Init fehlgeschlagen: {self._init_error}")
            return

        import asyncio
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._async_main())
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as e:
            # BaseException: bacpypes3-Fehlerantworten werden von 'except Exception' nicht gefangen
            import traceback
            print(f"❌ BACnet asyncio-Loop Fehler: {type(e).__name__}: {e}")
            traceback.print_exc()
            try:
                self.error_occurred.emit(f"BACnet-Lesevorgang wurde beendet:\n{type(e).__name__}: {e}")
            except Exception:
                pass
        finally:
            try:
                self._loop.close()
            except Exception:
                pass

    async def _async_wait_poll(self):
        """Poll-Pause in 100-ms-Schritten, damit stop() sofort greift."""
        import asyncio
        end = time.monotonic() + float(self.poll_interval)
        while self.running and time.monotonic() < end:
            await asyncio.sleep(0.1)

    # ── Async-Haupt-Schleife (läuft innerhalb der Event Loop) ─────────────────
    async def _async_main(self):
        """Wrapper: stellt sicher, dass die BAC0-Apps IMMER sauber getrennt werden
        (auch bei Fehlern beim Start eines weiteren Ports oder bei Abbruch)."""
        try:
            await self._async_main_inner()
        finally:
            await self._disconnect_apps()

    async def _disconnect_apps(self):
        """BAC0-Apps trennen. disconnect() wird awaited, falls es awaitable ist –
        sonst bleibt die IP in BAC0 registriert ('IP Address ... already used')."""
        import asyncio, inspect
        for port, app in list(self.bacnet_apps.items()):
            try:
                res = app.disconnect()
                if inspect.isawaitable(res):
                    await res
                print(f"  ✓ BAC0 Port {port} getrennt")
            except Exception as e:
                print(f"  ⚠️ BAC0 Port {port}: Trennen fehlgeschlagen: {type(e).__name__}: {e}")
        self.bacnet_apps.clear()
        # Kurz der Loop Zeit geben, damit von BAC0 intern gestartete Tasks abgeschlossen werden
        try:
            await asyncio.sleep(0.3)
        except Exception:
            pass

    async def _async_main_inner(self):
        import asyncio
        import BAC0

        # Lokale IP ermitteln – BAC0 kann sie nicht immer selbst finden
        local_ip = self._detect_local_ip()
        if not local_ip:
            err = (
                "Lokale IP-Adresse konnte nicht ermittelt werden.\n"
                "Netzwerkverbindung prüfen."
            )
            print(f"❌ {err}")
            self.error_occurred.emit(err)
            return
        print(f"🌐 Lokale IP für BAC0: {local_ip}")

        # BAC0.lite() pro Port starten
        for port in sorted(self._ports_used):
            try:
                print(f"📡 Starte BAC0.lite auf {local_ip}:{port} …")
                app = BAC0.lite(ip=local_ip, port=port)
                # Kurz warten bis BAC0 bereit ist
                await asyncio.sleep(2)
                self.bacnet_apps[port] = app
                print(f"✅ BAC0 gestartet auf {local_ip}:{port}")
            except Exception as e:
                if type(e).__name__ == 'InitializationError':
                    # Erwarteter Fehler (z.B. Netzwerkkabel nicht gesteckt, IP nicht
                    # vorhanden, Port belegt) → kurze Meldung statt Python-Traceback
                    err = (f"BACnet kann nicht gestartet werden (Port {port}).\n\n"
                           f"Die lokale IP {local_ip} ist auf diesem Rechner nicht verfügbar "
                           f"oder Port {port} ist bereits belegt.\n\n"
                           f"Bitte prüfen:\n"
                           f"• Netzwerkkabel / Verbindung zum Regler\n"
                           f"• IP-Adresse des Netzwerkadapters\n"
                           f"• Läuft noch ein anderes BACnet-Programm (z.B. YABE)?")
                    print(f"❌ BACnet-Start fehlgeschlagen: IP {local_ip} / Port {port} nicht nutzbar")
                else:
                    err = f"BAC0 Initialisierungsfehler Port {port}: {e}"
                    print(f"❌ {err}")
                    import traceback; traceback.print_exc()
                self.error_occurred.emit(err)
                return

        print("🟣 BACnetReader async-Loop gestartet")
        units = self.config.get_units()
        first_run = True

        # ── 🎯 UNICAST MODE: Überspringe WhoIs Broadcast ────
        # Grund: WhoIs ist zu langsam und wird von Windows/Firewall blockiert
        # Lösung: Nutze Unicast direkt zu den IPs aus der Config (wie YABE!)
        # Das ist SCHNELLER und ZUVERLÄSSIGER!
        self._resolved_addresses = {}   # {unit_name: ip_str}
        print("✅ UNICAST-MODE aktiv (WhoIs Broadcast übersprungen!)")
        print("📍 Nutze Unicast-IPs direkt aus Config:")
        
        for unit_name, (ip, port, device_instance) in self.unit_mapping.items():
            self._resolved_addresses[unit_name] = ip
            print(f"  ✅ '{unit_name}' → Unicast zu {ip}:{port} (DevInst={device_instance})")

        while self.running:
            try:
                data = {}

                for unit_name, unit_info in units.items():
                    mapping = self.unit_mapping.get(unit_name)
                    if not mapping:
                        continue
                    ip, port, device_instance = mapping
                    if not ip:
                        continue

                    app = self.bacnet_apps.get(port)
                    if not app:
                        continue

                    # WhoIs-aufgelöste Adresse verwenden (oder IP-Fallback)
                    read_addr = self._resolved_addresses.get(unit_name, ip)

                    unit_data = {}
                    unit_timeouts = 0

                    for point in unit_info['datapoints']:
                        description = point.get('description', 'Unknown')
                        obj_id_str  = point.get('address', '').strip()
                        typ_raw     = point.get('typ', 'AV').strip().upper()

                        if not obj_id_str:
                            continue

                        try:
                            obj_id = int(obj_id_str)
                        except (ValueError, TypeError):
                            if first_run:
                                print(f"  ⚠️ Ungültige Objekt-ID für '{description}': '{obj_id_str}'")
                            continue

                        obj_type = BACNET_OBJ_TYPE_MAP.get(typ_raw)
                        if not obj_type:
                            if first_run:
                                print(f"  ⚠️ Unbekannter BACnet-Typ '{typ_raw}' für '{description}'")
                            continue

                        is_digital = typ_raw in BACNET_DIGITAL_TYPES
                        value = 0
                        raw_value = None
                        read_err_txt = None

                        try:
                            # BAC0 2026 / bacpypes3 erwartet Object-ID als 'objectType:instance'
                            read_str  = f'{read_addr} {obj_type}:{obj_id} presentValue'
                            # BAC0 eigenes Timeout verwenden – asyncio.wait_for kann
                            # die interne BAC0-Coroutine in inkonsistenten Zustand bringen
                            try:
                                # Reiner Unicast ReadProperty – KEIN Who-Is / I-Am
                                if unit_timeouts >= 3:
                                    # Gerät antwortet nicht → restliche Punkte nicht abfragen,
                                    # letzte Werte werden weiter unten gehalten
                                    if unit_timeouts == 3:
                                        print(f"  ⏭️ {datetime.now():%H:%M:%S} '{unit_name}': 3 Timeouts → "
                                              f"restliche Punkte nicht abgefragt, letzte Werte gehalten")
                                        unit_timeouts += 1
                                    raise _BacnetSkipRead()
                                raw_value = await self._read_retry(app, read_addr, obj_type, obj_id)
                            except (KeyboardInterrupt, SystemExit, asyncio.CancelledError):
                                raise
                            except BaseException as read_ex:
                                # BaseException: bacpypes3-Error(read-property) wird von
                                # 'except Exception' nicht zuverlässig gefangen
                                raw_value = None
                                if isinstance(read_ex, _BacnetSkipRead):
                                    pass
                                elif _is_unknown_object_error(read_ex):
                                    # Objekt existiert nicht → meist falscher Typ in der CSV
                                    reported = getattr(self, '_type_mismatch_reported', None)
                                    if reported is None:
                                        reported = self._type_mismatch_reported = set()
                                    key = (unit_name, typ_raw, obj_id)
                                    if key not in reported:
                                        reported.add(key)
                                        actual = await _b3_probe_actual_type(app, read_addr, typ_raw, obj_id)
                                        if actual:
                                            msg = (f"❌ TYP-FEHLER '{unit_name}' / '{description}': "
                                                   f"CSV-Typ {typ_raw} {obj_id} existiert im Gerät nicht – "
                                                   f"Gerät hat {actual} {obj_id}. "
                                                   f"→ Spalte 'typ' auf {actual} ändern.")
                                        else:
                                            msg = (f"❌ TYP-FEHLER '{unit_name}' / '{description}': "
                                                   f"Objekt {typ_raw} {obj_id} existiert im Gerät nicht "
                                                   f"(auch nicht als anderer Typ). "
                                                   f"→ Typ und Objekt-ID in der CSV prüfen.")
                                        print(f"  {msg}")
                                        self.error_occurred.emit(msg)
                                else:
                                    read_err_txt = f"{type(read_ex).__name__}: {read_ex}"
                                    if first_run:
                                        print(f"  ⚠️ Read-Fehler '{description}': {type(read_ex).__name__}: {read_ex}")
                                    if isinstance(read_ex, (asyncio.TimeoutError, RuntimeError)):
                                        unit_timeouts += 1

                            if raw_value is None:
                                pass  # Bereits als Fehler behandelt
                            elif is_digital:
                                if isinstance(raw_value, bool):
                                    value = 1 if raw_value else 0
                                elif isinstance(raw_value, str):
                                    value = 1 if raw_value.lower() in ('active', 'true', '1') else 0
                                else:
                                    value = 1 if raw_value else 0
                            else:
                                try:
                                    raw_f = float(raw_value) if raw_value is not None else 0.0
                                except (ValueError, TypeError):
                                    raw_f = 0.0

                                factor_str = str(point.get('factor', '1')).strip().replace(',', '.')
                                try:
                                    factor_f = float(factor_str) if factor_str else 1.0
                                except ValueError:
                                    factor_f = 1.0

                                if factor_f != 0.0 and factor_f != 1.0:
                                    import math as _math
                                    abs_factor = abs(factor_f)
                                    # Faktor >= 1 → Komma nach rechts → ganzzahlig → 0 Dezimalstellen
                                    # Faktor <  1 → Komma nach links  → -floor(log10) Dezimalstellen
                                    decimals = 0 if abs_factor >= 1.0 else max(1, -_math.floor(_math.log10(abs_factor)))
                                    value = round(raw_f * factor_f, decimals)
                                else:
                                    value = round(raw_f, 4)

                            if first_run:
                                print(f"  ✓ {description} ({obj_type} {obj_id}) = {value}")

                        except (KeyboardInterrupt, SystemExit, asyncio.CancelledError):
                            raise
                        except BaseException as e:
                            if first_run:
                                print(f"  ⚠️ Lesefehler '{description}' ({obj_type} {obj_id}): {e}")

                        # Lesefehler → letzten gültigen Anzeigewert halten statt 0 einzutragen
                        lg_key = (unit_name, description)
                        read_failed = raw_value is None
                        if read_failed:
                            held = lg_key in self._last_good
                            if held:
                                value = self._last_good[lg_key]
                            if read_err_txt:
                                print(f"  ⚠️ {datetime.now():%H:%M:%S} Lesefehler '{unit_name}' / '{description}' "
                                      f"({obj_type} {obj_id}): {read_err_txt} → "
                                      f"{'letzter Wert gehalten' if held else 'kein Vorwert → 0'}")
                        else:
                            self._last_good[lg_key] = value

                        try:
                            min_val = float(point.get('min', 0) or 0)
                        except (ValueError, TypeError):
                            min_val = 0.0
                        try:
                            max_val = float(point.get('max', 100) or 100)
                        except (ValueError, TypeError):
                            max_val = 100.0

                        unit_data[description] = {
                            'value':       value,
                            'address':     obj_id,
                            'type':        'digital' if is_digital else 'float',
                            'description': description,
                            'min':         min_val,
                            'max':         max_val,
                            'unit':        point.get('unit', ''),
                            'factor':      point.get('factor', '1'),
                            'register':    'coil' if is_digital else 'holding',
                            'stale':       read_failed,
                        }

                    if first_run and unit_data:
                        ok_cnt = sum(1 for v in unit_data.values() if v['value'] != 0)
                        print(f"  ✅ BACnet {unit_name}: {ok_cnt}/{len(unit_data)} Datenpunkte gelesen")

                    data[unit_name] = unit_data

                if data:
                    self.data_updated.emit(data)
                    first_run = False

                # asyncio.sleep statt time.sleep – gibt die Loop frei
                await self._async_wait_poll()

            except (KeyboardInterrupt, SystemExit, asyncio.CancelledError):
                raise
            except BaseException as e:
                print(f"❌ BACnet Poll-Fehler: {type(e).__name__}: {e}")
                await self._async_wait_poll()

        # Aufräumen: BAC0-Apps werden im Wrapper _async_main() (finally) getrennt

    # ── Schreiben (thread-sicher via run_coroutine_threadsafe) ────────────────
    def write_register(self, unit_name, address, register_type, typ, value, bereich='1', float_endian='big'):
        """Schreibt einen BACnet-Datenpunkt mit Priority Array 16."""
        mapping = self.unit_mapping.get(unit_name)
        if not mapping:
            print(f"⚠️ Kein BACnet-Mapping für '{unit_name}'")
            return False

        ip, port, device_instance = mapping
        app = self.bacnet_apps.get(port)
        if not app:
            print(f"⚠️ Kein BAC0-App für Port {port}")
            return False

        # WhoIs-aufgelöste Adresse verwenden (oder IP-Fallback)
        write_addr = getattr(self, '_resolved_addresses', {}).get(unit_name, ip)

        try:
            typ_upper = typ.strip().upper()
            obj_type  = BACNET_OBJ_TYPE_MAP.get(typ_upper)
            if not obj_type:
                print(f"⚠️ Unbekannter BACnet-Typ '{typ}' beim Schreiben")
                return False

            if typ_upper not in BACNET_WRITABLE_TYPES:
                print(f"⚠️ Typ '{typ}' ist schreibgeschützt (nur AI/BI lesbar)")
                return False

            is_digital = typ_upper in BACNET_DIGITAL_TYPES

            if is_digital:
                write_val = 'active' if int(value) else 'inactive'
            else:
                factor_str = str(bereich).strip().replace(',', '.')
                try:
                    factor_f = float(factor_str) if factor_str else 1.0
                except ValueError:
                    factor_f = 1.0
                write_val = round(float(value) / factor_f, 6) if (factor_f != 0.0 and factor_f != 1.0) else float(value)

            # Priority 16 → GLT-sicher
            write_str = f'{write_addr} {obj_type}:{address} presentValue {write_val} - 16'
            print(f"  📝 BACnet Write: {write_str}")

            # Schreiben in der asyncio-Loop des Threads ausführen
            if self._loop and self._loop.is_running():
                import asyncio, concurrent.futures
                future = asyncio.run_coroutine_threadsafe(
                    self._async_write(app, write_str, unit_name, obj_type, address, write_val),
                    self._loop
                )
                return future.result(timeout=5)
            else:
                # Fallback: direkt (falls Loop noch nicht läuft)
                print("⚠️ BACnet-Loop läuft nicht – Schreiben nicht möglich")
                return False

        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException as e:
            print(f"⚠️ BACnet Schreibfehler '{unit_name}' Adr:{address}: {type(e).__name__}: {e}")
            import traceback; traceback.print_exc()
            return False

    async def _async_write(self, app, write_str, unit_name, obj_type, address, write_val):
        """Führt den BAC0-Schreibbefehl innerhalb der asyncio-Loop aus."""
        import asyncio
        try:
            await _b3_write_present_value(app, write_str.split(' ')[0], obj_type, address, write_val, 16)
            print(f"✅ BACnet geschrieben: {unit_name} {obj_type} {address} = {write_val} (Prio 16)")
            return True
        except (KeyboardInterrupt, SystemExit, asyncio.CancelledError):
            raise
        except BaseException as e:
            if _is_unknown_object_error(e):
                print(f"❌ BACnet Schreiben: Objekt {obj_type} {address} existiert im Gerät nicht – Typ in der CSV prüfen")
            else:
                print(f"⚠️ BACnet async Schreibfehler: {type(e).__name__}: {e}")
            return False

    def stop(self):
        """Stoppt den Thread – asyncio-Loop beendet sich sauber."""
        print("🟣 BACnetReader Thread wird gestoppt")
        self.running = False


# ════════════════════════════════════════════════════════════════════════════
#  MBS Universal Gateway – HTTPS Reader (kein UDP nötig)
# ════════════════════════════════════════════════════════════════════════════

class MBSReader(QThread):
    """Liest BACnet-Datenpunkte über das MBS UGW HTTPS-API (ugw-dpstatus).

    Ablauf:
      1. Login: POST {method:'ugw-login', user, password} → Session-ID
      2. Poll:  POST {method:'ugw-dpstatus', params:{mode,pageSize,route}, session}
      3. Mapping: config typ='AI' + address='1040' → short_addr='AI-1040'
                  dpstatus addr='local AI-1040'   → short_addr='AI-1040'  ✅
      4. actvalue × factor → data_updated Signal

    Keine bac1.txt oder JSON nötig – die config.csv enthält alle Infos.
    """
    data_updated   = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self, config, poll_interval, gateway_url, gateway_user,
                 gateway_password, gateway_route, gateway_session_id=None):
        super().__init__()
        self.config           = config
        self.poll_interval    = poll_interval
        self.gateway_url      = gateway_url.rstrip('/')
        if self.gateway_url and not self.gateway_url.startswith(('http://', 'https://')):
            self.gateway_url = 'https://' + self.gateway_url
        self.gateway_user     = gateway_user
        self.gateway_password = gateway_password
        self.gateway_route    = str(gateway_route)
        self.gateway_session_id = gateway_session_id  # NEU: Manuell eingegebene Session-ID
        self.running          = True
        self.session_id       = None
        self.session_http     = None  # NEU: Für write_register() Requests
        self.session_http     = None  # 🔧 FIX: Speichern für write_register()

    def _login(self, session_http):
        """
        Versucht Login am MBS Gateway und extrahiert die explizite Session-ID.
        
        ✨ WICHTIG: Wenn gateway_session_id vorgegeben ist, wird sie direkt verwendet.
                   Sonst: Das Gateway gibt die Session-ID im JSON-Response zurück,
                   z.B. in 'session', 'sessionId', 'sid' oder als Cookie.
                   Wir extrahieren die echte ID und verwenden sie in allen Requests.
        """
        import hashlib
        import requests
        
        # 1️⃣ Falls Session-ID bereits vorgegeben → direkt verwenden!
        if self.gateway_session_id:
            print(f"🔑 MBS: Verwende vorgegeben Session-ID")
            print(f"   Session-ID: {self.gateway_session_id[:30]}...")
            return self.gateway_session_id
        
        # 2️⃣ Sonst: Automatischer Login
        ugw_url = self.gateway_url + '/cgi-bin/wwwugw.cgi'
        
        print(f"🔑 MBS Login-Versuch...")
        print(f"   URL: {ugw_url}")
        print(f"   User: {self.gateway_user}")
        print(f"   Route: {self.gateway_route}")
        
        # Zwei Versuche: Klartext und MD5-Hash
        for attempt, pw in enumerate([self.gateway_password,
                                      hashlib.md5(self.gateway_password.encode()).hexdigest()], 1):
            method = "Klartext" if attempt == 1 else "MD5-Hash"
            print(f"   Versuch {attempt} ({method})...", end=" ", flush=True)
            
            try:
                r = session_http.post(
                    ugw_url,
                    json={'method': 'ugw-login',
                          'user': self.gateway_user,
                          'password': pw},
                    timeout=10, 
                    verify=False
                )
                
                print(f"HTTP {r.status_code}", end=" ", flush=True)
                
                # HTTP 200 = Erfolg ✅
                if r.status_code == 200:
                    print("✅")
                    
                    # ──────────────────────────────────────────────────────────
                    # 🔐 Session-ID Extraktion (mehrere Möglichkeiten)
                    # ──────────────────────────────────────────────────────────
                    session_id = None
                    
                    # 1️⃣ Versuche Session-ID aus JSON-Response zu extrahieren
                    try:
                        response_data = r.json()
                        # Häufige Keys für Session-ID
                        for key in ['session', 'sessionId', 'session_id', 'sid', 'token', 'jsessionid']:
                            if key in response_data:
                                session_id = response_data[key]
                                print(f"   ✅ Session-ID aus JSON ({key}): {str(session_id)[:20]}...")
                                break
                    except (ValueError, KeyError):
                        pass
                    
                    # 2️⃣ Falls keine ID im JSON → versuche aus Cookies zu extrahieren
                    if not session_id and session_http.cookies:
                        # Suche nach Session-Cookies
                        for cookie_name in ['JSESSIONID', 'jsessionid', 'SessionId', 'session_id', 'sid']:
                            if cookie_name in session_http.cookies:
                                session_id = session_http.cookies.get(cookie_name)
                                print(f"   ✅ Session-ID aus Cookie ({cookie_name}): {session_id[:20]}...")
                                break
                        
                        # Falls noch keine ID → alle Cookies zeigen
                        if not session_id:
                            cookie_names = list(session_http.cookies.keys())
                            if cookie_names:
                                print(f"   ℹ️  Verfügbare Cookies: {', '.join(cookie_names)}")
                                # Nutze den ersten Cookie als Fallback
                                session_id = session_http.cookies.get(cookie_names[0])
                                print(f"   ⚠️  Verwende Cookie '{cookie_names[0]}' als Session-ID")
                    
                    # 3️⃣ Fallback: Authentische Cookie-basierte Session
                    if not session_id:
                        print(f"   ⚠️  Keine explizite Session-ID gefunden → Cookie-basiert")
                        session_id = "COOKIE_BASED"
                    
                    # Rückgabe: echte Session-ID
                    return session_id
                
                # Andere HTTP-Status
                elif r.status_code == 401:
                    print(f"❌ (Unauthorized - falsches Passwort?)")
                elif r.status_code == 423:
                    print(f"❌ (Locked - Konto gesperrt?)")
                else:
                    response_text = r.text[:100].replace('\n', ' ')
                    print(f"❌ ({response_text})")
            
            except requests.exceptions.Timeout:
                print(f"❌ (Timeout - Gateway antwortet nicht)")
            except requests.exceptions.ConnectionError as e:
                print(f"❌ (Connection Error)")
            except Exception as e:
                print(f"❌ (Fehler: {str(e)[:50]})")
        
        print(f"❌ Login fehlgeschlagen!")
        return None

    def _poll(self, session_http, sid):
        """Ruft ugw-dpstatus ab und gibt {short_addr: float_value} zurück."""
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        ugw_url = self.gateway_url + '/cgi-bin/wwwugw.cgi'
        values = {}
        mode = 'first'
        session_ok = False  # Flag ob wir gültige Session haben

        while True:
            # Versuche mehrere Parameter-Namen für die Session-ID
            request_payload = {
                'method': 'ugw-dpstatus',
                'params': {'mode': mode,
                           'pageSize': '200',
                           'route': self.gateway_route},
                'session': sid  # Standard: 'session'
            }
            
            r = session_http.post(
                ugw_url,
                json=request_payload,
                timeout=15, verify=False
            )
            
            if r.status_code != 200:
                # Detailliertes Error-Logging bei Status-Fehler
                print(f"⚠️ ugw-dpstatus Status {r.status_code}")
                print(f"   Session-ID: {sid[:30]}{'...' if len(sid) > 30 else ''}")
                print(f"   Response: {r.text[:200]}")
                
                # Versuche verschiedene Session-Parameter wenn 401
                if r.status_code == 401 and not session_ok:
                    print(f"   💡 Versuche alternative Session-Parameter...")
                    
                    # Versuch 2: sessionId statt session
                    alt_payload = request_payload.copy()
                    alt_payload.pop('session', None)
                    alt_payload['sessionId'] = sid
                    
                    r_alt = session_http.post(ugw_url, json=alt_payload, timeout=15, verify=False)
                    if r_alt.status_code == 200:
                        print(f"   ✅ 'sessionId' funktioniert! Nutze diesen Parameter.")
                        request_payload = alt_payload
                        r = r_alt
                        session_ok = True
                    else:
                        print(f"   ❌ 'sessionId' auch {r_alt.status_code}")
                        # Versuch 3: session_id statt session
                        alt_payload2 = request_payload.copy()
                        alt_payload2.pop('session', None)
                        alt_payload2['session_id'] = sid
                        
                        r_alt2 = session_http.post(ugw_url, json=alt_payload2, timeout=15, verify=False)
                        if r_alt2.status_code == 200:
                            print(f"   ✅ 'session_id' funktioniert! Nutze diesen Parameter.")
                            request_payload = alt_payload2
                            r = r_alt2
                            session_ok = True
                        else:
                            print(f"   ❌ 'session_id' auch {r_alt2.status_code}")
                            print(f"   ⚠️ Gebe auf - Session-ID ungültig")
                            return values  # Gebe leere values zurück
                else:
                    # Für weitere Versuche (mode='next')
                    if not session_ok:
                        return values  # Session war nicht OK
                    else:
                        break  # Mode='next' hat auch Fehler - Pagination beenden
            
            if r.status_code == 200:
                session_ok = True

            data = r.json()

            # Datenpunkte extrahieren – unterstützt alle bekannten Strukturen:
            # 1. Flache Liste:  [{addr, actvalue}, ...]
            # 2. Dict mit Key:  {datapoints: [{addr, actvalue}, ...]}
            # 3. Liste von Dicts mit datapoints-Key
            datapoints = []
            if isinstance(data, list):
                # Prüfen ob es direkt Datenpunkte sind (haben 'addr' Key)
                if data and isinstance(data[0], dict) and 'addr' in data[0]:
                    datapoints = data
                else:
                    # Liste von Container-Dicts
                    for item in data:
                        if isinstance(item, dict):
                            datapoints.extend(item.get('datapoints', []))
            elif isinstance(data, dict):
                datapoints = data.get('datapoints', data.get('data', []))

            for dp in datapoints:
                addr = dp.get('addr', '')
                # 'local AI-1040' → 'AI-1040'
                short = addr.split(' ', 1)[-1] if ' ' in addr else addr
                # Bindestrich-Normalisierung: 'AI 1040' → 'AI-1040'
                short = short.replace(' ', '-')
                try:
                    values[short] = float(str(dp.get('actvalue', '0')).replace(',', '.'))
                except (ValueError, TypeError):
                    values[short] = 0.0

            # Pagination: weitere Seiten?
            has_more = False
            if isinstance(data, list):
                last_item = data[-1] if data and isinstance(data[-1], dict) else {}
                has_more = not last_item.get('last', True)
            elif isinstance(data, dict):
                has_more = not data.get('last', True)

            if not has_more or len(datapoints) == 0:
                break
            mode = 'next'

        if values:
            print(f"   MBS Poll: {len(values)} Datenpunkte empfangen")
        return values

    def run(self):
        """Poll-Schleife: Login → Poll → data_updated."""
        import requests, urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        print("🟠 MBSReader Thread gestartet")
        first_run = True

        session_http = requests.Session()
        self.session_http = session_http  # 🔧 FIX: Speichern für write_register()

        # Initialer Login (darf den Thread nie per Exception beenden → Qt-Abort)
        try:
            self.session_id = self._login(session_http)
        except Exception as e:
            print(f"❌ MBS Login-Exception: {e}")
            self.session_id = None
        if not self.session_id:
            self.error_occurred.emit(
                "MBS Gateway Login fehlgeschlagen.\n\n"
                "Mögliche Lösungen:\n"
                "1. Session-ID im Dialog manuell eingeben (empfohlen)\n"
                "2. Benutzername + Passwort überprüfen\n"
                "3. Gateway-URL überprüfen\n"
                "4. Netzwerkverbindung prüfen")
            return

        while self.running:
            try:
                live_values = self._poll(session_http, self.session_id)

                # Session abgelaufen → neu einloggen
                if not live_values and self.running:
                    print("⚠️ MBS: Leere Antwort – versuche Re-Login...")
                    self.session_id = self._login(session_http)
                    if not self.session_id:
                        self.error_occurred.emit("MBS Re-Login fehlgeschlagen.")
                        break
                    live_values = self._poll(session_http, self.session_id)

                # Config-Units aufbauen
                units = self.config.get_units()
                data  = {}

                for unit_name, unit_info in units.items():
                    unit_data = {}
                    for point in unit_info.get('datapoints', []):
                        # short_addr aus typ + address der config.csv
                        # z.B. typ='AI', address='1040' → 'AI-1040'
                        # dpstatus liefert addr='local AI-1040' → short='AI-1040' ✅
                        obj_type    = str(point.get('object_type', point.get('typ', 'AI'))).strip()
                        obj_addr    = str(point.get('address', '')).strip()
                        short_addr  = f"{obj_type}-{obj_addr}"
                        description = point.get('description', short_addr)
                        factor_str  = str(point.get('factor', '1')).replace(',', '.').strip()
                        try:
                            factor = float(factor_str) if factor_str else 1.0
                        except ValueError:
                            factor = 1.0
                        try:
                            min_v = float(str(point.get('min', 0)).replace(',', '.'))
                            max_v = float(str(point.get('max', 100)).replace(',', '.'))
                        except (ValueError, TypeError):
                            min_v, max_v = 0.0, 100.0

                        raw   = live_values.get(short_addr, 0.0)
                        value = raw * factor

                        unit_data[description] = {
                            'value':       value,
                            'address':     short_addr,
                            'type':        'float',
                            'description': description,
                            'min':         min_v,
                            'max':         max_v,
                            'unit':        point.get('unit', ''),
                            'factor':      str(factor),
                            'register':    'holding',
                        }

                    if first_run and unit_data:
                        nonzero = sum(1 for v in unit_data.values() if v['value'] != 0)
                        print(f"  ✅ MBS {unit_name}: {nonzero}/{len(unit_data)} Datenpunkte ≠ 0")
                    data[unit_name] = unit_data

                # WICHTIG: Immer data_updated emittieren (auch wenn leer)
                # damit die GUI "Initialisierung..." aktualisiert
                if data or first_run:
                    self.data_updated.emit(data)
                    first_run = False
                
                # Wenn live_values leer → Status-Message an GUI
                if not live_values and data:
                    # Alle Werte sind 0 weil live_values leer war
                    status_msg = "⚠️ MBS: Keine Datenpunkte empfangen (Status 401 oder andere Fehler)"
                    self.error_occurred.emit(status_msg)
                    print(status_msg)

            except Exception as e:
                print(f"❌ MBS Poll-Fehler: {e}")
                self.error_occurred.emit(f"MBS Poll-Fehler: {e}")

            _interruptible_sleep(self, self.poll_interval)

    def stop(self):
        print("🟠 MBSReader Thread wird gestoppt")
        self.running = False

    def write_register(self, unit_name, address, register_type, typ, value,
                       bereich='1', float_endian='big'):
        """MBS Gateway schreiben via ugw-dpset.
        
        Schreibt einen Datenpunkt über die MBS HTTPS-API.
        Nutzt die persistent session_http mit Cookies/Session!
        Gibt True bei Erfolg zurück, False bei Fehler.
        """
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        if not self.session_id:
            print("⚠️ MBS write_register: Keine Session-ID vorhanden")
            return False
        
        # 🔧 FIX: Prüfe auf session_http (für Cookies!)
        if not self.session_http:
            print("⚠️ MBS write_register: session_http nicht verfügbar (Thread läuft nicht?)")
            return False

        ugw_url = self.gateway_url + '/cgi-bin/wwwugw.cgi'
        # short_addr z.B. 'AI-1040' → MBS-addr 'local AI-1040'
        mbs_addr = 'local ' + address.replace('-', ' ', 1)

        try:
            payload = {
                'method':  'ugw-dpset',
                'session': self.session_id,
                'params': {
                    'addr':  mbs_addr,
                    'value': str(value),
                    'route': self.gateway_route,
                }
            }
            # 🔧 FIX: Nutze self.session_http statt requests.post()!
            # Dadurch sind alle Cookies/Session korrekt vorhanden
            r = self.session_http.post(ugw_url, json=payload, timeout=10, verify=False)
            if r.status_code == 200:
                print(f"✅ MBS Write OK: {mbs_addr} = {value}")
                return True
            else:
                print(f"⚠️ MBS Write Fehler {r.status_code}: {r.text[:100]}")
                return False
        except Exception as e:
            print(f"❌ MBS Write Exception: {e}")
            return False


class DataLogger:
    """Klasse zum Protokollieren von Daten"""
    def __init__(self, csv_path, unit_names=None):
        self.csv_dir = os.path.dirname(csv_path)
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if unit_names:
            # Sanitize und max 3 Units im Dateinamen
            units_str = "_".join(
                str(u).replace(' ', '_').replace('/', '_').replace('\\', '_')
                for u in list(unit_names)[:3]
            )
            self.log_file = os.path.join(self.csv_dir, f"trend_{units_str}_{self.timestamp}.csv")
        else:
            self.log_file = os.path.join(self.csv_dir, f"trend_{self.timestamp}.csv")
        self.data_buffer = []
        self.initialize_log()
    
    def initialize_log(self):
        """Initialisiert die Log-Datei"""
        try:
            with open(self.log_file, 'w', newline='', encoding='utf-8') as f:
                f.write("timestamp;unitname;description;address;value;min;max;unit;factor\n")
            print(f"📝 Log-Datei erstellt: {self.log_file}")
        except Exception as e:
            print(f"❌ Fehler beim Erstellen der Log-Datei: {e}")
    
    def log_data(self, data):
        """Protokolliert Daten"""
        try:
            with open(self.log_file, 'a', newline='', encoding='utf-8') as f:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                for unit_name, unit_data in data.items():
                    for desc, point_data in unit_data.items():
                        f.write(f"{timestamp};{unit_name};{point_data['description']};")
                        f.write(f"{point_data['address']};{point_data['value']};")
                        f.write(f"{point_data['min']};{point_data['max']};{point_data['unit']};{point_data.get('factor', '1')}\n")
        except Exception as e:
            print(f"❌ Fehler beim Schreiben der Log-Datei: {e}")

class DigitalDisplayWidget(QWidget):
    """Widget zur Anzeige von digitalen LEDs - 2-zeilig, kompakt"""
    def __init__(self, unit_name, datapoints, parent=None):
        super().__init__(parent)
        self.unit_name = unit_name
        self.datapoints = datapoints
        self.values = {}
        self.led_labels = {}
        self.is_alarm = {}  # Speichert ob Alarm-Signal
        self.init_ui()

    def init_ui(self):
        layout = QGridLayout()
        layout.setSpacing(3)
        layout.setContentsMargins(4, 2, 4, 2)
        max_cols = 10
        row, col = 0, 0

        self.setStyleSheet("background-color: #F5F5F5; color: #000000;")  # grauer Hintergrund → schwarze Schrift lesbar

        for point in self.datapoints:
            description = point.get('description', 'Unknown')
            address = point.get('address', 'N/A')
            # Rot wenn "alarm", "fehler" oder "failure" im Text
            desc_lower = description.lower()
            is_alarm = any(word in desc_lower for word in ['alarm', 'fehler', 'failure'])
            self.is_alarm[description] = is_alarm

            item_widget = QWidget()
            item_layout = QHBoxLayout()
            item_layout.setSpacing(3)
            item_layout.setContentsMargins(1, 1, 6, 1)

            led_label = QLabel()
            led_label.setFixedSize(14, 14)
            # Startzustand: Alle gelb
            led_label.setStyleSheet(
                "background-color: #FFFF00; border: 1px solid #CCA000; border-radius: 7px;"
            )
            item_layout.addWidget(led_label)

            text_label = QLabel(description)
            text_label.setFont(QFont("Arial", 9, QFont.Weight.Bold))
            text_label.setStyleSheet("color: #000000;")
            text_label.setToolTip(f"Adresse: {address}")
            item_layout.addWidget(text_label)

            item_widget.setLayout(item_layout)
            layout.addWidget(item_widget, row, col)
            self.led_labels[description] = led_label

            col += 1
            if col >= max_cols:
                col = 0
                row += 1

        # Maximal 2 Zeilen sichtbar halten
        num_rows = max(1, row + (1 if col > 0 else 0))
        self.setMaximumHeight(num_rows * 26 + 10)
        self.setLayout(layout)

    def update_values(self, data):
        if self.unit_name not in data:
            return
        for description, point_data in data[self.unit_name].items():
            if description not in self.led_labels:
                continue
            value = point_data['value']
            self.values[description] = value
            is_alarm = self.is_alarm.get(description, False)

            if is_alarm:
                # Alarm-Signal: 0=Gelb, 1=Rot
                if value == 1:
                    style = "background-color: #FF0000; border: 1px solid #CC0000; border-radius: 7px;"
                else:
                    style = "background-color: #FFFF00; border: 1px solid #CCA000; border-radius: 7px;"
            else:
                # Normal-Signal: 1=Grün, 0=Gelb
                if value == 1:
                    style = "background-color: #00FF00; border: 1px solid #00CC00; border-radius: 7px;"
                else:
                    style = "background-color: #FFFF00; border: 1px solid #CCA000; border-radius: 7px;"
            self.led_labels[description].setStyleSheet(style)

class AnalogTrendWidget(QWidget):
    """Widget: Jeder analoge Trend in eigenem Subplot mit Auto-Skalierung + Scrollbar"""
    def __init__(self, unit_name, datapoints, parent=None, display_window_minutes=120):
        super().__init__(parent)
        self.unit_name = unit_name
        self.datapoints = datapoints
        self.display_window_minutes = display_window_minutes  # None = unbegrenzt
        self.history = {}
        self.figure = None
        self.canvas = None
        self.annotation = None
        self.tooltip_text = None
        self.plots_created = False
        # Normalisierte Description-Namen für robustes Matching (Leerzeichen, Case)
        self.desc_set = {p.get('description', '').strip().lower() for p in datapoints}
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Einfach nur ein Label bis Daten da sind
        self.placeholder = QLabel("Sammle Daten... Charts werden geladen wenn genug Daten vorhanden sind.")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setStyleSheet("color: gray; font-size: 11px; padding: 40px;")
        layout.addWidget(self.placeholder)
        
        self.setLayout(layout)
        self.main_layout = layout

    def update_values(self, data):
        if self.unit_name not in data:
            return
        unit_data = data[self.unit_name]
        # CSV-Timestamp nutzen falls vorhanden (Trend-Modus), sonst aktuelle Zeit (Live-Modus)
        first_point = next(iter(unit_data.values()), {})
        timestamp = first_point.get('__timestamp__', None)
        if timestamp is None or not hasattr(timestamp, 'strftime'):
            timestamp = datetime.now()

        for desc, point_data in unit_data.items():
            if desc.startswith('__'):
                continue
            # Normalisierter Vergleich: Leerzeichen und Groß-/Kleinschreibung ignorieren
            if desc.strip().lower() not in self.desc_set:
                continue
            if desc not in self.history:
                self.history[desc] = {
                    'timestamps': [],
                    'values': [],
                    'unit': point_data.get('unit', ''),
                    'min': point_data.get('min', None),
                    'max': point_data.get('max', None),
                }
            self.history[desc]['timestamps'].append(timestamp)
            self.history[desc]['values'].append(point_data.get('value', 0))

            # Nur die letzten X Minuten behalten (None = unbegrenzt)
            if self.display_window_minutes is not None:
                from datetime import timedelta
                cutoff_time = timestamp - timedelta(minutes=self.display_window_minutes)
                valid_indices = [i for i, t in enumerate(self.history[desc]['timestamps']) if t >= cutoff_time]
                if valid_indices:
                    self.history[desc]['timestamps'] = [self.history[desc]['timestamps'][i] for i in valid_indices]
                    self.history[desc]['values'] = [self.history[desc]['values'][i] for i in valid_indices]

        # Erstelle Plots erst wenn mindestens 3 Datenpunkte gesammelt
        if not self.plots_created:
            has_enough_data = any(len(h['values']) >= 3 for h in self.history.values())
            if has_enough_data:
                self.create_plots()
                self.plots_created = True
        
        # Beim Bulk-Laden (loading_mode=True) kein Neuzeichnen – nur am Ende einmal
        if self.plots_created and not getattr(self, 'loading_mode', False):
            self.plot_trends()
    
    def create_plots(self):
        """Erstellt die Plot-Widgets (nur einmal aufgerufen)"""
        # Entferne Placeholder
        self.placeholder.setParent(None)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        
        container = QWidget()
        container_layout = QVBoxLayout()
        container_layout.setContentsMargins(2, 2, 2, 2)
        container_layout.setSpacing(2)
        
        n = len(self.datapoints)
        if n == 0:
            n = 1
        plot_height = 120
        total_height = n * (plot_height + 4)
        
        self.figure = Figure(figsize=(8, total_height / 100), dpi=100)
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setFixedHeight(total_height)
        # Maus-Scroll weiterleiten
        self.canvas.wheelEvent = lambda e: scroll.verticalScrollBar().setValue(
            scroll.verticalScrollBar().value() - e.angleDelta().y() // 2
        )
        # Hover-Tooltip aktivieren
        self.annotation = None
        self.canvas.mpl_connect('motion_notify_event', self.on_hover)
        self.canvas.mpl_connect('axes_leave_event', self.on_leave)
        self.canvas.mpl_connect('button_press_event', self.on_double_click)
        
        container_layout.addWidget(self.canvas)
        container.setLayout(container_layout)
        scroll.setWidget(container)
        self.main_layout.addWidget(scroll)

    def on_double_click(self, event):
        """Doppelklick auf Subplot → Zoom-Fenster"""
        if not event.dblclick or event.inaxes is None:
            return
        for i, subplot_ax in enumerate(self.figure.get_axes()):
            if subplot_ax == event.inaxes:
                items = list(self.history.items())
                if i < len(items):
                    self._open_zoom_window(*items[i])
                break

    def _open_zoom_window(self, desc, d):
        """Öffnet großes Einzelplot-Fenster mit Live-Update"""
        if not d.get('timestamps') or not d.get('values'):
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Zoom – {desc}")
        dlg.setWindowFlags(dlg.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint)
        dlg.resize(900, 420)
        layout = QVBoxLayout(dlg)

        fig = Figure(figsize=(9, 4), dpi=100)
        canvas = FigureCanvas(fig)
        layout.addWidget(canvas)

        zoom_tooltip = [None]

        def redraw():
            current_d = self.history.get(desc, d)
            if not current_d.get('timestamps') or not current_d.get('values'):
                return
            ax.cla()
            x = list(range(len(current_d['values'])))
            ax.plot(x, current_d['values'], linewidth=1.5, color='#1976D2')

            cfg_min, cfg_max = current_d.get('min'), current_d.get('max')
            if cfg_min is not None and cfg_max is not None:
                try:
                    ymin, ymax = float(cfg_min), float(cfg_max)
                    if ymax > ymin:
                        m = (ymax - ymin) * 0.05
                        ax.set_ylim(ymin - m, ymax + m)
                except (ValueError, TypeError):
                    pass

            unit_str = current_d.get('unit', '')
            ax.set_title(f"{desc} [{unit_str}]", fontsize=11, fontweight='bold')
            ax.grid(True, alpha=0.3)

            npts = len(current_d['timestamps'])
            step = max(1, npts // 10)
            tick_pos = list(range(0, npts, step))
            tick_labels = [current_d['timestamps'][j].strftime('%H:%M:%S') for j in tick_pos if j < npts]
            ax.set_xticks(tick_pos[:len(tick_labels)])
            ax.set_xticklabels(tick_labels, rotation=30, ha='right', fontsize=8)

            zoom_tooltip[0] = None
            fig.tight_layout(pad=0.6)
            canvas.draw_idle()

        ax = fig.add_subplot(1, 1, 1)
        redraw()

        # Live-Update Timer
        timer = QTimer(dlg)
        timer.timeout.connect(redraw)
        timer.start(2000)

        # Tooltip
        def zoom_hover(event):
            if event.inaxes != ax or event.xdata is None:
                return
            xi = int(round(event.xdata))
            current_d = self.history.get(desc, d)
            if 0 <= xi < len(current_d.get('timestamps', [])):
                if zoom_tooltip[0]:
                    try:
                        zoom_tooltip[0].remove()
                    except Exception:
                        pass
                unit_str = current_d.get('unit', '')
                zoom_tooltip[0] = ax.text(
                    0.02, 0.02,
                    f"{current_d['timestamps'][xi].strftime('%H:%M:%S')} → {current_d['values'][xi]:.2f} {unit_str}",
                    transform=ax.transAxes, fontsize=9, color='white', fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.5', facecolor='blue', alpha=0.8, edgecolor='none'),
                    verticalalignment='bottom', horizontalalignment='left', zorder=1000
                )
                canvas.draw_idle()

        def zoom_leave(event):
            if zoom_tooltip[0]:
                try:
                    zoom_tooltip[0].remove()
                except Exception:
                    pass
                zoom_tooltip[0] = None
                canvas.draw_idle()

        canvas.mpl_connect('motion_notify_event', zoom_hover)
        canvas.mpl_connect('axes_leave_event', zoom_leave)

        dlg.show()

    def on_hover(self, event):
        """Zeigt Tooltip beim Hover über Datenpunkte - robust gegen figure.clear()"""
        if event.inaxes is None or not self.history:
            return
        
        ax = event.inaxes
        if event.xdata is None or event.ydata is None:
            return
        
        x_mouse = int(round(event.xdata))
        
        # Finde den Subplot-Index
        subplot_idx = None
        for i, subplot_ax in enumerate(self.figure.get_axes()):
            if subplot_ax == ax:
                subplot_idx = i
                break
        
        if subplot_idx is None:
            return
        
        # Finde den entsprechenden Datenpunkt
        items = list(self.history.items())
        if subplot_idx >= len(items):
            return
        
        desc, d = items[subplot_idx]
        
        if not d.get('timestamps') or not d.get('values'):
            return
        
        if 0 <= x_mouse < len(d['timestamps']):
            timestamp = d['timestamps'][x_mouse]
            value = d['values'][x_mouse]
            unit = d.get('unit', '')
            
            # Entferne altes Tooltip-Text-Objekt falls vorhanden
            if hasattr(self, 'tooltip_text') and self.tooltip_text:
                try:
                    self.tooltip_text.remove()
                except Exception:
                    pass
            
            # Erstelle neues Text-Objekt links unten im Plot
            self.tooltip_text = ax.text(
                0.02, 0.02,  # Position: links unten (2% vom Rand)
                f"{timestamp.strftime('%H:%M:%S')} → {value:.2f} {unit}",
                transform=ax.transAxes,  # Relative Koordinaten
                fontsize=9,
                color='white',
                fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='blue', alpha=0.8, edgecolor='none'),
                verticalalignment='bottom',
                horizontalalignment='left',
                zorder=1000  # Immer im Vordergrund
            )
            self.canvas.draw_idle()

    def on_leave(self, event):
        """Löscht Tooltip wenn Maus Plot verlässt"""
        if hasattr(self, 'tooltip_text') and self.tooltip_text:
            try:
                self.tooltip_text.remove()
                self.tooltip_text = None
                self.canvas.draw_idle()
            except Exception:
                pass


    def plot_trends(self):
        try:
            if not self.figure:
                return
            
            self.figure.clear()
            items = list(self.history.items())
            n = len(items)
            if n == 0:
                self.canvas.draw()
                return

            for i, (desc, d) in enumerate(items):
                if not d['values'] or not d['timestamps']:
                    continue
                
                ax = self.figure.add_subplot(n, 1, i + 1)
                x = list(range(len(d['values'])))
                # Kein Marker, nur Linie
                ax.plot(x, d['values'], linewidth=1.2, color='#1976D2')
                
                # Y-Achse aus Config min/max – nur wenn beide vorhanden, sonst Auto
                cfg_min = d.get('min', None)
                cfg_max = d.get('max', None)
                if cfg_min is not None and cfg_max is not None:
                    try:
                        ymin = float(cfg_min)
                        ymax = float(cfg_max)
                        if ymax > ymin:
                            margin = (ymax - ymin) * 0.05
                            ax.set_ylim(ymin - margin, ymax + margin)
                    except (ValueError, TypeError):
                        pass  # Fallback: matplotlib Auto-Skalierung
                
                unit_str = d.get('unit', '')
                # Schriftgrösse 8, fett
                ax.set_ylabel(f"{desc}\n[{unit_str}]", fontsize=9, fontweight='bold',
                              rotation=0, ha='right', va='center')
                ax.tick_params(labelsize=6)
                ax.grid(True, alpha=0.2)
                
                if i == n - 1 and d['timestamps']:
                    npts = len(d['timestamps'])
                    step = max(1, npts // 8)
                    tick_pos = list(range(0, npts, step))
                    tick_labels = [d['timestamps'][j].strftime('%H:%M') for j in tick_pos if j < len(d['timestamps'])]
                    ax.set_xticks(tick_pos[:len(tick_labels)])
                    ax.set_xticklabels(tick_labels, rotation=30, ha='right', fontsize=6)
                else:
                    ax.set_xticks([])

            # tight_layout immer aufrufen – verhindert verschobene Ansicht beim ersten Zeichnen
            try:
                self.figure.tight_layout(pad=0.4)
            except Exception:
                pass
            
            self.canvas.draw()
        except Exception as e:
            print(f"⚠️ Fehler beim Zeichnen Analog-Trend: {e}")


class DigitalTrendWidget(QWidget):
    """Widget: Jeder digitale Trend in eigenem Subplot (0/1) + Scrollbar"""
    def __init__(self, unit_name, datapoints, parent=None, display_window_minutes=120):
        super().__init__(parent)
        self.unit_name = unit_name
        self.datapoints = datapoints
        self.display_window_minutes = display_window_minutes  # None = unbegrenzt
        self.history = {}
        self.figure = None
        self.canvas = None
        self.annotation = None
        self.tooltip_text = None
        self.plots_created = False
        self.desc_set = {p.get('description', '').strip().lower() for p in datapoints}
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.placeholder = QLabel("Sammle Daten... Charts werden geladen wenn genug Daten vorhanden sind.")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setStyleSheet("color: gray; font-size: 11px; padding: 40px;")
        layout.addWidget(self.placeholder)
        
        self.setLayout(layout)
        self.main_layout = layout

    def update_values(self, data):
        if self.unit_name not in data:
            return
        unit_data = data[self.unit_name]
        first_point = next(iter(unit_data.values()), {})
        timestamp = first_point.get('__timestamp__', None)
        if timestamp is None or not hasattr(timestamp, 'strftime'):
            timestamp = datetime.now()

        for desc, point_data in unit_data.items():
            if desc.startswith('__'):
                continue
            if desc.strip().lower() not in self.desc_set:
                continue
            if desc not in self.history:
                self.history[desc] = {'timestamps': [], 'values': []}
            self.history[desc]['timestamps'].append(timestamp)
            self.history[desc]['values'].append(point_data.get('value', 0))

            if self.display_window_minutes is not None:
                from datetime import timedelta
                cutoff_time = timestamp - timedelta(minutes=self.display_window_minutes)
                valid_indices = [i for i, t in enumerate(self.history[desc]['timestamps']) if t >= cutoff_time]
                if valid_indices:
                    self.history[desc]['timestamps'] = [self.history[desc]['timestamps'][i] for i in valid_indices]
                    self.history[desc]['values'] = [self.history[desc]['values'][i] for i in valid_indices]

        if not self.plots_created:
            has_enough_data = any(len(h['values']) >= 3 for h in self.history.values())
            if has_enough_data:
                self.create_plots()
                self.plots_created = True
        
        # Beim Bulk-Laden (loading_mode=True) kein Neuzeichnen – nur am Ende einmal
        if self.plots_created and not getattr(self, 'loading_mode', False):
            self.plot_trends()
    
    def create_plots(self):
        """Erstellt die Plot-Widgets (nur einmal aufgerufen)"""
        self.placeholder.setParent(None)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        
        container = QWidget()
        container_layout = QVBoxLayout()
        container_layout.setContentsMargins(2, 2, 2, 2)
        container_layout.setSpacing(2)
        
        n = len(self.datapoints)
        if n == 0:
            n = 1
        plot_height = 80
        total_height = n * (plot_height + 4)
        
        self.figure = Figure(figsize=(8, total_height / 100), dpi=100)
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setFixedHeight(total_height)
        # Maus-Scroll weiterleiten
        self.canvas.wheelEvent = lambda e: scroll.verticalScrollBar().setValue(
            scroll.verticalScrollBar().value() - e.angleDelta().y() // 2
        )
        # Hover-Tooltip aktivieren
        self.annotation = None
        self.canvas.mpl_connect('motion_notify_event', self.on_hover)
        self.canvas.mpl_connect('axes_leave_event', self.on_leave)
        self.canvas.mpl_connect('button_press_event', self.on_double_click)
        
        container_layout.addWidget(self.canvas)
        container.setLayout(container_layout)
        scroll.setWidget(container)
        self.main_layout.addWidget(scroll)

    def on_double_click(self, event):
        """Doppelklick auf Subplot → Zoom-Fenster"""
        if not event.dblclick or event.inaxes is None:
            return
        for i, subplot_ax in enumerate(self.figure.get_axes()):
            if subplot_ax == event.inaxes:
                items = list(self.history.items())
                if i < len(items):
                    self._open_zoom_window(*items[i])
                break

    def _open_zoom_window(self, desc, d):
        """Öffnet großes Einzelplot-Fenster (digital 0/1) mit Live-Update"""
        if not d.get('timestamps') or not d.get('values'):
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Zoom – {desc}")
        dlg.setWindowFlags(dlg.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint)
        dlg.resize(900, 300)
        layout = QVBoxLayout(dlg)

        fig = Figure(figsize=(9, 2.5), dpi=100)
        canvas = FigureCanvas(fig)
        layout.addWidget(canvas)

        zoom_tooltip = [None]

        def redraw():
            current_d = self.history.get(desc, d)
            if not current_d.get('timestamps') or not current_d.get('values'):
                return
            ax.cla()
            x = list(range(len(current_d['values'])))
            ax.step(x, current_d['values'], linewidth=1.5, color='#D32F2F', where='post')
            ax.set_ylim(-0.2, 1.2)
            ax.set_yticks([0, 1])
            ax.set_yticklabels(['AUS', 'EIN'], fontsize=9)
            ax.set_title(desc, fontsize=11, fontweight='bold')
            ax.grid(True, axis='x', alpha=0.3)

            npts = len(current_d['timestamps'])
            step = max(1, npts // 10)
            tick_pos = list(range(0, npts, step))
            tick_labels = [current_d['timestamps'][j].strftime('%H:%M:%S') for j in tick_pos if j < npts]
            ax.set_xticks(tick_pos[:len(tick_labels)])
            ax.set_xticklabels(tick_labels, rotation=30, ha='right', fontsize=8)

            zoom_tooltip[0] = None
            fig.tight_layout(pad=0.6)
            canvas.draw_idle()

        ax = fig.add_subplot(1, 1, 1)
        redraw()

        # Live-Update Timer
        timer = QTimer(dlg)
        timer.timeout.connect(redraw)
        timer.start(2000)

        # Tooltip
        def zoom_hover(event):
            if event.inaxes != ax or event.xdata is None:
                return
            xi = int(round(event.xdata))
            current_d = self.history.get(desc, d)
            if 0 <= xi < len(current_d.get('timestamps', [])):
                if zoom_tooltip[0]:
                    try:
                        zoom_tooltip[0].remove()
                    except Exception:
                        pass
                status = "EIN" if current_d['values'][xi] == 1 else "AUS"
                zoom_tooltip[0] = ax.text(
                    0.02, 0.02,
                    f"{current_d['timestamps'][xi].strftime('%H:%M:%S')} → {status}",
                    transform=ax.transAxes, fontsize=9, color='white', fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.5', facecolor='darkred', alpha=0.8, edgecolor='none'),
                    verticalalignment='bottom', horizontalalignment='left', zorder=1000
                )
                canvas.draw_idle()

        def zoom_leave(event):
            if zoom_tooltip[0]:
                try:
                    zoom_tooltip[0].remove()
                except Exception:
                    pass
                zoom_tooltip[0] = None
                canvas.draw_idle()

        canvas.mpl_connect('motion_notify_event', zoom_hover)
        canvas.mpl_connect('axes_leave_event', zoom_leave)

        dlg.show()

    def on_hover(self, event):
        """Zeigt Tooltip beim Hover über Datenpunkte - robust gegen figure.clear()"""
        if event.inaxes is None or not self.history:
            return
        
        ax = event.inaxes
        if event.xdata is None or event.ydata is None:
            return
        
        x_mouse = int(round(event.xdata))
        
        # Finde den Subplot-Index
        subplot_idx = None
        for i, subplot_ax in enumerate(self.figure.get_axes()):
            if subplot_ax == ax:
                subplot_idx = i
                break
        
        if subplot_idx is None:
            return
        
        # Finde den entsprechenden Datenpunkt
        items = list(self.history.items())
        if subplot_idx >= len(items):
            return
        
        desc, d = items[subplot_idx]
        
        if not d.get('timestamps') or not d.get('values'):
            return
        
        if 0 <= x_mouse < len(d['timestamps']):
            timestamp = d['timestamps'][x_mouse]
            value = d['values'][x_mouse]
            status = "EIN" if value == 1 else "AUS"
            
            # Entferne altes Tooltip-Text-Objekt falls vorhanden
            if hasattr(self, 'tooltip_text') and self.tooltip_text:
                try:
                    self.tooltip_text.remove()
                except Exception:
                    pass
            
            # Erstelle neues Text-Objekt links unten im Plot
            self.tooltip_text = ax.text(
                0.02, 0.02,  # Position: links unten
                f"{timestamp.strftime('%H:%M:%S')} → {status}",
                transform=ax.transAxes,
                fontsize=9,
                color='white',
                fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='darkred', alpha=0.8, edgecolor='none'),
                verticalalignment='bottom',
                horizontalalignment='left',
                zorder=1000
            )
            self.canvas.draw_idle()

    def on_leave(self, event):
        """Löscht Tooltip wenn Maus Plot verlässt"""
        if hasattr(self, 'tooltip_text') and self.tooltip_text:
            try:
                self.tooltip_text.remove()
                self.tooltip_text = None
                self.canvas.draw_idle()
            except Exception:
                pass


    def plot_trends(self):
        try:
            if not self.figure:
                return
            
            self.figure.clear()
            items = list(self.history.items())
            n = len(items)
            if n == 0:
                self.canvas.draw()
                return

            for i, (desc, d) in enumerate(items):
                if not d['values'] or not d['timestamps']:
                    continue
                
                ax = self.figure.add_subplot(n, 1, i + 1)
                x = list(range(len(d['values'])))
                ax.step(x, d['values'], where='post', linewidth=1.2, color='#D32F2F')
                
                ax.set_ylim(-0.1, 1.1)
                ax.set_yticks([0, 1])
                ax.set_yticklabels(['0', '1'], fontsize=6)
                # Schriftgrösse 8, fett
                ax.set_ylabel(desc, fontsize=9, fontweight='bold', rotation=0, ha='right', va='center')
                ax.tick_params(labelsize=6)
                ax.grid(True, alpha=0.2, axis='x')
                
                if i == n - 1 and d['timestamps']:
                    npts = len(d['timestamps'])
                    step = max(1, npts // 8)
                    tick_pos = list(range(0, npts, step))
                    tick_labels = [d['timestamps'][j].strftime('%H:%M') for j in tick_pos if j < len(d['timestamps'])]
                    ax.set_xticks(tick_pos[:len(tick_labels)])
                    ax.set_xticklabels(tick_labels, rotation=30, ha='right', fontsize=6)
                else:
                    ax.set_xticks([])

            # tight_layout immer aufrufen – verhindert verschobene Ansicht beim ersten Zeichnen
            try:
                self.figure.tight_layout(pad=0.4)
            except Exception:
                pass
            
            self.canvas.draw()
        except Exception as e:
            print(f"⚠️ Fehler beim Zeichnen Digital-Trend: {e}")


class UnitVisualizationTab(QWidget):
    """Tab zur Visualisierung einer Unit"""
    def __init__(self, unit_name, unit_info, data, history, parent=None, display_window_minutes=120):
        super().__init__(parent)
        self.unit_name = unit_name
        self.unit_info = unit_info
        self.data = data
        self.history = history
        self.display_window_minutes = display_window_minutes
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(3)

        # Header: eine kompakte Zeile
        ip = self.unit_info.get('ip', '')
        com = self.unit_info.get('com', '')
        slave_id = self.unit_info.get('slave_id', 'N/A')
        protocol = self.unit_info.get('protocol', 'modbus')
        if protocol == 'bacnet':
            port = self.unit_info.get('port', 47808)
            dev_inst = self.unit_info.get('device_instance', slave_id)
            conn = f"BACnet IP: {ip}:{port}  |  DevInst: {dev_inst}"
        elif ip:
            conn = f"TCP: {ip}   |   Slave-ID: {slave_id}"
        else:
            conn = f"RTU: {com}   |   Slave-ID: {slave_id}"
        header = QLabel(f"  {self.unit_name}   |   {conn}")
        header.setStyleSheet(
            "background-color: #1565C0; color: white; padding: 3px 6px; "
            "font-weight: bold; font-size: 9px;"
        )
        header.setFixedHeight(22)
        layout.addWidget(header)

        # Datenpunkte nach Typ aufteilen
        all_points = self.unit_info['datapoints']
        digital_points = [p for p in all_points if
                          p.get('typ', '').lower() in MODBUS_DIGITAL_TYPES
                          or p.get('typ', '').upper() in BACNET_DIGITAL_TYPES
                          or p.get('register', '').lower() == 'coil'
                          or p.get('register', '').lower() == 'discrete'
                          or p.get('register', '').lower() == 'status']
        analog_points  = [p for p in all_points if p not in digital_points]

        # --- Digitale LEDs (kompakt oben) ---
        if digital_points:
            dig_label = QLabel(f"  ● Digitale Signale ({len(digital_points)})")
            dig_label.setStyleSheet(
                "background-color: #388E3C; color: white; padding: 2px 6px; "
                "font-weight: bold; font-size: 8px;"
            )
            dig_label.setFixedHeight(18)
            layout.addWidget(dig_label)
            self.digital_widget = DigitalDisplayWidget(self.unit_name, digital_points)
            layout.addWidget(self.digital_widget)

        # --- Trends: Links Digital (schmal), Mitte+Rechts Analog (je 50%) ---
        # QSplitter: proportionale Startbreiten (Digital : Analog 1 : Analog 2 = 2 : 3 : 3),
        # unabhängig von der Bildschirmgröße, per Maus verschiebbar
        trend_row = QSplitter(Qt.Orientation.Horizontal)
        trend_row.setChildrenCollapsible(False)
        trend_row.setHandleWidth(4)
        _trend_weights = []

        # Links: Digitale Trends (schmal)
        if digital_points:
            digital_container = QWidget()
            digital_container.setMinimumWidth(180)  # Mindestbreite, damit Achsenbeschriftung sichtbar bleibt
            dl = QVBoxLayout()
            dl.setContentsMargins(0, 0, 0, 0)
            dl.setSpacing(1)
            lbl2 = QLabel(f"  📉 Digital ({len(digital_points)})")
            lbl2.setStyleSheet(
                "background-color: #B71C1C; color: white; padding: 2px 4px; "
                "font-weight: bold; font-size: 8px;"
            )
            lbl2.setFixedHeight(16)
            dl.addWidget(lbl2)
            self.digital_trend_widget = DigitalTrendWidget(self.unit_name, digital_points,
                                                             display_window_minutes=self.display_window_minutes)
            dl.addWidget(self.digital_trend_widget, stretch=1)
            digital_container.setLayout(dl)
            trend_row.addWidget(digital_container)
            _trend_weights.append(2)

        # Mitte + Rechts: Analoge Trends in 2 Spalten aufgeteilt
        if analog_points:
            # Teile analog_points in zwei Hälften
            mid = (len(analog_points) + 1) // 2  # Aufrunden für ungerade Anzahl
            analog_left = analog_points[:mid]
            analog_right = analog_points[mid:]
            
            # Linke Analog-Spalte
            if analog_left:
                analog_container_left = QWidget()
                al_left = QVBoxLayout()
                al_left.setContentsMargins(0, 0, 0, 0)
                al_left.setSpacing(1)
                lbl_left = QLabel(f"  📈 Analog 1 ({len(analog_left)})")
                lbl_left.setStyleSheet(
                    "background-color: #E65100; color: white; padding: 2px 4px; "
                    "font-weight: bold; font-size: 8px;"
                )
                lbl_left.setFixedHeight(16)
                al_left.addWidget(lbl_left)
                self.analog_widget_left = AnalogTrendWidget(self.unit_name, analog_left,
                                                              display_window_minutes=self.display_window_minutes)
                al_left.addWidget(self.analog_widget_left, stretch=1)
                analog_container_left.setLayout(al_left)
                analog_container_left.setMinimumWidth(220)
                trend_row.addWidget(analog_container_left)
                _trend_weights.append(3)
            
            # Rechte Analog-Spalte
            if analog_right:
                analog_container_right = QWidget()
                al_right = QVBoxLayout()
                al_right.setContentsMargins(0, 0, 0, 0)
                al_right.setSpacing(1)
                lbl_right = QLabel(f"  📈 Analog 2 ({len(analog_right)})")
                lbl_right.setStyleSheet(
                    "background-color: #E65100; color: white; padding: 2px 4px; "
                    "font-weight: bold; font-size: 8px;"
                )
                lbl_right.setFixedHeight(16)
                al_right.addWidget(lbl_right)
                self.analog_widget_right = AnalogTrendWidget(self.unit_name, analog_right,
                                                               display_window_minutes=self.display_window_minutes)
                al_right.addWidget(self.analog_widget_right, stretch=1)
                analog_container_right.setLayout(al_right)
                analog_container_right.setMinimumWidth(220)
                trend_row.addWidget(analog_container_right)
                _trend_weights.append(3)

        # Startaufteilung proportional + Stretch-Faktoren (gilt auch beim Vergrößern/Verkleinern)
        for _i, _w in enumerate(_trend_weights):
            trend_row.setStretchFactor(_i, _w)
        trend_row.setSizes([_w * 100 for _w in _trend_weights])

        layout.addWidget(trend_row, stretch=1)
        self.setLayout(layout)

    def update_display(self, data):
        if hasattr(self, 'digital_widget'):
            self.digital_widget.update_values(data)
        if hasattr(self, 'analog_widget_left'):
            self.analog_widget_left.update_values(data)
        if hasattr(self, 'analog_widget_right'):
            self.analog_widget_right.update_values(data)
        if hasattr(self, 'digital_trend_widget'):
            self.digital_trend_widget.update_values(data)


class OverviewTab(QWidget):
    """Übersichts-Tab mit Live-Werten – horizontales Dashboard"""

    _write_finished = pyqtSignal(bool, str)

    def __init__(self, config, data, main_window=None, parent=None):
        super().__init__(parent)
        self.config = config
        self.data = data
        self.main_window = main_window
        self.value_items = {}
        self.tables = {}
        self._write_finished.connect(self._on_write_finished)
        self.init_ui()

    def _on_write_finished(self, ok, message):
        """Ergebnis eines Schreibvorgangs (läuft im GUI-Thread)."""
        if not ok:
            QMessageBox.warning(self, "Fehler", message)

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(4, 4, 4, 4)

        title = QLabel("📊 Übersicht – Alle Datenpunkte (Live)")
        title.setStyleSheet(
            "background-color: #37474F; color: white; padding: 3px 6px; "
            "font-weight: bold; font-size: 9px;"
        )
        title.setFixedHeight(22)
        layout.addWidget(title)

        # ── Scrollbereich (horizontal) ──────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(False)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        container = QWidget()
        hbox = QHBoxLayout()
        hbox.setSpacing(10)
        hbox.setContentsMargins(2, 2, 2, 2)

        container.setLayout(hbox)
        container.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Minimum)

        units = self.config.get_units()

        for unit_name in sorted(units.keys()):
            unit_info = units[unit_name]

            table = QTableWidget()
            table.setColumnCount(5)
            table.setHorizontalHeaderLabels([
                "Adresse", "Typ", "Beschreibung", "Ist-Wert", "Soll-Wert"
            ])

            table.setMinimumWidth(500)
            table.setMaximumWidth(700) #  geändert von 420
            #table.setMaximumHeight(920)
            table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

            r = 0
            for point in unit_info['datapoints']:
                description = point.get('description', '')
                address = point.get('address', '')
                typ = point.get('typ', '')
                register = point.get('register', '')
                bms_access = point.get('bms-access', 'r').strip().lower()

                table.insertRow(r)
                table.setItem(r, 0, QTableWidgetItem(str(address)))
                # Typ-Label: BACnet-Typen direkt anzeigen, Modbus mit Register
                typ_display = typ if typ.upper() in BACNET_OBJ_TYPE_MAP else f"{register}/{typ}"
                table.setItem(r, 1, QTableWidgetItem(typ_display))
                table.setItem(r, 2, QTableWidgetItem(description))

                val_item = QTableWidgetItem("–")
                val_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(r, 3, val_item)
                self.value_items[(unit_name, description)] = val_item

                if bms_access == 'rw':
                    write_widget = QWidget()
                    wl = QHBoxLayout()
                    wl.setContentsMargins(2, 1, 2, 1)
                    wl.setSpacing(3)

                    try:
                        min_v = float(point.get('min', 0) or 0)
                        max_v = float(point.get('max', 100) or 100)
                    except Exception:
                        min_v, max_v = 0.0, 100.0

                    spinbox = QDoubleSpinBox()
                    spinbox.setMinimum(min_v)
                    spinbox.setMaximum(max_v)
                    spinbox.setDecimals(1)
                    spinbox.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)  # keine Pfeile -> mehr Platz für den Wert
                    spinbox.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    spinbox.setFixedWidth(85)
                    wl.addWidget(spinbox)

                    btn = QPushButton("✏️")
                    btn.setFixedSize(24, 20)

                    def make_handler(u, p, sb):
                        def handler():
                            self.write_value(u, p, sb.value())
                        return handler

                    btn.clicked.connect(make_handler(unit_name, point, spinbox))
                    wl.addWidget(btn)

                    write_widget.setLayout(wl)
                    table.setCellWidget(r, 4, write_widget)
                else:
                    table.setItem(r, 4, QTableWidgetItem(""))

                r += 1

            table.resizeColumnsToContents()
            table.setColumnWidth(4, 125)  # Soll-Wert: Feld (85) + Stift-Button + Rand
            header_h = table.horizontalHeader().height()
            rows_h = sum(table.rowHeight(i) for i in range(r))
            table.setFixedHeight(header_h + rows_h + 4)

            TITLE_H = 24   # feste Titelleisten-Höhe (1 Zeile)

            wrapper_layout = QVBoxLayout()
            wrapper_layout.setContentsMargins(0, 0, 0, 0)
            wrapper_layout.setSpacing(0)

            header = QLabel(unit_name)
            header.setStyleSheet(
                "background-color: #1976D2; color: white; padding: 4px; font-weight: bold;"
            )
            header.setFixedHeight(TITLE_H)
            header.setWordWrap(False)
            header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

            wrapper_layout.addWidget(header)
            wrapper_layout.addWidget(table)

            wrapper = QWidget()
            wrapper.setLayout(wrapper_layout)
            wrapper.setMinimumWidth(440)
            # Wrapper auf exakt Titel + Tabelle fixieren → kein Strecken
            wrapper.setFixedHeight(TITLE_H + table.height())

            hbox.addWidget(wrapper)
            self.tables[unit_name] = table

        scroll.setWidget(container)
        layout.addWidget(scroll)
        self.setLayout(layout)

    def write_value(self, unit_name, point, value):
        try:
            address = int(point.get('address', 0))
            register = point.get('register', 'holding').lower()
            if register == 'status':
                register = 'discrete'
            typ = point.get('typ', 'uint16').lower()
            bereich = point.get('factor', '1')

            # float_endian tolerant aus CSV lesen
            def _get_float_endian(p):
                for k in p:
                    if k.lower().replace(' ', '').replace('_', '') == 'floatendian':
                        return p[k].strip().lower() if isinstance(p[k], str) else 'big'
                return 'big'
            float_endian = _get_float_endian(point)

            if self.main_window is None or self.main_window.reader is None:
                QMessageBox.warning(self, "Nicht verbunden",
                                    "Schreiben nur im Live-Modus möglich.")
                return

            reader = self.main_window.reader
            description = point.get('description', f'Adr {address}')
            print(f"✍️ SCHREIBEN angefordert: {unit_name} / {description} "
                  f"(Adr {address}, {register}, {typ}) = {value}")

            # Schreiben im Hintergrund – GUI bleibt bedienbar, auch bei Timeout/Lock des Readers
            def _worker():
                try:
                    ok = bool(reader.write_register(
                        unit_name, address, register, typ, value, bereich, float_endian))
                    msg = f"Schreiben fehlgeschlagen: {unit_name} / {description}"
                except (KeyboardInterrupt, SystemExit):
                    raise
                except BaseException as ex:
                    ok = False
                    msg = f"Schreiben fehlgeschlagen: {unit_name} / {description}\n{type(ex).__name__}: {ex}"
                print(f"{'✅' if ok else '❌'} SCHREIBEN {'erfolgreich' if ok else 'fehlgeschlagen'}: "
                      f"{unit_name} / {description} = {value}")
                self._write_finished.emit(ok, msg)

            threading.Thread(target=_worker, daemon=True, name=f"write-{unit_name}").start()

        except Exception as e:
            QMessageBox.warning(self, "Fehler", str(e))

    def update_display(self, data):
        for (unit_name, description), item in self.value_items.items():
            if unit_name in data and description in data[unit_name]:
                value = data[unit_name][description]['value']
                unit_str = data[unit_name][description].get('unit', '')
                item.setText(f"{value} {unit_str}".strip())

                if isinstance(value, (int, float)):
                    item.setForeground(QColor(0, 0, 0))
                    if value == 1:
                        item.setBackground(QColor(220, 255, 220))
                    elif value == 0:
                        item.setBackground(QColor(255, 220, 220))
                    else:
                        item.setBackground(QColor(240, 248, 255))


class ModbusVisualizerWindow(QMainWindow):
    """Hauptfenster für die Modbus-Visualisierung"""
    def __init__(self, splash=None):
        super().__init__()
        self.splash = splash  # Splash-Referenz für späteren Close
        self.setWindowTitle(f"{Version}")
        
        # 🔧 FIX: Fenster-Größe dynamisch an aktuellen Bildschirm anpassen
        screen = QApplication.primaryScreen()
        screen_geometry = screen.geometry()
        
        # 90% der verfügbaren Bildschirm-Größe nutzen
        window_width = int(screen_geometry.width() * 0.90)
        window_height = int(screen_geometry.height() * 0.90)
        
        # Fenster in Bildschirm-Mitte positionieren
        x_pos = (screen_geometry.width() - window_width) // 2
        y_pos = (screen_geometry.height() - window_height) // 2
        
        print(f"📺 Bildschirm: {screen_geometry.width()}×{screen_geometry.height()}")
        print(f"🖥️  Fenster: {window_width}×{window_height} @ ({x_pos}, {y_pos})")
        
        self.setGeometry(x_pos, y_pos, window_width, window_height)
        
        self.config = None
        self.reader = None
        self.logger = None
        self.mode = None
        self.data = {}
        self.history = {}
        self.tabs = {}
        self.display_window_minutes = 120  # Standard-Anzeige-Zeitfenster für Trend-Charts
        self.replay_timer = None
        self.replay_timestamps = []
        self.replay_index = 0
        
        print("🚀 Modbus Visualisierung wird gestartet...")
        
        self.init_ui()
        self.showMaximized() # fenster in maximaler grösse öffnen
        
        # Starte Dateiauswahl NACH show() mit QTimer
        QTimer.singleShot(100, self.select_mode_and_files)
    
    def init_ui(self):
        """Initialisiert die UI"""
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── Header-Leiste ──────────────────────────────────────────────────
        header_bar = QWidget()
        header_bar.setStyleSheet("background-color: #263238;")
        header_bar.setFixedHeight(46)
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(10, 4, 10, 4)
        header_layout.setSpacing(12)

        # Unit-Namen / Status-Text
        self.header_label = QLabel("Modbus / BACnet Visualisierung - Initialisierung...")
        self.header_label.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        self.header_label.setStyleSheet("color: white; background: transparent;")
        header_layout.addWidget(self.header_label, stretch=1)

        # Ladebalken (initial versteckt, nur beim Trend-Laden sichtbar)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(14)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat(" Lade Trend... %p%")
        self.progress_bar.setStyleSheet(
            "QProgressBar { border: 1px solid #546E7A; border-radius: 3px; "
            "background: #37474F; color: white; font-size: 9px; }"
            "QProgressBar::chunk { background-color: #1976D2; border-radius: 2px; }"
        )
        self.progress_bar.setVisible(False)
        header_layout.addWidget(self.progress_bar, stretch=1)

        # Blinkendes Modus-Feld
        self.mode_indicator = QLabel("  ●  INITIALISIERUNG  ")
        self.mode_indicator.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        self.mode_indicator.setFixedHeight(28)
        self.mode_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mode_indicator.setStyleSheet(
            "color: #aaa; background-color: #455A64; border-radius: 4px; padding: 0 8px;"
        )
        header_layout.addWidget(self.mode_indicator)

        # Reset-Button
        self.reset_btn = QPushButton("🔄  Reset / Neu laden")
        self.reset_btn.setFixedHeight(28)
        self.reset_btn.setStyleSheet(
            "QPushButton { background-color: #A4B027; color: white; font-size: 10px; "
            "font-weight: bold; border-radius: 4px; padding: 0 12px; }"
            "QPushButton:hover { background-color: #454542; }"
            "QPushButton:pressed { background-color: #BF190C; }"
        )
        #self.reset_btn.setToolTip("Verbindung trennen und Dateiauswahl neu starten")
        self.reset_btn.clicked.connect(self.reset_and_reload)
        header_layout.addWidget(self.reset_btn)

        # Beenden-Button
        self.quit_btn = QPushButton("⏹  Beenden")
        self.quit_btn.setFixedHeight(28)
        self.quit_btn.setStyleSheet(
            "QPushButton { background-color: #212121; color: #FF5252; font-size: 10px; "
            "font-weight: bold; border-radius: 4px; padding: 0 12px; border: 1px solid #FF5252; }"
            "QPushButton:hover { background-color: #B71C1C; color: white; border: 1px solid #B71C1C; }"
            "QPushButton:pressed { background-color: #7F0000; }"
        )
        #self.quit_btn.setToolTip("Alle Verbindungen trennen und Programm beenden")

        
        self.quit_btn.clicked.connect(self.quit_application)
        header_layout.addWidget(self.quit_btn)

        header_bar.setLayout(header_layout)
        layout.addWidget(header_bar)

        # Blink-Timer (500 ms)
        self._blink_state = True
        self._blink_timer = QTimer()
        self._blink_timer.timeout.connect(self._blink_tick)
        self._blink_timer.start(500)

        self.tab_widget = QTabWidget()
        layout.addWidget(self.tab_widget)

        self.central_widget.setLayout(layout)

    # ── Blink-Logik ────────────────────────────────────────────────────────
    def _blink_tick(self):
        """Lässt das Modus-Feld blinken – nur im Live-Modus"""
        if self.mode not in ('live', 'bacnet_live', 'bacnet_mbs'):
            return
        self._blink_state = not self._blink_state
        color = {'live': '#038632',
                 'bacnet_live': '#CB06B7',
                 'bacnet_mbs': '#FD5910'}[self.mode]
        if self._blink_state:
            self.mode_indicator.setStyleSheet(
                f"color: white; background-color: {color}; border-radius: 4px; padding: 0 8px;"
            )
        else:
            self.mode_indicator.setStyleSheet(
                f"color: {color}; background-color: #37474F; border-radius: 4px; padding: 0 8px;"
            )

    def _set_mode_indicator(self, mode):
        """Setzt Farbe und Text des Modus-Indikators"""
        if mode == 'live':
            self.mode_indicator.setText("  ●  MODBUS LIVE  ")
            self.mode_indicator.setStyleSheet(
                "color: white; background-color: #C62828; border-radius: 4px; padding: 0 8px;"
            )
        elif mode == 'bacnet_live':
            self.mode_indicator.setText("  ●  BACNET LIVE  ")
            self.mode_indicator.setStyleSheet(
                "color: white; background-color: #7B1FA2; border-radius: 4px; padding: 0 8px;"
            )
        elif mode == 'bacnet_mbs':
            self.mode_indicator.setText("  ●  BACNET MBS LIVE  ")
            self.mode_indicator.setStyleSheet(
                "color: white; background-color: #E65100; border-radius: 4px; padding: 0 8px;"
            )
        elif mode == 'trend':
            self.mode_indicator.setText("  ■  TREND VISUALISIERUNG  ")
            self.mode_indicator.setStyleSheet(
                "color: white; background-color: #1565C0; border-radius: 4px; padding: 0 8px;"
            )
        else:
            self.mode_indicator.setText("  ●  INITIALISIERUNG  ")
            self.mode_indicator.setStyleSheet(
                "color: #aaa; background-color: #455A64; border-radius: 4px; padding: 0 8px;"
            )

    # ── Reset / Neu laden ──────────────────────────────────────────────────
    def reset_and_reload(self):
        """Stoppt alles und startet die Dateiauswahl neu"""
        reply = QMessageBox.question(
            self, "Reset bestätigen",
            "Aktuelle Verbindung trennen und neu starten?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        print("🔄 Reset wird durchgeführt...")

        # Timer + Reader sauber stoppen (Thread wird NIE zerstört solange er läuft)
        self._stop_all()

        # Zustand zurücksetzen
        self.mode = None
        self.config = None
        self.logger = None
        self.data = {}
        self.history = {}
        self.tabs = {}
        self.replay_timestamps = []
        self.replay_index = 0

        # Tabs leeren und Widgets freigeben (clear() löscht sie nicht!)
        while self.tab_widget.count():
            w = self.tab_widget.widget(0)
            self.tab_widget.removeTab(0)
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        if hasattr(self, 'overview_tab'):
            del self.overview_tab

        # Header zurücksetzen
        self.header_label.setText("Modbus / BACnet Visualizer - Initialisierung...")
        self._set_mode_indicator(None)
        if getattr(self, '_blink_timer', None) is not None:
            self._blink_timer.start(500)

        print("✅ Reset abgeschlossen – starte Dateiauswahl neu")
        QTimer.singleShot(100, self.select_mode_and_files)

    def _shutdown_reader(self):
        """Stoppt den Reader-Thread ohne Absturz.
        - Signale trennen (keine Events mehr in zerstörte Tabs)
        - stop() + ausreichend lange warten (BAC0 trennt erst nach der Schleife)
        - läuft der Thread danach noch, wird er in _zombie_readers gehalten,
          statt ein laufendes QThread-Objekt zu zerstören (= Hard-Crash)."""
        reader = self.reader
        self.reader = None
        if reader is None:
            return
        for sig in ('data_updated', 'error_occurred'):
            try:
                getattr(reader, sig).disconnect()
            except Exception:
                pass
        try:
            reader.stop()
        except Exception as e:
            print(f"⚠️ reader.stop() Fehler: {e}")
        if not reader.wait(10000):
            print("⚠️ Reader-Thread läuft noch – wird im Hintergrund weiter beendet")
            if not hasattr(self, '_zombie_readers'):
                self._zombie_readers = []
            self._zombie_readers.append(reader)
            def _cleanup(r=reader):
                try:
                    self._zombie_readers.remove(r)
                except ValueError:
                    pass
            reader.finished.connect(_cleanup)

    def _stop_all(self):
        """Stoppt alle laufenden Verbindungen und Timer – intern genutzt."""
        for attr in ('update_timer', 'replay_timer', '_blink_timer'):
            timer = getattr(self, attr, None)
            if timer is not None:
                try:
                    timer.stop()
                except Exception:
                    pass
        # Die Live-Timer neu anlegen zu lassen ist Sache der start_*-Methoden
        if getattr(self, 'update_timer', None) is not None:
            self.update_timer = None
        self.replay_timer = None
        self._shutdown_reader()
        print("✅ Alle Verbindungen getrennt")

    def quit_application(self):
        """Beendet das Programm sauber: Verbindungen trennen, dann schließen."""
        reply = QMessageBox.question(
            self, "Beenden",
            "Alle Verbindungen trennen und Programm beenden?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        print("⏹  Programm wird beendet...")
        self._stop_all()
        QApplication.quit()

    def closeEvent(self, event):
        """Wird beim Schließen des Fensters (X-Button) aufgerufen."""
        print("⏹  Fenster geschlossen – trenne Verbindungen...")
        self._stop_all()
        event.accept()

    def run_modscan(self):
        """Öffnet den Datenpunkt-Scanner und wartet, bis er geschlossen wird."""
        try:
            from dpscan import MainWindow as ScannerWindow
        except ImportError as e:
            QMessageBox.warning(self, "DP Scan", f"Scanner konnte nicht geladen werden:\n{e}")
            return

        # Fenster nur einmal erzeugen: Ergebnisse bleiben erhalten und
        # noch laufende Scan-Threads werden nicht mit dem Fenster zerstört
        if getattr(self, '_scanner_window', None) is None:
            self._scanner_window = ScannerWindow()
            self._scanner_window.setWindowModality(Qt.WindowModality.ApplicationModal)

        loop = QEventLoop()
        original_close = type(self._scanner_window).closeEvent

        def on_close(event):
            original_close(self._scanner_window, event)
            loop.quit()

        self._scanner_window.closeEvent = on_close
        self._scanner_window.show()
        loop.exec()

    def select_mode_and_files(self):
        """Wählt Modus und Dateien – mit Schritt-zurück-Unterstützung"""
        print("\n📋 Starte Dateiauswahl...")
        
        # Alle notwendigen Imports für diese Methode
        from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, 
                                      QLabel, QLineEdit, QTextEdit, QPushButton,
                                      QMessageBox, QFileDialog)
        
        state = 'mode'
        mode = None
        config_file = None
        poll_interval = 5
        
        while True:
            # ── Modus-Auswahl ──────────────────────────────────────────────
            if state == 'mode':
                # Splash schliessen kurz bevor Dialog erscheint
                if self.splash:
                    self.splash.close()
                    self.splash = None
                mode_dialog = ModeSelectionDialog(self)
                if mode_dialog.exec() != QDialog.DialogCode.Accepted:
                    print("❌ Modus-Auswahl abgebrochen")
                    # FIX: Graceful shutdown statt sys.exit()
                    QApplication.quit()
                    return
                mode = mode_dialog.selected_mode
                self.mode = mode
                print(f"✅ Modus gewählt: {mode}")
                if mode == 'dpscan':
                    self.run_modscan()      # kehrt zurück, wenn der Scanner geschlossen wird
                    self.mode = None
                    continue                # state bleibt 'mode' -> Auswahlmenü erscheint wieder
                elif mode == 'bacnet_live':
                    state = 'bacnet_config'
                elif mode == 'bacnet_mbs':
                    state = 'mbs_config'
                elif mode == 'trend':
                    state = 'trend_config_type'
                else:
                    state = 'config'
            
            # ── Modbus Config-CSV auswählen ────────────────────────────────
            elif state == 'config':
                config_dialog = FileSelectionDialog(self, "csv", "Wähle die Modbus-config.csv")
                if config_dialog.exec() != QDialog.DialogCode.Accepted or not config_dialog.get_selected_file():
                    print("↩️  Zurück zur Modus-Auswahl")
                    state = 'mode'
                    continue
                config_file = config_dialog.get_selected_file()
                print(f"✅ Config-Datei: {config_file}")
                self.config = ModbusConfig(config_file)
                if mode == 'live':
                    state = 'interval'
                else:
                    # Trend-Modus: Config-Typ-Auswahl überspringen, direkt Trend-CSV
                    state = 'trend'

            # ── Config-Typ Auswahl (Trend-Modus) ──────────────────────────
            elif state == 'trend_config_type':
                type_dialog = QDialog(self)
                type_dialog.setWindowTitle("Config-Typ für Trend")
                type_dialog.setGeometry(100, 100, 400, 200)
                tl = QVBoxLayout()
                tl.addWidget(QLabel("Welches Protokoll wurde für die Trend-Daten verwendet?"))
                btn_mod = QPushButton("Modbus config.csv wählen")
                btn_mod.setStyleSheet("background-color: #038632; color: white; padding: 12px; border-radius: 4px;")
                btn_bac = QPushButton("BACnet config.csv wählen")
                btn_bac.setStyleSheet("background-color: #CB06B7; color: white; padding: 12px; border-radius: 4px;")
                btn_back = QPushButton("↩️  Zurück")
                btn_back.setStyleSheet("padding: 8px;")
                chosen = [None]
                btn_mod.clicked.connect(lambda: [chosen.__setitem__(0, 'modbus'), type_dialog.accept()])
                btn_bac.clicked.connect(lambda: [chosen.__setitem__(0, 'bacnet'), type_dialog.accept()])
                btn_back.clicked.connect(type_dialog.reject)
                tl.addWidget(btn_mod)
                tl.addWidget(btn_bac)
                tl.addWidget(btn_back)
                type_dialog.setLayout(tl)
                if type_dialog.exec() != QDialog.DialogCode.Accepted or chosen[0] is None:
                    print("↩️  Zurück zur Modus-Auswahl")
                    state = 'mode'
                    continue
                state = 'trend_modbus_config' if chosen[0] == 'modbus' else 'trend_bacnet_config'

            # ── Modbus Config für Trend ────────────────────────────────────
            elif state == 'trend_modbus_config':
                config_dialog = FileSelectionDialog(self, "csv", "Wähle die Modbus-config.csv (für Trend)")
                if config_dialog.exec() != QDialog.DialogCode.Accepted or not config_dialog.get_selected_file():
                    print("↩️  Zurück zur Config-Typ-Auswahl")
                    state = 'trend_config_type'
                    continue
                config_file = config_dialog.get_selected_file()
                print(f"✅ Modbus Config für Trend: {config_file}")
                self.config = ModbusConfig(config_file)
                state = 'trend'

            # ── BACnet Config für Trend ────────────────────────────────────
            elif state == 'trend_bacnet_config':
                config_dialog = FileSelectionDialog(self, "csv", "Wähle die BACnet-config.csv (für Trend)")
                if config_dialog.exec() != QDialog.DialogCode.Accepted or not config_dialog.get_selected_file():
                    print("↩️  Zurück zur Config-Typ-Auswahl")
                    state = 'trend_config_type'
                    continue
                config_file = config_dialog.get_selected_file()
                print(f"✅ BACnet Config für Trend: {config_file}")
                self.config = BACnetConfig(config_file)
                state = 'trend'
            
            # ── MBS Config-CSV auswählen ───────────────────────────────────
            elif state == 'mbs_config':
                config_dialog = FileSelectionDialog(self, "csv", "Wähle die BACnet-config.csv (für MBS Gateway)")
                if config_dialog.exec() != QDialog.DialogCode.Accepted or not config_dialog.get_selected_file():
                    print("↩️  Zurück zur Modus-Auswahl")
                    state = 'mode'
                    continue
                config_file = config_dialog.get_selected_file()
                print(f"✅ MBS Config-Datei: {config_file}")
                self.config = BACnetConfig(config_file)
                state = 'mbs_settings'

            # ── MBS Gateway-Einstellungen ──────────────────────────────────
            elif state == 'mbs_settings':
                from PyQt6.QtWidgets import QLineEdit, QTextEdit, QLabel

                # IP aus erster Unit der config.csv vorbelegen
                csv_ip = ''
                try:
                    units = self.config.get_units()
                    for uinfo in units.values():
                        ip_candidate = uinfo.get('ip', '').strip()
                        if ip_candidate:
                            csv_ip = ip_candidate
                            break
                except Exception:
                    pass
                default_url = f"https://{csv_ip}" if csv_ip else "https://169.254.0.1"

                settings_dialog = QDialog(self)
                settings_dialog.setWindowTitle("MBS Gateway Verbindung")
                settings_dialog.setGeometry(100, 100, 520, 450)
                sl = QVBoxLayout()
                
                # Info-Text
                note = QLabel(
                    "🔐 MBS Gateway-Verbindung\n\n"
                    "Hinweise:\n"
                    "• Gateway-IP wird aus der config.csv gelesen (kann angepasst werden)\n"
                    "• Session-ID: Manuell vom MBS-Gateway kopieren (siehe Login-Anleitung)\n"
                    "• Route: Standard = 940"
                )
                note.setStyleSheet("color: #333; font-size: 10px; padding: 6px; background-color: #E8F5E9; border-radius: 4px;")
                note.setWordWrap(True)
                sl.addWidget(note)
                
                # Gateway HTTPS-URL
                sl.addWidget(QLabel("🌐 Gateway HTTPS-URL:"))
                url_edit = QLineEdit(default_url)
                url_edit.setPlaceholderText("z.B. https://169.254.0.1")
                sl.addWidget(url_edit)
                
                # Benutzername (optional)
                sl.addWidget(QLabel("👤 Benutzername (optional):"))
                user_edit = QLineEdit("gw")
                user_edit.setPlaceholderText("Standard: gw")
                sl.addWidget(user_edit)
                
                # Passwort (optional)
                sl.addWidget(QLabel("🔑 Passwort (optional):"))
                pass_edit = QLineEdit("GATEWAY")
                pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
                pass_edit.setPlaceholderText("Standard: GATEWAY")
                sl.addWidget(pass_edit)
                
                # Session-ID (WICHTIG - neu)
                sl.addWidget(QLabel("🎫 Session-ID (vom MBS-Gateway):"))
                session_info = QLabel(
                    "<b>Wie bekommst du die Session-ID?</b><br>"
                    "1. Öffne den Firefox Browser: <code>https://&lt;MBS-IP&gt;/cgi-bin/wwwugw.cgi</code><br>"
                    "2. Browser-DevTools (F12) > Netzwerkanalyse starten > XHR > Anfrage "
                    "im EDGE Browser > Request Headers > Authorization > Basic"
                    "3. Login mit Benutzername + Passwort<br>"
                    "   --> Nach erfolgreichem Login:<br>"
                    "   Session ID kopieren<br>"
                    "4. Session-ID hier einfügen"
                    
                )
                session_info.setStyleSheet(
                    "color: #000000; font-size: 10px; background-color: #D4FB04; padding: 6px; border-radius: 4px;"
                )
                session_info.setWordWrap(True)
                sl.addWidget(session_info)
                
                session_edit = QTextEdit()
                session_edit.setPlaceholderText(" Session-ID hier einfügen (oder leer lassen für automatischen Login)")
                session_edit.setMinimumHeight(60)
                session_edit.setMaximumHeight(80)
                sl.addWidget(session_edit)
                
                # Route
                sl.addWidget(QLabel("🛣️  BACnet Route (Standard: 940):"))
                route_edit = QLineEdit("940")
                route_edit.setPlaceholderText("940")
                sl.addWidget(route_edit)
                
                # Buttons
                btn_row = QHBoxLayout()
                btn_test = QPushButton("🧪 Verbindung testen")
                btn_test.setStyleSheet(
                    "background-color: #2196F3; color: white; padding: 10px; border-radius: 4px; font-weight: bold;"
                )
                btn_back = QPushButton("↩️  Zurück")
                btn_ok   = QPushButton("✅ Weiter")
                btn_ok.setStyleSheet("background-color: #E65100; color: white; padding: 10px; border-radius: 4px; font-weight: bold;")
                
                test_result = {'ok': False, 'msg': ''}
                
                def test_connection():
                    """Testet MBS-Verbindung mit eingegebenen Credentials"""
                    url = url_edit.text().strip()
                    user = user_edit.text().strip() or "gw"
                    pwd = pass_edit.text().strip() or "GATEWAY"
                    sess = session_edit.toPlainText().strip()
                    route = route_edit.text().strip() or "940"
                    
                    if not url:
                        QMessageBox.warning(settings_dialog, "Eingabe erforderlich", "Bitte Gateway-URL eingeben")
                        return
                    
                    # URL-Schema
                    if not url.startswith(('http://', 'https://')):
                        url = 'https://' + url
                    
                    try:
                        import requests, urllib3
                        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
                        
                        ugw_url = url.rstrip('/') + '/cgi-bin/wwwugw.cgi'
                        print(f"🧪 Teste MBS-Verbindung: {ugw_url}")
                        
                        session_http = requests.Session()
                        
                        # Wenn Session-ID eingegeben → direkt verwenden
                        if sess:
                            print(f"   Verwende eingegeben Session-ID: {sess[:20]}...")
                            try:
                                r = session_http.post(
                                    ugw_url,
                                    json={
                                        'method': 'ugw-dpstatus',
                                        'params': {'mode': 'first', 'pageSize': '10', 'route': route},
                                        'session': sess
                                    },
                                    timeout=5,
                                    verify=False
                                )
                                if r.status_code == 200:
                                    data = r.json()
                                    if 'error' not in str(data).lower():
                                        test_result['ok'] = True
                                        test_result['msg'] = f"✅ Session-ID gültig! {len(str(data))} Bytes Daten"
                                        QMessageBox.information(settings_dialog, "Test erfolgreich", test_result['msg'])
                                        return
                            except Exception as e:
                                test_result['msg'] = f"❌ Mit Session-ID: {str(e)[:100]}"
                        
                        # Fallback: Automatischer Login
                        print(f"   Automatischer Login als '{user}'...")
                        import hashlib
                        
                        for attempt, pw in enumerate([pwd, hashlib.md5(pwd.encode()).hexdigest()], 1):
                            method = "Klartext" if attempt == 1 else "MD5"
                            try:
                                r = session_http.post(
                                    ugw_url,
                                    json={'method': 'ugw-login', 'user': user, 'password': pw},
                                    timeout=5,
                                    verify=False
                                )
                                if r.status_code == 200:
                                    print(f"   ✅ Login ({method}) erfolgreich!")
                                    test_result['ok'] = True
                                    test_result['msg'] = f"✅ Automatischer Login erfolgreich! (Cookies gespeichert)"
                                    QMessageBox.information(settings_dialog, "Test erfolgreich", test_result['msg'])
                                    return
                            except Exception:
                                pass
                        
                        test_result['msg'] = "❌ Login fehlgeschlagen – bitte Session-ID manuell eingeben"
                        QMessageBox.warning(settings_dialog, "Test fehlgeschlagen", test_result['msg'])
                        
                    except Exception as e:
                        test_result['msg'] = f"❌ Fehler: {str(e)[:100]}"
                        QMessageBox.critical(settings_dialog, "Verbindungsfehler", test_result['msg'])
                
                btn_test.clicked.connect(test_connection)
                btn_back.clicked.connect(settings_dialog.reject)
                btn_ok.clicked.connect(settings_dialog.accept)
                
                btn_row.addWidget(btn_back)
                btn_row.addWidget(btn_test)
                btn_row.addWidget(btn_ok)
                sl.addLayout(btn_row)
                
                settings_dialog.setLayout(sl)
                if settings_dialog.exec() != QDialog.DialogCode.Accepted:
                    print("↩️  Zurück zur Config-Auswahl")
                    state = 'mbs_config'
                    continue
                
                # URL-Schema sicherstellen
                raw_url = url_edit.text().strip()
                if raw_url and not raw_url.startswith(('http://', 'https://')):
                    raw_url = 'https://' + raw_url
                
                self._mbs_url      = raw_url
                self._mbs_user     = user_edit.text().strip() or "gw"
                self._mbs_password = pass_edit.text().strip() or "GATEWAY"
                self._mbs_session  = session_edit.toPlainText().strip()  # NEU: Session-ID speichern
                self._mbs_route    = route_edit.text().strip() or '940'
                state = 'mbs_interval'

            # ── Poll-Intervall MBS ─────────────────────────────────────────
            elif state == 'mbs_interval':
                interval_dialog = PollIntervalDialog(self)
                if interval_dialog.exec() != QDialog.DialogCode.Accepted:
                    print("↩️  Zurück zu Gateway-Einstellungen")
                    state = 'mbs_settings'
                    continue
                poll_interval = interval_dialog.get_interval()
                self.display_window_minutes = interval_dialog.get_display_window()
                print(f"✅ MBS Poll-Intervall: {poll_interval} Sekunden")
                print(f"✅ Anzeige-Zeitfenster: {self.display_window_minutes} Minuten")
                self.logger = DataLogger(config_file, list(self.config.get_units().keys()))
                self.start_mbs_live_mode(poll_interval)
                break

            # ── BACnet Config-CSV auswählen ────────────────────────────────
            elif state == 'bacnet_config':
                config_dialog = FileSelectionDialog(self, "csv", "Wähle die BACnet-config.csv")
                if config_dialog.exec() != QDialog.DialogCode.Accepted or not config_dialog.get_selected_file():
                    print("↩️  Zurück zur Modus-Auswahl")
                    state = 'mode'
                    continue
                config_file = config_dialog.get_selected_file()
                print(f"✅ BACnet Config-Datei: {config_file}")
                self.config = BACnetConfig(config_file)
                state = 'bacnet_interval'
            
            # ── Poll-Intervall Modbus (nur Live-Modus) ─────────────────────
            elif state == 'interval':
                interval_dialog = PollIntervalDialog(self, show_serial_settings=True)
                if interval_dialog.exec() != QDialog.DialogCode.Accepted:
                    print("↩️  Zurück zur Config-Auswahl")
                    state = 'config'
                    continue
                poll_interval = interval_dialog.get_interval()
                serial_settings = interval_dialog.get_serial_settings()
                self.display_window_minutes = interval_dialog.get_display_window()
                print(f"✅ Poll-Intervall: {poll_interval} Sekunden")
                print(f"✅ RTU-Einstellungen: {serial_settings}")
                print(f"✅ Anzeige-Zeitfenster: {self.display_window_minutes} Minuten")
                self.logger = DataLogger(config_file, list(self.config.get_units().keys()))
                self.start_live_mode(poll_interval, serial_settings)
                break

            # ── Poll-Intervall BACnet ──────────────────────────────────────
            elif state == 'bacnet_interval':
                interval_dialog = PollIntervalDialog(self, show_bacnet_settings=True)
                if interval_dialog.exec() != QDialog.DialogCode.Accepted:
                    print("↩️  Zurück zur BACnet Config-Auswahl")
                    state = 'bacnet_config'
                    continue
                poll_interval = interval_dialog.get_interval()
                bacnet_settings = interval_dialog.get_bacnet_settings()
                self.display_window_minutes = interval_dialog.get_display_window()
                print(f"✅ BACnet Poll-Intervall: {poll_interval} Sekunden")
                print(f"✅ BACnet-Einstellungen: {bacnet_settings}")
                print(f"✅ Anzeige-Zeitfenster: {self.display_window_minutes} Minuten")
                self.logger = DataLogger(config_file, list(self.config.get_units().keys()))
                self.start_bacnet_live_mode(poll_interval, bacnet_settings)
                break
            
            # ── Trend-CSV auswählen ───────────────────────────────────────
            elif state == 'trend':
                trend_dialog = FileSelectionDialog(self, "csv", "Wähle die Trend-CSV")
                if trend_dialog.exec() != QDialog.DialogCode.Accepted or not trend_dialog.get_selected_file():
                    print("↩️  Zurück zur Config-Auswahl")
                    state = 'config'
                    continue
                trend_file = trend_dialog.get_selected_file()
                print(f"✅ Trend-CSV: {trend_file}")

                window_dialog = PollIntervalDialog(self, show_poll_interval=False)
                if window_dialog.exec() != QDialog.DialogCode.Accepted:
                    print("↩️  Zurück zur Config-Auswahl")
                    state = 'config'
                    continue
                self.display_window_minutes = window_dialog.get_display_window()
                print(f"✅ Anzeige-Zeitfenster: {self.display_window_minutes} Minuten")

                self.load_trend_data(trend_file)
                break
    
    def start_live_mode(self, poll_interval, serial_settings=None):
        """Startet den Modbus Live-Modus"""
        print("\n🟢 Starte Modbus Live-Modus...")
        
        self.poll_interval = poll_interval
        
        self.reader = ModbusReader(self.config, poll_interval, serial_settings)
        self.reader.data_updated.connect(self.on_data_updated)
        self.reader.error_occurred.connect(self.on_error)
        self.reader.start()
        
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.refresh_ui)
        self.update_timer.start(1000)
        
        # 🔧 FIX: Sofort refresh_ui() aufrufen, damit "Initialisierung..." schnell verschwindet!
        self.refresh_ui()
        
        self.create_visualization_tabs()

    def start_mbs_live_mode(self, poll_interval):
        """Startet den MBS Gateway HTTPS Live-Modus (kein UDP)."""
        print("\n🟠 Starte MBS Gateway HTTPS Live-Modus...")
        self.poll_interval = poll_interval

        self.reader = MBSReader(
            config           = self.config,
            poll_interval    = poll_interval,
            gateway_url      = self._mbs_url,
            gateway_user     = self._mbs_user,
            gateway_password = self._mbs_password,
            gateway_route    = self._mbs_route,
            gateway_session_id = self._mbs_session,  # NEU: Session-ID übergeben
        )
        self.reader.data_updated.connect(self.on_data_updated)
        self.reader.error_occurred.connect(self.on_error)
        self.reader.start()

        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.refresh_ui)
        self.update_timer.start(1000)

        # 🔧 FIX: Sofort refresh_ui() aufrufen, damit "Initialisierung..." schnell verschwindet!
        self.refresh_ui()

        self.create_visualization_tabs()

    def start_bacnet_live_mode(self, poll_interval, bacnet_settings=None):
        """Startet den BACnet IP Live-Modus mit UDP-Prüfung"""
        print("\n🟣 Starte BACnet IP Live-Modus...")

        # UDP vorab prüfen und Fehlermeldung anzeigen bevor bac0 gestartet wird
        units = self.config.get_units()
        ports_to_check = set()
        for unit_info in units.values():
            try:
                ports_to_check.add(int(unit_info.get('port', 47808)))
            except (ValueError, TypeError):
                ports_to_check.add(47808)

        for port in sorted(ports_to_check):
            ok, err = check_udp_port(port)
            if not ok:
                QMessageBox.critical(
                    self, "UDP-Port nicht verfügbar",
                    f"UDP-Port {port} kann nicht geöffnet werden:\n\n{err}\n\n"
                    "Mögliche Ursachen:\n"
                    "• Firewall blockiert den Port\n"
                    "• Ein anderes BACnet-Programm belegt bereits den Port\n"
                    "• Fehlende Netzwerkrechte\n\n"
                    "Bitte Netzwerkeinstellungen prüfen und neu versuchen."
                )
                print(f"❌ UDP-Port {port} nicht verfügbar: {err}")
                QTimer.singleShot(100, self.select_mode_and_files)
                return

        print(f"✅ UDP-Ports geprüft: {sorted(ports_to_check)} → alle verfügbar")

        self.poll_interval = poll_interval

        self.reader = BACnetReader(self.config, poll_interval, bacnet_settings)

        if not self.reader._init_ok:
            QMessageBox.critical(
                self, "BACnet Initialisierungsfehler",
                f"BACnet konnte nicht gestartet werden:\n\n{self.reader._init_error}\n\n"
                "Bitte Netzwerkeinstellungen prüfen."
            )
            print(f"❌ BACnet Init fehlgeschlagen: {self.reader._init_error}")
            QTimer.singleShot(100, self.select_mode_and_files)
            return

        self.reader.data_updated.connect(self.on_data_updated)
        self.reader.error_occurred.connect(self.on_error)
        self.reader.start()

        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.refresh_ui)
        self.update_timer.start(1000)

        # 🔧 FIX: Sofort refresh_ui() aufrufen, damit "Initialisierung..." schnell verschwindet!
        self.refresh_ui()

        self.create_visualization_tabs()
        print("✅ BACnet Live-Modus gestartet")
    
    def load_trend_data(self, trend_file):
        """Lädt Trend-Daten aus CSV (stabil auch bei großen Dateien)"""

        print("\n📊 Lade Trend-Daten...")

        try:
            # Nur benötigte Spalten laden → viel schneller
            cols = [
                "timestamp",
                "unitname",
                "description",
                "value",
                "address",
                "min",
                "max",
                "unit",
                "factor"
            ]

            df = pd.read_csv(
                trend_file,
                delimiter=";",
                usecols=lambda c: c in cols,
                low_memory=False
            )

            if df.empty:
                raise ValueError("Trend CSV ist leer!")

            # Timestamp konvertieren
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
            df = df.dropna(subset=["timestamp"])

            # Nur die letzten X Minuten (Anzeige-Zeitfenster aus dem Dialog, None = alles)
            latest_time = df["timestamp"].max()
            display_window = getattr(self, 'display_window_minutes', 120)
            if display_window is not None:
                cutoff = latest_time - pd.Timedelta(minutes=display_window)
                df = df[df["timestamp"] >= cutoff]
            else:
                cutoff = df["timestamp"].min()

            print(f"⏱ Zeitraum: {cutoff} → {latest_time}")
            print(f"📊 Datensätze: {len(df)}")

            # Debug: unique Descriptions in CSV ausgeben
            if "description" in df.columns and "unitname" in df.columns:
                for uname, ugroup in df.groupby("unitname"):
                    descs = sorted(ugroup["description"].dropna().str.strip().unique())
                    print(f"  🔍 Unit '{uname.strip()}': {len(descs)} Descriptions in Trend-CSV:")
                    for d in descs[:10]:  # Nur erste 10 zum Debugging
                        print(f"    - '{d}'")

            # Zeitstempel runden → reduziert Datenmenge massiv
            df["timestamp"] = df["timestamp"].dt.floor("1s")

            # Fehlende Pflicht-Spalten früh prüfen
            for required_col in ("unitname", "description"):
                if required_col not in df.columns:
                    raise ValueError(f"Pflicht-Spalte fehlt in CSV: '{required_col}'")

            grouped = df.groupby("timestamp")
            total_steps = len(grouped)

            # 🔧 FIX: create_visualization_tabs ERST nach Config-Setup aufrufen
            # (wird weiter unten nochmal aufgerufen wenn nötig)
            try:
                if not hasattr(self, 'tabs') or not self.tabs:
                    self.create_visualization_tabs()
            except Exception as e:
                print(f"⚠️ Visualization tabs konnte nicht erstellt werden: {e}")
                print("   Versuche trotzdem zu laden...")

            # Ladebalken einblenden - aber vorher überprüfen ob er existiert
            if hasattr(self, 'progress_bar') and self.progress_bar:
                self.progress_bar.setValue(0)
                self.progress_bar.setVisible(True)
                QApplication.processEvents()
            else:
                print("⚠️ Progress-bar nicht verfügbar")

            # loading_mode aktivieren → Charts zeichnen erst am Ende einmal
            def set_loading(flag):
                if hasattr(self, 'tabs'):
                    for tab in self.tabs.values():
                        if hasattr(tab, 'analog_widget_left'):
                            tab.analog_widget_left.loading_mode = flag
                        if hasattr(tab, 'analog_widget_right'):
                            tab.analog_widget_right.loading_mode = flag
                        if hasattr(tab, 'digital_trend_widget'):
                            tab.digital_trend_widget.loading_mode = flag

            set_loading(True)

            print("📈 Starte Visualisierung...")

            step = 0
            for timestamp, group in grouped:

                data = {}

                for row in group.itertuples():

                    unit = getattr(row, "unitname", None)
                    desc = getattr(row, "description", None)

                    # NaN-Werte aus pandas explizit abfangen
                    if not unit or not desc or (isinstance(unit, float)) or (isinstance(desc, float)):
                        continue

                    # Normalisieren: Leerzeichen entfernen → muss mit config-unitname übereinstimmen
                    unit = unit.strip()
                    desc = desc.strip()

                    if unit not in data:
                        data[unit] = {}

                    data[unit][desc] = {
                        "value": getattr(row, "value", 0),
                        "address": getattr(row, "address", ""),
                        "type": "float",
                        "description": desc,
                        "min": getattr(row, "min", 0),
                        "max": getattr(row, "max", 100),
                        "unit": getattr(row, "unit", ""),
                        "factor": getattr(row, "factor", "1"),
                        "register": "holding",
                        "__timestamp__": timestamp   # CSV-Zeitstempel
                    }

                # Fortschritt + GUI-Events alle 10 Schritte
                if step % 10 == 0:
                    pct = int((step + 1) / max(total_steps, 1) * 100)
                    self.progress_bar.setValue(pct)
                    QApplication.processEvents()

                # Daten bei JEDEM Schritt senden → kein Datenpunkt wird übersprungen
                for unit_name, tab in self.tabs.items():
                    if hasattr(tab, "update_display"):
                        tab.update_display(data)

                step += 1

            # loading_mode beenden → einmalig alle Charts zeichnen
            set_loading(False)
            for tab in self.tabs.values():
                if hasattr(tab, 'analog_widget_left') and tab.analog_widget_left.plots_created:
                    tab.analog_widget_left.plot_trends()
                if hasattr(tab, 'analog_widget_right') and tab.analog_widget_right.plots_created:
                    tab.analog_widget_right.plot_trends()
                if hasattr(tab, 'digital_trend_widget') and tab.digital_trend_widget.plots_created:
                    tab.digital_trend_widget.plot_trends()

            # Ladebalken auf 100% setzen, kurz sichtbar lassen, dann ausblenden
            self.progress_bar.setValue(100)
            QApplication.processEvents()
            QTimer.singleShot(1500, lambda: self.progress_bar.setVisible(False))
            print("✅ Trend-Visualisierung geladen")

        except Exception as e:
            QMessageBox.critical(
                self,
                "Fehler",
                f"Fehler beim Laden der Trend-Datei:\n{e}"
            )
            print(f"❌ Fehler: {e}")
    

    def start_trend_replay(self):
        """Spielt historische Daten ab wie Live-Updates"""
        print("\n📈 Starte Trend-Replay...")
        
        if not self.history:
            print("⚠️ Keine historischen Daten vorhanden")
            self.update_header()
            return
        
        # Erstelle Liste aller Timestamps (sortiert)
        all_timestamps = set()
        for unit_name, records in self.history.items():
            for record in records:
                all_timestamps.add(record.get('timestamp'))
        
        self.replay_timestamps = sorted(list(all_timestamps))
        self.replay_index = 0
        
        print(f"📊 {len(self.replay_timestamps)} Timestamps zum Abspielen")
        print(f"⏱️  Geschwindigkeit: 50ms pro Update (~{len(self.replay_timestamps)*0.05:.1f}s gesamt)")
        
        # Zeige Progress
        self.header_label.setText(f"⏳ Lade Daten... 0%")
        
        # Starte Replay-Timer (alle 50ms = 20 Updates/Sekunde)
        self.replay_timer = QTimer()
        self.replay_timer.timeout.connect(self.replay_next_update)
        self.replay_timer.start(50)
    
    def replay_next_update(self):
        """Spielt den nächsten Zeitpunkt ab"""
        try:
            if self.replay_index >= len(self.replay_timestamps):
                # Fertig!
                self.replay_timer.stop()
                self.update_header()
                print("✅ Trend-Replay abgeschlossen")
                return
            
            current_ts = self.replay_timestamps[self.replay_index]
            
            # Erstelle data dict für diesen Timestamp (wie im Live-Modus)
            data = {}
            for unit_name, records in self.history.items():
                data[unit_name] = {}
                
                # Finde alle Records für diesen Timestamp
                for record in records:
                    if record.get('timestamp') == current_ts:
                        desc = record.get('description', '')
                        if desc:
                            data[unit_name][desc] = {
                                'value': record.get('value', 0),
                                'address': record.get('address', ''),
                                'type': 'float',
                                'description': desc,
                                'min': 0,
                                'max': 100,
                                'unit': '',
                                'factor': record.get('factor', '1'),
                                'register': 'holding'
                            }
            
            # Sende Update an alle Tabs (wie im Live-Modus!)
            if data:
                for unit_name, tab in self.tabs.items():
                    if hasattr(tab, 'update_display'):
                        try:
                            tab.update_display(data)
                        except Exception:
                            pass
            
            # Update Progress
            progress = int((self.replay_index + 1) / len(self.replay_timestamps) * 100)
            self.header_label.setText(f"⏳ Lade Daten... {progress}%")
            
            # Nächster Timestamp
            self.replay_index += 1
            
        except Exception as e:
            print(f"⚠️ Replay-Fehler: {e}")
            self.replay_timer.stop()
            self.update_header()


    def on_data_updated(self, data):
        """Wird aufgerufen, wenn neue Daten verfügbar sind (im Poll-Takt)"""
        if self.reader is None and self.mode != 'trend':
            return  # Nachzügler nach Reset ignorieren
        self.data = data
        
        if self.logger:
            self.logger.log_data(data)
        
        # Historie speichern
        for unit_name, unit_data in data.items():
            if unit_name not in self.history:
                self.history[unit_name] = deque(maxlen=HISTORY_MAX_RECORDS_PER_UNIT)
            
            for desc, point_data in unit_data.items():
                self.history[unit_name].append({
                    'timestamp': datetime.now(),
                    'description': desc,
                    'value': point_data['value'],
                    'address': point_data['address'],
                    'factor': point_data['factor']
                })
        
        # Chart-Tabs im Poll-Takt aktualisieren (nicht jede Sekunde)
        for unit_name, tab in self.tabs.items():
            if hasattr(tab, 'update_display'):
                tab.update_display(self.data)

    def on_error(self, error_msg):
        """Behandelt Fehler"""
        print(f"⚠️  {error_msg}")
    
    def refresh_ui(self):
        """Aktualisiert NUR die Overview-Tabelle (jede Sekunde für Live-Anzeige).
        Chart-Tabs werden ausschliesslich in on_data_updated (Poll-Takt) aktualisiert."""
        if self.data and self.config is not None:
            if hasattr(self, 'overview_tab'):
                self.overview_tab.update_display(self.data)
    
    def create_visualization_tabs(self):
        """Erstellt Visualisierungs-Reiter"""
        print("\n📊 Erstelle Visualisierungs-Reiter...")
        self.tab_widget.clear()
        self.tabs = {}
        units = self.config.get_units()
        
        for unit_name, unit_info in sorted(units.items()):
            print(f"  Erstelle Tab für: {unit_name}")
            try:
                tab = UnitVisualizationTab(unit_name, unit_info, self.data, self.history,
                                            display_window_minutes=self.display_window_minutes)
                self.tabs[unit_name] = tab
                self.tab_widget.addTab(tab, unit_name)
                print(f"  ✓ Tab {unit_name} erstellt")
            except Exception as e:
                print(f"  ⚠️ Fehler beim Erstellen von Tab {unit_name}: {e}")
                import traceback
                traceback.print_exc()
        
        # Overview-Tab
        print(f"  Erstelle Overview-Tab")
        try:
            overview_tab = self.create_overview_tab()
            self.tab_widget.addTab(overview_tab, "📊 Overview")
            print(f"  ✓ Overview-Tab erstellt")
        except Exception as e:
            print(f"  ⚠️ Fehler beim Erstellen Overview-Tab: {e}")
            import traceback
            traceback.print_exc()
        
        # Header aktualisieren
        self.update_header()
        print("✅ Visualisierungs-Reiter erstellt")
    
    def update_header(self):
        """Aktualisiert den Header"""
        units = self.config.get_units()
        header_parts = []
        
        for unit_name, unit_info in units.items():
            ip       = unit_info.get('ip', 'N/A')
            com      = unit_info.get('com', 'N/A')
            protocol = unit_info.get('protocol', 'modbus')
            
            if protocol == 'bacnet':
                port     = unit_info.get('port', 47808)
                dev_inst = unit_info.get('device_instance', '?')
                if self.mode == 'bacnet_mbs':
                    header_parts.append(f"{unit_name} (MBS-HTTPS: {getattr(self,'_mbs_url','?')} Route:{getattr(self,'_mbs_route','?')})")
                else:
                    header_parts.append(f"{unit_name} (BACnet UDP: {ip}:{port} DevInst:{dev_inst})")
            elif ip:
                header_parts.append(f"{unit_name} (TCP: {ip})")
            else:
                header_parts.append(f"{unit_name} (RTU: {com})")
        
        header_text = " | ".join(header_parts)
        self.header_label.setText(header_text)
        self._set_mode_indicator(self.mode)
    
    def create_overview_tab(self):
        """Erstellt den Overview-Tab mit Live-Werten"""
        widget = OverviewTab(self.config, self.data, main_window=self)
        self.overview_tab = widget
        return widget

_CRASH_NOTIFIER = None
_crash_state = {'count': 0, 'last': 0.0}


def _report_unhandled(origin, exc_type, exc, tb):
    """Unbehandelte Exception: in LOG schreiben und (gedrosselt) Dialog im GUI-Thread zeigen."""
    import traceback
    details = ''.join(traceback.format_exception(exc_type, exc, tb))
    print(f"❌ UNBEHANDELTER FEHLER ({origin}):\n{details}")
    now = time.monotonic()
    if (_CRASH_NOTIFIER is not None and _crash_state['count'] < 5
            and now - _crash_state['last'] > 15):
        _crash_state['count'] += 1
        _crash_state['last'] = now
        try:
            _CRASH_NOTIFIER.show_error.emit(f"{exc_type.__name__}: {exc}")
        except Exception:
            pass


def _install_exception_hooks():
    """Verhindert stilles Beenden bei unbehandelten Fehlern (PyQt6 ruft sonst abort())."""
    global _CRASH_NOTIFIER
    from PyQt6.QtCore import QObject

    class _Notifier(QObject):
        show_error = pyqtSignal(str)

        def __init__(self):
            super().__init__()
            self._boxes = []
            self.show_error.connect(self._show)

        def _show(self, text):
            log_hint = f"\n\nDetails in der LOG-Datei:\n{_LOG_SINK.path}" if _LOG_SINK.path else ""
            box = QMessageBox(QMessageBox.Icon.Warning, "Unerwarteter Fehler",
                              f"Ein unerwarteter Fehler ist aufgetreten:\n\n{text}\n\n"
                              f"Das Programm läuft weiter.{log_hint}",
                              QMessageBox.StandardButton.Ok)
            box.setWindowModality(Qt.WindowModality.NonModal)
            self._boxes.append(box)
            box.finished.connect(lambda *_: self._boxes.remove(box) if box in self._boxes else None)
            box.show()

    _CRASH_NOTIFIER = _Notifier()   # lebt im GUI-Thread → Signale aus Threads werden eingereiht

    def _excepthook(exc_type, exc, tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        _report_unhandled("Hauptthread", exc_type, exc, tb)

    def _threadhook(args):
        if args.exc_type is SystemExit:
            return
        name = getattr(args.thread, 'name', '?')
        _report_unhandled(f"Thread {name}", args.exc_type, args.exc_value, args.exc_traceback)

    def _unraisablehook(unraisable):
        print(f"⚠️ Nicht auslösbare Exception in {unraisable.object!r}: "
              f"{unraisable.exc_type.__name__}: {unraisable.exc_value}")

    sys.excepthook = _excepthook
    threading.excepthook = _threadhook
    sys.unraisablehook = _unraisablehook


def main():
    app = QApplication(sys.argv)
    _install_exception_hooks()

    # ── Splash Screen sofort anzeigen ────────────────────────────────────────
    script_dir = os.path.dirname(os.path.abspath(__file__))
    ico_candidates = [f for f in os.listdir(script_dir) if f.lower().endswith('.ico')]
    # Pystulz.ico bevorzugen, sonst erste gefundene .ico
    ico_candidates.sort(key=lambda f: f.lower() != 'Modbac.ico')

    splash = None
    if ico_candidates:
        ico_path = os.path.join(script_dir, ico_candidates[0])

        # Programm-Icon für Fenster/Taskleiste (Windows: eigene AppUserModelID,
        # sonst zeigt die Taskleiste das python.exe-Icon)
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("scriptcrow.devops.modbac")
        except Exception:
            pass
        app.setWindowIcon(QIcon(ico_path))
        from PyQt6.QtWidgets import QSplashScreen
        from PyQt6.QtGui import QPixmap
        pixmap = QPixmap(ico_path).scaled(
            400, 400,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        splash = QSplashScreen(pixmap)
        splash.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.FramelessWindowHint
        )
        splash.show()
        app.processEvents()

    # Hauptfenster im Hintergrund laden (Splash bleibt sichtbar)
    window = ModbusVisualizerWindow(splash=splash)
    window.show()
    app._main_window = window

    sys.exit(app.exec())
    # FIX: time.sleep(3) entfernt – wird nach sys.exit() nie erreicht

if __name__ == '__main__':
    main()