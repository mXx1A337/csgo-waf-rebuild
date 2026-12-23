#!/usr/bin/env python3
"""Minimal Source master server for CS:GO 2019 cross-play (our own backend).

The engine (engine/masterserver.cpp) already speaks the Source master protocol:
  - game servers send a challenge request, get a challenge, then send a heartbeat
  - clients query the master to list active servers
Point the engine at this server via CSGO_MASTER_SERVER="ip:port" when running
tools/merge_and_patch.py (it rewrites g_MasterServers in masterserver.cpp).

This is a STARTING POINT. The exact byte layout must be matched against
engine/masterserver.cpp (bf_read/bf_write order: WriteLong(challenge), gametag,
etc.). Capture traffic from a real master or step through the engine code to
finalize the packet codec — see CROSSPLAY.md "档位 1".

Run:  python3 backend/master_server.py [--port 27010]
"""
import argparse, socket, struct, time, sys

HEARTBEAT_TIMEOUT = 60  # seconds before a server is considered dead

class Master:
    def __init__(self, port):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("0.0.0.0", port))
        self.servers = {}     # (ip, port) -> dict(last, raw, tag)
        self.challenges = {}  # addr -> (challenge, time)
        self.port = port

    def _challenge(self, addr):
        ch = int(time.time()) & 0x7fffffff
        self.challenges[addr] = (ch, time.time())
        # Engine reads: msg.ReadLong() twice (challenge + challenge2).
        # Respond with a W-packet carrying the challenge.
        return struct.pack("<BI", ord("W"), ch)

    def handle(self, data, addr):
        now = time.time()
        if not data:
            return None
        hdr = data[:1]
        if hdr in (b"W", b"w"):
            # challenge request from a game server
            return self._challenge(addr)
        if hdr in (b"Z", b"z"):
            # heartbeat: engine sends challenge echo + server info.
            # Record the server; refine parsing against masterserver.cpp.
            self.servers[addr] = {"last": now, "raw": data[1:]}
            return None
        if hdr in (b"1", b"q"):
            # server list query from a client
            alive = [a for a, v in self.servers.items() if now - v["last"] < HEARTBEAT_TIMEOUT]
            out = bytearray()
            for ip, port in alive:
                out += f"{ip}:{port}\n".encode()
            out += b"0.0.0.0:0\n"  # end marker (verify against protocol)
            return bytes(out)
        # Unknown packet: log first bytes for codec work.
        print(f"[master] unknown from {addr}: {data[:16]!r}", file=sys.stderr)
        return None

    def run(self):
        print(f"[master] listening UDP 0.0.0.0:{self.port}", flush=True)
        while True:
            data, addr = self.sock.recvfrom(4096)
            reply = self.handle(data, addr)
            if reply:
                self.sock.sendto(reply, addr)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=27010)
    args = ap.parse_args()
    Master(args.port).run()
