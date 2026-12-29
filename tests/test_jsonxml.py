# FILE: test_jsonxml.py
#
# Tests for reading events from JSON and XML: convertJSONToEvent(Ex) and
# convertXMLToEvent(Ex) (needs libvscphelper 16.0.0.326 or later).
#
# Run with pytest from the tests folder. VSCPHELPER_LIB can point to the
# helper library.

import os
import sys
from ctypes import byref

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, '..', '..', 'pyvscp'))
import vscp

sys.path.append(os.path.join(HERE, '..'))
import vscphelper as vhlp

import pytest

if not hasattr(vhlp.lib, 'vscphlp_convertJSONToEventEx'):
    pytest.skip('The loaded helper library cannot read JSON and XML (needs 16.0.0.326 or later)',
                allow_module_level=True)

if not hasattr(vscp.vscpEventEx, 'timestamp_ns'):
    pytest.skip('pyvscp without timestamp_ns (needs pyvscp 0.3.16 or later)',
                allow_module_level=True)

PARSING = getattr(vscp, 'VSCP_ERROR_PARSING', 62)
FRAME_VERSION_UNIX_NS = 0x0100
NS = 1798463655123456000            # 2026-12-28T13:14:15.123456Z
DATETIME = '2026-12-28T13:14:15.123456000Z'
GUID = list(range(0xF0, 0x100))
DATA = [0x89, 0x02, 0x00, 0xE6]


def make_eventex():
    ex = vscp.vscpEventEx()
    ex.head = FRAME_VERSION_UNIX_NS | vscp.VSCP_PRIORITY_NORMAL
    ex.obid = 77
    ex.year = 0xFFFF
    ex.month = 0xFF
    ex.timestamp_ns = NS
    ex.vscpclass = 10
    ex.vscptype = 6
    for i, b in enumerate(GUID):
        ex.guid[i] = b
    ex.sizedata = len(DATA)
    for i, b in enumerate(DATA):
        ex.data[i] = b
    return ex


def check(ev, data):
    assert ev.head & 0x0300 == FRAME_VERSION_UNIX_NS
    assert ev.timestamp_ns == NS
    assert ev.obid == 77
    assert ev.vscpclass == 10
    assert ev.vscptype == 6
    assert list(ev.guid) == GUID
    assert ev.sizedata == len(DATA)
    assert data == DATA


@pytest.mark.parametrize('fmt', ['JSON', 'XML'])
def test_eventex_round_trip(fmt):
    to_text = getattr(vhlp, 'convertEventExTo' + fmt)
    from_text = getattr(vhlp, 'convert' + fmt + 'ToEventEx')
    rv, text = to_text(make_eventex())
    assert rv == vscp.VSCP_ERROR_SUCCESS
    assert DATETIME in text
    rv, ex = from_text(vscp.vscpEventEx(), text)
    assert rv == vscp.VSCP_ERROR_SUCCESS, text
    check(ex, list(ex.data[:ex.sizedata]))
    rv, again = to_text(ex)
    assert again == text


@pytest.mark.parametrize('fmt', ['JSON', 'XML'])
def test_event_round_trip(fmt):
    rv, text = getattr(vhlp, 'convertEventExTo' + fmt)(make_eventex())
    assert rv == vscp.VSCP_ERROR_SUCCESS
    e = vscp.vscpEvent()
    rv, e = getattr(vhlp, 'convert' + fmt + 'ToEvent')(e, text)
    assert rv == vscp.VSCP_ERROR_SUCCESS, text
    check(e, [e.pdata[i] for i in range(e.sizedata)])
    rv, again = getattr(vhlp, 'convertEventTo' + fmt)(e)
    assert rv == vscp.VSCP_ERROR_SUCCESS
    assert again == text
    vhlp.deleteVSCPevent(byref(e))


@pytest.mark.parametrize('fmt', ['JSON', 'XML'])
def test_not_an_event(fmt):
    rv, _ = getattr(vhlp, 'convert' + fmt + 'ToEventEx')(vscp.vscpEventEx(), 'not an event')
    assert rv == PARSING


def test_max_data_json_and_xml():
    ex = make_eventex()
    ex.sizedata = vscp.VSCP_LEVEL2_MAXDATA
    for i in range(ex.sizedata):
        ex.data[i] = 0xFF
    for fmt in ('JSON', 'XML'):
        rv, text = getattr(vhlp, 'convertEventExTo' + fmt)(ex)
        assert rv == vscp.VSCP_ERROR_SUCCESS, fmt
        rv, back = getattr(vhlp, 'convert' + fmt + 'ToEventEx')(vscp.vscpEventEx(), text)
        assert rv == vscp.VSCP_ERROR_SUCCESS, fmt
        assert back.sizedata == vscp.VSCP_LEVEL2_MAXDATA
    # The other writers have room for 512 data bytes too
    for name in ('convertEventExToHTML', 'convertEventExToString'):
        rv, text = getattr(vhlp, name)(ex)
        assert rv == vscp.VSCP_ERROR_SUCCESS, name
        assert text.count('255') + text.count('0xFF') >= vscp.VSCP_LEVEL2_MAXDATA, name
