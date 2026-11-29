# macOS runtime licenses

The macOS build bundles CPython, Tcl/Tk, Pillow, Pymunk/Chipmunk, CFFI, and PyObjC’s Cocoa and Quartz bridges. The generated application also contains the PyInstaller bootloader. The build copies license material from the installed wheel metadata and from this directory into `Lulu.app/Contents/Resources/LICENSES`.

- `python-build-standalone-20251217/` contains the original CPython and dependency notices from the `python/licenses/` directory of the [CPython 3.12.12 macOS build archive](https://github.com/astral-sh/python-build-standalone/releases/download/20251217/cpython-3.12.12%2B20251217-x86_64-apple-darwin-pgo%2Blto-full.tar.zst). This collection includes notices for dependencies of the original Python distribution.
- `Tcl-8.6.14-LICENSE.txt` is the [Tcl 8.6.14 license](https://github.com/tcltk/tcl/blob/core-8-6-14/license.terms).
- `Tk-8.6.14-LICENSE.txt` is the [Tk 8.6.14 license](https://github.com/tcltk/tk/blob/core-8-6-14/license.terms).
- `pyobjc-core-13.1-LICENSE.txt` is the [PyObjC Core 13.1 license](https://github.com/ronaldoussoren/pyobjc/blob/v13.1/pyobjc-core/License.txt).

The original project’s design and artwork notices are in `THIRD_PARTY_NOTICES.md`.
