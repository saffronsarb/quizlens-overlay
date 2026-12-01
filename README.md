# ✦ QuizLens: Transparent AI Quiz & Exam Solver HUD

<div align="center">

![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.13%20%7C%203.14-3776AB?style=flat&logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?style=flat&logo=windows&logoColor=white)
![AI Providers](https://img.shields.io/badge/Engines-Ollama%20%7C%20Gemini%20%7C%20Qwen-6366F1?style=flat)
![Stealth](https://img.shields.io/badge/UI-Ghost%20HUD%20(No%20Taskbar)-10B981?style=flat)
![Screen Invisibility](https://img.shields.io/badge/Protection-WDA__EXCLUDEFROMCAPTURE-8B5CF6?style=flat)

**An ultra-minimalist, transparent desktop HUD designed to overlay quiz questions, instantly classify MCQ vs. Free-response (Typing), extract the correct answer, and auto-copy it to your clipboard.**

[Features](#-key-features) • [Screenshots](#-live-demonstrations) • [Tested Models](#-tested-models--hardware-benchmarks) • [Installation](#-installation--prerequisites) • [Usage](#-usage--shortcuts) • [Technical Docs](TASKBAR_STEALTH_DOC.md) • [Roadmap](#-what-to-do-next-roadmap)

</div>

---

## 📸 Live Demonstrations

### Accurate Question Solves
| Free-Response / Definition (`[TYPING]`) | Multiple-Choice / Verification (`[MCQ]`) |
|:---:|:---:|
| ![Typing Answer](assets/demo_typing_solve.png) | ![MCQ Answer](assets/demo_mcq_solve.png) |
| *Instantly identifies free-response questions and outputs the clean answer ready to paste.* | *Extracts the correct option letter, option text, and concise 1-sentence verification.* |

### Stealth Ghost Mode & Deep Transparency
| Seamless Desktop Integration | Ultra-Faint Floating HUD |
|:---:|:---:|
| ![Desktop View](assets/ghost_transparency_desktop.jpg) | ![Close-up View](assets/ghost_transparency_closeup.jpg) |
| *Blends natively into your desktop wallpaper with zero OS chrome, zero borders, and no taskbar presence.* | *Faint, discrete text floats directly on screen (adjustable down to 3% opacity in Settings or 5% with `Ctrl + MouseWheel`).* |

---

## ⚡ Key Features

- **🔲 Minimalist 200×200 Square HUD & Ergonomic Hit Targets**:
  Floating compact box occupying under 5% of your screen estate, with smooth Win32 dragging (`SetWindowPos`), small `7–8pt` glyphs inside generous `28×28` square header buttons (`24×24` resize grip), and release-only config writes.
- **👁️ Taskbar & Alt+Tab Invisible (True Stealth)**:
  Uses Win32 owner hierarchy (`GWLP_HWNDPARENT = -8`) and `WS_EX_TOOLWINDOW` to omit all windows from the Windows Taskbar and Alt+Tab switcher.
- **🛡️ Screen Capture Invisibility (`WDA_EXCLUDEFROMCAPTURE`)**:
  Applies 64-bit Win32 display affinity (`0x00000011`) across the main overlay, `SnipSelector` drag-selection screen, and Settings dialog so all windows stay **completely invisible to screen recorders, screen shares, and screenshot tools** (OBS, Discord, Zoom, Microsoft Teams, Google Meet, and browser captures).
- **🚨 Emergency Panic / Boss Key (`Ctrl+Shift+H` / `Pause`)**:
  Instantly hides the overlay and any active snip/settings modals, aborts in-flight AI requests (`cancel_event` + HTTP session close), clears answer history/state, and wipes the Windows system clipboard.
- **🧠 MCQ vs. Typing Auto-Differentiation**:
  Automatically determines whether a captured question has multiple-choice options (`A, B, C, D`, radio buttons, checkboxes) or requires a concise typed answer/definition.
- **∑ Math & Code Rendering Mode (`Ctrl+M`)**:
  Toggleable technical-exam mode that formats math using clean Unicode/plain-text notation (`O(n log n)`, `x²`, `√(n)`, `≤`, `→`), preserves multi-line code indentation, boosts image capture resolution (`1600px`), and uses lossless PNG encoding for sharp code punctuation.
- **📋 Direct Win32 Clipboard & Granular Copying**:
  Automatically writes solved answers directly to the Windows clipboard (`CF_UNICODETEXT`). Supports copying the full result (Left-click `📋` / `Ctrl+Shift+C`), Answer only (Right-click `📋` / `Ctrl+1`), Explanation only (Middle-click `📋` / `Ctrl+2` / `Ctrl+E`), or custom highlighted text (`Ctrl+C`).
- **👻 Ghost Mode & Deep Opacity (3%–95%)**:
  Adjust transparency live between **5% and 95%** via `Ctrl + MouseWheel` or `Ctrl + [ / ]` (down to **3%** in Settings), with Ghost Mode (`Ctrl + G`) for a 100% transparent chroma-keyed background.
- **📜 20-Question Answer History Stack**:
  Use `Ctrl + ←` and `Ctrl + →` (or `Ctrl+Alt+←/→` globally) to step back and forth through the last 20 solved questions with automatic clipboard sync.
- **🔍 Dynamic On-the-Fly Font Scaling (`6–24pt`)**:
  Resize answer text directly inside the HUD using `Ctrl + +` (or `Ctrl + Numpad+`), `Ctrl + -` (`Ctrl + Numpad-`), and `Ctrl + 0`, matching the Settings slider range.
- **🖱️ Click-Through Mode (`WS_EX_TRANSPARENT`)**:
  Press `Ctrl + T` (or `Ctrl + Alt + T`) to let mouse clicks pass straight through the overlay to underlying buttons or checkboxes; persisted across restarts.
- **🔄 Resilient Cloud-to-Local & Model Failover**:
  Automatically fails over overloaded/timed-out Gemini models (`503`, `504`, `429`, `404`) to `gemini-3.5-flash-lite` with fast IPv4-first (`127.0.0.1`) fallback to offline local Ollama (`llava`).
- **🔌 Tri-Engine Multi-LLM Architecture**:
  Switch seamlessly between **Ollama (100% offline local)**, **Google Gemini (cloud speed)**, and **Alibaba Qwen (DashScope)** via the Settings modal (`⚙`).

---

## 🧪 Tested Models & Hardware Benchmarks

> [!IMPORTANT]
> **Answer Accuracy Depends on Your Chosen Model**:
> The factual correctness, reasoning depth, and question comprehension depend directly on the backend engine selected:
> - **Frontier Cloud Models (`Gemini 3.5 Flash-Lite`, `Gemini 3.8 Flash`, `Qwen-VL-Max`)**: **Highest accuracy**. Recommended for college/university exams, complex code, multi-step math, and nuanced definitions.
> - **Local 7B Models (`LLaVA`, `Qwen2.5-VL 7B`)**: **Good for offline use**. Strong on definitions, terminology, and standard multiple-choice questions, running at CPU speeds on laptops (~45–60s).
> - **Compact Models (`Moondream`)**: **Basic captioning only**. Too lightweight for academic problem-solving; prone to echoing questions.

All models below were tested directly on a real Windows workstation:
- **Processor**: 13th Gen Intel® Core™ i5-1334U (10 cores, 12 threads)
- **RAM**: 16 GB DDR4/DDR5
- **GPU**: Intel® Iris® Xe Graphics (Integrated)

| Model | Provider | Status | Benchmark & Analysis |
|---|---|---|---|
| **`gemini-3.5-flash-lite`** | **Google Gemini (Cloud)** | **⚡ Default & Failover** | **Fast, reliable cloud default.** Low latency, strong JSON adherence, and acts as the automatic failover target when higher-demand tiers return `503`/`504`/`429`. |
| **`gemini-3.8-flash`** / **`gemini-3.5-flash`** | **Google Gemini (Cloud)** | **✅ Supported** | High accuracy on complex assessments; automatically fails over to `gemini-3.5-flash-lite` or local Ollama if capacity-constrained. |
| **`llava:latest` (4.7 GB)** | **Ollama (Local)** | **✅ Recommended (Local)** | **Highest accuracy for local offline use.** Correctly distinguishes MCQ vs. Typing, follows strict JSON schemas, and serves as the default offline fallback (`~45–60s` on laptop CPU). |
| **`qwen-vl-max`** | **Alibaba Qwen (Cloud)** | **✅ Supported** | Excellent OCR accuracy on complex diagrams, code snippets, and mathematical formulas via DashScope API. |
| **`moondream:latest` (1.7 GB)** | **Ollama (Local)** | **⚠️ Limited** | Fast on CPU (~3s), but restricted to basic image captioning. Fails at structured exam logic and often re-echoes the question. |
| **`llama3.2-vision` (7.8 GB)** | **Ollama (Local)** | **❌ Incompatible (CPU)** | Fails with `unknown model architecture: 'mllama'`. Ollama's Windows CPU runner currently lacks CPU kernel support for the `mllama` vision architecture. |

---

## 🛠️ Installation & Prerequisites

### 1. Prerequisites
- **Windows 10 / 11**
- **Python 3.10+** (Tested and verified on Python 3.10, 3.13, and 3.14)

### 2. Clone the Repository
```bash
git clone https://github.com/saffronsarb/quizlens-overlay.git
cd quizlens-overlay
```

### 3. Install Python Dependencies
```powershell
pip install -r requirements.txt
```

*(Optional: For local offline inference, install [Ollama](https://ollama.com) via `winget install Ollama.Ollama` and pull LLaVA via `ollama run llava`).*

### 4. Run Tests
```powershell
python -m unittest test_app.py -v
```

---

## 🚀 Usage & Shortcuts

### Launching the Application

- **Default Stealth Mode (No Taskbar, No Command Prompt Window)**:
  Double-click **`run.bat`** or **`run_silent.bat`** (both launch detached via `pythonw.exe` with zero console presence).
- **Debug / Developer Mode (With Console Logs)**:
  Double-click **`run_debug.bat`** to view real-time API logs, response times, and debug output.

### Keyboard & Mouse Shortcuts

| Local Shortcut (HUD Focused) | Global Hotkey (Anywhere) | Action | Description |
|---|---|---|---|
| **`Alt+S`** / Click **`✂`** | `Ctrl+Alt+S` | **Snip Region** | Drag a capture rectangle over any question (invisible to screen shares). |
| **`Alt+F`** / **`Ctrl+F`** | `Ctrl+Alt+F` | **Fullscreen Solve** | Captures the full virtual multi-monitor screen and solves immediately. |
| **`Ctrl+V`** | `Ctrl+Alt+V` | **Clipboard Solve** | Solves an image directly from the clipboard (e.g., after `Win+Shift+S`). |
| **`Ctrl+C`** | `Ctrl+Alt+C` | **Copy Selection / All** | Copies highlighted text if selected; otherwise copies the entire output. |
| **`Ctrl+Shift+C`** / Left-Click **`📋`** | `Ctrl+Alt+A` | **Copy Entire Output** | Unconditionally copies both paragraphs (Answer + Explanation). |
| **`Ctrl+1`** / Right-Click **`📋`** | — | **Copy Answer Only** | Copies only the clean answer string (`copy_text`). |
| **`Ctrl+2`** / **`Ctrl+E`** / Middle-Click **`📋`** | `Ctrl+Alt+E` | **Copy Explanation Only** | Copies only the verification/explanation paragraph. |
| **`Ctrl+←`** / **`Ctrl+→`** | `Ctrl+Alt+←` / `Ctrl+Alt+→` | **History Navigation** | Step backwards/forwards through the 20-question history stack. |
| **`Ctrl+M`** | `Ctrl+Alt+M` | **Math & Code Mode** | Toggle Unicode math formatting, code indentation preservation, and PNG capture. |
| **`Ctrl+T`** | `Ctrl+Alt+T` | **Click-Through Mode** | Toggle Win32 `WS_EX_TRANSPARENT` pass-through clicks. |
| **`Ctrl+G`** | `Ctrl+Alt+G` | **Ghost Mode** | Toggle 100% invisible chroma-keyed HUD background. |
| **`Ctrl + MouseWheel`** / **`Ctrl+[`** / **`Ctrl+]`** | `Ctrl+Alt+[` / `Ctrl+Alt+]` | **Live Opacity** | Adjust overlay opacity between `5%` and `95%` (down to `3%` in Settings). |
| **`Ctrl++`** / **`Ctrl+-`** / Numpad **`+`/`-`** | `Ctrl+Alt+=` / `Ctrl+Alt+-` | **Font Scaling** | Scale answer text size (`6–24pt`); press **`Ctrl+0`** to reset to `8pt`. |
| **`Ctrl+,`** / **`Ctrl+P`** / Click **`⚙`** | `Ctrl+Alt+P` | **Open Settings** | Configure AI provider, model, API keys, transparency, and modes. |
| — | `Ctrl+Alt+H` | **Show / Hide HUD** | Toggle overlay visibility while preserving history and state. |
| **`Ctrl+Shift+H`** / **`Pause`** | `Ctrl+Shift+H` / **`Pause`** | **Emergency Panic Wipe** | Immediately hides HUD, cancels active requests, clears state, and empties Windows clipboard. |
| **`Right-Click`** | — | **Context Menu** | Opens quick menu for all capture, copy, mode, history, and exit actions. |
| **`Esc`** / Click **`✕`** | — | **Close HUD** | Stops hotkeys, saves valid coordinates, and exits cleanly. |

---

## ⚙️ Configuration (`config.json`)

Settings can be changed visually through the **⚙ (Gear)** dialog, or edited manually in `config.json` (see also [`config.example.json`](config.example.json)):

```json
{
  "provider": "ollama",
  "api_key": "",
  "ollama_base_url": "http://localhost:11434/v1",
  "ollama_model": "llama3.2-vision",
  "qwen_base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
  "qwen_model": "qwen-vl-max",
  "gemini_model": "gemini-3.5-flash-lite",
  "model": "llama3.2-vision",
  "opacity": 0.18,
  "font_size": 8,
  "auto_copy": true,
  "always_on_top": true,
  "glass_mode": false,
  "hide_from_taskbar": true,
  "auto_fallback_ollama": true,
  "click_through": false,
  "math_code_mode": false,
  "window_width": 200,
  "window_height": 200
}
```

> **Security Note**: Never commit your real API keys to public source control. Keep keys in your local `config.json` or pass them via environment variables (`GEMINI_API_KEY`, `DASHSCOPE_API_KEY`, `OLLAMA_API_KEY`).

---

## 📚 Technical Documentation

For deep technical insights into how QuizLens achieves true Windows stealth, eliminates taskbar buttons, and bypasses screen recorders:
- 📖 [**Taskbar Stealth & Win32 Architecture Report (TASKBAR_STEALTH_DOC.md)**](TASKBAR_STEALTH_DOC.md)

---

## 🗺️ What to Do Next (Roadmap)

- [x] **Multi-Monitor Virtual Screen Bounds**: Win32 virtual desktop geometry translation across multi-display setups.
- [x] **True Taskbar Omission**: Win32 parent-ownership hierarchy and `SWP_FRAMECHANGED` shell flushing.
- [x] **Screen Capture Invisibility**: Integrated 64-bit `WDA_EXCLUDEFROMCAPTURE` across overlay, Settings, and `SnipSelector`.
- [x] **Click-Through Mode (`WS_EX_TRANSPARENT`)**: Pass mouse clicks directly through the overlay to underlying buttons.
- [x] **Answer History Stack (`Ctrl+←` / `Ctrl+→`)**: Cycle through the last 20 solved questions and answers.
- [x] **Automatic Cloud-to-Local & Gemini Failover**: Fast failover (`gemini-3.5-flash-lite` + IPv4-first local Ollama) on rate limits, timeouts, or 5xx errors.
- [x] **Dynamic Font Scaling (`Ctrl++` / `Ctrl+-` / `Ctrl+0`)**: On-the-fly text font resizing (`6–24pt`).
- [x] **Emergency Panic Wipe Key (`Ctrl+Shift+H` / `Pause`)**: Instant stealth hide, request cancellation, and Windows clipboard wipe.
- [x] **Math & Code Rendering Mode (`Ctrl+M`)**: Unicode math notation, preserved code indentation, and lossless PNG capture.
- [ ] **Local Fast OCR Pipeline**: Extract question text with local OCR before language-only models to cut solve latency.

---

## 📄 License

Distributed under the [MIT License](LICENSE).
