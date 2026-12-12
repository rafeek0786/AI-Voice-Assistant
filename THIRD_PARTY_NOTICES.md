# Dependency and model notices

Original rebuilt source is MIT. Installed distribution metadata was checked: SpeechRecognition BSD-3-Clause; PocketSphinx BSD-family with its bundled model notices; pyttsx3 MPL-2.0; comtypes MIT. Pyttsx3 is used unmodified as an imported dependency; no MPL-covered source is copied/modified here. NumPy/Pandas BSD-family, Streamlit/optional Playwright Apache-2.0, pytest MIT. Pywin32, speech model data and other transitive components retain their included licenses/notices.

No acoustic model, personal voice recording, proprietary dataset or private model file is vendored in this source repository. Model/voice distribution stays with installed dependencies/Windows. No paid API, voice cloning or cloud speech fallback.

## Premium interface and speech additions

React/ReactDOM, Vite, TypeScript, Lucide and FastAPI retain their respective MIT licenses. ONNX Runtime is MIT; kokoro-onnx is MIT; Kokoro model weights/voice packs are Apache-2.0. Phonemizer and eSpeak NG retain GPL-3.0 licensing in their separately installed distributions; no dependency binaries or voice weights are redistributed in this repository. Consult [kokoro-onnx source/license](https://github.com/thewh1teagle/kokoro-onnx) and [Kokoro model card](https://huggingface.co/hexgrad/Kokoro-82M). Piper was evaluated but is not installed or bundled. Optional Ollama/model licenses apply only if separately installed. All logos, banner and cinematic core artwork here are original project graphics; screenshots show the actual local application.


## Local conversation engine

[Qwen2.5-0.5B-Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) uses Apache-2.0; the fixed official revision and SHA-256 are recorded in `assistant/local_llm.py`. [llama-cpp-python](https://github.com/abetlen/llama-cpp-python) and [llama.cpp](https://github.com/ggml-org/llama.cpp) use MIT. No weights are distributed in this repository. The verified Kokoro fp32 variant is the original v1 checkpoint with the existing British model voices, retaining the upstream model license.
