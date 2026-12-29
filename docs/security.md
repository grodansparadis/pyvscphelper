# AES/HMAC and datagram clients

These APIs require the updated Python wrapper and a matching native
`vscp-helper-lib` build. Set `VSCPHELPER_LIB` to the full shared-library path
before importing `vscphelper` if the library is not on the system search path.
The wrapper changes are unreleased in this checkout.

Security is opt-in. Algorithms `1`, `2`, and `3` select AES-128, AES-192, and
AES-256 with 16-, 24-, and 32-byte AES keys respectively. Each requires a
separately generated 32-byte HMAC-SHA-256 key. The tag is truncated to 16
bytes and verified before decryption. Configure identical keys on both peers
through a secure channel; the library does not exchange them.

## TCP binary mode

Configure security before binary negotiation, either before opening the
session or after login while still in text mode. For example, with keys and
credentials supplied by the application:

```python
import os
import sys
import vscp
import vscphelper


def check(status):
    if status != 0:
        raise RuntimeError("VSCP error {}".format(status))


aes_key = bytes.fromhex(os.environ["VSCP_DATAGRAM_AES_KEY"])
hmac_key = bytes.fromhex(os.environ["VSCP_DATAGRAM_HMAC_KEY"])
session = vscphelper.newSession()
if session <= 0:
    raise RuntimeError("Could not create session")
connected = False
try:
    check(vscphelper.setBinarySecurity(session, 3, aes_key, hmac_key))
    check(vscphelper.open(session, os.environ["VSCP_ENDPOINT"],
                          os.environ["VSCP_USER"], os.environ["VSCP_PASSWORD"]))
    connected = True
    check(vscphelper.doCmdBinary(session))
    event = vscp.vscpEventEx()
    event.vscpclass, event.vscptype = 10, 6
    check(vscphelper.sendEventEx(session, event))
finally:
    if connected:
        status = vscphelper.close(session)
        if status != 0:
            print("Close failed (error {})".format(status), file=sys.stderr)
    vscphelper.closeSession(session)
```

Use an `stcp://` endpoint and trusted server certificate to protect login.
`setBinarySecurity(session, 0)` disables frame security when disconnected or
still in text mode. `getBinarySecurity()` and `isBinaryMode()` return
`(status, value)`. `sendBinaryFrame()` accepts a complete plaintext inner
frame with its CRC; `receiveBinaryFrame(session, timeout_ms)` returns
`(status, bytes_or_none)` and frees the native allocation after copying.
Do not pre-encrypt events or raw frames before automatic binary sending.

## UDP and multicast

`newUdpClient()` and `newMulticastClient()` return handles.
`configureDatagramClient()` accepts a dictionary or JSON string; keys in that
configuration are hexadecimal strings. A nonempty `hmac-key` enables
authenticated send **and** receive; omitting it leaves legacy datagrams
unauthenticated.

```python
config = {
    "ip": "udp://239.255.42.99:9598",
    "interface": "lo",  # choose the appropriate interface on your system
    "ttl": 1,
    "encryption": 3,
    "key": aes_key.hex(),
    "hmac-key": hmac_key.hex(),
}
client = vscphelper.newMulticastClient()
if not client:
    raise RuntimeError("Could not create multicast client")
try:
    check(vscphelper.configureDatagramClient(client, config))
    check(vscphelper.connectDatagramClient(client))
    outgoing = vscp.vscpEventEx()
    outgoing.vscpclass, outgoing.vscptype = 10, 6
    check(vscphelper.sendDatagramEventEx(client, outgoing))
    incoming = vscp.vscpEventEx()
    check(vscphelper.receiveDatagramEventEx(client, incoming, 3000))
    print(incoming.vscpclass, incoming.vscptype)
finally:
    status = vscphelper.closeDatagramClient(client)
    if status != 0:
        print("Close failed (error {})".format(status), file=sys.stderr)
```

The example assumes the imports, `check`, and keys above and a separate peer
using the same group and keys. For a self-contained UDP loopback example see
[authenticated_udp.py](../examples/authenticated_udp.py). Receive timeouts
are in milliseconds; rejected datagrams are not returned. Configuration,
filtering, connection state, and queue operations return native status codes.
Disconnect and clear or drain queued events before changing security settings.

## Standalone frames

Given a valid `plain` inner frame containing its CRC:

```python
status, encrypted = vscphelper.encryptFrameV1(plain, aes_key, hmac_key, 3)
check(status)
status, decrypted = vscphelper.decryptFrameV1(encrypted, aes_key, hmac_key)
check(status)
```

Outputs are Python-owned `bytes`; on failure the output is `None`. Encryption
generates a random IV unless an explicit 16-byte IV is supplied for testing.
The standalone encrypted inner frame does not include the three-byte
version/length prefix. Decryption retains the encryption nibble. Applications
transporting their own frames must validate the prefix and expected algorithm.

## Event layout and ownership

TCP `sendEventEx`, `receiveEventEx`, `blockingReceiveEventEx`, and datagram
event-ex operations translate both the older `pyvscp` 0.3.14 structure and the
current native layout. For an older event, a received version-1 timestamp is
available exactly as the added `timestamp_ns` attribute; the legacy calendar
fields and `getNsTimestamp()` retain microsecond precision. When sending a
version-1 legacy event, set `timestamp_ns` to preserve nanoseconds, or the
calendar fields are used.

Other existing event functions still pass the `pyvscp` structures directly.
They require a `pyvscp` layout matching the native library: the published
0.3.14 layout predates the current ABI, so use the updated `pyvscp` source
or a compatible later release for those functions.

Scalar operations return a status (`0` means success); output helpers return
`(status, value)` with `None` on failure. Invalid Python types and invalid
timeouts raise exceptions. `closeSession()` releases only its own session,
not the shared library or other sessions.

## Security limits

Frame encryption does not protect text-mode commands or login, verify a
server's identity, exchange keys, or prevent replay. Use TLS for login and
identity verification and add application-level replay protection. Do not
reuse AES keys as HMAC keys, log configuration containing keys, or commit
secrets. Environment variables shown for examples can be visible to other
processes.

[filename](./bottom_copyright.md ':include')
