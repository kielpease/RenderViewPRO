import struct
from io import BytesIO


def exr_parts(path):
    """Read channel names and part labels from the OpenEXR headers."""
    def name(stream):
        result = bytearray()
        while (byte := stream.read(1)) != b"\0":
            if not byte:
                raise ValueError("Unexpected end of EXR header")
            result.extend(byte)
        return result.decode()

    with path.open("rb") as stream:
        assert stream.read(4) == b"\x76\x2f\x31\x01"
        version_and_flags, = struct.unpack("<I", stream.read(4))
        multipart = bool(version_and_flags & 0x1000)
        parts = []
        while attribute := name(stream):
            fields = {}
            while attribute:
                kind = name(stream)
                size, = struct.unpack("<I", stream.read(4))
                fields[attribute] = (kind, stream.read(size))
                attribute = name(stream)
            kind, data = fields["channels"]
            assert kind == "chlist"
            channels = BytesIO(data)
            names = []
            while channel := name(channels):
                pixel_type, = struct.unpack("<I", channels.read(4))
                channels.read(12)  # Linear flag and sampling.
                names.append((channel, pixel_type))
            parts.append((fields.get("name", ("string", b""))[1].decode(), names))
            if not multipart:
                break
        return parts
