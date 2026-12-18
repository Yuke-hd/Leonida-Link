"""Receive Hyperion FlatBuffer frames sent by PicCap."""

from socketserver import BaseRequestHandler, ThreadingTCPServer
import struct
import time

import cv2
import flatbuffers
from flatbuffers.table import Table
from flatbuffers.number_types import Int32Flags, Uint8Flags
import numpy as np

def value(table, field, kind, default=0):
    offset = table.Offset(4 + field * 2)
    return table.Get(kind, table.Pos + offset) if offset else default

def child(table, field):
    offset = table.Offset(4 + field * 2)
    if not offset:
        raise ValueError('Missing FlatBuffer value')
    return Table(table.Bytes, table.Indirect(table.Pos + offset))

def vector(table, field):
    offset = table.Offset(4 + field * 2)
    size = table.VectorLen(offset)
    start = table.Vector(offset)
    return np.frombuffer(table.Bytes, np.uint8, count=size, offset=start)

def root(packet):
    return Table(packet, struct.unpack_from('<I', packet)[0])

def acknowledgement(priority=None):
    builder = flatbuffers.Builder(32)
    builder.StartObject(3)
    if priority is not None:
        builder.PrependInt32Slot(2, priority, -1)
    builder.Finish(builder.EndObject())
    packet = builder.Output()
    return struct.pack('>I', len(packet)) + packet

def unpack_image(image):
    pixels = child(image, 1)
    if value(image, 0, Uint8Flags) == 1:
        w, h = (value(pixels, field, Int32Flags) for field in (1, 2))
        if not (0 < w <= 3840 and 0 < h <= 2160):
            raise ValueError('Invalid RGB dimensions')
        return cv2.cvtColor(vector(pixels, 0).reshape(h, w, 3), cv2.COLOR_RGB2BGR)
    if value(image, 0, Uint8Flags) == 2:
        w, h, stride_y, stride_uv = (value(pixels, field, Int32Flags) for field in range(2, 6))
        if not (0 < w <= 3840 and 0 < h <= 2160 and w % 2 == 0 and h % 2 == 0):
            raise ValueError('Invalid NV12 dimensions')
        y = vector(pixels, 0).reshape(h, stride_y or w)[:, :w]
        uv = vector(pixels, 1).reshape(h // 2, stride_uv or w)[:, :w]
        return cv2.cvtColor(np.concatenate((y, uv)), cv2.COLOR_YUV2BGR_NV12)
    raise ValueError('Unknown PicCap image format')

class CaptureServer(ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, port, tv, frame):
        self.tv = tv
        self.frame = frame
        super().__init__((address, port), CaptureConnection)

    def verify_request(self, request, client_address):
        return client_address[0] == self.tv


class CaptureConnection(BaseRequestHandler):
    def handle(self):
        sock = self.request
        sock.settimeout(15)
        next_frame = 0
        registered = False
        try:
            with sock.makefile("rb") as reader:
                while head := reader.read(4):
                    if len(head) != 4:
                        return
                    size = struct.unpack(">I", head)[0]
                    if not 4 <= size <= 28 * 1024 * 1024:
                        return
                    packet = reader.read(size)
                    if len(packet) != size:
                        return
                    request = root(packet)
                    command = value(request, 0, Uint8Flags)
                    if command == 4:
                        priority = value(child(request, 1), 1, Int32Flags)
                        sock.sendall(acknowledgement(priority))
                        registered = True
                    elif registered:
                        sock.sendall(acknowledgement())
                        if command == 2 and time.monotonic() >= next_frame:
                            frame = unpack_image(child(request, 1))
                            next_frame = time.monotonic() + 0.8
                            self.server.frame(frame)
        except (OSError, ValueError, struct.error, cv2.error):
            # The sender reconnects after changing capture settings or inputs.
            return
