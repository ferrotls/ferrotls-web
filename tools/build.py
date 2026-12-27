#!/usr/bin/env python3
"""Generates the inner pages of the FerroTLS site from tools/results.csv (the measured numbers) so the numbers on the page are the numbers in the CSV.
Run from the site folder:  python3 tools/build.py"""
import csv, html, os, re, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GH = "https://github.com/FerroTLS/FerroTLS"

# ---------------------------------------------------------------- data
D = collections.defaultdict(dict)
for r in csv.DictReader(open(os.path.join(ROOT, "tools", "results.csv"))):
    D[(r["suite"], r["metric"])][r["library"].strip()] = (float(r["median"]), float(r["min"]), float(r["max"]))
AES, CHA = "TLS_AES_128_GCM_SHA256", "TLS_CHACHA20_POLY1305_SHA256"
LIBS = ["FerroTLS", "rustls", "OpenSSL"]

def med(s, m, l): return D[(s, m)][l][0]
def num(x):
    return f"{x:,.0f}"
def mbs(x):
    return f"{x:,.0f}"
def ratio_text(l, s, m):
    f, o = med(s, m, "FerroTLS"), med(s, m, l)
    r = o / f
    if 0.95 <= r <= 1.05:
        return f"{l} is about the same ({r:.2f}×)"
    if r > 1:
        return f"{l} is <b>{r:.1f}×</b> faster"
    return f"{l} is <b>{1/r:.1f}×</b> slower"

# ---------------------------------------------------------------- shared layout
NAV = [("safe.html", "Safe"), ("fast.html", "Fast"), ("flexible.html", "Flexible"), ("docs.html", "Docs"), ("status.html", "Status")]

def head(title, desc, rel=""):
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{html.escape(desc)}">
  <meta name="theme-color" content="#354d78">
  <title>{html.escape(title)}</title>
  <link rel="icon" href="assets/ferrotls-mark.svg" type="image/svg+xml">
  <link rel="stylesheet" href="styles.css">
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
"""

def nav(cur):
    items = "".join(f'<li><a href="{h}"{" aria-current=\"page\"" if h == cur else ""}>{t}</a></li>' for h, t in NAV)
    return f"""<nav class="site-nav" aria-label="Main">
  <div class="nav-inner">
    <a class="nav-brand" href="index.html"><img src="assets/ferrotls-mark.svg" alt=""><span>Ferro<span class="brand-accent" style="color:#1f8f5f">TLS</span></span></a>
    <button class="menu-toggle" type="button" aria-expanded="false" aria-controls="nav-links">Menu</button>
    <ul class="nav-links" id="nav-links">{items}<li><a class="nav-cta" href="{GH}">GitHub</a></li></ul>
  </div>
</nav>
"""

FOOT = f"""<footer class="site-footer">
  <div class="footer-links">
    <a href="{GH}">GitHub</a>
    <a href="https://crates.io/crates/ferrotls">crates.io</a>
    <a href="docs.html">Documentation</a>
    <a href="status.html">Status</a>
  </div>
  <div class="footer-bottom">
    <a class="footer-brand" href="index.html">FerroTLS</a>
    <span>Part of FerroLibrary · The Neus Foundation</span>
    <span>© 2026 FerroLibrary Foundation</span>
  </div>
</footer>
<script src="app.js"></script>
</body>
</html>
"""

def page(fname, title, label, h1, lead, body, desc):
    out = head(f"{title} — FerroTLS", desc) + nav(fname)
    out += f"""<header class="page-hero"><div class="page-hero-inner">
  <span class="section-label">{label}</span>
  <h1>{h1}</h1>
  <p>{lead}</p>
