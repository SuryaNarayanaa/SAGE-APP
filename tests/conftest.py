import sys
from unittest.mock import MagicMock


class MockModule(MagicMock):
    __file__ = "mock"
    __path__ = ["mock"]

    def __getattr__(self, name):
        return MagicMock()


# Only mock missing modules
sys.modules["numpy"] = MockModule()
sys.modules["fitz"] = MockModule()
sys.modules["pymupdf4llm"] = MockModule()
sys.modules["onnxruntime"] = MockModule()
sys.modules["openai"] = MockModule()
sys.modules["aiofiles"] = MockModule()
sys.modules["tavily"] = MockModule()
