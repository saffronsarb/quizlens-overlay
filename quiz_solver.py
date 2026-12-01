import io
import json
import re
import base64
import os
import sys
import time
import threading
import subprocess
import shutil
from urllib.parse import urlparse
import requests
from PIL import Image

SYSTEM_INSTRUCTION = """You are an ultra-fast, high-precision quiz and exam assistant.
You will receive an image containing a question from a quiz, test, or assessment on a computer screen.

Your objectives:
1. DETERMINE THE QUESTION TYPE:
   - "MCQ": Multiple-choice question with explicit options printed in the image (e.g., A, B, C, D; radio buttons; checkboxes).
   - "TYPING": Free-response or definition question where NO multiple-choice options are provided in the image (e.g., short answer, definition, fill-in-the-blank, numeric calculation, exact phrase).

2. DETERMINE THE EXACT CORRECT ANSWER:
   - If MCQ:
     * Identify the correct option from the options visible in the image.
     * Set 'correct_answer' to the option letter AND option text from the image.
     * Set 'copy_text' to the exact option text ready for clipboard paste.
     * NEVER invent options that are not shown in the image.
   - If TYPING:
     * Answer the question directly with the most accurate, concise definition, fact, or value.
     * Keep it free of preamble like "The answer is" or filler phrases.
     * Set 'correct_answer' and 'copy_text' to this exact answer string.

3. PROVIDE CONCISE JUSTIFICATION:
   - Provide a concise, accurate 1-2 sentence explanation verifying the concept and why this exact answer is correct.
   - Ensure the definition or reasoning strictly matches standard terminology and definitions.

4. ASSESS YOUR CONFIDENCE:
   - Set 'confidence' to an integer from 0 to 100 reflecting your certainty in the answer.
   - Use >= 85 when the question, code, and options are sharp and unambiguous.
   - Use < 75 if the image is blurry, cropped, missing options, or ambiguous.

You MUST respond strictly with valid JSON conforming to this schema:
{
  "type": "MCQ" | "TYPING",
  "question_summary": "Concise summary of the question identified",
  "correct_answer": "Direct answer string",
  "copy_text": "Cleanest string ready for clipboard paste",
  "confidence": 95,
  "explanation": "1-sentence verification of why this answer is correct"
}
"""

MATH_CODE_INSTRUCTION = """
MATH & CODE RENDERING MODE (ENABLED):
- Format mathematical formulas clearly using Unicode symbols and plain-text fractions (e.g., (a + b) / c, x², xⁿ, √(n), O(n log n), log₂ n, Σ, ≤, ≥, ≠, ×, →, ∞, ∈, ∪, ∩, ∧, ∨, ¬) instead of raw LaTeX ($...$, \\frac{}{}).
- Preserve exact line breaks and leading indentation (spaces) whenever outputting code snippets in 'correct_answer', 'copy_text', or 'explanation'. Never collapse multi-line code into a single line.
- For CSE/programming/math questions, carefully trace execution, pointer/index values, complexity, boolean logic, or SQL semantics step by step before committing to the final answer.
"""

_LATEX_REPLACEMENTS = (
    (r"\\leq\b", "≤"),
    (r"\\le\b", "≤"),
    (r"\\geq\b", "≥"),
    (r"\\ge\b", "≥"),
    (r"\\neq\b", "≠"),
    (r"\\ne\b", "≠"),
    (r"\\approx\b", "≈"),
    (r"\\times\b", "×"),
    (r"\\cdot\b", "·"),
    (r"\\div\b", "÷"),
    (r"\\pm\b", "±"),
    (r"\\rightarrow\b", "→"),
    (r"\\to\b", "→"),
    (r"\\leftarrow\b", "←"),
    (r"\\infty\b", "∞"),
    (r"\\sum\b", "Σ"),
    (r"\\prod\b", "Π"),
    (r"\\in\b", "∈"),
    (r"\\notin\b", "∉"),
    (r"\\subseteq\b", "⊆"),
    (r"\\subset\b", "⊂"),
    (r"\\cup\b", "∪"),
    (r"\\cap\b", "∩"),
    (r"\\land\b", "∧"),
    (r"\\lor\b", "∨"),
    (r"\\lnot\b", "¬"),
    (r"\\forall\b", "∀"),
    (r"\\exists\b", "∃"),
    (r"\\Theta\b", "Θ"),
    (r"\\theta\b", "θ"),
    (r"\\Omega\b", "Ω"),
    (r"\\omega\b", "ω"),
    (r"\\pi\b", "π"),
    (r"\\alpha\b", "α"),
    (r"\\beta\b", "β"),
    (r"\\lambda\b", "λ"),
)