</div></header>
<main id="main">
{body}
</main>
""" + FOOT
    open(os.path.join(ROOT, fname), "w").write(out)

def prose(inner):
    return f'<section class="prose"><div class="prose-inner">\n{inner}\n</div></section>'

def pager(prev, nxt):
    a = f'<a href="{prev[0]}">← {prev[1]}</a>' if prev else "<span></span>"
    b = f'<a href="{nxt[0]}">{nxt[1]} →</a>' if nxt else "<span></span>"
    return f'<div class="pagination-links">{a}{b}</div>'

# ---------------------------------------------------------------- fast.html (performance report)
def perf_cards(s):
    cards = [("full_handshakes_per_s_server", "full handshakes / second", "server side, per core"),
             ("resumed_handshakes_per_s_server", "resumed handshakes / second", "server side, per core"),
             ("send_MB_per_s", "MB / second sent", "bulk, 16 KiB records, per core"),
             ("receive_MB_per_s", "MB / second received", "bulk, 16 KiB records, per core")]
    out = '<div class="perf-cards">'
    for m, t, sub in cards:
        out += f'<div class="perf-card"><div class="big">{num(med(s, m, "FerroTLS"))}</div><div class="unit">{t}</div><div class="unit">{sub}</div>'
        out += f'<p class="vs first">{ratio_text("rustls", s, m)}</p><p class="vs">{ratio_text("OpenSSL", s, m)}</p></div>'
    return out + "</div>"

def bars(s, m, unit):
    mx = max(D[(s, m)][l][0] for l in LIBS)
    out = '<div class="bars">'
    for l in LIBS:
        v, lo, hi = D[(s, m)][l]
        out += (f'<div class="bar-row"><span>{l}</span><div class="bar-track"><div class="bar-fill{" ferro" if l == "FerroTLS" else ""}" style="width:{v/mx*100:.1f}%"></div></div>'
                f'<span class="bar-val">{num(v)} {unit} <small>({num(lo)}–{num(hi)})</small></span></div>')
    return out + "</div>"

def metric_block(s):
    names = [("full_handshakes_per_s_server", "Full handshakes per second, server side", "/s"),
             ("full_handshakes_per_s_client", "Full handshakes per second, client side", "/s"),
             ("resumed_handshakes_per_s_server", "Resumed handshakes per second, server side", "/s"),
             ("resumed_handshakes_per_s_client", "Resumed handshakes per second, client side", "/s"),
             ("send_MB_per_s", "Bulk data sent (encrypt), MB per second", "MB/s"),
             ("receive_MB_per_s", "Bulk data received (decrypt), MB per second", "MB/s")]
    out = ""
    for m, t, u in names:
        out += f'<div class="metric-title">{t}</div>' + bars(s, m, u)
    return out

def fast():
    body = prose(f"""
<h2>Headline numbers</h2>
<p>These are FerroTLS 0.1.0-alpha.1 against rustls 0.23.49 and OpenSSL 3.0.13, TLS 1.3 with <code>TLS_AES_128_GCM_SHA256</code>, X25519 and an ECDSA P-256
certificate, on one thread of one machine, measured on 2026-12-26. Each card shows FerroTLS's own number and how the other two compare.</p>
{perf_cards(AES)}
<div class="callout warn"><strong>The honest reading</strong>
<p>FerroTLS is the <b>slowest</b> of the three in almost every row. The gap is small for resumed handshakes against OpenSSL, about 3× for full server handshakes against OpenSSL,
and roughly 9× for bulk AES-128-GCM against both. FerroTLS is a new library with no assembly and no C code; at alpha.1 the work went into correctness and
checking, not speed. This page exists so that you can see the cost before you choose it.</p></div>

