"""Offline provider contract tests in the optional CLI environment."""

from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock

from rag_engine.generator import REFUSAL_TEXT, GroundedResponder


class Contract(TestCase):
    def test_selection(self):
        cfg = SimpleNamespace(
            gemini_api_key="fake", min_rerank_score=0, gemini_model="stub"
        )
        responder = GroundedResponder(Mock(), cfg)
        responder._client = Mock()
        send = responder._client.models.generate_content

        def run():
            return responder.answer_from_chunks(
                "When?", [{"page": 3, "text": "Apply by Friday.", "rerank_score": 1}]
            )

        send.return_value.text = '{"index":0,"quote":"Friday"}'
        self.assertEqual(run(), "Gemini selection · page 3\nFriday")
        send.return_value.text = '{"index":0,"quote":""}'
        self.assertEqual(run(), REFUSAL_TEXT)
        for text in [
            "{}",
            '{"index":1,"quote":"Friday"}',
            '{"index":0,"quote":"Sunday"}',
            '{"index":0,"quote":"Friday","page":4}',
        ]:
            send.return_value.text = text
            self.assertTrue(run().startswith("Retrieval only"))
        send.side_effect = TimeoutError()
        self.assertTrue(run().startswith("Retrieval only"))
        cfg.gemini_api_key = ""
        self.assertTrue(run().startswith("Retrieval only"))


if __name__ == "__main__":
    main()
