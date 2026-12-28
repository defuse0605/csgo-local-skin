# Third-party notices

This project is an unofficial local tool and is not affiliated with Valve,
Steam, or AlliedModders.

## Counter-Strike: Global Offensive / Valve

- Target game: stand-alone CS:GO, Steam AppID 4465480.
- The repository contains no game binaries, maps, textures, models, audio, or
  other Valve asset files.
- `catalog.json`, `paint.json`, `gloves.json`, and similar JSON files contain
  identifiers, names, colour values, and texture paths derived from a local
  CS:GO installation for interoperability. They are not original works of this
  project and are not licensed under the MIT License. CS:GO and related
  names, marks, and game content are the property of Valve Corporation.
- The tool reads textures and data from the user's own installed game at
  runtime and temporarily changes local game files only during a preview.
  Users are responsible for complying with Valve's terms and applicable law.

## Python runtime (portable release only)

- Python 3.12 is distributed under the Python Software Foundation License.
- The bundled runtime retains its `LICENSE.txt` and third-party license files.

## numpy

- numpy is distributed under the BSD-3-Clause license.
- The bundled runtime includes its license under
  `runtime/Lib/site-packages/numpy-*.dist-info/LICENSE.txt`.

## Pillow

- Pillow is distributed under the HPND license.
- The bundled runtime includes its license under
  `runtime/Lib/site-packages/pillow-*.dist-info/licenses/LICENSE`.

## Tcl/Tk

- Tcl/Tk are distributed under BSD-style licenses.
- The bundled runtime includes license terms under `runtime/tcl/tk8.6/license.terms`
  and related Tcl/Tk license files.

## Source dependencies

The source tree does not bundle the above Python packages. When installing from
`requirements.txt`, follow the respective package licenses.

## Development tools

Development used AI coding assistants (GPT, Grok, DeepSeek) and standard Python
tools. This does not imply endorsement by the providers of those tools.
