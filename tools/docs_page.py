# executed by build.py (shares its helpers): builds docs.html
def _code(s):
    return "<pre><code>" + html.escape(s.strip("\n")) + "</code></pre>"

def docs():
    toc = [("install", "Get it"), ("concepts", "Concepts"), ("rust", "Rust"), ("c", "C and C++"), ("python", "Python"), ("go", "Go"), ("node", "Node.js"),
           ("recipes", "Recipes"), ("errors", "Errors"), ("threads", "Threads"), ("reference", "Reference")]
    tochtml = '<nav class="toc" aria-label="On this page"><strong>ON THIS PAGE</strong>' + "".join(f'<a href="#{i}">{t}</a>' for i, t in toc) + "</nav>"
    body = f"""
<div class="docs-layout">
{tochtml}
<div class="docs-body">
<section class="prose"><div class="prose-inner">

<div class="callout warn"><strong>Alpha.1</strong><p>FerroTLS 0.1.0-alpha.1 is experimental and has no independent audit. The snippets on this page are taken from code that runs in the project's tests, except where a line says otherwise.</p></div>

<h2 id="install">Get it</h2>
<p>Alpha.1 is distributed as source (the <code>.crate</code> files and the repository). Build the library once and use either the Rust crate or the shared library with the C ABI.</p>
{_code("git clone " + GH + """
cd FerroTLS
cargo build --release          # target/release/libferrotls.so (and the static library)
cargo test --release           # 768 tests""")}
<p>In a Rust project, depend on it by path or, once it is published on crates.io, by exact version: <code>ferrotls = "=0.1.0-alpha.1"</code>. The language bindings load the shared library: set <code>FERROTLS_LIB</code> to its path, or leave it in <code>target/release</code>.</p>

<h2 id="concepts">Concepts</h2>
<ul>
<li><b>Sans-IO.</b> The core never touches a socket. A <b>session</b> takes bytes you received (<code>feed</code>), does its work (<code>advance</code>), hands you bytes to send (<code>take_output</code>), and gives you decrypted data (<code>read</code>). That is why one engine serves TCP, UDP, QUIC and tests.</li>
<li><b>Config and session.</b> A <b>config</b> (trust roots, certificate, ALPN, tickets ...) is built once and shared. A <b>session</b> is one connection made from a config.</li>
<li><b>Trust.</b> Clients need trust roots: <code>Roots</code> from your own PEM, or the system bundle on Linux. There is no switch to skip verification.</li>
<li><b>Name.</b> The client passes the server name it expects; the certificate is checked against it, and it is sent as SNI.</li>
<li><b>Convenience layers.</b> On top of the sans-IO calls every maintained binding now has a socket-style layer so you rarely write the loop yourself: Rust <code>SecureStream</code>, Python <code>ferrotls.ClientContext</code>, Go <code>ferrotls.Dial</code>, Node.js <code>net.connect</code>.</li>
</ul>

<h2 id="rust">Rust</h2>
<h3>Blocking client</h3>
{_code('''use ferrotls::api::{ClientConfig, ClientSession, PeerName, SecureStream, TrustRoots};
use std::{io::{Read, Write}, net::TcpStream, sync::Arc};

let roots = TrustRoots::from_system()?;                       // Linux bundle files
let cfg = Arc::new(ClientConfig::new(&roots)?.with_alpn(&[b"http/1.1"])?);
let name = PeerName::try_from("example.org")?;
let tcp = TcpStream::connect(("example.org", 443))?;
let mut tls = SecureStream::new(ClientSession::new(cfg, name)?, tcp);
write!(tls, "GET / HTTP/1.1\\r\\nHost: example.org\\r\\nConnection: close\\r\\n\\r\\n")?;
let mut body = Vec::new();
tls.read_to_end(&mut body)?;''')}
<h3>Blocking server</h3>
{_code('''use ferrotls::api::{pem_load, ServerConfig, ServerSession};
let cfg = Arc::new(ServerConfig::new(pem_load::certs(&cert_pem)?, pem_load::private_key(&key_pem)?.unwrap())?);
let (tcp, _) = listener.accept()?;
let mut tls = ServerSession::accept(cfg, tcp)?;               // runs the whole handshake, returns Read + Write''')}
<p>Async code uses <code>ferrotls::aio</code> (poll-based, no runtime dependency). Complete programs: <code>examples/tls_client.rs</code>, <code>examples/sni_server.rs</code>.</p>

