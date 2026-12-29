"""Integration tests for the authenticated binary and datagram bindings."""

import binascii
import ctypes
import datetime
import hashlib
import hmac
import json
import os
import socket
import subprocess
import sys
import threading
import unittest
from unittest import mock

import vscp
import vscphelper


AES_KEY = bytes(range(32))
HMAC_KEY = bytes(range(32, 64))
IV = bytes(range(16))
PLAIN = bytes.fromhex("e000076de8")
AES256_VECTOR = bytes.fromhex(
    "e3b865bcf520d83d2708502ae712638aeb"
    "000102030405060708090a0b0c0d0e0f"
    "270fec51e9794541f47aab3dd9f947ce"
)


class LegacyEventEx(ctypes.Structure):
    _fields_ = [
        ("crc", ctypes.c_uint16), ("obid", ctypes.c_uint32),
        ("year", ctypes.c_uint16), ("month", ctypes.c_ubyte),
        ("day", ctypes.c_ubyte), ("hour", ctypes.c_ubyte),
        ("minute", ctypes.c_ubyte), ("second", ctypes.c_ubyte),
        ("timestamp", ctypes.c_uint32), ("head", ctypes.c_uint16),
        ("vscpclass", ctypes.c_uint16), ("vscptype", ctypes.c_uint16),
        ("guid", ctypes.c_ubyte * 16), ("sizedata", ctypes.c_uint16),
        ("data", ctypes.c_ubyte * 512),
    ]

    def getNsTimestamp(self):
        date = datetime.datetime(self.year, self.month, self.day, self.hour,
                                 self.minute, self.second, tzinfo=datetime.timezone.utc)
        return int(date.timestamp()) * 1000000000 + self.timestamp * 1000

    def setFromNsTimestamp(self, timestamp_ns):
        date = datetime.datetime.fromtimestamp(timestamp_ns // 1000000000,
                                               datetime.timezone.utc)
        self.year, self.month, self.day = date.year, date.month, date.day
        self.hour, self.minute, self.second = date.hour, date.minute, date.second
        self.timestamp = (timestamp_ns % 1000000000) // 1000


def event_frame(vscp_type):
    frame = bytearray(38)
    frame[14:16] = (10).to_bytes(2, "big")
    frame[16:18] = vscp_type.to_bytes(2, "big")
    frame[-2:] = binascii.crc_hqx(frame[1:-2], 0xffff).to_bytes(2, "big")
    return bytes(frame)


def receive_exact(connection, length):
    result = bytearray()
    while len(result) < length:
        chunk = connection.recv(length - len(result))
        if not chunk:
            raise EOFError("test peer received an incomplete record")
        result.extend(chunk)
    return bytes(result)


class AuthenticatedPeer:
    def __init__(self, algorithm, tamper=False, event_type=None):
        self.algorithm = algorithm
        self.tamper = tamper
        self.event_type = event_type
        self.error = None
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.listener.settimeout(5)
        self.port = self.listener.getsockname()[1]
        self.thread = threading.Thread(target=self.run)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.listener.close()
        self.thread.join(10)
        if self.thread.is_alive():
            raise RuntimeError("authenticated test peer did not stop")
        if self.error is not None and exc_type is None:
            raise self.error

    def run(self):
        try:
            connection, _ = self.listener.accept()
            with connection:
                connection.settimeout(5)
                connection.sendall(b"+OK - test peer\r\n")
                while True:
                    line = bytearray()
                    while not line.endswith(b"\n"):
                        line.extend(receive_exact(connection, 1))
                    command = bytes(line).split(b" ", 1)[0].strip().upper()
                    if command == b"VERS":
                        connection.sendall(b"26,10,1\r\n+OK\r\n")
                    elif command == b"CHID":
                        connection.sendall(b"1\r\n+OK\r\n")
                    else:
                        connection.sendall(b"+OK\r\n")
                    if command == b"BINARY":
                        break

                prefix = receive_exact(connection, 3)
                length = int.from_bytes(prefix[1:], "big") & 0x1fff
                wire = prefix + receive_exact(connection, length)
                if prefix[0] != 0x55 or int.from_bytes(prefix[1:], "big") >> 13 != 1:
                    raise AssertionError("incorrect authenticated binary prefix")
                if self.event_type is None and wire[3] != (PLAIN[0] | self.algorithm):
                    raise AssertionError("incorrect algorithm or frame type")
                expected_tag = hmac.new(HMAC_KEY, wire[:-16], hashlib.sha256).digest()[:16]
                if not hmac.compare_digest(expected_tag, wire[-16:]):
                    raise AssertionError("incorrect outgoing HMAC")
                key = AES_KEY[:8 * (self.algorithm + 1)]
                decrypted = subprocess.run(
                    ["openssl", "enc", "-d", "-aes-%d-cbc" % (8 * len(key)),
                     "-K", key.hex(), "-iv", wire[-32:-16].hex(), "-nosalt"],
                    input=wire[4:-32], stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, check=True).stdout
                if self.event_type is None:
                    if decrypted != PLAIN[1:]:
                        raise AssertionError("incorrect outgoing AES plaintext")
                else:
                    event = bytes((wire[3] & 0xf0,)) + decrypted
                    if (len(event) < 38 or int.from_bytes(event[14:16], "big") != 10 or
                            int.from_bytes(event[16:18], "big") != self.event_type or
                            binascii.crc_hqx(event[1:-2], 0xffff) !=
                            int.from_bytes(event[-2:], "big")):
                        raise AssertionError("incorrect outgoing event")
                if self.tamper:
                    wire = wire[:-1] + bytes((wire[-1] ^ 1,))
                connection.sendall(wire)
        except Exception as error:
            self.error = error