_SUPERSCRIPTS = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
    "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "n": "ⁿ", "i": "ⁱ", "+": "⁺", "-": "⁻",
}

class QuizSolver:
    _GEMINI_FAILOVER_TOKENS = (
        "503", "UNAVAILABLE", "504", "DEADLINE_EXCEEDED",
        "500", "INTERNAL", "429", "RESOURCE_EXHAUSTED",
        "404", "NOT_FOUND", "TIMED OUT", "TIMEOUT",
    )

    def __init__(
        self,
        provider: str = "ollama",
        api_key: str = "",
        model: str = "llama3.2-vision",
        base_url: str = "http://localhost:11434/v1",
        enable_fallback: bool = True,
        fallback_model: str = "llava",
        fallback_base_url: str = "http://localhost:11434/v1",
        math_code_mode: bool = False
    ):
        self.provider = provider.lower()
        self.api_key = api_key.strip()
        self.model = model
        self.base_url = self._normalize_base_url(base_url or "http://localhost:11434/v1")
        self.enable_fallback = enable_fallback
        self.fallback_model = fallback_model
        self.fallback_base_url = self._normalize_base_url(fallback_base_url or "http://localhost:11434/v1")
        self.math_code_mode = bool(math_code_mode)
        self.gemini_client = None
        self._lock = threading.Lock()
        self._active_sessions: set[requests.Session] = set()

        if self.provider == "gemini" and self.api_key:
            self._init_gemini()
        else:
            self.gemini_client = None

    @staticmethod
    def _normalize_base_url(url: str, default_scheme: str = "http") -> str:
        """Normalize user-entered endpoint URL (adds scheme if omitted, strips trailing /chat/completions)."""
        cleaned = (url or "").strip().rstrip("/")
        if not cleaned:
            return ""
        if "://" not in cleaned:
            cleaned = f"{default_scheme}://{cleaned}"
        if cleaned.endswith("/chat/completions"):
            cleaned = cleaned[:-len("/chat/completions")].rstrip("/")
        return cleaned

    @staticmethod
    def _is_loopback_url(url: str) -> bool:
        """Return True if URL targets localhost / loopback."""
        try:
            host = (urlparse(url).hostname or "").lower()
            return host in ("localhost", "127.0.0.1", "::1")
        except Exception:
            return False

    @classmethod
    def _ollama_candidate_bases(cls, base_url: str) -> list[str]:
        """Build deduplicated Ollama root URLs, prioritizing IPv4 127.0.0.1 over localhost to avoid WinSock IPv6 2s stalls."""
        norm = cls._normalize_base_url(base_url or "http://localhost:11434/v1")
        clean = norm
        for suffix in ("/v1", "/api"):
            if clean.endswith(suffix):
                clean = clean[:-len(suffix)]
                break
        parsed = urlparse(clean)
        host = (parsed.hostname or "").lower()
        candidates = []
        if host == "localhost":
            candidates.append(clean.replace("://localhost", "://127.0.0.1", 1))
            candidates.append(clean)
        elif host == "127.0.0.1":
            candidates.append(clean)
            candidates.append(clean.replace("://127.0.0.1", "://localhost", 1))
        else:
            candidates.append(clean)
        return list(dict.fromkeys(candidates))

    @classmethod
    def _is_gemini_failover_error(cls, err_msg: str) -> bool:
        """Check whether a Gemini API error warrants automatic failover to flash-lite / Ollama."""
        upper = (err_msg or "").upper()
        return any(tok in upper for tok in cls._GEMINI_FAILOVER_TOKENS)

    def _create_gemini_client(self, timeout_ms: int = 20000, attempts: int = 1):
        """Instantiate a Gemini client with bounded timeout and fail-fast retry options."""
        from google import genai
        try:
            from google.genai import types
            http_opts = types.HttpOptions(
                timeout=timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=attempts),
            )
            return genai.Client(api_key=self.api_key, http_options=http_opts)
        except Exception:
            return genai.Client(api_key=self.api_key)

    def _init_gemini(self):
        try:
            self.gemini_client = self._create_gemini_client(timeout_ms=20000, attempts=1)
        except Exception as e:
            self.gemini_client = None
            print(f"Gemini client init error: {e}")

    def update_credentials(
        self,
        provider: str,
        api_key: str,
        model: str,
        base_url: str = "",
        enable_fallback: bool = True,
        fallback_model: str = "llava",
        fallback_base_url: str = "http://localhost:11434/v1",
        math_code_mode: bool | None = None
    ):
        self.provider = provider.lower()
        self.api_key = api_key.strip()
        self.model = model
        self.enable_fallback = enable_fallback
        self.fallback_model = fallback_model
        if math_code_mode is not None:
            self.math_code_mode = bool(math_code_mode)
        if fallback_base_url:
            self.fallback_base_url = self._normalize_base_url(fallback_base_url)
        if base_url:
            default_scheme = "https" if self.provider == "qwen" else "http"
            self.base_url = self._normalize_base_url(base_url, default_scheme=default_scheme)
        elif self.provider == "ollama":
            self.base_url = "http://localhost:11434/v1"
        elif self.provider == "qwen":
            self.base_url = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"

        if self.provider == "gemini" and self.api_key:
            self._init_gemini()
        else:
            self.gemini_client = None

    def test_connection(self) -> tuple[bool, str]:
        """Verify API key/server connectivity for the selected provider."""
        if self.provider == "ollama":
            return self._test_ollama()
        elif self.provider == "qwen":
            return self._test_qwen()
        elif self.provider == "gemini":
            return self._test_gemini()
        else:
            return False, f"Unknown provider: {self.provider}"

    def _ensure_ollama_running(
        self,
        target_url: str = None,
        cancel_event: threading.Event | None = None
    ) -> bool:
        """If Ollama is configured on localhost and unreachable, attempt to launch it."""
        if cancel_event and cancel_event.is_set():
            return False
        url_to_check = self._normalize_base_url(target_url or self.base_url)
        try:
            parsed = urlparse(url_to_check)
            host = (parsed.hostname or "localhost").lower()
            port = parsed.port or 11434

            if host not in ("localhost", "127.0.0.1", "::1"):
                return False  # Remote host, cannot start locally

            probe_hosts = list(dict.fromkeys(["127.0.0.1", host, "localhost"]))
            no_proxy = {"http": None, "https": None}

            # Fast probe to see if already responding
            for probe_host in probe_hosts:
                if cancel_event and cancel_event.is_set():
                    return False
                try:
                    r = requests.get(f"http://{probe_host}:{port}", timeout=(0.8, 1.0), proxies=no_proxy)
                    if r.status_code == 200:
                        return True
                except Exception:
                    pass

            # Not responding - find local Ollama binary
            candidates = [
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama app.exe"),
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe"),
                shutil.which("ollama")
            ]
            started = False
            for cand in candidates:
                if cancel_event and cancel_event.is_set():
                    return False
                if cand and os.path.isfile(cand):
                    creation_flags = 0
                    if os.name == "nt":
                        creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0)
                        if cand.endswith("ollama.exe"):
                            creation_flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)

                    cmd = [cand] if cand.endswith("app.exe") else [cand, "serve"]
                    subprocess.Popen(
                        cmd,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        stdin=subprocess.DEVNULL,
                        creationflags=creation_flags
                    )
                    started = True
                    break

            if not started:
                return False

            # Poll for readiness (up to 8 seconds, abortable via cancel_event)
            for _ in range(16):
                if cancel_event and cancel_event.is_set():
                    return False
                time.sleep(0.5)
                for probe_host in ("127.0.0.1", "localhost"):
                    if cancel_event and cancel_event.is_set():
                        return False
                    try:
                        r = requests.get(f"http://{probe_host}:{port}", timeout=(0.8, 1.0), proxies=no_proxy)
                        if r.status_code == 200:
                            return True
                    except Exception:
                        pass
        except Exception as e:
            print(f"Error auto-starting Ollama: {e}")
        return False

    def _test_ollama(self) -> tuple[bool, str]:
        """Test connection to local or remote Ollama server."""
        endpoints = self._ollama_candidate_bases(self.base_url)
        clean_base = endpoints[0]
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        # If offline on localhost, attempt auto-start
        self._ensure_ollama_running(clean_base)

        # 1. First probe Ollama native /api/tags
        for ep in endpoints:
            proxies = {"http": None, "https": None} if self._is_loopback_url(ep) else None
            try:
                resp = requests.get(f"{ep}/api/tags", headers=headers, timeout=(2.5, 4.0), proxies=proxies)
                if resp.status_code == 200:
                    models_data = resp.json().get("models", [])
                    model_names = [m.get("name", "") for m in models_data if isinstance(m, dict)]
                    if self.model and any(self.model in name for name in model_names):
                        return True, f"Ollama online! '{self.model}' ready."
                    elif model_names:
                        return True, f"Ollama online! Available: {model_names[0]}"
                    return True, "Ollama online! (No model pulled yet)"
                if resp.status_code in (401, 403):
                    return False, f"Ollama auth failed ({resp.status_code}) — check API Key."
            except requests.exceptions.ConnectionError:
                pass
            except Exception:
                pass

        # 2. Probe OpenAI compatibility /v1/models
        for ep in endpoints:
            proxies = {"http": None, "https": None} if self._is_loopback_url(ep) else None
            try:
                v1_url = f"{ep}/v1/models"
                resp = requests.get(v1_url, headers=headers, timeout=(2.5, 4.0), proxies=proxies)
                if resp.status_code == 200:
                    return True, "Ollama OpenAI endpoint online!"
                if resp.status_code in (401, 403):
                    return False, f"Ollama auth failed ({resp.status_code}) — check API Key."
            except requests.exceptions.ConnectionError:
                pass
            except Exception as e:
                return False, f"Cannot connect: {str(e)[:40]}"

        return False, f"Ollama not running at {clean_base}"

    def _test_qwen(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, "Qwen API key is missing."
        base = self._normalize_base_url(self.base_url, default_scheme="https")
        url = f"{base}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": "Reply with OK"}],
            "max_tokens": 10
        }
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=(6, 12))
            if resp.status_code == 200:
                return True, "Qwen API key is valid and active!"
            err_data = resp.json() if "application/json" in resp.headers.get("content-type", "") else {}
            err_msg = err_data.get("message") or err_data.get("error", {}).get("message") or resp.text[:100]
            return False, f"Qwen error ({resp.status_code}): {err_msg}"
        except requests.exceptions.Timeout:
            return False, "Qwen connection timed out."
        except Exception as e:
            return False, f"Connection failed: {str(e)[:80]}"

    def _test_gemini(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, "Gemini API key is missing."
        try:
            client = self._create_gemini_client(timeout_ms=12000, attempts=1)
            target_model = self.model or "gemini-3.5-flash-lite"
            try:
                resp = client.models.generate_content(
                    model=target_model,
                    contents="Reply with OK"
                )
            except Exception as test_err:
                if self._is_gemini_failover_error(str(test_err)) and target_model != "gemini-3.5-flash-lite":
                    resp = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents="Reply with OK"
                    )
                else:
                    raise test_err
            if resp and (resp.text or "").strip():
                return True, "Gemini API key is active!"
            return False, "No response from Gemini."
        except Exception as e:
            return False, f"Gemini error: {str(e)[:120]}"

    def _get_system_instruction(self) -> str:
        """Build active system prompt including Math & Code rendering rules when enabled."""
        if self.math_code_mode:
            return f"{SYSTEM_INSTRUCTION}\n{MATH_CODE_INSTRUCTION}"
        return SYSTEM_INSTRUCTION

    @staticmethod
    def _normalize_confidence(value) -> int | None:
        """Normalize model confidence value into an integer percentage 0..100, or None."""
        if value is None or isinstance(value, bool):
            return None
        try:
            if isinstance(value, str):
                cleaned = value.strip().rstrip("%").strip()
                if not cleaned:
                    return None
                num = float(cleaned)
            elif isinstance(value, (int, float)):
                num = float(value)
            else:
                return None
            if 0.0 < num <= 1.0:
                num *= 100.0
            return max(0, min(100, int(round(num))))
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _format_math_code_text(text: str) -> str:
        """Convert common LaTeX math sequences into clean Unicode/plain-text while preserving code indentation."""
        if not text:
            return text
        out = text
        # Convert \frac{a}{b} -> (a) / (b) (or single tokens a / b)
        for _ in range(3):
            out, count = re.subn(
                r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}",
                lambda m: f"{m.group(1).strip()}/{m.group(2).strip()}"
                if re.fullmatch(r"[\w.]+", m.group(1).strip()) and re.fullmatch(r"[\w.]+", m.group(2).strip())
                else f"({m.group(1).strip()}) / ({m.group(2).strip()})",
                out,
            )
            if count == 0:
                break
        out = re.sub(r"\\sqrt\s*\{([^{}]+)\}", r"√(\1)", out)
        out = re.sub(r"\^\{([0-9ni+-]+)\}", lambda m: "".join(_SUPERSCRIPTS.get(c, c) for c in m.group(1)), out)
        for pattern, repl in _LATEX_REPLACEMENTS:
            out = re.sub(pattern, repl, out)
        return out

    def _build_success_result(self, parsed_data: dict, raw_text: str) -> dict:
        """Build normalized solver response dictionary."""
        correct_ans = str(parsed_data.get("correct_answer", "No answer found"))
        copy_txt = str(parsed_data.get("copy_text", correct_ans))
        explanation = str(parsed_data.get("explanation", ""))
        confidence = self._normalize_confidence(parsed_data.get("confidence"))

        if self.math_code_mode:
            correct_ans = self._format_math_code_text(correct_ans)
            copy_txt = self._format_math_code_text(copy_txt)
            explanation = self._format_math_code_text(explanation)

        return {
            "success": True,
            "type": str(parsed_data.get("type", "MCQ")).upper(),
            "question_summary": str(parsed_data.get("question_summary", "Question analyzed")),
            "correct_answer": correct_ans,
            "copy_text": copy_txt,
            "confidence": confidence,
            "explanation": explanation,
            "raw": raw_text,
        }

    def _encode_image_b64(self, pil_image: Image.Image) -> tuple[str, str]:
        """Encode image to base64 (lossless PNG for Math & Code mode, JPEG otherwise)."""
        buffered = io.BytesIO()
        if self.math_code_mode:
            pil_image.save(buffered, format="PNG")
            mime_type = "image/png"
        else:
            pil_image.save(buffered, format="JPEG", quality=90)
            mime_type = "image/jpeg"
        return mime_type, base64.b64encode(buffered.getvalue()).decode("utf-8")

    def cancel_active_requests(self):
        """Close active HTTP sessions immediately (used by Emergency Panic Key)."""
        with self._lock:
            sessions = list(self._active_sessions)
            self._active_sessions.clear()
        for session in sessions:
            try:
                session.close()
            except Exception:
                pass

    def _post_with_cancel(self, url: str, payload: dict, headers: dict, timeout, cancel_event: threading.Event | None):
        """Perform an HTTP POST bound to a cancellable session (bypassing proxies for loopback)."""
        if cancel_event and cancel_event.is_set():
            return None
        session = requests.Session()
        if self._is_loopback_url(url):
            session.trust_env = False
        with self._lock:
            self._active_sessions.add(session)
        try:
            return session.post(url, json=payload, headers=headers, timeout=timeout)
        finally:
            with self._lock:
                self._active_sessions.discard(session)
            try:
                session.close()
            except Exception:
                pass

    def solve_question(self, pil_image: Image.Image, cancel_event: threading.Event | None = None) -> dict:
        """Analyze image, classify question, and return structured answer."""
        if cancel_event and cancel_event.is_set():
            return {"success": False, "cancelled": True, "error": "Request cancelled"}

        # Convert image to RGB
        if pil_image.mode != "RGB":
            pil_image = pil_image.convert("RGB")

        # Performance optimization: Downscale oversized images (higher cap in Math/Code mode for sharp code/subscripts)
        max_dim = 1600 if self.math_code_mode else 1024
        if pil_image.width > max_dim or pil_image.height > max_dim:
            pil_image = pil_image.copy()
            pil_image.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

        if self.provider == "ollama":
            return self._solve_ollama(pil_image, cancel_event=cancel_event)
        elif self.provider == "qwen":
            res = self._solve_qwen(pil_image, cancel_event=cancel_event)
            if res.get("cancelled") or (cancel_event and cancel_event.is_set()):
                return {"success": False, "cancelled": True, "error": "Request cancelled"}
            if not res.get("success") and self.enable_fallback:
                fallback_res = self._fallback_solve_ollama(
                    pil_image, original_error=res.get("error", "Qwen error"), cancel_event=cancel_event
                )
                if fallback_res.get("success") or fallback_res.get("cancelled"):
                    return fallback_res
            return res
        elif self.provider == "gemini":
            res = self._solve_gemini(pil_image, cancel_event=cancel_event)
            if res.get("cancelled") or (cancel_event and cancel_event.is_set()):
                return {"success": False, "cancelled": True, "error": "Request cancelled"}
            if not res.get("success") and self.enable_fallback:
                fallback_res = self._fallback_solve_ollama(
                    pil_image, original_error=res.get("error", "Gemini error"), cancel_event=cancel_event
                )
                if fallback_res.get("success") or fallback_res.get("cancelled"):
                    return fallback_res
            return res
        else:
            return {"success": False, "error": f"Unknown provider: {self.provider}"}

    def _fallback_solve_ollama(
        self,
        pil_image: Image.Image,
        original_error: str = "",
        cancel_event: threading.Event | None = None
    ) -> dict:
        """Attempt offline fallback via local Ollama when cloud engine fails."""
        if cancel_event and cancel_event.is_set():
            return {"success": False, "cancelled": True, "error": "Request cancelled"}
        try:
            fallback_url = self.fallback_base_url or "http://localhost:11434/v1"
            self._ensure_ollama_running(fallback_url, cancel_event=cancel_event)
            if cancel_event and cancel_event.is_set():
                return {"success": False, "cancelled": True, "error": "Request cancelled"}
            fallback_solver = QuizSolver(
                provider="ollama",
                model=self.fallback_model or "llava",
                base_url=fallback_url,
                enable_fallback=False,
                math_code_mode=self.math_code_mode
            )
            res = fallback_solver._solve_ollama(pil_image, cancel_event=cancel_event, skip_autostart=True)
            if res.get("cancelled"):
                return res
            if res.get("success"):
                res["fallback"] = True
                res["original_provider"] = self.provider
                return res
        except Exception as e:
            print(f"Fallback attempt failed: {e}")
        return {"success": False, "error": f"{original_error} (Ollama fallback also failed)"}

    def _solve_ollama(
        self,
        pil_image: Image.Image,
        cancel_event: threading.Event | None = None,
        skip_autostart: bool = False
    ) -> dict:
        """Solve using Ollama (supporting local or remote vision models)."""
        if cancel_event and cancel_event.is_set():
            return {"success": False, "cancelled": True, "error": "Request cancelled"}
        if not skip_autostart:
            self._ensure_ollama_running(self.base_url, cancel_event=cancel_event)
        if cancel_event and cancel_event.is_set():
            return {"success": False, "cancelled": True, "error": "Request cancelled"}

        try:
            mime_type, img_b64 = self._encode_image_b64(pil_image)
            base_candidates = self._ollama_candidate_bases(self.base_url)
            clean_base = base_candidates[0]

            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"

            sys_prompt = self._get_system_instruction()
            user_prompt = (
                "Analyze this quiz/test image. If options A/B/C/D are printed, classify as MCQ. "
                "If NO options are visible, classify as TYPING and output the concise factual answer/definition. Output valid JSON."
            )

            # Standard OpenAI Vision payload
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": sys_prompt},
                    {
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{img_b64}"}},
                            {"type": "text", "text": user_prompt}
                        ]
                    }
                ],
                "temperature": 0.1,
                "stream": False
            }

            reachable_host = None

            # 1. Try OpenAI /v1/chat/completions endpoint across candidates
            for b_cand in base_candidates:
                if cancel_event and cancel_event.is_set():
                    return {"success": False, "cancelled": True, "error": "Request cancelled"}
                v1_url = f"{b_cand}/v1/chat/completions"
                try:
                    resp = self._post_with_cancel(v1_url, payload, headers, timeout=(5, 200), cancel_event=cancel_event)
                    if resp is None:
                        return {"success": False, "cancelled": True, "error": "Request cancelled"}
                    reachable_host = b_cand
                    if resp.status_code == 200:
                        data = resp.json()
                        choices = data.get("choices") or []
                        raw_text = (choices[0].get("message", {}).get("content", "") if choices else "") or ""
                        if not raw_text.strip():
                            return {"success": False, "error": "Ollama returned an empty response."}
                        parsed_data = self._parse_json_response(raw_text)
                        return self._build_success_result(parsed_data, raw_text)
                    if resp.status_code in (401, 403):
                        return {"success": False, "error": f"Ollama auth failed ({resp.status_code}). Check API key in Settings."}
                    if resp.status_code >= 500:
                        return {"success": False, "error": f"Ollama server error ({resp.status_code}): {resp.text[:100]}"}
                    # For 400/404/405 on /v1/chat/completions, try native /api/chat on this reachable host
                    break
                except requests.exceptions.ConnectionError:
                    continue
                except requests.exceptions.Timeout:
                    return {
                        "success": False,
                        "error": "Ollama request timed out (>200s).\n\nSwitch to Gemini in Settings (⚙) for faster responses."
                    }
                except Exception:
                    if cancel_event and cancel_event.is_set():
                        return {"success": False, "cancelled": True, "error": "Request cancelled"}

            # 2. Try native Ollama /api/chat endpoint
            native_payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": user_prompt, "images": [img_b64]}
                ],
                "stream": False,
                "format": "json"
            }

            native_targets = [reachable_host] if reachable_host else base_candidates
            for b_cand in native_targets:
                if cancel_event and cancel_event.is_set():
                    return {"success": False, "cancelled": True, "error": "Request cancelled"}
                native_url = f"{b_cand}/api/chat"
                try:
                    resp2 = self._post_with_cancel(native_url, native_payload, headers, timeout=(5, 200), cancel_event=cancel_event)
                    if resp2 is None:
                        return {"success": False, "cancelled": True, "error": "Request cancelled"}
                    if resp2.status_code == 200:
                        data2 = resp2.json()
                        raw_text = (data2.get("message", {}).get("content", "")) or ""
                        if not raw_text.strip():
                            return {"success": False, "error": "Ollama returned an empty response."}
                        parsed_data = self._parse_json_response(raw_text)
                        return self._build_success_result(parsed_data, raw_text)
                    if resp2.status_code in (401, 403):
                        return {"success": False, "error": f"Ollama auth failed ({resp2.status_code}). Check API key in Settings."}
                    if resp2.status_code == 404:
                        return {"success": False, "error": f"Model '{self.model}' not found in Ollama.\nRun: ollama pull {self.model}"}
                    return {"success": False, "error": f"Ollama error ({resp2.status_code}): {resp2.text[:100]}"}
                except requests.exceptions.ConnectionError:
                    continue
                except requests.exceptions.Timeout:
                    return {
                        "success": False,
                        "error": "Ollama request timed out (>200s).\n\nSwitch to Gemini in Settings (⚙) for faster responses."
                    }
                except Exception:
                    if cancel_event and cancel_event.is_set():
                        return {"success": False, "cancelled": True, "error": "Request cancelled"}

            return {
                "success": False,
                "error": f"Ollama is offline ({clean_base} unreachable).\n\n"
                         f"• If local: Run 'ollama serve' in terminal\n"
                         f"• If remote: Check URL in Settings (⚙)\n"
                         f"• Or switch to Gemini/Qwen in Settings (⚙)"
            }

        except Exception as e:
            return {"success": False, "error": f"Ollama error: {str(e)[:80]}"}

    def _solve_qwen(self, pil_image: Image.Image, cancel_event: threading.Event | None = None) -> dict:
        """Solve using Qwen Vision (DashScope / OpenAI-compatible endpoint)."""
        if cancel_event and cancel_event.is_set():
            return {"success": False, "cancelled": True, "error": "Request cancelled"}
        if not self.api_key:
            return {"success": False, "error": "No Qwen API Key found. Open Settings (⚙) to enter it."}

        try:
            mime_type, img_b64 = self._encode_image_b64(pil_image)
            base = self._normalize_base_url(self.base_url, default_scheme="https")
            url = f"{base}/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": self._get_system_instruction()},
                    {
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{img_b64}"}},
                            {
                                "type": "text",
                                "text": "Analyze this quiz/test screen capture. Determine if MCQ or TYPING question, find the correct answer, and output JSON strictly conforming to the schema."
                            }
                        ]
                    }
                ],
                "temperature": 0.1
            }

            resp = self._post_with_cancel(url, payload, headers, timeout=(8, 35), cancel_event=cancel_event)
            if resp is None or (cancel_event and cancel_event.is_set()):
                return {"success": False, "cancelled": True, "error": "Request cancelled"}
            if resp.status_code != 200:
                err_text = resp.text[:120]
                try:
                    err_json = resp.json()
                    err_text = err_json.get("message") or err_json.get("error", {}).get("message") or err_text
                except Exception:
                    pass
                return {"success": False, "error": f"Qwen API error ({resp.status_code}): {err_text}"}

            data = resp.json()
            choices = data.get("choices") or []
            raw_text = (choices[0].get("message", {}).get("content", "") if choices else "") or ""
            if not raw_text.strip():
                return {"success": False, "error": "Qwen returned an empty response."}
            parsed_data = self._parse_json_response(raw_text)
            return self._build_success_result(parsed_data, raw_text)

        except requests.exceptions.Timeout:
            return {"success": False, "error": "Qwen API timed out."}
        except requests.exceptions.ConnectionError:
            return {"success": False, "error": "Qwen endpoint unreachable (network/DNS error)."}
        except Exception as e:
            if cancel_event and cancel_event.is_set():
                return {"success": False, "cancelled": True, "error": "Request cancelled"}
            return {"success": False, "error": f"Qwen processing error: {str(e)[:120]}"}

    def _solve_gemini(self, pil_image: Image.Image, cancel_event: threading.Event | None = None) -> dict:
        """Solve using Gemini API."""
        if cancel_event and cancel_event.is_set():
            return {"success": False, "cancelled": True, "error": "Request cancelled"}
        if not self.api_key:
            return {"success": False, "error": "No Gemini API Key found. Open Settings (⚙) to enter it."}

        try:
            from google.genai import types

            if not self.gemini_client:
                self.gemini_client = self._create_gemini_client(timeout_ms=20000, attempts=1)

            config = types.GenerateContentConfig(
                system_instruction=self._get_system_instruction(),
                temperature=0.1,
                response_mime_type="application/json"
            )

            prompt = (
                "Analyze this quiz/test screen capture. Determine if it is an MCQ or a TYPING question, "
                "find the correct answer, and return the structured JSON result."
            )

            target_model = self.model or "gemini-3.5-flash-lite"
            try:
                response = self.gemini_client.models.generate_content(
                    model=target_model,
                    contents=[pil_image, prompt],
                    config=config
                )
            except Exception as gem_err:
                if cancel_event and cancel_event.is_set():
                    return {"success": False, "cancelled": True, "error": "Request cancelled"}
                if self._is_gemini_failover_error(str(gem_err)) and target_model != "gemini-3.5-flash-lite":
                    response = self.gemini_client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=[pil_image, prompt],
                        config=config
                    )
                else:
                    raise gem_err

            if cancel_event and cancel_event.is_set():
                return {"success": False, "cancelled": True, "error": "Request cancelled"}
            try:
                raw_text = (response.text or "") if response else ""
            except Exception:
                raw_text = ""
            if not raw_text.strip():
                return {"success": False, "error": "Gemini returned an empty or blocked response."}
            parsed_data = self._parse_json_response(raw_text)
            return self._build_success_result(parsed_data, raw_text)

        except Exception as e:
            if cancel_event and cancel_event.is_set():
                return {"success": False, "cancelled": True, "error": "Request cancelled"}
            return {"success": False, "error": f"Gemini error: {str(e)[:120]}"}

    def _parse_json_response(self, text: str) -> dict:
        """Clean and extract structured data from model output."""
        cleaned = text.strip()
        # 1. Check if model wrapped JSON in markdown code blocks anywhere in text
        fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
        candidate = fence_match.group(1).strip() if fence_match else cleaned

        # Strip remaining backticks if any
        if candidate.startswith("```json"):
            candidate = candidate[7:]
        elif candidate.startswith("```"):
            candidate = candidate[3:]
        if candidate.endswith("```"):
            candidate = candidate[:-3]
        candidate = candidate.strip()

        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            # 2. Try extracting the outer-most JSON object {...}
            try:
                first_brace = cleaned.find("{")
                last_brace = cleaned.rfind("}")
                if first_brace != -1 and last_brace > first_brace:
                    return json.loads(cleaned[first_brace:last_brace + 1])
            except Exception:
                pass

            # 3. Fallback to resilient regex field extraction
            type_match = re.search(r'"type"\s*:\s*"([^"]+)"', cleaned, re.IGNORECASE)
            ans_match = re.search(r'"correct_answer"\s*:\s*"([^"]+)"', cleaned, re.IGNORECASE)
            copy_match = re.search(r'"copy_text"\s*:\s*"([^"]+)"', cleaned, re.IGNORECASE)
            expl_match = re.search(r'"explanation"\s*:\s*"([^"]+)"', cleaned, re.IGNORECASE)
            summ_match = re.search(r'"question_summary"\s*:\s*"([^"]+)"', cleaned, re.IGNORECASE)
            conf_match = re.search(r'"confidence"\s*:\s*"?(\d+(?:\.\d+)?%?)"?', cleaned, re.IGNORECASE)

            ans = ans_match.group(1) if ans_match else cleaned[:100]
            copy_txt = copy_match.group(1) if copy_match else ans

            return {
                "type": (type_match.group(1) if type_match else "MCQ").upper(),
                "question_summary": summ_match.group(1) if summ_match else "Extracted question",
                "correct_answer": ans,
                "copy_text": copy_txt,
                "confidence": conf_match.group(1) if conf_match else None,
                "explanation": expl_match.group(1) if expl_match else ""
            }
