# Third-party notices

This project is an unofficial local tool. It is not affiliated with, endorsed
by, or sponsored by Valve, Steam, AlliedModders, or the projects listed below.

## Counter-Strike: Global Offensive / Valve

- Target game: stand-alone CS:GO, Steam AppID 4465480.
- The repository contains **no game textures, models, maps, VPK files, audio,
  binaries, or other Valve resource/executable files**.
- The following files contain identifiers, names, colour values, texture paths,
  sample inventory data, slot numbers, or minimal material definitions derived
  from a local CS:GO installation for interoperability. They are not original
  works of this project and are **not licensed under the MIT License**:
  - `04-local-inventory/data/catalog.json`
  - `08-player/paint.json`
  - `08-player/gloves.json`
  - `04-local-inventory/samples/final.vdf` (sample inventory fixture)
  - `08-player/gold.vmt` (minimal material definition; it references a Valve
    texture path but does not include any texture art)
  - loadout slot numbers and item/finish identifiers in
    `04-local-inventory/vdf_bridge.py`, `08-player/finish.py`,
    `08-player/gun_loadout.py`, and `08-player/knife_variants.py`
- CS:GO, Counter-Strike, Valve, and related names, marks, and game content are
  the property of Valve Corporation.
- The tool reads the user's own installed game data and textures at runtime and
  temporarily changes local game files only during a preview. Users are
  responsible for complying with Valve's terms and applicable law.

## Portable runtime licenses

The **portable release ZIP** bundles a Python 3.12 runtime and its third-party
libraries. The license texts and notices are included in the ZIP under
`runtime/licenses/`; the source repository does not contain the runtime.

Main files in `runtime/licenses/` (see its `README.md` for the full list):

- `OpenSSL-Apache-2.0.txt` and `OpenSSL-3.5.10-Notice.txt` — OpenSSL 3.5.10
  (`libcrypto-3-x64.dll`, `libssl-3-x64.dll`), Apache License 2.0. Apache 2.0
  requires a copy of the license to accompany redistribution.
- `zlib-LICENSE.txt` — zlib (`zlib1.dll`).
- `libffi-LICENSE.txt` — libffi (`libffi-8.dll`).
- `expat-LICENSE.txt` — Expat (`pyexpat.pyd`, `_elementtree.pyd`).
- `XZ-Utils-COPYING.txt` and `XZ-Utils-0BSD.txt` — XZ Utils / liblzma
  (`_lzma.pyd`), BSD Zero Clause License (0BSD).
- `SQLite-Public-Domain.txt` — SQLite 3.55.0 (`sqlite3.dll`, `_sqlite3.pyd`),
  public domain.
- `bzip2-LICENSE.txt` — bzip2/libbzip2 (`_bz2.pyd`), BSD-style license.
- `Python-3.12-PSF-LICENSE.txt` and `Python-3.12-incorporated-software.txt` —
  Python 3.12.16 PSF License Version 2 and Python's incorporated-software
  notices (also `runtime/LICENSE.txt`).
- `numpy-2.3.5-LICENSE.txt` — numpy 2.3.5, BSD-3-Clause (also
  `runtime/Lib/site-packages/numpy-*.dist-info/LICENSE.txt`).
- `Pillow-13.0.0-LICENSE.txt` — Pillow 13.0.0, HPND (also
  `runtime/Lib/site-packages/pillow-*.dist-info/licenses/LICENSE`).
- `Tcl-license.terms` and `Tk-license.terms` — Tcl/Tk, BSD-style terms (also
  `runtime/tcl/tk8.6/license.terms`).
- `Microsoft-VCRuntime.txt` — Microsoft Visual C++ runtime DLLs
  (`vcruntime140.dll`, `vcruntime140_1.dll`). These are Microsoft products
  under Microsoft's license terms, **not** MIT-licensed and not part of this
  project's source.

The license texts are retained for attribution and compliance. They do not
change the MIT license of this project's original code. The runtime components
remain the property of their respective authors.

## Source dependencies

The source tree does not bundle the Python packages above. When installing from
`requirements.txt`, follow the respective package licenses (numpy: BSD-3-Clause;
Pillow: HPND).

## Development tools

Development used AI coding assistants (GPT, Grok, DeepSeek) and standard Python
tools. This does not imply endorsement by the providers of those tools.
