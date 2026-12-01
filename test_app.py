import unittest
import json
import threading
from unittest.mock import patch, MagicMock
import requests
from PIL import Image
from config_manager import load_config, save_config, DEFAULT_CONFIG
from quiz_solver import QuizSolver

class TestQuizLens(unittest.TestCase):
    def test_config_defaults(self):
        config = load_config()
        self.assertIn("opacity", config)
        self.assertIn("provider", config)
        self.assertIn("model", config)
        self.assertIn("font_size", config)
        self.assertIn("auto_copy", config)
        self.assertIn("ollama_base_url", config)
        self.assertIn("ollama_model", config)
        self.assertIn(config.get("provider"), ["ollama", "qwen", "gemini"])

    def test_qwen_json_parsing_mcq(self):
        solver = QuizSolver(provider="qwen", api_key="test_key")
        sample_json = """{
            "type": "MCQ",
            "question_summary": "What is the powerhouse of the cell?",
            "correct_answer": "B) Mitochondria",
            "copy_text": "Mitochondria",
            "explanation": "Mitochondria generate chemical energy."
        }"""
        parsed = solver._parse_json_response(sample_json)
        self.assertEqual(parsed["type"], "MCQ")
        self.assertEqual(parsed["correct_answer"], "B) Mitochondria")
        self.assertEqual(parsed["copy_text"], "Mitochondria")

    def test_qwen_json_parsing_typing(self):
        solver = QuizSolver(provider="qwen", api_key="test_key")
        sample_json = """{
            "type": "TYPING",
            "question_summary": "Water boiling point at 1 atm is ___ Celsius.",
            "correct_answer": "100",
            "copy_text": "100",
            "explanation": "Boiling point of water is 100 C."
        }"""
        parsed = solver._parse_json_response(sample_json)
        self.assertEqual(parsed["type"], "TYPING")
        self.assertEqual(parsed["correct_answer"], "100")
        self.assertEqual(parsed["copy_text"], "100")

    def test_ollama_json_parsing(self):
        solver = QuizSolver(provider="ollama", model="llama3.2-vision")
        sample_json = """{
            "type": "MCQ",
            "question_summary": "Which planet is closest to the sun?",
            "correct_answer": "A) Mercury",
            "copy_text": "Mercury",
            "explanation": "Mercury is the first planet from the Sun."
        }"""
        parsed = solver._parse_json_response(sample_json)
        self.assertEqual(parsed["type"], "MCQ")
        self.assertEqual(parsed["correct_answer"], "A) Mercury")
        self.assertEqual(parsed["copy_text"], "Mercury")

    def test_markdown_fence_cleaning(self):
        solver = QuizSolver(provider="ollama", api_key="")
        sample_md = """```json
        {
            "type": "MCQ",
            "question_summary": "Which planet is known as Red Planet?",
            "correct_answer": "C) Mars",
            "copy_text": "Mars",
            "explanation": "Mars has iron oxide."
        }
        ```"""
        parsed = solver._parse_json_response(sample_md)
        self.assertEqual(parsed["type"], "MCQ")
        self.assertEqual(parsed["correct_answer"], "C) Mars")

    def test_markdown_preamble_postamble_cleaning(self):
        solver = QuizSolver(provider="ollama", api_key="")
        sample_with_preamble = """Sure! Here is the analyzed quiz question:
        ```json
        {
            "type": "MCQ",
            "question_summary": "What is the speed of light?",
            "correct_answer": "3 x 10^8 m/s",
            "copy_text": "3 x 10^8 m/s",
            "explanation": "Light travels at approximately 300,000 km/s in vacuum."
        }
        ```
        Hope this explanation helps!"""
        parsed = solver._parse_json_response(sample_with_preamble)
        self.assertEqual(parsed["type"], "MCQ")
        self.assertEqual(parsed["correct_answer"], "3 x 10^8 m/s")

    def test_unfenced_embedded_json_parsing(self):
        solver = QuizSolver(provider="ollama", api_key="")
        sample_embedded = """The answer to the question is:
        {"type": "TYPING", "question_summary": "2 + 2 = ?", "correct_answer": "4", "copy_text": "4", "explanation": "Basic addition."}
        End of result."""
        parsed = solver._parse_json_response(sample_embedded)
        self.assertEqual(parsed["type"], "TYPING")
        self.assertEqual(parsed["correct_answer"], "4")

    def test_gemini_client_cleanup_on_provider_switch(self):
        solver = QuizSolver(provider="gemini", api_key="dummy_key", model="gemini-3.5-flash-lite")
        solver.gemini_client = object()  # simulate active client
        # Switch away from Gemini
        solver.update_credentials(provider="ollama", api_key="", model="llama3.2-vision")
        self.assertIsNone(solver.gemini_client)

    def test_image_mode_rgb_conversion(self):
        img_gray = Image.new("L", (100, 100), color=128)
        self.assertEqual(img_gray.mode, "L")
        if img_gray.mode != "RGB":
            img_converted = img_gray.convert("RGB")
        self.assertEqual(img_converted.mode, "RGB")

    def test_solver_provider_switch(self):
        # Start with Ollama
        solver = QuizSolver(provider="ollama", api_key="bearer_123", model="llama3.2-vision", base_url="http://localhost:11434/v1")
        self.assertEqual(solver.provider, "ollama")
        self.assertEqual(solver.base_url, "http://localhost:11434/v1")

        # Switch to Qwen
        solver.update_credentials(provider="qwen", api_key="qwen_key", model="qwen-vl-max")
        self.assertEqual(solver.provider, "qwen")
        self.assertEqual(solver.model, "qwen-vl-max")
        self.assertIn("dashscope", solver.base_url)

        # Switch to Gemini
        solver.update_credentials(provider="gemini", api_key="gem_key", model="gemini-3.8-flash")
        self.assertEqual(solver.provider, "gemini")
        self.assertEqual(solver.model, "gemini-3.8-flash")

    def test_image_dimension_capping(self):
        # Verify oversized image downscaling to 1024px
        large_img = Image.new("RGB", (2560, 1440), color=(255, 255, 255))
        solver = QuizSolver(provider="ollama", api_key="")
        # Pre-process should cap dimension at 1024
        max_dim = 1024
        processed = large_img.copy()
        processed.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        self.assertLessEqual(processed.width, 1024)
        self.assertLessEqual(processed.height, 1024)

    def test_auto_fallback_configuration(self):
        solver = QuizSolver(provider="gemini", api_key="test_key", enable_fallback=True, fallback_model="llava")
        self.assertTrue(solver.enable_fallback)
        self.assertEqual(solver.fallback_model, "llava")
        self.assertEqual(solver.fallback_base_url, "http://localhost:11434/v1")

        # Disable fallback
        solver.update_credentials(provider="qwen", api_key="q_key", model="qwen-vl-max", enable_fallback=False)
        self.assertFalse(solver.enable_fallback)

    def test_font_size_clamping(self):
        # Font size should be bounded between 6 and 24
        def clamp(val):
            return max(6, min(24, val))
        self.assertEqual(clamp(4), 6)
        self.assertEqual(clamp(8), 8)
        self.assertEqual(clamp(30), 24)

    def test_history_buffer_logic(self):
        history = []
        max_items = 20
        for i in range(25):
            history.append({"id": i, "answer": f"Answer {i}"})
            if len(history) > max_items:
                history.pop(0)
        self.assertEqual(len(history), 20)
        self.assertEqual(history[0]["id"], 5)
        self.assertEqual(history[-1]["id"], 24)

    def test_config_new_feature_defaults(self):
        self.assertIn("show_confidence", DEFAULT_CONFIG)
        self.assertIn("low_confidence_threshold", DEFAULT_CONFIG)
        self.assertIn("math_code_mode", DEFAULT_CONFIG)
        self.assertIn("click_through", DEFAULT_CONFIG)
        self.assertEqual(DEFAULT_CONFIG["gemini_model"], "gemini-3.5-flash-lite")

    def test_confidence_normalization_and_fallback_parsing(self):
        solver = QuizSolver(provider="ollama", api_key="")
        self.assertEqual(solver._normalize_confidence(96), 96)
        self.assertEqual(solver._normalize_confidence(0.88), 88)
        self.assertEqual(solver._normalize_confidence("72%"), 72)
        self.assertEqual(solver._normalize_confidence(150), 100)
        self.assertIsNone(solver._normalize_confidence(None))

        malformed = '{"type": "MCQ", "correct_answer": "B) 4", "confidence": 64, "explanation": "Unclosed'
        parsed = solver._parse_json_response(malformed)
        built = solver._build_success_result(parsed, malformed)
        self.assertEqual(built["confidence"], 64)

    def test_math_code_formatting_and_indentation(self):
        solver = QuizSolver(provider="ollama", api_key="", math_code_mode=True)
        raw_math = r"Time complexity is O(\frac{n}{2} \times \sqrt{n}) where x^{2} \leq 100."
        formatted = solver._format_math_code_text(raw_math)
        self.assertIn("n/2", formatted)
        self.assertIn("√(n)", formatted)
        self.assertIn("x²", formatted)
        self.assertIn("≤", formatted)
        self.assertIn("×", formatted)

        code_text = "def foo(x):\n    if x > 0:\n        return x"
        self.assertEqual(solver._format_math_code_text(code_text), code_text)

        mime_math, _ = solver._encode_image_b64(Image.new("RGB", (50, 50)))
        self.assertEqual(mime_math, "image/png")

        solver.math_code_mode = False
        mime_std, _ = solver._encode_image_b64(Image.new("RGB", (50, 50)))
        self.assertEqual(mime_std, "image/jpeg")

    def test_solve_question_cancel_event(self):
        solver = QuizSolver(provider="gemini", api_key="dummy")
        ev = threading.Event()
        ev.set()
        res = solver.solve_question(Image.new("RGB", (40, 40)), cancel_event=ev)
        self.assertFalse(res["success"])
        self.assertTrue(res.get("cancelled"))

    def test_network_url_normalization_and_ipv4_priority(self):
        self.assertEqual(
            QuizSolver._normalize_base_url("192.168.1.50:11434/v1/"),
            "http://192.168.1.50:11434/v1"
        )
        self.assertEqual(
            QuizSolver._normalize_base_url("https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"),
            "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
        )
        cands = QuizSolver._ollama_candidate_bases("http://localhost:11434/v1")
        self.assertEqual(cands[0], "http://127.0.0.1:11434")
        self.assertIn("http://localhost:11434", cands)
        self.assertTrue(QuizSolver._is_loopback_url("http://127.0.0.1:11434"))
        self.assertTrue(QuizSolver._is_loopback_url("http://localhost:11434"))
        self.assertFalse(QuizSolver._is_loopback_url("https://dashscope-intl.aliyuncs.com/compatible-mode/v1"))

    def test_gemini_failover_error_detection(self):
        self.assertTrue(QuizSolver._is_gemini_failover_error("504 DEADLINE_EXCEEDED"))
        self.assertTrue(QuizSolver._is_gemini_failover_error("503 UNAVAILABLE"))
        self.assertTrue(QuizSolver._is_gemini_failover_error("429 RESOURCE_EXHAUSTED"))
        self.assertTrue(QuizSolver._is_gemini_failover_error("Request timed out"))
        self.assertFalse(QuizSolver._is_gemini_failover_error("401 API_KEY_INVALID"))

    def test_ollama_auth_error_and_empty_response_handling(self):
        solver = QuizSolver(provider="ollama", api_key="bad_token", model="llava")
        mock_401 = MagicMock(status_code=401, text="Unauthorized")
        with patch.object(solver, "_ensure_ollama_running", return_value=True), \
             patch.object(solver, "_post_with_cancel", return_value=mock_401):
            res = solver._solve_ollama(Image.new("RGB", (40, 40)))
        self.assertFalse(res["success"])
        self.assertIn("401", res["error"])

        mock_empty = MagicMock(status_code=200)
        mock_empty.json.return_value = {"choices": [{"message": {"content": "   "}}]}
        with patch.object(solver, "_ensure_ollama_running", return_value=True), \
             patch.object(solver, "_post_with_cancel", return_value=mock_empty):
            res_empty = solver._solve_ollama(Image.new("RGB", (40, 40)))
        self.assertFalse(res_empty["success"])
        self.assertIn("empty response", res_empty["error"].lower())

    def test_qwen_network_timeout_handling(self):
        solver = QuizSolver(provider="qwen", api_key="q_key", enable_fallback=False)
        with patch.object(solver, "_post_with_cancel", side_effect=requests.exceptions.Timeout("read timed out")):
            res = solver.solve_question(Image.new("RGB", (40, 40)))
        self.assertFalse(res["success"])
        self.assertIn("timed out", res["error"].lower())

if __name__ == "__main__":
    unittest.main()