<h2 id="c">C and C++</h2>
<p>The C ABI is sans-IO and returns a status code from every call (negative = error, <code>ferrotls_last_error_message</code> has the text). This compiles against <code>include/ferrotls.h</code>:</p>
{_code(open('/tmp/csnip/a.c').read().split('/* Sans-IO client')[1].join(['/* Sans-IO client','']) if False else open('/tmp/csnip/a.c').read().split('#include "ferrotls.h"\n')[1])}
<p>C++ users can include the header-only <code>include/ferrotls.hpp</code>, which wraps the same functions in RAII classes (<code>ServerConfig</code>, <code>Session</code>, <code>CertificateAuthority</code> ...).</p>

<h2 id="python">Python</h2>
{_code('''import ferrotls

ctx = ferrotls.ClientContext(ca_file="ca.pem", alpn=("http/1.1",))   # no ca_*: system roots
with ctx.connect("example.org", 443, timeout=10) as s:
    s.sendall(b"GET / HTTP/1.1\\r\\nHost: example.org\\r\\nConnection: close\\r\\n\\r\\n")
    print(s.version(), s.selected_alpn_protocol(), s.recv(4096)[:60])

# one call:
r = ferrotls.get("https://example.org/", context=ctx)
print(r.status, len(r.body))''')}
<p>A server, an asyncio client and a threaded HTTPS server (all from <code>bindings/python/tests/test_net.py</code>):</p>
{_code('''ca = ferrotls.CertificateAuthority("dev CA", 30)
cert, key = ca.issue_leaf(["localhost"])
sctx = ferrotls.ServerContext(cert, key, alpn=("http/1.1",), session_tickets=True)

with sctx.listen("127.0.0.1", 8443) as lst:            # handshake happens on first read/write
    lst.start(lambda conn, addr: conn.sendall(b"hi " + conn.recv(100)))

# asyncio
srv = await ferrotls.start_server(handler, sctx)         # async handler(stream)
s = await ferrotls.open_connection("localhost", port, ferrotls.ClientContext(ca_pem=ca.cert_pem()))
await s.sendall(b"abc\\n"); print(await s.readline())

# http.server over FerroTLS
httpd = ferrotls.HTTPSServer(("127.0.0.1", 8443), MyHandler, sctx); httpd.serve_forever()''')}
<p><code>TLSSocket</code> has <code>recv, send, sendall, makefile, settimeout, close, version(), selected_alpn_protocol(), session_reused, server_name</code>. A connection cut without close_notify raises an error; it is never reported as a clean end of stream.</p>

<h2 id="go">Go</h2>
{_code('''roots, _ := ferrotls.NewRoots()
roots.AddPEM(caPEM)                                  // or ferrotls.SystemRoots()
cfg, _ := ferrotls.NewClientConfig(roots)

conn, err := ferrotls.Dial("tcp", "example.org:443", cfg)      // a net.Conn
client := ferrotls.NewHTTPClient(cfg)                           // *http.Client, HTTP/1.1
resp, err := client.Get("https://example.org/")

// server
sc, _ := ferrotls.NewServerConfig(certPEM, keyPEM)
l, _ := ferrotls.Listen("tcp", "127.0.0.1:8443", sc)           // a net.Listener
http.Serve(l, handler)''')}
<p><code>NetConn</code> implements <code>net.Conn</code> (deadlines included), allows one reader and one writer goroutine at once, and is race-detector clean in the binding's tests. <code>Dial</code> uses the host in the address as the name to verify; use <code>Dialer{{ServerName: ...}}</code> to override.</p>

