"""Send and receive one authenticated event over UDP loopback."""

import os
import sys

import vscp
import vscphelper


def check(status, operation):
    if status != vscp.VSCP_ERROR_SUCCESS:
        raise RuntimeError("%s failed (VSCP error %s)" % (operation, status))


def main():
    endpoint = os.environ.get("VSCP_DATAGRAM_ENDPOINT", "udp://127.0.0.1:9598")
    config = {
        "ip": endpoint,
        "encryption": 3,
        "key": os.environ["VSCP_DATAGRAM_AES_KEY"],
        "hmac-key": os.environ["VSCP_DATAGRAM_HMAC_KEY"],
    }
    client = vscphelper.newUdpClient()
    if not client:
        raise RuntimeError("Could not create UDP client")
    try:
        check(vscphelper.configureDatagramClient(client, config), "configure")
        check(vscphelper.connectDatagramClient(client), "connect")
        event = vscp.vscpEventEx()
        event.vscpclass = 10
        event.vscptype = 6
        event.sizedata = 1
        event.data[0] = 42
        check(vscphelper.sendDatagramEventEx(client, event), "send")
        received = vscp.vscpEventEx()
        check(vscphelper.receiveDatagramEventEx(client, received, 3000), "receive")
        print("Received class %d, type %d, data %s" %
              (received.vscpclass, received.vscptype,
               bytes(received.data[:received.sizedata]).hex()))
    finally:
        status = vscphelper.closeDatagramClient(client)
        if status != vscp.VSCP_ERROR_SUCCESS:
            print("Close failed (VSCP error %s)" % status, file=sys.stderr)


if __name__ == "__main__":
    main()
