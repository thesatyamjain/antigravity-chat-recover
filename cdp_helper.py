import socket, json, base64, os, struct

def get_page_target():
    dt_path = r'C:\Users\hp\AppData\Roaming\Antigravity\DevToolsActivePort'
    lines = open(dt_path, 'r', encoding='utf-8').read().splitlines()
    port = int(lines[0].strip())
    browser_path = lines[1].strip()

    s = socket.socket()
    s.connect(('127.0.0.1', port))
    key = base64.b64encode(os.urandom(16)).decode('utf-8')
    req = f'GET {browser_path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n'
    s.sendall(req.encode('utf-8'))
    s.recv(4096)

    # get targets
    msg = json.dumps({'id': 1, 'method': 'Target.getTargets'}).encode('utf-8')
    frame = bytearray([0x81, 0x80 | len(msg)])
    mask = os.urandom(4)
    frame.extend(mask)
    frame.extend(bytearray(b ^ mask[i % 4] for i, b in enumerate(msg)))
    s.sendall(frame)

    buf = bytearray()
    while True:
        chunk = s.recv(4096)
        if not chunk: break
        buf.extend(chunk)
        if len(buf) > 2:
            plen = buf[1] & 0x7f
            offset = 2
            if plen == 126 and len(buf) >= 4:
                plen = struct.unpack('!H', buf[2:4])[0]
                offset = 4
            if len(buf) >= offset + plen:
                raw = buf[offset:offset+plen].decode('utf-8', errors='ignore')
                targets = json.loads(raw)['result']['targetInfos']
                pages = [t for t in targets if t.get('type') == 'page']
                s.close()
                if not pages:
                    raise RuntimeError("No page target found")
                return port, pages[0]['targetId'], pages[0].get('url', '')
    s.close()
    raise RuntimeError("Failed to read targets")

class AntigravityCDP:
    def __init__(self):
        self.port, self.page_id, self.url = get_page_target()
        self.sock = socket.socket()
        self.sock.connect(('127.0.0.1', self.port))
        key = base64.b64encode(os.urandom(16)).decode('utf-8')
        req = f'GET /devtools/page/{self.page_id} HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n'
        self.sock.sendall(req.encode('utf-8'))
        handshake = self.sock.recv(4096).decode('utf-8', errors='ignore')
        if '101' not in handshake:
            raise RuntimeError(f"WS Handshake failed: {handshake}")
        self.msg_id = 100

    def _send(self, data_bytes):
        length = len(data_bytes)
        frame = bytearray([0x81])
        if length <= 125:
            frame.append(0x80 | length)
        elif length <= 65535:
            frame.append(0x80 | 126)
            frame.extend(struct.pack('!H', length))
        else:
            frame.append(0x80 | 127)
            frame.extend(struct.pack('!Q', length))
        mask = os.urandom(4)
        frame.extend(mask)
        frame.extend(bytearray(b ^ mask[i % 4] for i, b in enumerate(data_bytes)))
        self.sock.sendall(frame)

    def _recv(self):
        buf = bytearray()
        while True:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("Socket closed")
            buf.extend(chunk)
            if len(buf) >= 2:
                plen = buf[1] & 0x7f
                offset = 2
                if plen == 126:
                    if len(buf) < 4: continue
                    plen = struct.unpack('!H', buf[2:4])[0]
                    offset = 4
                elif plen == 127:
                    if len(buf) < 10: continue
                    plen = struct.unpack('!Q', buf[2:10])[0]
                    offset = 10
                if len(buf) >= offset + plen:
                    return json.loads(buf[offset:offset+plen].decode('utf-8', errors='ignore'))

    def evaluate(self, expression, await_promise=False):
        self.msg_id += 1
        req = {
            'id': self.msg_id,
            'method': 'Runtime.evaluate',
            'params': {
                'expression': expression,
                'returnByValue': True,
                'awaitPromise': await_promise
            }
        }
        self._send(json.dumps(req).encode('utf-8'))
        while True:
            resp = self._recv()
            if resp.get('id') == self.msg_id:
                if 'error' in resp:
                    raise RuntimeError(resp['error'])
                res = resp.get('result', {})
                if 'exceptionDetails' in res:
                    raise RuntimeError(res['exceptionDetails'])
                return res.get('result', {}).get('value')

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass

if __name__ == '__main__':
    cdp = AntigravityCDP()
    print('Connected to Antigravity page:', cdp.url)
    val = cdp.evaluate('window.location.href')
    print('Eval result:', val)
    cdp.close()