class SecurityTests(unittest.TestCase):
    def test_standalone_vectors_and_failures(self):
        for algorithm in (1, 2, 3):
            with self.subTest(algorithm=algorithm):
                key = AES_KEY[:8 * (algorithm + 1)]
                status, wire = vscphelper.encryptFrameV1(PLAIN, key, HMAC_KEY, algorithm, IV)
                self.assertEqual(0, status)
                if algorithm == 3:
                    self.assertEqual(AES256_VECTOR, wire)
                status, plaintext = vscphelper.decryptFrameV1(wire, key, HMAC_KEY)
                self.assertEqual(0, status)
                self.assertEqual(bytes((PLAIN[0] | algorithm,)) + PLAIN[1:], plaintext)
                for position in (0, 1, len(wire) - 17, len(wire) - 1):
                    tampered = bytearray(wire)
                    tampered[position] ^= 0x10 if position == 0 else 0x01
                    status, plaintext = vscphelper.decryptFrameV1(tampered, key, HMAC_KEY)
                    self.assertNotEqual(0, status)
                    self.assertIsNone(plaintext)
                status, plaintext = vscphelper.decryptFrameV1(wire, key, bytes(32))
                self.assertNotEqual(0, status)
                self.assertIsNone(plaintext)
                self.assertNotEqual(0, vscphelper.encryptFrameV1(PLAIN, key, HMAC_KEY, algorithm, IV[:-1])[0])
                self.assertNotEqual(0, vscphelper.encryptFrameV1(PLAIN, key[:-1], HMAC_KEY, algorithm, IV)[0])

        with self.assertRaises(TypeError):
            vscphelper.encryptFrameV1("not bytes", AES_KEY, HMAC_KEY, 3)
        first = vscphelper.encryptFrameV1(PLAIN, AES_KEY, HMAC_KEY, 3)[1]
        second = vscphelper.encryptFrameV1(PLAIN, AES_KEY, HMAC_KEY, 3)[1]
        self.assertNotEqual(first, second)
        largest = bytearray(8144)
        largest[0] = 0xe0
        largest[-2:] = binascii.crc_hqx(largest[1:-2], 0xffff).to_bytes(2, "big")
        status, wire = vscphelper.encryptFrameV1(largest, AES_KEY, HMAC_KEY, 3, IV)
        self.assertEqual(0, status)
        self.assertEqual(8177, len(wire))
        status, decoded = vscphelper.decryptFrameV1(wire, AES_KEY, HMAC_KEY)
        self.assertEqual(0, status)
        self.assertEqual(bytes((0xe3,)) + largest[1:], decoded)
        self.assertEqual((64, None),
                         vscphelper.encryptFrameV1(bytes(8145), AES_KEY, HMAC_KEY, 3, IV))

    def test_session_configuration_and_lifetime(self):
        first = vscphelper.newSession()
        second = vscphelper.newSession()
        self.assertTrue(first and second)
        try:
            for algorithm in (1, 2, 3):
                key = AES_KEY[:8 * (algorithm + 1)]
                self.assertEqual(0, vscphelper.setBinarySecurity(first, algorithm, key, HMAC_KEY))
                self.assertEqual((0, algorithm), vscphelper.getBinarySecurity(first))
                self.assertNotEqual(0, vscphelper.setBinarySecurity(first, algorithm, key, AES_KEY))
                self.assertEqual((0, algorithm), vscphelper.getBinarySecurity(first))
            self.assertEqual(0, vscphelper.setBinarySecurity(first, 0))
            self.assertEqual((0, 0), vscphelper.getBinarySecurity(first))
            vscphelper.closeSession(first)
            first = None
            self.assertEqual((0, 0), vscphelper.getBinarySecurity(second))
        finally:
            if first:
                vscphelper.closeSession(first)
            vscphelper.closeSession(second)

    def test_tcp_authenticated_binary(self):
        for algorithm in (1, 2, 3):
            for tamper in (False, True):
                with self.subTest(algorithm=algorithm, tamper=tamper):
                    with AuthenticatedPeer(algorithm, tamper) as peer:
                        session = vscphelper.newSession()
                        self.assertTrue(session)
                        try:
                            key = AES_KEY[:8 * (algorithm + 1)]
                            self.assertEqual(0, vscphelper.setBinarySecurity(session, algorithm, key, HMAC_KEY))
                            self.assertEqual(0, vscphelper.open(
                                session, "tcp://127.0.0.1:%d" % peer.port, "admin", "secret"))
                            self.assertEqual(0, vscphelper.doCmdBinary(session))
                            self.assertEqual((0, True), vscphelper.isBinaryMode(session))
                            self.assertEqual(0, vscphelper.sendBinaryFrame(session, PLAIN))
                            status, frame = vscphelper.receiveBinaryFrame(session, 3000)
                            if tamper:
                                self.assertNotEqual(0, status)
                                self.assertIsNone(frame)
                            else:
                                self.assertEqual((0, PLAIN), (status, frame))
                        finally:
                            vscphelper.closeSession(session)

    def test_tcp_authenticated_events(self):
        with AuthenticatedPeer(3, event_type=7) as peer:
            session = vscphelper.newSession()
            self.assertTrue(session)
            try:
                self.assertEqual(0, vscphelper.setBinarySecurity(session, 3, AES_KEY, HMAC_KEY))
                self.assertEqual(0, vscphelper.open(
                    session, "tcp://127.0.0.1:%d" % peer.port, "admin", "secret"))
                self.assertEqual(0, vscphelper.doCmdBinary(session))
                outgoing = vscp.vscpEventEx()
                outgoing.vscpclass, outgoing.vscptype = 10, 7
                outgoing.sizedata = 2
                outgoing.data[0], outgoing.data[1] = 0x2a, 0x3b
                self.assertEqual(0, vscphelper.sendEventEx(session, outgoing))
                incoming = vscp.vscpEventEx()
                self.assertEqual(0, vscphelper.blockingReceiveEventEx(session, incoming, 3000))
                self.assertEqual((10, 7), (incoming.vscpclass, incoming.vscptype))
                self.assertEqual(b"\x2a\x3b", bytes(incoming.data[:incoming.sizedata]))
            finally:
                vscphelper.closeSession(session)

    def test_authenticated_udp_and_rejection(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        client = vscphelper.newUdpClient()
        self.assertTrue(client)
        try:
            config = {"ip": "udp://127.0.0.1:%d" % port, "encryption": 3,
                      "key": AES_KEY.hex(), "hmac-key": HMAC_KEY.hex()}
            self.assertEqual(0, vscphelper.configureDatagramClient(client, config))
            self.assertEqual(0, vscphelper.connectDatagramClient(client))
            self.assertEqual((0, True), vscphelper.isDatagramClientConnected(client))
            outgoing = vscp.vscpEventEx()
            outgoing.vscpclass, outgoing.vscptype = 10, 6
            outgoing.sizedata = 512
            outgoing.data[:] = bytes(range(256)) * 2
            self.assertEqual(0, vscphelper.sendDatagramEventEx(client, outgoing))
            incoming = vscp.vscpEventEx()
            self.assertEqual(0, vscphelper.receiveDatagramEventEx(client, incoming, 3000))
            self.assertEqual((10, 6, 512), (incoming.vscpclass, incoming.vscptype, incoming.sizedata))
            self.assertEqual(bytes(outgoing.data), bytes(incoming.data))
            self.assertEqual((0, 0), vscphelper.getDatagramClientCount(client))
            self.assertEqual(0, vscphelper.clearDatagramClientQueue(client))

            frame = event_frame(7)
            status, inner = vscphelper.encryptFrameV1(frame, AES_KEY, HMAC_KEY, 3, IV)
            self.assertEqual(0, status)
            wire = b"\x55" + (0x2000 | len(inner)).to_bytes(2, "big") + inner
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                for invalid in (frame, wire[:-1] + bytes((wire[-1] ^ 1,))):
                    sender.sendto(invalid, ("127.0.0.1", port))
                    self.assertEqual(vscp.VSCP_ERROR_TIMEOUT,
                                     vscphelper.receiveDatagramEventEx(client, incoming, 200))
                sender.sendto(wire, ("127.0.0.1", port))
            self.assertEqual(0, vscphelper.receiveDatagramEventEx(client, incoming, 3000))
            self.assertEqual(7, incoming.vscptype)

            event_filter = vscp.vscpEventFilter()
            event_filter.filter_type, event_filter.mask_type = 8, 0xffff
            self.assertEqual(0, vscphelper.setDatagramClientFilter(client, event_filter))
            outgoing.vscptype = 7
            self.assertEqual(0, vscphelper.sendDatagramEventEx(client, outgoing))
            self.assertEqual(vscp.VSCP_ERROR_TIMEOUT,
                             vscphelper.receiveDatagramEventEx(client, incoming, 200))
            outgoing.vscptype = 8
            self.assertEqual(0, vscphelper.sendDatagramEventEx(client, outgoing))
            self.assertEqual(0, vscphelper.receiveDatagramEventEx(client, incoming, 3000))
            self.assertEqual(8, incoming.vscptype)
        finally:
            self.assertEqual(0, vscphelper.closeDatagramClient(client))

    def test_multicast_configuration(self):
        client = vscphelper.newMulticastClient()
        self.assertTrue(client)
        try:
            self.assertNotEqual(0, vscphelper.configureDatagramClient(
                client, {"encryption": 3, "hmac-key": HMAC_KEY.hex()}))
            self.assertEqual(0, vscphelper.configureDatagramClient(
                client, {"ip": "udp://224.0.23.158:9598", "ttl": 1,
                         "encryption": 3, "key": AES_KEY.hex(), "hmac-key": HMAC_KEY.hex()}))
        finally:
            self.assertEqual(0, vscphelper.closeDatagramClient(client))

    def test_udp_all_aes_key_sizes(self):
        for algorithm in (1, 2, 3):
            with self.subTest(algorithm=algorithm):
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                    probe.bind(("127.0.0.1", 0))
                    port = probe.getsockname()[1]
                client = vscphelper.newUdpClient()
                self.assertTrue(client)
                try:
                    key = AES_KEY[:8 * (algorithm + 1)]
                    self.assertEqual(0, vscphelper.configureDatagramClient(
                        client, {"ip": "udp://127.0.0.1:%d" % port,
                                 "encryption": algorithm, "key": key.hex(),
                                 "hmac-key": HMAC_KEY.hex()}))
                    self.assertEqual(0, vscphelper.connectDatagramClient(client))
                    outgoing = vscp.vscpEventEx()
                    outgoing.vscpclass, outgoing.vscptype = 10, algorithm
                    self.assertEqual(0, vscphelper.sendDatagramEventEx(client, outgoing))
                    incoming = vscp.vscpEventEx()
                    self.assertEqual(0, vscphelper.receiveDatagramEventEx(client, incoming, 3000))
                    self.assertEqual(algorithm, incoming.vscptype)
                finally:
                    self.assertEqual(0, vscphelper.closeDatagramClient(client))

    def test_udp_event_layout_and_data_limits(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        client = vscphelper.newUdpClient()
        self.assertTrue(client)
        try:
            self.assertEqual(0, vscphelper.configureDatagramClient(
                client, {"ip": "udp://127.0.0.1:%d" % port, "encryption": 3,
                         "key": AES_KEY.hex(), "hmac-key": HMAC_KEY.hex()}))
            self.assertEqual(0, vscphelper.connectDatagramClient(client))
            outgoing = vscp.vscpEventEx()
            outgoing.vscpclass, outgoing.vscptype = 10, 8
            outgoing.guid[:] = bytes(range(16))
            outgoing.sizedata = 512
            outgoing.data[:] = bytes(index % 256 for index in range(512))
            self.assertEqual(0, vscphelper.sendDatagramEventEx(client, outgoing))
            incoming = vscp.vscpEventEx()
            self.assertEqual(0, vscphelper.receiveDatagramEventEx(client, incoming, 3000))
            self.assertEqual((10, 8), (incoming.vscpclass, incoming.vscptype))
            self.assertEqual(bytes(outgoing.guid), bytes(incoming.guid))
            self.assertEqual(bytes(outgoing.data), bytes(incoming.data))
            outgoing.sizedata = 513
            with self.assertRaisesRegex(ValueError, "512 bytes"):
                vscphelper.sendDatagramEventEx(client, outgoing)
            outgoing.sizedata = 0
            outgoing.head = 0x0100
            if not hasattr(outgoing, "timestamp_ns"):
                expected = outgoing.getNsTimestamp()
                self.assertEqual(0, vscphelper.sendDatagramEventEx(client, outgoing))
                self.assertEqual(0, vscphelper.receiveDatagramEventEx(client, incoming, 3000))
                self.assertEqual(expected, incoming.timestamp_ns)
            outgoing.timestamp_ns = 1700000000123456789
            self.assertEqual(0, vscphelper.sendDatagramEventEx(client, outgoing))
            self.assertEqual(0, vscphelper.receiveDatagramEventEx(client, incoming, 3000))
            self.assertEqual(outgoing.timestamp_ns, incoming.timestamp_ns)
            if not hasattr(type(incoming), "timestamp_ns"):
                self.assertEqual(1700000000123456000, incoming.getNsTimestamp())
            incoming.vscpclass = 321
            self.assertEqual(vscp.VSCP_ERROR_TIMEOUT,
                             vscphelper.receiveDatagramEventEx(client, incoming, 50))
            self.assertEqual(321, incoming.vscpclass)
        finally:
            self.assertEqual(0, vscphelper.closeDatagramClient(client))

    def test_legacy_event_layout_conversion(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        client = vscphelper.newUdpClient()
        self.assertTrue(client)
        try:
            self.assertEqual(0, vscphelper.configureDatagramClient(
                client, {"ip": "udp://127.0.0.1:%d" % port, "encryption": 3,
                         "key": AES_KEY.hex(), "hmac-key": HMAC_KEY.hex()}))
            self.assertEqual(0, vscphelper.connectDatagramClient(client))
            with mock.patch.object(vscp, "vscpEventEx", LegacyEventEx):
                outgoing = vscp.vscpEventEx()
                outgoing.head = 0x0100
                outgoing.timestamp_ns = 1700000000123456789
                outgoing.vscpclass, outgoing.vscptype = 10, 9
                outgoing.sizedata = 2
                outgoing.data[0], outgoing.data[1] = 0x2a, 0x3b
                self.assertEqual(0, vscphelper.sendDatagramEventEx(client, outgoing))
                incoming = vscp.vscpEventEx()
                self.assertEqual(0, vscphelper.receiveDatagramEventEx(client, incoming, 3000))
                self.assertEqual((10, 9), (incoming.vscpclass, incoming.vscptype))
                self.assertEqual(b"\x2a\x3b", bytes(incoming.data[:incoming.sizedata]))
                self.assertEqual(outgoing.timestamp_ns, incoming.timestamp_ns)
                self.assertEqual(1700000000123456000, incoming.getNsTimestamp())
                outgoing.timestamp_ns = -1
                with self.assertRaisesRegex(ValueError, "unsigned 64-bit"):
                    vscphelper.sendDatagramEventEx(client, outgoing)
                outgoing.timestamp_ns = "not an integer"
                with self.assertRaisesRegex(TypeError, "integer"):
                    vscphelper.sendDatagramEventEx(client, outgoing)
        finally:
            self.assertEqual(0, vscphelper.closeDatagramClient(client))

    @unittest.skipUnless(os.environ.get("VSCPHELPER_NODE_ROOT"),
                         "set VSCPHELPER_NODE_ROOT to run cross-language tests")
    def test_authenticated_datagram_interoperability_with_node(self):
        fixture = os.path.join(os.environ["VSCPHELPER_NODE_ROOT"],
                               "test", "fixtures", "interop-peer.js")
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        client = vscphelper.newUdpClient()
        self.assertTrue(client)
        try:
            self.assertEqual(0, vscphelper.configureDatagramClient(
                client, {"ip": "udp://127.0.0.1:%d" % port, "encryption": 3,
                         "key": AES_KEY.hex(), "hmac-key": HMAC_KEY.hex()}))
            self.assertEqual(0, vscphelper.connectDatagramClient(client))
            subprocess.run(["node", fixture, "send", str(port), event_frame(11).hex()],
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
            incoming = vscp.vscpEventEx()
            self.assertEqual(0, vscphelper.receiveDatagramEventEx(client, incoming, 3000))
            self.assertEqual((10, 11), (incoming.vscpclass, incoming.vscptype))
        finally:
            self.assertEqual(0, vscphelper.closeDatagramClient(client))

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        peer = subprocess.Popen(["node", fixture, "receive", str(port)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            ready = peer.stdout.readline()
            if ready != "READY\n":
                output, error = peer.communicate(timeout=10)
                self.fail("Node peer did not start: %s%s" % (ready + output, error))
            status, inner = vscphelper.encryptFrameV1(event_frame(12), AES_KEY, HMAC_KEY, 3, IV)
            self.assertEqual(0, status)
            wire = b"\x55" + (0x2000 | len(inner)).to_bytes(2, "big") + inner
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                sender.sendto(wire, ("127.0.0.1", port))
            output, error = peer.communicate(timeout=10)
            self.assertEqual(0, peer.returncode, error)
            self.assertEqual({"vscpClass": 10, "vscpType": 12}, json.loads(output))
        finally:
            if peer.poll() is None:
                peer.terminate()
                peer.communicate(timeout=10)

    @unittest.skipUnless(sys.platform.startswith("linux"), "uses the Linux loopback interface name")
    def test_authenticated_multicast_all_aes_key_sizes(self):
        group = "239.255.42.99"
        for algorithm in (1, 2, 3):
            with self.subTest(algorithm=algorithm):
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                    probe.bind(("127.0.0.1", 0))
                    port = probe.getsockname()[1]
                client = vscphelper.newMulticastClient()
                self.assertTrue(client)
                try:
                    key = AES_KEY[:8 * (algorithm + 1)]
                    self.assertEqual(0, vscphelper.configureDatagramClient(
                        client, {"ip": "udp://%s:%d" % (group, port), "interface": "lo",
                                 "ttl": 1, "encryption": algorithm, "key": key.hex(),
                                 "hmac-key": HMAC_KEY.hex()}))
                    self.assertEqual(0, vscphelper.connectDatagramClient(client))
                    status, inner = vscphelper.encryptFrameV1(
                        event_frame(7), key, HMAC_KEY, algorithm, IV)
                    self.assertEqual(0, status)
                    wire = b"\x55" + (0x2000 | len(inner)).to_bytes(2, "big") + inner
                    incoming = vscp.vscpEventEx()
                    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                        sender.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF,
                                          socket.inet_aton("127.0.0.1"))
                        sender.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
                        sender.sendto(wire[:-1] + bytes((wire[-1] ^ 1,)), (group, port))
                        self.assertEqual(vscp.VSCP_ERROR_TIMEOUT,
                                         vscphelper.receiveDatagramEventEx(client, incoming, 200))
                        sender.sendto(wire, (group, port))
                    self.assertEqual(0, vscphelper.receiveDatagramEventEx(client, incoming, 3000))
                    self.assertEqual(7, incoming.vscptype)
                    outgoing = vscp.vscpEventEx()
                    outgoing.vscpclass, outgoing.vscptype = 10, 6
                    self.assertEqual(0, vscphelper.sendDatagramEventEx(client, outgoing))
                finally:
                    self.assertEqual(0, vscphelper.closeDatagramClient(client))


if __name__ == "__main__":
    unittest.main()
