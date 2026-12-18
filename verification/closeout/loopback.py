"""Minimal local WebSocket peer for the isolated NPC reconnect GameTest."""

import base64
from contextlib import contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading


class NpcPeer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != '/ws' or self.headers.get('Upgrade', '').lower() != 'websocket':
            self.send_error(400)
            return
        key = self.headers['Sec-WebSocket-Key'] + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11'
        accept = base64.b64encode(hashlib.sha1(key.encode('ascii')).digest()).decode('ascii')
        self.protocol_version = 'HTTP/1.1'
        self.send_response(101)
        self.send_header('Upgrade', 'websocket')
        self.send_header('Connection', 'Upgrade')
        self.send_header('Sec-WebSocket-Accept', accept)
        self.end_headers()
        self.close_connection = True
        self.connection.settimeout(120)
        try:
            # Only acknowledge a single masked, unfragmented hello. Never log or forward game data.
            header = self.rfile.read(2)
            if len(header) != 2 or header[0] != 0x81 or not header[1] & 128:
                return
            size = header[1] & 127
            if size == 127:
                return
            if size == 126:
                size = int.from_bytes(self.rfile.read(2), 'big')
            mask = self.rfile.read(4)
            if len(mask) != 4:
                return
            data = bytes(value ^ mask[i % 4] for i, value in enumerate(self.rfile.read(size)))
            if json.loads(data).get('type') != 'hello':
                return
            ack = b'{"type":"hello_ok"}'
            self.wfile.write(bytes((0x81, len(ack))) + ack)
            while self.rfile.read1(4096):
                pass
        except (ConnectionError, TimeoutError, ValueError):
            return


@contextmanager
def npc_peer():
    with ThreadingHTTPServer(('127.0.0.1', 0), NpcPeer) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()