<h2>What was measured</h2>
<p>The method follows the one used by <a href="https://rustls.dev/perf/">rustls.dev/perf</a>: full handshakes, resumed handshakes and bulk transfer, per core, with the
library's own cost separated from the kernel and the network. Nothing here uses sockets. Client and server run in one process and exchange bytes through memory, and the time spent
inside each side's calls is added up separately, so “server side” is what one core would spend serving that many handshakes.</p>
<ul>
<li><b>Full handshake</b>: a new connection, certificate chain verified and host name checked by the client, no resumption.</li>
<li><b>Resumed handshake</b>: TLS 1.3 ticket resumption (the library checks that every counted handshake really was a resumption; a run that is not resumed stops the program). All three libraries still do a fresh key exchange.</li>
<li><b>Bulk</b>: 256 MiB sent in 16 KiB writes after the handshake; send time is the sender's encryption, receive time is the receiver's decryption.</li>
<li>Seven runs of 1.5 s each for handshakes; the figure is the median and the range in brackets is the slowest to fastest run.</li>
</ul>

<h2>AES-128-GCM results</h2>
{metric_block(AES)}

<h2>ChaCha20-Poly1305 results</h2>
<p>Same method, <code>TLS_CHACHA20_POLY1305_SHA256</code> negotiated. Handshake numbers are close to the AES rows, because handshake cost is dominated by the key exchange and the signature.</p>
{perf_cards(CHA)}
{metric_block(CHA)}

<h2>Where the machine, versions and settings come from</h2>
<div class="table-wrap"><table class="data">
<tr><th>Item</th><th>Value</th></tr>
<tr><td>Machine</td><td>2 vCPU Linux virtual machine (kernel 6.18), a shared cloud sandbox; one thread used. Not a bare-metal or tuned benchmark host.</td></tr>
<tr><td>Compiler</td><td>rustc 1.97.0, <code>--release</code>, thin LTO, <code>codegen-units = 1</code></td></tr>
<tr><td>FerroTLS</td><td>0.1.0-alpha.1 with FerroCrypto 0.1.0-alpha.1 (pure Rust, no assembly)</td></tr>
<tr><td>rustls</td><td>0.23.49, <code>ring</code> crypto provider (the default provider, aws-lc-rs, was not measured)</td></tr>
<tr><td>OpenSSL</td><td>3.0.13 (30 Jan 2024) through the <code>openssl</code> crate. This is the distribution's version and is older than the OpenSSL 3.x releases that have faster paths.</td></tr>
<tr><td>Settings the same for all three</td><td>TLS 1.3 only, X25519 only, one cipher suite per table, ECDSA P-256 server certificate, client verifies chain and host name, one ticket</td></tr>
</table></div>

<h2>What this report does not tell you</h2>
<ul>
<li><b>Variation.</b> The machine is a shared VM. Runs differ by a few percent and sometimes more (see the ranges). The tables are one session, not a long study.</li>
<li><b>Other CPUs.</b> Only one x86-64 model was measured. AArch64, other x86-64 generations and machines without AES-NI or PCLMULQDQ were not.</li>
<li><b>Real connections.</b> There are no sockets, no kernel cost, no concurrency across threads and no latency measurements. In-memory results overstate what a server can do per core.</li>
<li><b>Other libraries.</b> BoringSSL, AWS-LC, rustls with aws-lc-rs, GnuTLS, wolfSSL, Go's crypto/tls and the post-quantum hybrid default of FerroTLS (X25519MLKEM768) were not part of this comparison. FerroTLS uses the hybrid by default; here it was set to X25519 so that all three do the same key exchange.</li>
<li><b>Memory.</b> An earlier FerroTLS-only measurement (2026-11-22, same machine type) found about 11 KiB of heap per idle TLS 1.3 connection (client and server together), 6 KiB for TLS 1.2. The same measurement was not made for rustls or OpenSSL, so there is no comparison.</li>
<li><b>Certificate types.</b> Only ECDSA P-256 was measured. RSA-2048 and Ed25519 certificates were not.</li>
</ul>

