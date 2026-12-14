import os
import unittest
from unittest.mock import patch
import agent
import ingest
from analyzer import Report


class Retrieval(unittest.TestCase):
    @patch("ingest.collection")
    def test_empty(self, c):
        c.return_value.count.return_value = 0
        self.assertEqual(ingest.search("WBC", "meaning"), [])
        self.assertIn(
            "No matching", agent.route("What is WBC?", Report(), [])["answer"]
        )

    def test_local(self):
        self.assertGreater(ingest.collection().count(), 0, "Run python ingest.py first")
        history = []
        reply = agent.route("What does WBC mean?", Report(), history)
        self.assertIn("white blood cell count", reply["answer"])
        self.assertEqual(reply["sources"][0]["topic"], "WBC")
        self.assertIn(
            "white blood",
            agent.route("Tell me more about it", Report(), history)["answer"],
        )

    def test_all_topics(self):
        for topic in agent.TOPICS:
            self.assertTrue(ingest.search(topic, "definition"), topic)

    @patch.dict(os.environ, GROQ_API_KEY="fake")
    @patch("agent.Groq")
    def test_groq(self, client):
        call = client.return_value.chat.completions.create
        result = call.return_value.choices.__getitem__.return_value.message
        result.content = '{"sentences":[0,1],"questions":[0,2]}'
        q = "What does WBC mean? private-id-12345"
        agent.route(q, Report(), [], False)
        call.assert_not_called()
        a = agent.route(q, Report(), [], True)
        self.assertIn("Groq", a["mode"])
        self.assertNotIn("12345", str(call.call_args))
        result.content = '{"sentences":[9999],"questions":[0,2]}'
        a = agent.route(q, Report(), [], True)
        self.assertIn("Local", a["mode"])
        self.assertNotIn("9999", a["answer"])
        call.side_effect = RuntimeError("offline")
        self.assertIn("Local", agent.route(q, Report(), [], True)["mode"])


if __name__ == "__main__":
    unittest.main()
