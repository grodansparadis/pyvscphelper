

```clike
(rv,e) convertXMLToEvent( e, text )
```

> Needs libvscphelper 16.0.0.326 or later and pyvscp 0.3.16 or later (for `timestamp_ns`).

### Parameters

#### e
The VSCP event (`vscp.vscpEvent`) that will be filled in.

#### text
A string with one event in XML format.

### Return Value
Tuple with the return value and the event. `VSCP_ERROR_SUCCESS` is returned on
success, `VSCP_ERROR_PARSING` if the text is not a valid event.

### Description
Read a VSCP event from XML, the opposite of
[convertEventToXML](converteventtoxml.md).

The XML element is the one [convertEventToXML](converteventtoxml.md) writes: an `event` element with the attributes `head`, `obid`, `datetime`, `timestamp`, `class`, `type`, `guid` and `data`.

The time is read in the current event format: when the head has frame
version 1 (`0x0100`), the event gets the nanosecond Unix time in
`timestamp_ns`, and `year` and `month` are set to `0xFFFF` and `0xFF` to mark
it. Without the `timestamp` attribute the time comes from `datetime`, to the whole second.
Events with frame version 0 get the date fields and the microsecond
`timestamp`.

The helper library allocates `e.pdata` for the data. Release it with `deleteVSCPevent(byref(e))` when you are done with the event.

### Example

```python
    from ctypes import byref
    e = vscp.vscpEvent()
    rv, e = vhlp.convertXMLToEvent(e, '<event head="352" datetime="2026-12-28T13:14:15.123456000Z" timestamp="1798463655123456000" class="10" type="6" guid="-" data="0x89,0x02,0x00,0xE6" />')
    assert rv == vscp.VSCP_ERROR_SUCCESS
    assert e.vscpclass == 10 and e.vscptype == 6
    assert e.timestamp_ns == 1798463655123456000
    assert [e.pdata[i] for i in range(e.sizedata)] == [137, 2, 0, 230]
    vhlp.deleteVSCPevent(byref(e))
```

### See Also

[convertEventToXML](converteventtoxml.md),
[convertXMLToEventEx](convertxmltoeventex.md),
[convertJSONToEvent](convertjsontoevent.md)



[filename](./bottom_copyright.md ':include')