<h2>Why is FerroTLS slower?</h2>
<p>Notes from the project's own benchmark file, not a proof: FerroTLS contains no assembly and no C, so every primitive is portable Rust with a small amount of SIMD, where rustls (with <code>ring</code>) and OpenSSL
use hand-tuned assembly for AES-GCM, ChaCha20, P-256 and X25519. The AES-GCM path is the clearest case. It is about 9× behind, and the earlier history shows how much was recovered already: the first measurement was
below 40 MB/s and today's is about 690 MB/s. The ChaCha20-Poly1305 gap is smaller (about 2.6× to 3.6×) because ChaCha20 is easier to make fast without assembly. The handshake gap comes from the P-256
and X25519 arithmetic. None of this has been profiled against rustls and OpenSSL line by line.</p>

<h2>Reproduce it</h2>
<p>The comparison program is a small separate Rust project (<code>ferrotls-bench</code>, kept outside the FerroTLS package because it needs rustls and the OpenSSL crate, which FerroTLS never depends on).
It prints a CSV. This page is generated from that CSV (<code>tools/results.csv</code>).</p>
<pre><code>cd ferrotls-bench
cargo run --release -- 7 1.5 256     # runs, seconds per run, MiB of bulk data</code></pre>
<p>FerroTLS's own measurements (memory per connection, concurrency, resumption, TLS 1.2, record sizes) come from <code>cargo run --release --example perf</code> and <code>--example bench</code>; they are written up in
<a href="{GH}/blob/main/docs/BENCH.md">docs/BENCH.md</a>.</p>
{pager(("safe.html", "Safe"), ("flexible.html", "Flexible"))}
""")
    page("fast.html", "Performance report", "PERFORMANCE", "Performance report.",
         "Measured, compared and not flattering. FerroTLS against rustls and OpenSSL on the same machine, with the method and the limits written next to the numbers.",
         body, "FerroTLS performance report: handshakes and bulk throughput compared with rustls and OpenSSL, with method and limits.")

# ---------------------------------------------------------------- safe.html
def safe():
    body = prose(f"""
<h2>Design rules</h2>
<ul>
<li><b>No insecure fallback.</b> If a feature cannot be negotiated safely, the handshake fails. Nothing quietly drops to a weaker mode.</li>
<li><b>Certificate verification is never silently off.</b> The Rust API, the C ABI and every binding have no switch to skip verification; the example client says so in its first lines. You can pin a key or trust your own authority, but you cannot turn the check off.</li>
<li><b>Risky features are opt-in.</b> 0-RTT early data, AES-CCM suites, finite-field Diffie-Hellman groups, certificate compression, delegated credentials and key logging are off until you enable them.</li>
<li><b>Declined on purpose:</b> SSL and TLS 1.0 / 1.1, static-RSA key exchange, CBC suites, renegotiation, delivering early data before the client has finished the handshake, and resuming a session together with client certificates.</li>
</ul>

<h2>Memory safety and dependencies</h2>
<p>FerroTLS is Rust and its only dependency is the author's own FerroCrypto, which in turn has none. In the FerroTLS engine itself the only <code>unsafe</code> is one volatile write that wipes DTLS-SRTP key material, the C ABI layer (<code>src/ffi.rs</code>) that has to touch raw pointers, and the Windows/macOS root-store calls. FerroCrypto uses a handful of <code>unsafe</code> blocks for operating-system randomness and for volatile reads and writes that stop the compiler from removing a wipe or a constant-time result.
Secrets live in types that are wiped when dropped.</p>

<h2>Certificates</h2>
<ul>
<li>Chain building and verification, validity dates, key usage, host name and IP matching on the subject alternative name (the common name is never used).</li>
<li>Name constraints of a trust anchor are enforced for DNS and IP names, so a local authority can be limited to the names it may vouch for.</li>
<li>CRLs and stapled OCSP responses; pinned-key mode; mutual TLS.</li>
<li>Algorithms: Ed25519, ECDSA P-256 / P-384, RSA-PSS and PKCS#1 verification.</li>
</ul>

