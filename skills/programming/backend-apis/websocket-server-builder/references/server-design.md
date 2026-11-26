# Server Design

## Authentication

- Browsers can't set custom headers on WebSocket connections. Options: (1) short-lived single-use ticket from an
  authenticated HTTP endpoint passed as a query parameter (`wss://rt.example.com/ws?ticket=...`, valid ~30 s), (2) cookie
  auth on same-site deployments plus an Origin check, (3) token as the first message with a short deadline before close.
- Check `Origin` against an allow-list on the upgrade request (prevents cross-site WebSocket hijacking with cookies).
- Re-check authorization when subscribing to topics; expire sessions when tokens expire (send a reauth request).

## Envelope

```json
{"v": 1, "type": "message.created", "id": "evt_01JD...", "topic": "room:42", "ts": 1767225600123, "data": { ... }}
{"v": 1, "type": "ack", "id": "evt_01JD..."}
```
- `id` for deduplication and resume; client acks only for messages that need guaranteed delivery.
- Commands from clients carry a client-generated `id`; server replies with `{"type":"result","re":id}`.
- Unknown `type`s are ignored by clients (forward compatibility).

## Heartbeats

Server pings every 20-30 s (protocol-level ping frames); a connection with no pong for 2 intervals is closed. Set load
balancer/proxy idle timeouts above the ping interval (AWS ALB default idle timeout is 60 s; nginx
`proxy_read_timeout` default 60 s).

## Backpressure

- Track `bufferedAmount` (browser) / write buffer (server). Each connection gets a bounded queue (e.g. 1 MB or 1,000
  messages).
- When full: drop low-priority messages (presence, typing), coalesce state updates (send latest only), or close with code
  1013/4xxx and let the client reconnect and resync.
- Never let one slow consumer block a broadcast loop: write asynchronously per connection.

## Limits

Max message size (e.g. 64 KB, `maxPayload` in ws), messages per second per connection (token bucket), subscriptions per
connection, connections per user/IP.

## Node.js (ws)

```js
const wss = new WebSocketServer({ noServer: true, maxPayload: 64 * 1024 });
server.on("upgrade", async (req, socket, head) => {
  if (!ALLOWED_ORIGINS.has(req.headers.origin)) return socket.destroy();
  const user = await redeemTicket(new URL(req.url, "http://x").searchParams.get("ticket"));
  if (!user) return socket.destroy();
  wss.handleUpgrade(req, socket, head, (ws) => { ws.user = user; ws.isAlive = true; wss.emit("connection", ws); });
});
wss.on("connection", (ws) => {
  ws.on("pong", () => (ws.isAlive = true));
  ws.on("message", (raw) => handle(ws, raw));
});
setInterval(() => wss.clients.forEach((ws) => { if (!ws.isAlive) return ws.terminate(); ws.isAlive = false; ws.ping(); }), 25_000);
function send(ws, msg) { if (ws.bufferedAmount > 1_000_000) return ws.close(4008, "slow consumer"); ws.send(JSON.stringify(msg)); }
```
uWebSockets.js handles millions of connections per process with built-in pub/sub and backpressure (`getBufferedAmount`).

## Go

`github.com/coder/websocket` (formerly nhooyr) or gorilla/websocket: one reader goroutine and one writer goroutine per
connection with a buffered channel as the send queue; select with `default` to detect a full queue; `SetReadDeadline`
refreshed on pong.

## Python

`websockets` (asyncio) or FastAPI/Starlette WebSockets with uvicorn; per-connection `asyncio.Queue(maxsize=...)` and a
writer task; for very high connection counts prefer Go/Rust/Elixir/uWS.

## Elixir / Phoenix

Phoenix Channels: lightweight processes per connection, built-in PubSub across nodes, presence; millions of
connections per cluster are well documented.
