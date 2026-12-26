#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modbus / BACnet Datenpunkt-Scanner (PyQt6)

Unterstützt:
  * Modbus TCP (automatisch FC 01-04 und alle Datentypen)
  * Modbus RTU (automatisch alle Baudraten, FC 01-04 und alle Datentypen)
  * BACnet/IP Unicast (automatisch alle Objekttypen, ReadProperty)

Installation:
    pip install PyQt6 pymodbus pyserial


"""

from __future__ import annotations

import csv
import datetime as dt
import inspect
import socket
import struct
import threading
import time
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

try:
    from pymodbus.client import ModbusSerialClient, ModbusTcpClient

    PYMODBUS_OK = True
    PYMODBUS_ERR = ""
except Exception as exc:  # pragma: no cover
    PYMODBUS_OK = False
    PYMODBUS_ERR = str(exc)

# ---------------------------------------------------------------------------
# Konstanten
# ---------------------------------------------------------------------------

MODBUS_FUNCTIONS = {
    "Coils (FC 01)": "coils",
    "Discrete Inputs (FC 02)": "discrete_inputs",
    "Holding Register (FC 03)": "holding_registers",
    "Input Register (FC 04)": "input_registers",
}

REGISTER_FUNCTIONS = {"holding_registers", "input_registers"}

# Alle Datentypen werden automatisch aus den gelesenen Registern dekodiert.
# Die Breite ist die Anzahl der benötigten 16-Bit-Register.
DTYPE_WIDTH = {
    "int16": 1,
    "uint16": 1,
    "int32": 2,
    "uint32": 2,
    "float32": 2,
    "int64": 4,
    "uint64": 4,
    "float64": 4,
    "string": 4,
}

# Alle gängigen Baudraten; bei RTU werden sie automatisch durchprobiert.
RTU_BAUDRATES = [
    1200,
    2400,
    4800,
    9600,
    14400,
    19200,
    38400,
    57600,
    76800,
    115200,
]

BACNET_OBJECTS = [
    "analogInput",
    "analogOutput",
    "analogValue",
    "binaryInput",
    "binaryOutput",
    "binaryValue",
    "multiStateInput",
    "multiStateOutput",
    "multiStateValue",
    "trendLog",
    "schedule",
    "notificationClass",
    "device",
]

BACNET_TAG_NAMES = [
    "null",
    "boolean",
    "unsigned",
    "integer",
    "real",
    "double",
    "octetString",
    "characterString",
    "bitString",
    "enumerated",
    "date",
    "time",
    "objectIdentifier",
    "reserved13",
    "reserved14",
    "reserved15",
]

MAX_REGISTERS_PER_READ = 100
MAX_BITS_PER_READ = 2000
MAX_TABLE_ROWS = 200000
FLUSH_INTERVAL_MS = 150


# ---------------------------------------------------------------------------
# Helfer
# ---------------------------------------------------------------------------


class ScanAbort(RuntimeError):
    """Wird ausgelöst, wenn die Verbindung während des Scans verloren geht."""


def now_text() -> str:
    return dt.datetime.now().strftime("%H:%M:%S.%f")[:-3]


def format_value(value: Any) -> str:
    if isinstance(value, (list, tuple, set)):
        return ", ".join(str(v) for v in value)
    if isinstance(value, bool):
        return "True" if value else "False"
    return str(value)


def list_serial_ports() -> List[str]:
    try:
        from serial.tools import list_ports

        return [port.device for port in list_ports.comports()]
    except Exception:
        return []


@dataclass
class ScanResult:
    timestamp: str
    protocol: str
    address: str
    kind: str
    raw: str
    value: str
    status: str
    error: str = ""

    def as_dict(self) -> Dict[str, str]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Worker-Basis
# ---------------------------------------------------------------------------


class BaseScanWorker(QThread):
    result_ready = pyqtSignal(dict)
    log_message = pyqtSignal(str)
    scan_finished = pyqtSignal()
    scan_failed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop_event = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    def is_stopped(self) -> bool:
        return self._stop_event.is_set()

    def emit_result(
        self,
        protocol: str,
        address: str,
        kind: str,
        raw: str,
        value: str,
        status: str = "OK",
        error: str = "",
    ) -> None:
        self.result_ready.emit(
            ScanResult(
                timestamp=now_text(),
                protocol=protocol,
                address=address,
                kind=kind,
                raw=raw,
                value=value,
                status=status,
                error=error,
            ).as_dict()
        )


# ---------------------------------------------------------------------------
# Modbus Worker
# ---------------------------------------------------------------------------


class ModbusWorker(BaseScanWorker):
    """Scannt Units/Adressen automatisch mit allen Funktionen und Datentypen."""

    def __init__(self, config: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.config = config
        self._ok_count = 0
        self._failed_reads = 0

    def run(self) -> None:  # noqa: C901
        cfg = self.config
        protocol = "Modbus TCP" if cfg["mode"] == "tcp" else "Modbus RTU"
        client = None
        try:
            if not PYMODBUS_OK:
                raise RuntimeError(f"pymodbus nicht verfügbar: {PYMODBUS_ERR}")

            if cfg["mode"] == "tcp":
                client = ModbusTcpClient(
                    cfg["host"],
                    port=cfg["port"],
                    timeout=cfg["timeout"],
                    retries=cfg["retries"],
                )
                self.log_message.emit(
                    f"Verbinde mit {cfg['host']}:{cfg['port']} ..."
                )
                if not client.connect():
                    raise RuntimeError(
                        f"Verbindung zu {cfg['host']}:{cfg['port']} fehlgeschlagen."
                    )
                proto = "Modbus TCP"
                self.log_message.emit("Modbus TCP: Verbindung hergestellt.")
            else:
                if not cfg["serial_port"]:
                    raise RuntimeError("Kein serieller Port ausgewählt.")
                if cfg.get("auto_baud", True):
                    client, baud = self._detect_baud(cfg)
                    if client is None:
                        raise RuntimeError(
                            "Keine Antwort bei allen Baudraten "
                            f"({', '.join(str(b) for b in cfg['baudrates'])}) "
                            f"auf {cfg['serial_port']}."
                        )
                else:
                    baud = cfg["baudrates"][0]
                    client = self._make_serial_client(
                        cfg, baud, cfg["timeout"], cfg["retries"]
                    )
                    if not client.connect():
                        raise RuntimeError(
                            f"COM-Port {cfg['serial_port']} konnte nicht geöffnet werden."
                        )
                    self.log_message.emit(
                        f"Modbus RTU: {cfg['serial_port']} @ {baud} verbunden."
                    )
                proto = f"Modbus RTU {baud}"

            self._scan_all(client, cfg, proto)
            self.log_message.emit(
                f"{proto}: Scan beendet - {self._ok_count} Datenpunkte, "
                f"{self._failed_reads} fehlgeschlagene Leseversuche."
            )
            self.scan_finished.emit()

        except Exception as exc:
            self.log_message.emit(f"{protocol}: Fehler: {exc}")
            self.scan_failed.emit(str(exc))
        finally:
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass

    # -- Verbindungsaufbau -------------------------------------------------

    @staticmethod
    def _unit_keyword(client) -> str:
        try:
            signature = inspect.signature(client.read_holding_registers)
            return "device_id" if "device_id" in signature.parameters else "slave"
        except Exception:
            return "device_id"

    @staticmethod
    def _make_serial_client(cfg: Dict[str, Any], baud, timeout, retries):
        return ModbusSerialClient(
            port=cfg["serial_port"],
            baudrate=int(baud),
            bytesize=cfg["bytesize"],
            parity=cfg["parity"],
            stopbits=cfg["stopbits"],
            timeout=timeout,
            retries=retries,
        )

    def _detect_baud(self, cfg: Dict[str, Any]):
        """Probiert alle Baudraten und liefert den ersten funktionierenden Client."""
        probe_timeout = min(max(float(cfg["timeout"]), 0.1), 0.5)
        for baud in cfg["baudrates"]:
            if self.is_stopped():
                return None, None
            self.log_message.emit(
                f"Teste Baudrate {baud} (Units "
                f"{min(cfg['unit_start'], cfg['unit_end'])}-"
                f"{max(cfg['unit_start'], cfg['unit_end'])}) ..."
            )
            client = None
            try:
                client = self._make_serial_client(cfg, baud, probe_timeout, 0)
                if not client.connect():
                    self.log_message.emit(f"  {baud}: Port nicht verfügbar.")
                    continue
                unit_kw = self._unit_keyword(client)
                if self._baud_alive(client, cfg, unit_kw):
                    self.log_message.emit(f"  {baud}: Antwort erhalten.")
                    try:
                        client.close()
                    finally:
                        client = None
                    scan_client = self._make_serial_client(
                        cfg, baud, cfg["timeout"], cfg["retries"]
                    )
                    if not scan_client.connect():
                        raise RuntimeError(
                            f"Baudrate {baud}: erneutes Öffnen fehlgeschlagen."
                        )
                    self.log_message.emit(
                        f"Modbus RTU: {cfg['serial_port']} @ {baud} verbunden."
                    )
                    return scan_client, baud
                self.log_message.emit(f"  {baud}: keine Antwort.")
            except ScanAbort:
                raise
            except Exception as exc:
                self.log_message.emit(f"  {baud}: {exc}")
            finally:
                if client is not None:
                    try:
                        client.close()
                    except Exception:
                        pass
        return None, None

    def _baud_alive(self, client, cfg: Dict[str, Any], unit_kw: str) -> bool:
        unit_start, unit_end = sorted((cfg["unit_start"], cfg["unit_end"]))
        address = cfg["address_start"]
        for unit in range(unit_start, unit_end + 1):
            if self.is_stopped():
                return False
            try:
                response = self._read(
                    client, "holding_registers", address, 1, unit, unit_kw
                )
            except ScanAbort:
                raise
            except Exception:
                continue
            if self._response_alive(response):
                return True
        return False

    # -- Allgemeiner Scan --------------------------------------------------

    def _scan_all(
        self, client, cfg: Dict[str, Any], protocol: str
    ) -> None:
        unit_kw = self._unit_keyword(client)
        unit_start, unit_end = sorted((cfg["unit_start"], cfg["unit_end"]))
        addr_start, addr_end = sorted((cfg["address_start"], cfg["address_end"]))

        self.log_message.emit(
            f"{protocol}: scanne Units {unit_start}-{unit_end}, "
            f"Adressen {addr_start}-{addr_end}, alle Funktionen und Datentypen ..."
        )

        found_unit = False
        for unit in range(unit_start, unit_end + 1):
            if self.is_stopped():
                return
            self._ensure_connected(client)

            supported = self._probe_unit(client, cfg, unit, unit_kw)
            if not supported:
                self.log_message.emit(f"Unit {unit}: keine Antwort - übersprungen.")
                continue

            found_unit = True
            labels = [
                label
                for label, value in MODBUS_FUNCTIONS.items()
                if value in supported
            ]
            self.log_message.emit(
                f"Unit {unit}: {len(supported)} Funktion(en) aktiv "
                f"({', '.join(labels)}) ..."
            )

            for function in supported:
                if self.is_stopped():
                    return
                label = next(
                    (
                        text
                        for text, value in MODBUS_FUNCTIONS.items()
                        if value == function
                    ),
                    function,
                )
                if function in REGISTER_FUNCTIONS:
                    self._scan_register_function(
                        client,
                        cfg,
                        protocol,
                        unit,
                        unit_kw,
                        function,
                        label,
                        addr_start,
                        addr_end,
                    )
                else:
                    self._scan_bit_function(
                        client,
                        cfg,
                        protocol,
                        unit,
                        unit_kw,
                        function,
                        label,
                        addr_start,
                        addr_end,
                    )
            self.log_message.emit(f"Unit {unit}: fertig.")

        if not found_unit:
            self.log_message.emit("Keine Unit hat geantwortet.")

    def _probe_unit(
        self,
        client,
        cfg: Dict[str, Any],
        unit: int,
        unit_kw: str,
    ) -> List[str]:
        """Prüft, welche Funktionen die Unit an der Startadresse beantwortet."""
        supported: List[str] = []
        address = cfg["address_start"]
        for function in MODBUS_FUNCTIONS.values():
            if self.is_stopped():
                return supported
            try:
                response = self._read(
                    client, function, address, 1, unit, unit_kw
                )
            except ScanAbort:
                raise
            except Exception:
                continue

            if response is None:
                continue
            if not response.isError():
                supported.append(function)
                continue

            code = getattr(response, "exception_code", None)
            try:
                code = int(code) if code is not None else None
            except Exception:
                code = None
            # 1 = Funktion nicht unterstuetzt; 10/11 = Gateway ohne Antwort.
            if code is not None and code not in (1, 10, 11):
                supported.append(function)

        return supported

    # -- Lesen / Dekodieren ------------------------------------------------

    def _read(self, client, kind: str, address: int, count: int, unit: int, unit_kw: str):
        self._ensure_connected(client)
        method = getattr(client, f"read_{kind}")
        return method(address, count=count, **{unit_kw: unit})

    @staticmethod
    def _ensure_connected(client) -> None:
        if getattr(client, "connected", True) is False:
            raise ScanAbort("Verbindung zum Gerät verloren.")

    @staticmethod
    def _response_alive(response) -> bool:
        if response is None:
            return False
        try:
            if not response.isError():
                return True
        except Exception:
            return False
        code = getattr(response, "exception_code", None)
        try:
            code = int(code) if code is not None else None
        except Exception:
            code = None
        return code is not None and code in (1, 2, 3, 4, 5, 6, 7, 8)

    def _guess(self, client, registers: List[int], dtype: str, word_order: str, byte_order: str):
        regs = list(registers)
        if byte_order == "little":
            regs = [
                ((register & 0xFF) << 8) | ((register >> 8) & 0xFF)
                for register in regs
            ]
        data_type = getattr(client.DATATYPE, dtype.upper())
        return client.convert_from_registers(
            regs, data_type, word_order=word_order
        )

    def _scan_register_function(
        self,
        client,
        cfg: Dict[str, Any],
        protocol: str,
        unit: int,
        unit_kw: str,
        function: str,
        label: str,
        start: int,
        end: int,
    ) -> None:
        register_map = self._read_register_map(
            client, function, start, end, unit, unit_kw
        )
        word_order = cfg["word_order"]
        byte_order = cfg["byte_order"]

        for address in range(start, end + 1):
            if self.is_stopped():
                return
            if address not in register_map:
                continue
            for dtype, width in DTYPE_WIDTH.items():
                registers = [
                    register_map.get(address + offset) for offset in range(width)
                ]
                if any(register is None for register in registers):
                    continue
                try:
                    value = self._guess(
                        client, registers, dtype, word_order, byte_order
                    )
                except Exception:
                    continue

                raw = " ".join(str(register) for register in registers)
                value_text = format_value(value)
                if dtype == "string":
                    value_text = value_text.replace("\x00", "").strip()
                self.emit_result(
                    protocol,
                    f"U{unit} / {address}",
                    f"{label} / {dtype}",
                    raw,
                    value_text,
                )
                self._ok_count += 1

    def _scan_bit_function(
        self,
        client,
        cfg: Dict[str, Any],
        protocol: str,
        unit: int,
        unit_kw: str,
        function: str,
        label: str,
        start: int,
        end: int,
    ) -> None:
        bit_map = self._read_bit_map(client, function, start, end, unit, unit_kw)
        for address in range(start, end + 1):
            if self.is_stopped():
                return
            if address not in bit_map:
                continue
            bit = bit_map[address]
            self.emit_result(
                protocol,
                f"U{unit} / {address}",
                label,
                "1" if bit else "0",
                "True" if bit else "False",
            )
            self._ok_count += 1

    def _read_register_map(
        self,
        client,
        function: str,
        start: int,
        end: int,
        unit: int,
        unit_kw: str,
    ) -> Dict[int, int]:
        data: Dict[int, int] = {}
        chunk_start = start
        while chunk_start <= end and not self.is_stopped():
            count = min(MAX_REGISTERS_PER_READ, end - chunk_start + 1)
            self._fetch_registers(
                client, function, chunk_start, count, unit, unit_kw, data
            )
            chunk_start += count
        return data

    def _fetch_registers(
        self,
        client,
        function: str,
        start: int,
        count: int,
        unit: int,
        unit_kw: str,
        data: Dict[int, int],
    ) -> None:
        if self.is_stopped():
            return
        try:
            response = self._read(
                client, function, start, count, unit, unit_kw
            )
            if response is None:
                raise RuntimeError("Keine Antwort")
            if response.isError():
                raise RuntimeError(str(response))
            registers = list(getattr(response, "registers", []))[:count]
            for offset, register in enumerate(registers):
                data[start + offset] = int(register)
            return
        except ScanAbort:
            raise
        except Exception:
            self._failed_reads += 1
            if count <= 1:
                return
            half = count // 2
            self._fetch_registers(
                client, function, start, half, unit, unit_kw, data
            )
            self._fetch_registers(
                client,
                function,
                start + half,
                count - half,
                unit,
                unit_kw,
                data,
            )

    def _read_bit_map(
        self,
        client,
        function: str,
        start: int,
        end: int,
        unit: int,
        unit_kw: str,
    ) -> Dict[int, bool]:
        data: Dict[int, bool] = {}
        chunk_start = start
        while chunk_start <= end and not self.is_stopped():
            count = min(MAX_BITS_PER_READ, end - chunk_start + 1)
            self._fetch_bits(
                client, function, chunk_start, count, unit, unit_kw, data
            )
            chunk_start += count
        return data

    def _fetch_bits(
        self,
        client,
        function: str,
        start: int,
        count: int,
        unit: int,
        unit_kw: str,
        data: Dict[int, bool],
    ) -> None:
        if self.is_stopped():
            return
        try:
            response = self._read(
                client, function, start, count, unit, unit_kw
            )
            if response is None:
                raise RuntimeError("Keine Antwort")
            if response.isError():
                raise RuntimeError(str(response))
            bits = list(getattr(response, "bits", []))[:count]
            for offset, bit in enumerate(bits):
                data[start + offset] = bool(bit)
            return
        except ScanAbort:
            raise
        except Exception:
            self._failed_reads += 1
            if count <= 1:
                return
            half = count // 2
            self._fetch_bits(client, function, start, half, unit, unit_kw, data)
            self._fetch_bits(
                client,
                function,
                start + half,
                count - half,
                unit,
                unit_kw,
                data,
            )


# ---------------------------------------------------------------------------
# BACnet Worker (nur Unicast)
# ---------------------------------------------------------------------------


# BACnet/IP direkt über UDP: ausschließlich Unicast, ohne BAC0, kein Broadcast
BACNET_TYPE_IDS = {
    "analogInput": 0, "analogOutput": 1, "analogValue": 2,
    "binaryInput": 3, "binaryOutput": 4, "binaryValue": 5,
    "device": 8, "multiStateInput": 13, "multiStateOutput": 14,
    "notificationClass": 15, "schedule": 17, "multiStateValue": 19,
    "trendLog": 20,
}


def bac_tag(data: bytes, pos: int):
    """Liefert (Nummer, ist_Kontext, LVT, Inhalt, nächste Position)."""
    first = data[pos]
    pos += 1
    number, context, lvt = first >> 4, bool(first & 0x08), first & 0x07
    if number == 15:
        number = data[pos]
        pos += 1
    if (context and lvt in (6, 7)) or (not context and number == 1):
        return number, context, lvt, b"", pos
    length = lvt
    if lvt == 5:
        length = data[pos]
        pos += 1
        if length in (254, 255):
            size = 2 if length == 254 else 4
            length = int.from_bytes(data[pos:pos + size], "big")
            pos += size
    if pos + length > len(data):
        raise ValueError("BACnet-Tag unvollständig")
    return number, context, lvt, data[pos:pos + length], pos + length


def bac_decode(data: bytes):
    """Kodierten propertyValue in (Rohwert, Wert) umwandeln."""
    raw, values, pos = [], [], 0
    while pos < len(data):
        number, context, lvt, body, pos = bac_tag(data, pos)
        if context:
            name = {6: f"open{number}", 7: f"close{number}"}.get(lvt)
            raw.append(name or f"ctx{number}:{body.hex()}")
            continue
        name = BACNET_TAG_NAMES[number] if number < 16 else f"tag{number}"
        raw.append(f"{name}={lvt}" if number == 1 else f"{name}:{body.hex()}")
        if number == 0:
            value = "null"
        elif number == 1:
            value = bool(lvt)
        elif number in (2, 9):
            value = int.from_bytes(body, "big")
        elif number == 3:
            value = int.from_bytes(body, "big", signed=True)
        elif number in (4, 5):
            value = struct.unpack(">f" if number == 4 else ">d", body)[0]
        elif number == 7:
            charset = {0: "utf-8", 4: "utf-16-be", 5: "latin-1"}
            value = body[1:].decode(charset.get(body[0], "latin-1"), "replace")
        elif number == 8:
            bits = "".join(f"{b:08b}" for b in body[1:])
            value = bits[:len(bits) - body[0]]
        else:
            value = body.hex()
        values.append(value)
    return " ".join(raw), values[0] if len(values) == 1 else values


def bac_parse_reply(frame: bytes):
    """Liefert (Invoke-ID, propertyValue, Fehlertext) oder None."""
    try:
        if frame[0] != 0x81:
            return None
        frame = frame[:int.from_bytes(frame[2:4], "big")]
        pos = {0x0A: 4, 0x0B: 4, 0x04: 10}[frame[1]]
        control = frame[pos + 1]
        pos += 2
        if control & 0x80:
            return None
        if control & 0x20:
            pos += 3 + frame[pos + 2]
        if control & 0x08:
            pos += 3 + frame[pos + 2]
        if control & 0x20:
            pos += 1
        apdu = frame[pos:]
        kind, invoke = apdu[0] >> 4, apdu[1]
        if kind == 3:
            if apdu[0] & 0x08:
                return invoke, None, "segmentierte Antwort nicht unterstützt"
            # Objekt-ID (5 Byte) und Property überspringen
            start = bac_tag(apdu, bac_tag(apdu, 3)[4])[4]
            if apdu[start] >> 4 == 2:  # optionaler Array-Index
                start = bac_tag(apdu, start)[4]
            if apdu[start] != 0x3E or apdu[-1] != 0x3F:
                return None
            return invoke, apdu[start + 1:-1], ""
        if kind in (5, 6, 7):
            name = {5: "Error", 6: "Reject", 7: "Abort"}[kind]
            return invoke, None, f"{name} {apdu[2:].hex()}"
    except (IndexError, KeyError, ValueError):
        return None
    return None


class BacnetWorker(BaseScanWorker):
    """Liest per Unicast alle Objekttypen über einen Instanzbereich."""

    def __init__(self, config: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.config = config
        self._invoke = 0

    def run(self) -> None:
        sock = None
        try:
            cfg = self.config
            ip = socket.gethostbyname(cfg["ip"].split(":")[0].strip())
            port = int(cfg["port"])
            timeout = max(0.5, float(cfg["timeout"]))
            device_id = int(cfg["device_id"])
            start, end = sorted(
                (int(cfg["start_instance"]), int(cfg["end_instance"]))
            )
            sock = self._open_socket(port)
            target = (ip, port)

            device_name = ""
            if device_id > 0:
                value = self._read(sock, target, 8, device_id, 77, timeout)[0]
                if value is not None:
                    device_name = str(bac_decode(value)[1])
                    self.log_message.emit(f"BACnet: Gerät '{device_name}' bestätigt.")
                else:
                    self.log_message.emit(
                        "BACnet: Geräte-ID nicht bestätigt; scanne trotzdem."
                    )

            self.log_message.emit(
                f"BACnet: unicast {ip}:{port}, Instanzen {start}-{end} ..."
            )
            found = attempts = silent = 0
            for instance in range(start, end + 1):
                for object_type in BACNET_OBJECTS:
                    if self.is_stopped():
                        break
                    attempts += 1
                    value, error = self._read(
                        sock, target, BACNET_TYPE_IDS[object_type],
                        instance, 85, timeout,
                    )
                    if value is None:
                        silent = silent + 1 if error == "Timeout" else 0
                        if silent == 20 and not found:
                            raise RuntimeError(
                                "20 Timeouts in Folge - IP, Port und Firewall prüfen."
                            )
                        continue
                    silent = 0
                    raw, decoded = bac_decode(value)
                    self.emit_result(
                        f"BACnet/IP {device_name}".strip(),
                        f"{object_type},{instance}",
                        "presentValue", raw, format_value(decoded),
                    )
                    found += 1
                if self.is_stopped():
                    break
                if (instance - start) % 50 == 49:
                    self.log_message.emit(
                        f"BACnet: bis Instanz {instance}, {found} Datenpunkte."
                    )

            self.log_message.emit(
                f"BACnet: Scan beendet - {found} Datenpunkte ({attempts} Versuche)."
            )
            self.scan_finished.emit()
        except Exception as exc:
            self.log_message.emit(f"BACnet: Fehler: {exc}")
            self.scan_failed.emit(str(exc))
        finally:
            if sock is not None:
                sock.close()

    def _open_socket(self, port: int) -> socket.socket:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind(("0.0.0.0", port))
        except OSError:
            sock.close()
            self.log_message.emit(
                f"BACnet: Port {port} belegt, verwende freien Quellport."
            )
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.bind(("0.0.0.0", 0))
        sock.settimeout(0.1)
        return sock

    def _read(self, sock, target, type_id, instance, prop, timeout):
        """ReadProperty; liefert (Wert-Bytes oder None, Fehlertext)."""
        self._invoke = (self._invoke + 1) % 256
        apdu = (
            bytes((0x00, 0x05, self._invoke, 0x0C, 0x0C))
            + ((type_id << 22) | instance).to_bytes(4, "big")
            + bytes((0x19, prop))
        )
        npdu = b"\x01\x04" + apdu
        sock.sendto(b"\x81\x0a" + (len(npdu) + 4).to_bytes(2, "big") + npdu, target)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and not self.is_stopped():
            try:
                frame, sender = sock.recvfrom(2048)
            except (socket.timeout, ConnectionResetError):
                continue
            reply = bac_parse_reply(frame)
            if sender[0] == target[0] and reply and reply[0] == self._invoke:
                return reply[1], reply[2]
        return None, "Timeout"


# ---------------------------------------------------------------------------
# Wiederverwendbare Widgets
# ---------------------------------------------------------------------------


def spin(
    minimum: int, maximum: int, value: int, step: int = 1, suffix: str = ""
) -> QSpinBox:
    box = QSpinBox()
    box.setRange(minimum, maximum)
    box.setSingleStep(step)
    box.setValue(value)
    if suffix:
        box.setSuffix(suffix)
    return box


def dspin(
    minimum: float,
    maximum: float,
    value: float,
    decimals: int = 1,
    suffix: str = "",
) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(minimum, maximum)
    box.setDecimals(decimals)
    box.setSingleStep(0.5)
    box.setValue(value)
    if suffix:
        box.setSuffix(suffix)
    return box


class ModbusTab(QWidget):
    def __init__(self, mode: str, main_window: "MainWindow", parent=None):
        super().__init__(parent)
        self.mode = mode
        self.main = main_window
        self.worker: Optional[ModbusWorker] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        top = QHBoxLayout()

        connection = QGroupBox("Verbindung")
        form = QFormLayout(connection)

        if mode == "tcp":
            self.host = QLineEdit("127.0.0.1")
            self.tcp_port = spin(1, 65535, 502)
            form.addRow("IP-Adresse:", self.host)
            form.addRow("Port:", self.tcp_port)
        else:
            self.serial_port = QComboBox()
            self.serial_port.setEditable(True)
            refresh = QPushButton("Aktualisieren")
            refresh.clicked.connect(self.refresh_ports)
            row = QHBoxLayout()
            row.addWidget(self.serial_port, 1)
            row.addWidget(refresh)
            port_widget = QWidget()
            port_widget.setLayout(row)

            self.parity = QComboBox()
            self.parity.addItem("None (N)", "N")
            self.parity.addItem("Even (E)", "E")
            self.parity.addItem("Odd (O)", "O")

            self.stopbits = QComboBox()
            self.stopbits.addItem("1", 1)
            self.stopbits.addItem("2", 2)
            self.stopbits.setCurrentText("2")

            self.bytesize = QComboBox()
            for size in (5, 6, 7, 8):
                self.bytesize.addItem(str(size), size)
            self.bytesize.setCurrentText("8")

            self.auto_baud = QCheckBox("alle Baudraten automatisch scannen")
            self.auto_baud.setChecked(True)

            self.baudrate = QComboBox()
            self.baudrate.addItems([str(baud) for baud in RTU_BAUDRATES])
            self.baudrate.setCurrentText("19200")
            self.baudrate.setEnabled(False)
            self.auto_baud.toggled.connect(
                lambda checked: self.baudrate.setEnabled(not checked)
            )

            form.addRow("COM-Port:", port_widget)
            form.addRow("Parity:", self.parity)
            form.addRow("Stopbits:", self.stopbits)
            form.addRow("Datenbits:", self.bytesize)
            form.addRow("", self.auto_baud)
            form.addRow("Baudrate:", self.baudrate)

        top.addWidget(connection)

        slave_group = QGroupBox("Slave-ID / Unit")
        slave_form = QFormLayout(slave_group)
        self.unit_start = spin(0, 255, 1)
        self.unit_end = spin(0, 255, 1)
        slave_form.addRow("von:", self.unit_start)
        slave_form.addRow("bis:", self.unit_end)
        top.addWidget(slave_group)

        address_group = QGroupBox("Adressbereich")
        address_form = QFormLayout(address_group)
        self.address_start = spin(0, 65535, 0)
        self.address_end = spin(0, 65535, 10)
        address_form.addRow("von:", self.address_start)
        address_form.addRow("bis:", self.address_end)
        top.addWidget(address_group)

        advanced = QGroupBox("Erweitert")
        advanced_form = QFormLayout(advanced)
        self.timeout = dspin(0.1, 30.0, 1.0, 1, " s")
        self.retries = spin(0, 10, 0)

        self.word_order = QComboBox()
        self.word_order.addItem("Big (High-Wort zuerst)", "big")
        self.word_order.addItem("Little (Low-Wort zuerst)", "little")

        self.byte_order = QComboBox()
        self.byte_order.addItem("Big", "big")
        self.byte_order.addItem("Little (Bytes getauscht)", "little")

        advanced_form.addRow("Timeout:", self.timeout)
        advanced_form.addRow("Retries:", self.retries)
        advanced_form.addRow("Wort-Reihenfolge:", self.word_order)
        advanced_form.addRow("Byte-Reihenfolge:", self.byte_order)
        top.addWidget(advanced)
        top.addStretch(1)

        if mode == "tcp":
            info_text = (
                "Scannt automatisch alle Funktionen (FC 01-04) und alle "
                "Datentypen. Der Rohwert zeigt die gelesenen Register/Bits."
            )
        else:
            info_text = (
                "Scannt automatisch alle Baudraten, alle Funktionen (FC 01-04) "
                "und alle Datentypen. Der Rohwert zeigt die gelesenen "
                "Register/Bits."
            )
        info = QLabel(info_text)
        info.setWordWrap(True)

        self.start_btn = QPushButton("Scan starten")
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.start_btn.clicked.connect(self.start_scan)
        self.stop_btn.clicked.connect(self.stop_scan)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.start_btn)
        buttons.addWidget(self.stop_btn)

        root.addLayout(top)
        root.addWidget(info)
        root.addLayout(buttons)
        root.addStretch(1)

        if mode == "rtu":
            self.refresh_ports()

    def refresh_ports(self) -> None:
        current = self.serial_port.currentText()
        ports = list_serial_ports()
        self.serial_port.clear()
        self.serial_port.addItems(ports)
        if current:
            self.serial_port.setCurrentText(current)
        elif ports:
            self.serial_port.setCurrentIndex(0)

    def get_config(self) -> Dict[str, Any]:
        cfg: Dict[str, Any] = {
            "mode": self.mode,
            "unit_start": self.unit_start.value(),
            "unit_end": self.unit_end.value(),
            "address_start": self.address_start.value(),
            "address_end": self.address_end.value(),
            "timeout": self.timeout.value(),
            "retries": self.retries.value(),
            "word_order": self.word_order.currentData(),
            "byte_order": self.byte_order.currentData(),
        }
        if self.mode == "tcp":
            cfg["host"] = self.host.text().strip()
            cfg["port"] = self.tcp_port.value()
        else:
            cfg["serial_port"] = self.serial_port.currentText().strip()
            cfg["parity"] = self.parity.currentData()
            cfg["stopbits"] = self.stopbits.currentData()
            cfg["bytesize"] = self.bytesize.currentData()
            cfg["auto_baud"] = self.auto_baud.isChecked()
            if self.auto_baud.isChecked():
                cfg["baudrates"] = list(RTU_BAUDRATES)
            else:
                try:
                    cfg["baudrates"] = [int(self.baudrate.currentText())]
                except ValueError:
                    cfg["baudrates"] = [19200]
        return cfg

    def start_scan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        if not PYMODBUS_OK:
            QMessageBox.warning(
                self, "Fehler", f"pymodbus nicht verfügbar:\n{PYMODBUS_ERR}"
            )
            return

        cfg = self.get_config()
        if cfg["mode"] == "tcp" and not cfg["host"]:
            QMessageBox.warning(self, "Fehler", "Bitte IP-Adresse angeben.")
            return
        if cfg["mode"] == "rtu" and not cfg["serial_port"]:
            QMessageBox.warning(self, "Fehler", "Bitte seriellen Port auswählen.")
            return

        self.worker = ModbusWorker(cfg)
        self.worker.result_ready.connect(self.main.add_result)
        self.worker.log_message.connect(self.main.append_log)
        self.worker.scan_finished.connect(self.on_finished)
        self.worker.scan_failed.connect(self.on_failed)
        self.worker.finished.connect(self.on_thread_done)

        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.worker.start()

    def stop_scan(self) -> None:
        if self.worker is not None:
            self.worker.stop()
            self.worker.log_message.emit("Stop angefordert ...")
            self.stop_btn.setEnabled(False)

    def on_finished(self) -> None:
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def on_failed(self, message: str) -> None:
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        QMessageBox.warning(self, "Scan-Fehler", message)

    def on_thread_done(self) -> None:
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.worker = None


class BacnetTab(QWidget):
    def __init__(self, main_window: "MainWindow", parent=None):
        super().__init__(parent)
        self.main = main_window
        self.worker: Optional[BacnetWorker] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        connection = QGroupBox("Zielgerät (Unicast)")
        connection_form = QFormLayout(connection)
        self.ip = QLineEdit()
        self.ip.setPlaceholderText("z. B. 192.168.1.50")
        self.port = spin(1, 65535, 47808)
        self.device_id = spin(0, 4194303, 0)
        self.device_id.setSpecialValueText("nicht angegeben")
        connection_form.addRow("IP-Adresse:", self.ip)
        connection_form.addRow("UDP-Port:", self.port)
        connection_form.addRow("Geräte-ID:", self.device_id)

        instance_group = QGroupBox("Adressbereich (Objekt-Instanzen)")
        instance_form = QFormLayout(instance_group)
        self.start_instance = spin(0, 4194303, 0)
        self.end_instance = spin(0, 4194303, 10)
        instance_form.addRow("von:", self.start_instance)
        instance_form.addRow("bis:", self.end_instance)

        scan_group = QGroupBox("Scan")
        scan_form = QFormLayout(scan_group)
        self.timeout = dspin(0.5, 60.0, 5.0, 1, " s")
        scan_form.addRow("Timeout:", self.timeout)

        row = QHBoxLayout()
        row.addWidget(connection, 1)
        row.addWidget(instance_group, 1)
        row.addWidget(scan_group, 1)

        info = QLabel(
            "Liest unicast alle Objekttypen (analog, binary, multiState, ...) "
            "im Instanzbereich. Der Rohwert zeigt die kodierten "
            "BACnet-Tags der Antwort."
        )
        info.setWordWrap(True)

        self.start_btn = QPushButton("Scan starten")
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.start_btn.clicked.connect(self.start_scan)
        self.stop_btn.clicked.connect(self.stop_scan)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.start_btn)
        buttons.addWidget(self.stop_btn)

        root.addLayout(row)
        root.addWidget(info)
        root.addLayout(buttons)
        root.addStretch(1)

    def get_config(self) -> Dict[str, Any]:
        return {
            "ip": self.ip.text().strip(),
            "port": self.port.value(),
            "device_id": self.device_id.value(),
            "start_instance": self.start_instance.value(),
            "end_instance": self.end_instance.value(),
            "timeout": self.timeout.value(),
        }

    def start_scan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        cfg = self.get_config()
        if not cfg["ip"]:
            QMessageBox.warning(self, "Fehler", "Bitte IP-Adresse angeben.")
            return

        self.worker = BacnetWorker(cfg)
        self.worker.result_ready.connect(self.main.add_result)
        self.worker.log_message.connect(self.main.append_log)
        self.worker.scan_finished.connect(self.on_finished)
        self.worker.scan_failed.connect(self.on_failed)
        self.worker.finished.connect(self.on_thread_done)

        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.worker.start()

    def stop_scan(self) -> None:
        if self.worker is not None:
            self.worker.stop()
            self.worker.log_message.emit("Stop angefordert ...")
            self.stop_btn.setEnabled(False)

    def on_finished(self) -> None:
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def on_failed(self, message: str) -> None:
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        QMessageBox.warning(self, "Scan-Fehler", message)

    def on_thread_done(self) -> None:
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.worker = None


# ---------------------------------------------------------------------------
# Hauptfenster
# ---------------------------------------------------------------------------


class MainWindow(QMainWindow):
    HEADERS = [
        "Zeit",
        "Protokoll",
        "Adresse / Objekt",
        "Typ / Eigenschaft",
        "Rohwert",
        "Wert",
        "Status",
        "Fehler",
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Modbus / BACnet Datenpunkt-Scanner")
        self.resize(1280, 820)

        self._result_buffer: List[Dict[str, str]] = []
        self._cap_warned = False

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        splitter = QSplitter(Qt.Orientation.Vertical)

        self.tabs = QTabWidget()
        self.modbus_tcp_tab = ModbusTab("tcp", self)
        self.modbus_rtu_tab = ModbusTab("rtu", self)
        self.bacnet_tab = BacnetTab(self)
        self.tabs.addTab(self.modbus_tcp_tab, "Modbus TCP")
        self.tabs.addTab(self.modbus_rtu_tab, "Modbus RTU")
        self.tabs.addTab(self.bacnet_tab, "BACnet/IP")

        bottom = QWidget()
        bottom_layout = QVBoxLayout(bottom)
        bottom_layout.setContentsMargins(0, 0, 0, 0)

        toolbar = QHBoxLayout()
        self.auto_scroll = QCheckBox("Auto-Scroll")
        self.auto_scroll.setChecked(True)
        self.count_label = QLabel("0 Datenpunkte")
        export_btn = QPushButton("CSV exportieren")
        clear_btn = QPushButton("Ergebnisse löschen")
        clear_log_btn = QPushButton("Log löschen")
        export_btn.clicked.connect(self.export_csv)
        clear_btn.clicked.connect(self.clear_results)
        clear_log_btn.clicked.connect(lambda: self.log_view.clear())
        toolbar.addWidget(self.count_label)
        toolbar.addStretch(1)
        toolbar.addWidget(self.auto_scroll)
        toolbar.addWidget(export_btn)
        toolbar.addWidget(clear_btn)
        toolbar.addWidget(clear_log_btn)

        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)

        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.document().setMaximumBlockCount(5000)
        font = QFont("Monospace")
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.log_view.setFont(font)

        bottom_tabs = QTabWidget()
        bottom_tabs.addTab(self.table, "Ergebnisse")
        bottom_tabs.addTab(self.log_view, "Log")

        bottom_layout.addLayout(toolbar)
        bottom_layout.addWidget(bottom_tabs, 1)

        splitter.addWidget(self.tabs)
        splitter.addWidget(bottom)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)

        layout.addWidget(splitter)

        self._flush_timer = QTimer(self)
        self._flush_timer.setInterval(FLUSH_INTERVAL_MS)
        self._flush_timer.timeout.connect(self._flush_results)
        self._flush_timer.start()

    # ------------------------------------------------------------------

    def add_result(self, data: Dict[str, str]) -> None:
        self._result_buffer.append(data)

    def _flush_results(self) -> None:
        if not self._result_buffer:
            return
        batch = self._result_buffer
        self._result_buffer = []

        self.table.setUpdatesEnabled(False)
        try:
            for data in batch:
                row = self.table.rowCount()
                if row >= MAX_TABLE_ROWS:
                    if not self._cap_warned:
                        self._cap_warned = True
                        self.append_log(
                            f"Tabellenlimit von {MAX_TABLE_ROWS} Zeilen erreicht; "
                            "weitere Ergebnisse werden verworfen."
                        )
                    break
                self.table.insertRow(row)
                values = [
                    data.get("timestamp", ""),
                    data.get("protocol", ""),
                    data.get("address", ""),
                    data.get("kind", ""),
                    data.get("raw", ""),
                    data.get("value", ""),
                    data.get("status", ""),
                    data.get("error", ""),
                ]
                for column, text in enumerate(values):
                    item = QTableWidgetItem(text)
                    if column in (0, 6):
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    if data.get("status") == "FEHLER":
                        item.setForeground(QColor("#b00020"))
                    elif data.get("status") == "OK":
                        item.setForeground(QColor("#0b6e2e"))
                    self.table.setItem(row, column, item)
        finally:
            self.table.setUpdatesEnabled(True)

        self.count_label.setText(f"{self.table.rowCount()} Datenpunkte")
        if self.auto_scroll.isChecked():
            self.table.scrollToBottom()

    def append_log(self, text: str) -> None:
        self.log_view.append(f"{now_text()}  {text}")

    def clear_results(self) -> None:
        self._result_buffer.clear()
        self.table.setRowCount(0)
        self._cap_warned = False
        self.count_label.setText("0 Datenpunkte")

    def export_csv(self) -> None:
        if self.table.rowCount() == 0:
            QMessageBox.information(self, "Export", "Keine Ergebnisse vorhanden.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "CSV speichern",
            f"scan_{dt.datetime.now():%Y%m%d_%H%M%S}.csv",
            "CSV-Dateien (*.csv);;Alle Dateien (*)",
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.writer(handle, delimiter=";")
                writer.writerow(self.HEADERS)
                for row in range(self.table.rowCount()):
                    writer.writerow(
                        [
                            self.table.item(row, column).text()
                            if self.table.item(row, column)
                            else ""
                            for column in range(self.table.columnCount())
                        ]
                    )
            self.append_log(f"CSV gespeichert: {path}")
        except Exception as exc:
            QMessageBox.warning(self, "Export-Fehler", str(exc))

    def closeEvent(self, event) -> None:  # noqa: N802
        for tab in (self.modbus_tcp_tab, self.modbus_rtu_tab, self.bacnet_tab):
            worker = getattr(tab, "worker", None)
            if worker is not None and worker.isRunning():
                worker.stop()
                worker.wait(3000)
        event.accept()


def main() -> int:
    import sys

    from PyQt6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