<h2 id="node">Node.js</h2>
{_code('''const tls = require("./net");            // bindings/node/net.js; the sans-IO layer is ./ferrotls

const s = await tls.connectAsync({ host: "example.org", port: 443, ca: pem, alpn: ["http/1.1"] });
s.end("GET / HTTP/1.0\\r\\n\\r\\n"); s.on("data", (d) => process.stdout.write(d));

const r = await tls.get("https://example.org/", { ca: pem });  // { status, headers, body }

const srv = tls.createServer({ cert, key, alpn: ["http/1.1"] }, (sock) => sock.pipe(sock));
const web = tls.createHttpsServer({ cert, key }, (req, res) => res.end("hello"));''')}
<p><code>TLSSocket</code> is a <code>stream.Duplex</code>: pipe, backpressure and <code>http.Agent</code> work. <code>sniCallback(name, alpn)</code> picks a certificate per name; <code>sessionTickets: true</code> enables resumption.</p>

<h2 id="recipes">Recipes</h2>
<h3>A local certificate authority, and a certificate per name</h3>
<p>Create an authority (optionally limited to the names it may vouch for), issue short-lived server certificates, and choose one per connection from the SNI name. Walk-through with an OpenSSL check: <a href="{GH}/blob/main/docs/SNI-SERVER.md">docs/SNI-SERVER.md</a>. The leaves are server-authentication certificates; they are not usable as client certificates.</p>
<h3>Mutual TLS</h3>
<p>Server: give the config the roots that sign client certificates (<code>set_client_auth</code>, <code>SetClientAuth</code>, <code>client_ca_pem=</code>). Client: give it a certificate and key (<code>set_identity</code>, <code>client_cert=</code>). Without a valid certificate the connection ends in an error.</p>
<h3>Resumption and tickets</h3>
<p>Enable tickets on the server config and reuse one client config or context for many connections; the second connection reports <code>resumed</code> / <code>session_reused</code>.</p>
<h3>Pinning</h3>
<p>Trust exactly one certificate or authority by building the <code>Roots</code> from only that PEM.</p>

<h2 id="errors">Errors</h2>
<p>Statuses (Python and Go raise them as <code>Error</code> with <code>status</code> and <code>message</code>): <code>ARGUMENT</code>, <code>STATE</code>, <code>CONFIG</code>, <code>CERTIFICATE</code> (verification failed: wrong name, unknown authority, expired ...), <code>PEER_MISBEHAVED</code>, <code>PEER_INCOMPATIBLE</code>, <code>ALERT_RECEIVED</code>, <code>IO</code>, <code>BUFFER_TOO_SMALL</code>, <code>ECH_REJECTED</code>, <code>PANIC</code> (a Rust panic was contained at the C boundary), <code>TIMEOUT</code>, <code>TOO_LARGE</code>. After an error the alert to send is still available from the session's output.</p>

<h2 id="threads">Threads</h2>
<p>A config can be shared by many sessions. A session belongs to one thread at a time, except Go's <code>NetConn</code>, which is built for one reader and one writer. The Python and Node.js layers follow the same rule as their sockets.</p>

<h2 id="reference">Reference</h2>
<ul>
<li>Rust API reference: build it with <code>scripts/rustdoc.sh</code> (front page written for people who do not know Rust).</li>
<li><a href="{GH}/blob/main/docs/api.md">docs/api.md</a>, <a href="{GH}/blob/main/docs/bindings.md">docs/bindings.md</a>, <a href="{GH}/blob/main/docs/architecture.md">docs/architecture.md</a>, <a href="{GH}/blob/main/docs/certificates.md">docs/certificates.md</a>, <a href="{GH}/blob/main/docs/SNI-SERVER.md">docs/SNI-SERVER.md</a>.</li>
<li>C header: <code>include/ferrotls.h</code> (134 functions, ABI version 1).</li>
</ul>
{pager(("flexible.html", "Flexible"), ("status.html", "Status"))}
</div></section>
</div>
</div>
"""
    page("docs.html", "Documentation", "DOCUMENTATION", "Documentation.",
         "Install, the ideas behind the API, and working examples for Rust, C, Python, Go and Node.js.", body,
         "FerroTLS documentation: install, concepts and examples for Rust, C, Python, Go and Node.js.")

docs()
