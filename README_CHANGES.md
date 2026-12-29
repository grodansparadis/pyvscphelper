# Changes in pyvscphelper

Every change that goes into a release is listed here, newest release first.
Add each change under **Unreleased** when it is made. When a release is
tagged, rename **Unreleased** to the version and date, and start a new
**Unreleased** section above it.

## Unreleased

## v0.1.0 - 2026-12-29

- Packaging: the only dependency is `pyvscp>=0.3.16` (`vscphelper.py` imports nothing else). `crypto` and `pythoncrc` were not used; `pyvscpclasses` and `pyvscptypes` are only needed by the tests (`pip install pyvscphelper[test]`). Removed the template leftovers (`sample/`, `data/`, the `sample` command); classifiers Python 3.10 to 3.13, `python_requires >=3.8`, links to the docs, source and changes. The wheel is Python 3 only (it was marked universal, py2.py3)
- `convertJSONToEvent()`, `convertJSONToEventEx()`, `convertXMLToEvent()` and `convertXMLToEventEx()`: read an event from the JSON or XML that `convertEvent(Ex)ToJSON/XML()` write. Needs libvscphelper 16.0.0.326 or later and pyvscp 0.3.16 or later; tests in tests/test_jsonxml.py, docs for each
- The JSON, XML, HTML and string writers (and `writeVscpDataToString()`, `writeVscpDataWithSizeToString()`) had a 2048-byte buffer and failed with `VSCP_ERROR_BUFFER_TO_SMALL` for events with more than about 400 data bytes; the buffer is now 8192 bytes
- Measurement unit conversion: `convertMeasurementUnit()`, `getMeasurementUnitInfo()`, `convertMeasurement()`/`convertMeasurementEx()` (unit table in the helper library) and `loadUnitExpressions()`/`loadUnitExpressionsFromString()`, `convertMeasurementUnitExpr()`, `evalUnitExpression()` (expressions loaded at runtime). Needs libvscphelper 16.0.0.292 or later; tests in tests/test_units.py. Documentation in docs/measurementunits.md
- The v16 helper library (libvscphelper16) is loaded first, then the older names
- Add scripts/download-artifacts.sh to download and verify the newest CI build artifacts
- Added missing functions (6684a68)
- Add GitHub Actions workflow for Python package publishing (69ea3d0)
- More formatting (145eeeb)
- Formatted (195522d)
- Added upgrade info (da31e9a)
- Added some info about docs (33ea0e5)

## v0.0.12 - 2020-11-25

- Added docs for added methods (f7f97c0)
- Added event conversion metods (774ee2f)