<h2>Post-quantum key exchange</h2>
<p>The default key exchange offers <b>X25519MLKEM768</b> first, a hybrid of X25519 and ML-KEM-768, so recorded traffic is protected against a future quantum computer as long as one of the two holds. ML-KEM was checked against 80 NIST ACVP test vectors and against OpenSSL 4 and Go.</p>

<h2>Checking for timing leaks</h2>
<p>Secret-dependent branches and table lookups are the classic way to lose a key. FerroTLS and FerroCrypto check their own code two ways:</p>
<ul>
<li><b>Valgrind (the ctgrind method)</b>: secrets are marked uninitialised and Valgrind reports every branch or memory address that depends on them, in the compiled code of that build. All 23 FerroTLS targets were clean in the last run; a deliberately leaky control is detected, so the check can fail.</li>
<li><b>Statistical timing tests</b> (dudect-style, Welch t-test) with a leaky positive control.</li>
</ul>
<p>These checks found and fixed real problems (the compiler had turned a mask into a jump in Ed25519 reduction and in the P-256/P-384 table select). They are evidence for the machine and compiler used, <b>not a proof</b>.</p>

<h2>Fuzzing and hostile peers</h2>
<ul>
<li>Mutation fuzzers for every parser, hostile-peer tests, and a coverage-guided fuzzer with 19 targets (certificates, CRL, OCSP, ClientHello, ECH, HPKE, DTLS datagrams, inflate, ML-KEM ...).</li>
<li>FerroCrypto's 24 libFuzzer targets and FerroSSH's 8 were also run. The run found one real bug in the sibling FerroSSH library (a glob matcher with exponential time), now fixed.</li>
<li><b>Limit:</b> the campaigns were minutes per target (90 seconds to 3 minutes), not hours or days.</li>
</ul>

