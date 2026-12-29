

```clike
(rv,ex) convertJSONToEventEx( ex, text )
```

> Needs libvscphelper 16.0.0.326 or later and pyvscp 0.3.16 or later (for `timestamp_ns`).

### Parameters

#### ex
The VSCP event ex (`vscp.vscpEventEx`) that will be filled in.

#### text
A string with one event in JSON format.

### Return Value
Tuple with the return value and the event. `VSCP_ERROR_SUCCESS` is returned on
success, `VSCP_ERROR_PARSING` if the text is not a valid event.

### Description
Read a VSCP event ex from JSON, the opposite of
[convertEventExToJSON](converteventextojson.md).

The JSON object is the one [convertEventExToJSON](converteventextojson.md) writes: `head`, `obid`, `datetime`, `timestamp_ns`, `class`, `type`, `guid`, `data` and `note`. Missing values are set to zero; only `class` and `type` are needed. The older keys (`vscpHead`, `vscpClass`, `vscpType`, ...) are read too.

The time is read in the current event format: when the head has frame
version 1 (`0x0100`), the event gets the nanosecond Unix time in
`timestamp_ns`, and `year` and `month` are set to `0xFFFF` and `0xFF` to mark
it. Without `timestamp_ns` the time comes from `datetime`, to the whole second.
Events with frame version 0 get the date fields and the microsecond
`timestamp`.

### Example

```python
    ex = vscp.vscpEventEx()
    rv, ex = vhlp.convertJSONToEventEx(ex, '{"head": 352, "datetime": "2026-12-28T13:14:15.123456000Z", "timestamp_ns": 1798463655123456000, "class": 10, "type": 6, "guid": "-", "data": [137, 2, 0, 230]}')
    assert rv == vscp.VSCP_ERROR_SUCCESS
    assert ex.vscpclass == 10 and ex.vscptype == 6
    assert ex.timestamp_ns == 1798463655123456000
    assert list(ex.data[:ex.sizedata]) == [137, 2, 0, 230]
```

### See Also

[convertEventExToJSON](converteventextojson.md),
[convertJSONToEvent](convertjsontoevent.md),
[convertXMLToEventEx](convertxmltoeventex.md)



[filename](./bottom_copyright.md ':include')