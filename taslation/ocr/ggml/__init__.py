"""The OCR readers' networks computed by the ggml libraries of the translation program (llama.cpp's, in the engine
folder), for a computer whose torch has no GPU: on Windows with the Vulkan build, the readers read on the graphics card
without another download (`taslation.ocr.ggml.client` says when, how and what happens when it fails).

* `lib`: the libraries through ctypes - a device, weights on it, graphs;
* `nar`, `charspot`, `cpt`: the three networks as ggml graphs, the numbers of torch's;
* `wire`: the frames the program and its helper processes exchange over their pipes;
* `helper`: the helper process (``python -m taslation.ocr.ggml.helper``), which computes them. It imports no torch;
* `client`: the program's side - the helpers started, asked, watched and ended;
* `proof`: a reader's check on this computer before it reads there.

`lib`, the networks and `helper` import numpy, ctypes and safetensors alone."""
