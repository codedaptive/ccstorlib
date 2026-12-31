# Third-party notices for ccstorlib-sqlcipher

Modified by ccstorlib for this distribution of the public MOOT SDK v1.2.0.

Rust source: [MOOT System v1.2.0](https://github.com/codedaptive/moot-system/tree/c2cbfc0faa52c90914293bc48dd5803fc3565b98/packages/libs/SQLCipher/rust) at `c2cbfc0faa52c90914293bc48dd5803fc3565b98`.

Cargo.toml: Modified by ccstorlib from MOOT System v1.2.0 for namespaced packaging with crate-local SQLCipher sources.

ccstorlib modified `build.rs` and `src/vendored_engine_version.rs` to locate SQLCipher within this crate. The native files in `Sources/SQLCipher` are unchanged from MOOT System. `Sources/SQLCipher/LICENSE.md` contains the native license. The wrapper uses Apache-2.0. The build requests vendored OpenSSL through `openssl-sys`; that dependency is not included as source in this archive. Retain the applicable OpenSSL license and notices when distributing linked binaries.

Package license expression: `Apache-2.0 AND BSD-3-Clause`. This distribution uses Apache-2.0 for MOOT material (see `LICENSE` and `NOTICE`). Dependencies fetched separately by Cargo have their own terms. These notices do not enumerate every dependency of a downstream binary.

## SQLCipher 4.21.0 (SQLite 3.54.1) — BSD-3-Clause

For binary distributions containing SQLCipher, reproduce the copyrights, conditions and disclaimer below in the documentation or other accompanying materials. The amalgamation carries the following additional copyright lines under the same terms:

```text
Copyright (c) 2008-2024, ZETETIC LLC
Copyright (c) 2008, ZETETIC LLC
Copyright (c) 2008 - 2013, ZETETIC LLC

Copyright (c) 2025, ZETETIC LLC
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:
    * Redistributions of source code must retain the above copyright
      notice, this list of conditions and the following disclaimer.
    * Redistributions in binary form must reproduce the above copyright
      notice, this list of conditions and the following disclaimer in the
      documentation and/or other materials provided with the distribution.
    * Neither the name of the ZETETIC LLC nor the
      names of its contributors may be used to endorse or promote products
      derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY ZETETIC LLC ''AS IS'' AND ANY
EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL ZETETIC LLC BE LIABLE FOR ANY
DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND
ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```