<h2>Interoperability and conformance</h2>
<div class="table-wrap"><table class="data">
<tr><th>Peer or suite</th><th>What was run</th></tr>
<tr><td>OpenSSL</td><td>Both roles, TLS 1.3 and 1.2, resumption, 0-RTT, mutual TLS, KeyUpdate, post-handshake auth, STARTTLS, DTLS: 100+ scripted checks, all pass</td></tr>
<tr><td>curl, Go, NSS</td><td>Handshakes in both directions; Go ECH and QUIC-connection interop; NSS certificate compression</td></tr>
<tr><td>BoGo (BoringSSL's runner)</td><td>555 pass, 79 known and triaged failures, 5,102 tests for features FerroTLS does not implement</td></tr>
<tr><td>aioquic</td><td>QUIC TLS hook over real UDP packets, versions 1 and 2</td></tr>
</table></div>

<h2>What has NOT been done</h2>
<div class="callout warn"><strong>Read this before you rely on FerroTLS</strong>
<ul>
<li>No independent security audit or review. Everything above is the author's own evidence.</li>
<li>No formal verification, and no production deployment experience.</li>
<li>Only Linux x86-64 has been built and tested. The Windows and macOS root-store code and the CI workflows were never run.</li>
<li>Delegated credentials, ECH and certificate compression have been checked mostly against the project's own tests; foreign peers exist only for some of them.</li>
<li>Fuzzing was short. Timing checks cover one CPU.</li>
</ul></div>

<h2>Reporting a vulnerability</h2>
<p>Please report suspected vulnerabilities privately through GitHub's private vulnerability reporting for the repository (see <a href="{GH}/blob/main/SECURITY.md">SECURITY.md</a>), not in a public issue.</p>
{pager(None, ("fast.html", "Fast"))}
""")
    page("safe.html", "Safe", "SAFE", "Safe by default, honest about limits.",
         "What FerroTLS does to protect you, how each claim was checked, and what is still unproven. Alpha.1 has no independent audit.",
         body, "FerroTLS security design, checks performed and the limits of that evidence.")

# ---------------------------------------------------------------- flexible.html
def flexible():
    body = prose(f"""
<h2>One engine, three ways in</h2>
<ul>
<li><b><code>ferrotls::api</code></b>: blocking streams over any <code>Read + Write</code> and sans-IO calls for code that owns its own sockets.</li>
<li><b><code>ferrotls::aio</code></b>: a poll-based async adapter that does not depend on any runtime.</li>
<li><b><code>ferrotls::tls::engine</code></b>: the sans-IO protocol engine underneath: you feed bytes in and take bytes out, so FerroTLS works with sockets, pipes, files, in-memory buffers, QUIC or DTLS datagrams.</li>
</ul>

<h2>Protocols</h2>
<div class="table-wrap"><table class="data">
<tr><th>Protocol</th><th>Notes</th></tr>
<tr><td>TLS 1.3</td><td>Primary protocol. Tickets, PSK, KeyUpdate, exporters, mutual TLS, opt-in 0-RTT, ECH (RFC 9849), delegated credentials (RFC 9345), certificate compression (zlib).</td></tr>
<tr><td>TLS 1.2</td><td>A small AEAD-only subset with extended master secret required by default and no renegotiation.</td></tr>
<tr><td>DTLS 1.2 and 1.3</td><td>Sans-IO, connection IDs, cookies, DTLS-SRTP keys.</td></tr>
<tr><td>QUIC</td><td>The TLS hook (handshake bytes per level, secrets, transport parameters, QUIC v1 and v2 keys). A QUIC transport is not included.</td></tr>
</table></div>

<h2>Bring your own certificates, or make them</h2>
<ul>
<li>Pick a certificate per connection from the name the client asked for (SNI callback), with the ALPN list available to the callback. This is the building block for gateways and for inspection proxies you operate yourself.</li>
<li>Create a local certificate authority (ECDSA P-256, optional name constraints) and issue short-lived server certificates from it with <code>ferrocrypto::encoding::x509_build</code> or the C ABI.</li>
<li>Trust the system store on Linux, your own bundle, or a pinned key.</li>
</ul>

<h2>Languages</h2>
<p>FerroTLS has a C ABI (<code>include/ferrotls.h</code>, 134 functions, ABI version 1) and a header-only C++ wrapper. Bindings sit on top of it.</p>
<div class="lang-grid">
<div class="lang"><strong>Rust</strong><span class="tag ok">native</span></div>
<div class="lang"><strong>C / C++</strong><span class="tag ok">tested</span></div>
<div class="lang"><strong>Python</strong><span class="tag ok">tested</span></div>
<div class="lang"><strong>Go</strong><span class="tag ok">tested</span></div>
<div class="lang"><strong>Node.js</strong><span class="tag ok">tested</span></div>
<div class="lang"><strong>Java (JDK 21)</strong><span class="tag ok">tested</span></div>
<div class="lang"><strong>Ruby</strong><span class="tag ok">tested</span></div>
<div class="lang"><strong>PHP</strong><span class="tag ok">tested</span></div>
<div class="lang"><strong>Kotlin, Swift, C#</strong><span class="tag part">written, not run</span></div>
<div class="lang"><strong>Zig, Julia, Dart</strong><span class="tag part">written, not run</span></div>
<div class="lang"><strong>Lua, Fortran</strong><span class="tag part">written, not run</span></div>
</div>
<p>“Tested” means the binding's test suite ran on Linux x86-64 against the real library; Windows and macOS were not tried. The newer certificate-authority, certificate-callback and delegated-credential functions
are wrapped in Python, Go, Ruby, PHP, Java, C++ and Node.js; the written-but-not-run bindings do not have them yet. See <a href="status.html">Status</a> for the full table.</p>

<h2>Small footprint</h2>
<p>No third-party crates, no C compiler needed to build the Rust library, no OpenSSL to install. About 11 KiB of heap per idle TLS 1.3 connection (earlier measurement, both ends together; see the <a href="fast.html">performance report</a> for what was and was not compared).</p>
{pager(("fast.html", "Fast"), ("docs.html", "Docs"))}
""")
    page("flexible.html", "Flexible", "FLEXIBLE", "Flexible where you need it.",
         "A sans-IO engine, a blocking and an async API, a C ABI, and bindings for the languages you already use.",
         body, "FerroTLS architecture, protocols, certificates and language bindings.")

# ---------------------------------------------------------------- status.html
def status():
    body = prose(f"""
<div class="callout warn"><strong>Version 0.1.0-alpha.1 · experimental</strong>
<p>Nothing in FerroTLS is security-reviewed, security-audited or production-ready. Use it to try, test and give feedback.</p></div>

<h2>Evidence labels</h2>
<p>The project uses eight labels and does not treat them as interchangeable: Planned, Implemented, Build-verified, Test-verified, Interoperability-verified, Security-reviewed, Security-audited, Production-ready. Only the first five are used for FerroTLS today.</p>

<h2>Verified on</h2>
<ul>
<li>Linux x86-64 only. Windows, macOS and AArch64 were not built or run.</li>
<li>Rust 1.97 stable. The declared minimum Rust version (1.85) has not been tested.</li>
<li>FerroTLS test suite: 768 tests pass, 0 fail, 14 slow timing tests ignored by default.</li>
</ul>

<h2>Language bindings</h2>
<div class="table-wrap"><table class="data">
<tr><th>Language</th><th>Status</th><th>How it is tested</th></tr>
<tr><td>C, C++</td><td><span class="tag ok">tested</span></td><td>C tests with Valgrind; C++ wrapper built with <code>-Wall -Wextra -Werror</code></td></tr>
<tr><td>Python</td><td><span class="tag ok">tested</span></td><td>ctypes over the C ABI; test suite</td></tr>
<tr><td>Go</td><td><span class="tag ok">tested</span></td><td>cgo; test suite</td></tr>
<tr><td>Node.js</td><td><span class="tag ok">tested</span></td><td>koffi 2.x, Node 22</td></tr>
<tr><td>Java</td><td><span class="tag ok">tested</span></td><td>JDK 21 foreign-function API (preview)</td></tr>
<tr><td>Ruby, PHP</td><td><span class="tag ok">tested</span></td><td>Fiddle / FFI</td></tr>
<tr><td>Kotlin, Swift, C#, Zig, Julia, Dart, Lua, Fortran</td><td><span class="tag part">written, not run</span></td><td>No toolchain in the test environment</td></tr>
</table></div>

<h2>Known limits at alpha.1</h2>
<ul>
<li>Constraints on <em>presented</em> intermediate certificates are rejected, not processed. Email, URI and directory-name constraints are ignored.</li>
<li>No QUIC transport (only the TLS hook), no brotli or zstd certificate compression, no DNSSEC for the HTTPS-record lookup.</li>
<li>BoGo: 555 pass, 79 known failures. A list is in <code>docs/BOGO.md</code>.</li>
<li>Performance is behind rustls and OpenSSL in most rows of the <a href="fast.html">performance report</a>.</li>
</ul>

<h2>Where to read more</h2>
<ul>
<li><a href="{GH}/blob/main/docs/STATUS.md">docs/STATUS.md</a>: every feature with its evidence.</li>
<li><a href="{GH}/blob/main/docs/OPEN-ITEMS.md">docs/OPEN-ITEMS.md</a>: what is unfinished.</li>
<li><a href="{GH}/blob/main/CHANGELOG.md">CHANGELOG.md</a>: release history.</li>
</ul>
{pager(("docs.html", "Docs"), None)}
""")
    page("status.html", "Status", "STATUS", "Release status.",
         "What alpha.1 is, what it was tested on, and what is still open.",
         body, "FerroTLS 0.1.0-alpha.1 release status, tested platforms and known limits.")

# ---------------------------------------------------------------- index.html (patched from the original)
def index():
    s = open(os.path.join(ROOT, "tools", "index.orig.html")).read()
    s = s.replace('<link rel="stylesheet" href="styles.css">\n</head>\n\n<body>\n', '<link rel="stylesheet" href="styles.css">\n</head>\n\n<body>\n<a class="skip-link" href="#main">Skip to content</a>\n' + nav("index.html"), 1)
    s = s.replace('<a href="#documentation">\n          Documentation\n        </a>', '<a href="docs.html">\n          Documentation\n        </a>', 1)
    s = s.replace('<main>', '<main id="main">', 1)
    pill = f"""
    <section class="pillars" id="pillars">
      <div class="pillars-inner">
        <span class="section-label" style="color:#1f8f5f">WHY FERROTLS</span>
        <h2>Safe. Fast enough to measure. Flexible.</h2>
        <div class="pillar-grid">
          <article class="pillar"><span class="kicker">SAFE</span><h3>No way to switch verification off</h3>
            <p>Rust, no third-party dependencies, no insecure fallback, hybrid post-quantum key exchange by default, and timing checks on the compiled code. No independent audit yet, and the page says so.</p>
            <a class="more" href="safe.html">Security details →</a></article>
          <article class="pillar"><span class="kicker">FAST</span><h3>Measured against rustls and OpenSSL</h3>
            <p>A performance report in the manner of rustls.dev/perf. FerroTLS is behind in most rows today (about {med(AES,"full_handshakes_per_s_server","rustls")/med(AES,"full_handshakes_per_s_server","FerroTLS"):.0f}× behind rustls on full server handshakes) and the report shows the numbers and the method.</p>
            <a class="more" href="fast.html">See the report →</a></article>
          <article class="pillar"><span class="kicker">FLEXIBLE</span><h3>One engine, many languages</h3>
            <p>A sans-IO core, blocking and async Rust APIs, a C ABI and bindings for C++, Python, Go, Node.js, Java, Ruby and PHP, with SNI-based certificate selection and a built-in local authority.</p>
            <a class="more" href="flexible.html">How it fits →</a></article>
        </div>
      </div>
    </section>
"""
    s = s.replace('    <section class="feature-band" id="features">', pill + '\n    <section class="feature-band" id="features">', 1)
    s = s.replace('<a href="https://github.com/FerroTLS/FerroTLS/tree/main/docs">\n            Technical documentation <span>↗</span>', '<a href="docs.html">\n            Documentation <span>→</span>', 1)
    s = s.replace('<a href="https://github.com/FerroTLS/FerroTLS/blob/main/docs/bindings.md">\n            Binding status <span>↗</span>', '<a href="status.html">\n            Release status <span>→</span>', 1)
    s = s.replace('<a href="https://github.com/FerroTLS/FerroTLS/blob/main/SECURITY.md">\n            Security policy <span>↗</span>', '<a href="safe.html">\n            Security <span>→</span>', 1)
    s = s.replace('<a href="https://github.com/FerroTLS/FerroTLS/blob/main/README.md">\n            <strong>Documentation</strong>', '<a href="docs.html">\n            <strong>Documentation</strong>', 1)
    s = s.replace('class="experimental-notice"', 'class="experimental-notice"')
    s = s.replace('<a href="#documentation">Documentation</a>\n    </div>', '<a href="docs.html">Documentation</a>\n      <a href="status.html">Status</a>\n    </div>', 1)
    s = s.replace('<a class="footer-brand" href="#top">', '<a class="footer-brand" href="#top">', 1)
    s = s.replace("</body>", '  <script src="app.js"></script>\n</body>', 1)
    open(os.path.join(ROOT, "index.html"), "w").write(s)

if __name__ == "__main__":
    index(); fast(); safe(); flexible(); status()
    if os.path.exists(os.path.join(ROOT, "tools", "docs_page.py")):
        exec(open(os.path.join(ROOT, "tools", "docs_page.py")).read())
    print("built")
