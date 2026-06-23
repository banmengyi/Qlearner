import unittest

from app.database import should_bootstrap_schema
from app.security import create_access_token, decode_access_token
from app.services.ai_service import normalize_structured_chat
from app.services.behavior_modes import normalize_mode_key
from app.services.knowledge_service import chunk_text, cosine_similarity, format_sources_context, normalize_text


class SchemaBootstrapTests(unittest.TestCase):
    def test_bootstrap_allowed_only_for_fresh_non_alembic_database(self):
        self.assertTrue(should_bootstrap_schema(set(), {"users", "chat_history"}))
        self.assertFalse(should_bootstrap_schema({"users"}, {"users", "chat_history"}))
        self.assertFalse(should_bootstrap_schema({"alembic_version"}, {"users", "chat_history"}))


class SecurityTests(unittest.TestCase):
    def test_access_token_round_trip(self):
        token = create_access_token(123)
        self.assertEqual(decode_access_token(token), "123")


class ChatStructureTests(unittest.TestCase):
    def test_normalize_structured_chat_fills_defaults(self):
        data = normalize_structured_chat(
            question="什么是操作系统的进程调度？",
            subject="操作系统",
            answer="进程调度是决定哪个进程获得 CPU 的机制。",
            structured={"topic": "进程调度"},
        )
        self.assertEqual(data["subject"], "操作系统")
        self.assertEqual(data["topic"], "进程调度")
        self.assertTrue(data["follow_ups"])
        self.assertTrue(data["pitfalls"])


class ModeTests(unittest.TestCase):
    def test_unknown_mode_falls_back_to_general(self):
        self.assertEqual(normalize_mode_key("unknown-mode"), "general")


class KnowledgeServiceTests(unittest.TestCase):
    def test_chunk_text_keeps_overlap_and_skips_empty_text(self):
        self.assertEqual(chunk_text("   \n\n  "), [])
        chunks = chunk_text("a" * 1300, chunk_size=500, overlap=50)
        self.assertGreaterEqual(len(chunks), 3)
        self.assertTrue(all(chunk for chunk in chunks))
        self.assertTrue(chunks[1].startswith("a" * 50))

    def test_cosine_similarity_scores_matching_vectors(self):
        self.assertAlmostEqual(cosine_similarity([1, 0], [1, 0]), 1.0)
        self.assertAlmostEqual(cosine_similarity([1, 0], [0, 1]), 0.0)
        self.assertEqual(cosine_similarity([1, 0], [1]), 0.0)

    def test_sources_context_includes_filename_page_and_content(self):
        context = format_sources_context(
            [
                {
                    "filename": "lesson.pdf",
                    "page_number": 3,
                    "content": normalize_text("  进程调度\n\n 是操作系统重点。 "),
                }
            ]
        )
        self.assertIn("lesson.pdf", context)
        self.assertIn("页码：3", context)
        self.assertIn("进程调度", context)


if __name__ == "__main__":
    unittest.main()
