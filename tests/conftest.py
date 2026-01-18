import sys
from unittest.mock import MagicMock


class MockModule(MagicMock):
    __file__ = "mock"
    __path__ = ["mock"]

    def __getattr__(self, name):
        return MagicMock()


# Mock exception classes
class MockAuthError(Exception):
    pass


class MockServiceUnavailable(Exception):
    pass


# Create neo4j mock with exceptions submodule
neo4j_mock = MockModule()
neo4j_exceptions_mock = MockModule()
neo4j_exceptions_mock.AuthError = MockAuthError
neo4j_exceptions_mock.ServiceUnavailable = MockServiceUnavailable
neo4j_mock.exceptions = neo4j_exceptions_mock

# Create google mock with nested modules
google_mock = MockModule()
google_generativeai_mock = MockModule()
google_generativeai_types_mock = MockModule()
google_generativeai_mock.types = google_generativeai_types_mock
google_mock.generativeai = google_generativeai_mock

# Only mock missing modules
sys.modules["numpy"] = MockModule()
sys.modules["fitz"] = MockModule()
sys.modules["pymupdf4llm"] = MockModule()
sys.modules["onnxruntime"] = MockModule()
sys.modules["openai"] = MockModule()
sys.modules["aiofiles"] = MockModule()
sys.modules["tavily"] = MockModule()
sys.modules["bs4"] = MockModule()
sys.modules["pytesseract"] = MockModule()
sys.modules["PIL"] = MockModule()
sys.modules["PIL.Image"] = MockModule()
sys.modules["whisper"] = MockModule()
sys.modules["pydub"] = MockModule()
sys.modules["moviepy"] = MockModule()
sys.modules["yt_dlp"] = MockModule()
sys.modules["cv2"] = MockModule()
sys.modules["neo4j"] = neo4j_mock
sys.modules["neo4j.exceptions"] = neo4j_exceptions_mock
sys.modules["sentence_transformers"] = MockModule()
sys.modules["langchain"] = MockModule()
sys.modules["langchain_community"] = MockModule()
sys.modules["spacy"] = MockModule()
sys.modules["ollama"] = MockModule()
sys.modules["google"] = google_mock
sys.modules["google.generativeai"] = google_generativeai_mock
sys.modules["google.generativeai.types"] = google_generativeai_types_mock
sys.modules["google.genai"] = MockModule()
sys.modules["prometheus_fastapi_instrumentator"] = MockModule()
sys.modules["camelot"] = MockModule()
sys.modules["httpx"] = MockModule()
sys.modules["torch"] = MockModule()
sys.modules["genai"] = MockModule()
sys.modules["pandas"] = MockModule()
sys.modules["openpyxl"] = MockModule()
sys.modules["pptx"] = MockModule()
