# Unreleased

* Added opt-in AES-128/192/256-CBC and HMAC-SHA-256 for TCP binary sessions,
  standalone version-1 frames, and UDP/multicast clients. Added a runnable
  UDP example and authenticated transport integration tests.
* Added binary negotiation, frame send/receive, datagram configuration,
  lifecycle, event, filter, and queue helpers. Output operations return
  `(status, value)` with `None` on failure and copy library-owned frames.
* TCP and datagram event-ex operations translate the old `pyvscp` 0.3.14
  layout and the current native layout. Other event functions still require
  a `pyvscp` event layout matching the native library.
* `closeSession` now releases only its session; it no longer unloads the
  shared library and invalidates other active sessions.

These changes require a matching native helper library and have not yet been
published as a Python package. TLS setters remain available through the C
API, not Python convenience functions. Frame security is opt-in, does not
protect text login, and provides neither key exchange nor replay protection.
