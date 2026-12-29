# Official VSCP Python helper library

This is the official Python VSCP helper library for the VSCP project (https://www.vscp.org). This is a wrapper for the vscphelper lib.

Available on [PyPI](https://pypi.org/project/pyvscphelper/). See also [pyvscp](https://pypi.org/project/pyvscp/), [pyvscpclasses](https://pypi.org/project/pyvscpclasses/) and [pyvscptypes](https://pypi.org/project/pyvscptypes/).

Full documentation is [here](https://grodansparadis.github.io/pyvscphelper/#/)

Install with

```bash
pip3 install pyvscphelper
```

Upgrade with

```bash
pip3 install --upgrade pyvscphelper
```

Install the matching [VSCP helper shared library](https://github.com/grodansparadis/vscp-helper-lib)
separately. Set `VSCPHELPER_LIB` to its full path if it is not on the
library search path. The Python process and shared library must use the same
architecture. The security and datagram APIs below are unreleased in this
checkout; an older PyPI package or native library may not provide them.

## AES/HMAC and datagrams

The wrapper supports opt-in authenticated TCP binary frames and UDP/multicast
events, plus standalone version-1 frame encryption and decryption. AES-128,
AES-192, and AES-256 use separate 32-byte HMAC-SHA-256 keys. Text-mode login
and commands are not protected by frame security; use TLS for those. Neither
key exchange nor replay protection is provided.

See the [security guide](docs/security.md) for TCP, UDP, multicast,
standalone frames, return values, and `pyvscp` ABI compatibility.
A runnable UDP loopback example is in
[examples/authenticated_udp.py](examples/authenticated_udp.py). After
installing the wrapper, generate two independent keys and run:

```sh
export VSCP_DATAGRAM_AES_KEY="$(openssl rand -hex 32)"
export VSCP_DATAGRAM_HMAC_KEY="$(openssl rand -hex 32)"
python examples/authenticated_udp.py
```

Environment variables are convenient for examples but may be visible to
other processes. Use your application's secret manager in production; never
log or commit keys.

## Testing

With the required `pyvscp` module and `openssl` command installed:

```sh
VSCPHELPER_LIB=/absolute/path/to/the/shared-library \
  python -m unittest discover -s tests -p test_security.py -v
```

The integration tests use loopback sockets. Multicast tests use the Linux
`lo` interface and are skipped on other platforms. To also run the
bidirectional Python/Node datagram interoperability test, set
`VSCPHELPER_NODE_ROOT` to a built checkout of `node-vscp-helper`.
See
[release notes](RELEASE_NOTES.md) for compatibility and release status.
