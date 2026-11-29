# Third-Party Notices

Lulu V3 retains its own capybara character artwork and generated animation sources.
No character artwork, animation videos, or generation prompts from dsh-pet are distributed here.

Design reference: PC2005-cloud/dsh-pet
https://github.com/PC2005-cloud/dsh-pet
Reviewed snapshot: 6c5f04321be050525b5cbb7bb8ee5f53e89deb6f

The continuous-asset workflow, contextual weighted selection, per-monitor work-area
boundaries, and gentle-release distinction informed this implementation. This is
not an installation of the DSH plugin and does not connect to DSH services.

Offline animation interpolation used nihui/rife-ncnn-vulkan (MIT), release
20221029, model rife-v4.6: https://github.com/nihui/rife-ncnn-vulkan
The interpolation executable and models are development tools only and are not
included in the runtime package. Provenance is recorded with the Lulu artwork.

Runtime dependencies: CPython/Tcl/Tk, Pillow, Pymunk/Chipmunk, CFFI and pystray/six.
Their notices are supplied in LICENSES in the frozen Windows package.
PyInstaller is used only as a build tool; its bootloader license includes an
exception for distributing bundled applications.
