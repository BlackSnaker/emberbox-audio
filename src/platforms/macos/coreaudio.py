"""Read the default CoreAudio device, independently of decoder metadata."""
import ctypes as c
from functools import lru_cache


class Address(c.Structure):
    _fields_ = [('selector', c.c_uint32), ('scope', c.c_uint32), ('element', c.c_uint32)]


def code(value):
    return int.from_bytes(value.encode('ascii'), 'big')


@lru_cache(maxsize=1)
def libraries():
    hal = c.CDLL('/System/Library/Frameworks/CoreAudio.framework/CoreAudio')
    cf = c.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
    hal.AudioObjectGetPropertyData.argtypes = [
        c.c_uint32, c.POINTER(Address), c.c_uint32, c.c_void_p, c.POINTER(c.c_uint32), c.c_void_p]
    cf.CFStringGetCString.argtypes = [c.c_void_p, c.c_char_p, c.c_long, c.c_uint32]
    cf.CFStringGetCString.restype = c.c_bool
    cf.CFRelease.argtypes = [c.c_void_p]
    cf.CFRelease.restype = None
    return hal, cf


def read(device, selector, result):
    hal, _ = libraries()
    address = Address(code(selector), code('glob'), 0)
    size = c.c_uint32(c.sizeof(result))
    status = hal.AudioObjectGetPropertyData(device, c.byref(address), 0, None,
                                            c.byref(size), c.byref(result))
    if status or size.value != c.sizeof(result):
        raise OSError(status, selector)
    return result.value


def output():
    device = read(1, 'dOut', c.c_uint32())
    rate = read(device, 'nsrt', c.c_double())
    _, cf = libraries()
    name = read(device, 'lnam', c.c_void_p())
    buffer = c.create_string_buffer(1024)
    if name:
        try:
            cf.CFStringGetCString(name, buffer, len(buffer), 0x08000100)
        finally:
            cf.CFRelease(name)
    return buffer.value.decode('utf-8', 'replace'), round(rate)
