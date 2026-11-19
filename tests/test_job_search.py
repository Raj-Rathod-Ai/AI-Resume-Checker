import json
import os
import unittest
from unittest.mock import Mock, patch

from app import parse_search_results
from tools import get_latest_information


class JobSearchTests(unittest.TestCase):
    def test_parses_job_results_and_rejects_non_web_urls(self):
        results = parse_search_results(json.dumps({
            "provider": "ddgs",
            "results": [
                {
                    "title": "AI Engineer",
                    "href": "https://jobs.example.test/ai",
                    "body": "Python and machine learning.",
                },
                {
                    "title": "Unsafe link",
                    "href": "javascript:alert(1)",
                    "body": "Not a web result.",
                },
            ],
        }))

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "AI Engineer")
        self.assertEqual(results[0]["url"], "https://jobs.example.test/ai")
        self.assertEqual(results[0]["summary"], "Python and machine learning.")

    def test_ddgs_search_works_without_a_tavily_key(self):
        search_client = Mock()
        search_client.text.return_value = iter([{
            "title": "AI Engineer",
            "href": "https://jobs.example.test/ai",
            "body": "Role details",
        }])
        ddgs_factory = Mock()
        ddgs_factory.return_value.__enter__ = Mock(return_value=search_client)
        ddgs_factory.return_value.__exit__ = Mock(return_value=False)

        with patch.dict(os.environ, {"TAVILY_API_KEY": ""}), patch(
            "tools.DDGS", ddgs_factory
        ):
            result = json.loads(
                get_latest_information.invoke({"query": "AI Engineer jobs"})
            )

        self.assertEqual(result["provider"], "ddgs")
        self.assertEqual(result["results"][0]["title"], "AI Engineer")
        ddgs_factory.assert_called_once_with(timeout=12)


if __name__ == "__main__":
    unittest.main()
