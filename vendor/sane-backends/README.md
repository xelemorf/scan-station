# sane-backends 1.0.25 (vendored source tarball)

`sane-backends_1.0.25.orig.tar.gz` — the upstream **sane-backends 1.0.25** release
source tarball, unmodified (5,955,016 bytes; unpacks to `sane-backends-1.0.25/`).

- SHA-256 `a4d7ba8d62b2dea702ce76be85699940992daf3f44823ddc128812da33dc6e2c`
- SHA-1   `05824922d91571e1fc2f5cdd270745783d593754`

**Why it is here:** the Pi Zero 2 WH cannot scan reliably at 300 dpi with the
modern SANE genesys backend (the head stalls), so the station builds this legacy
release into `/opt/sane1025` — see `docs/INSTALL.md` section 6. The SANE project
no longer hosts 1.0.25, so the tarball is vendored to keep the build reproducible.

**Origin:** Debian snapshot archive —
<https://snapshot.debian.org/package/sane-backends/1.0.25-1/> — file from the
2015-11-04 snapshot (`sane-backends_1.0.25.orig.tar.gz`).
Direct link:
<https://snapshot.debian.org/archive/debian/20151104T215018Z/pool/main/s/sane-backends/sane-backends_1.0.25.orig.tar.gz>.

**License:** GPL-2.0 (sane-backends' own `LICENSE` and `COPYING` are inside the
tarball; the backend libraries carry the SANE linking exception).
