import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import unittest

from app.config import settings
from app.knowledge.store import KnowledgeStore
from app.skills.campus import CampusSkill
from app.skills.fallback import FallbackSkill
from app.skills.library import LibrarySkill
from app.skills.translation import TranslationSkill
from tests.stubs import StubLLM


class TestRetrieval(unittest.TestCase):
    def setUp(self):
        self.store = KnowledgeStore()

    def test_known_topics_match(self):
        for question in [
            "What is Shenzhen University's motto?",
            "When was Shenzhen University founded?",
            "What are Shenzhen University's two campuses?",
            "Where is Shenzhen University Library?",
            "深圳大学是哪一年成立的?",
        ]:
            with self.subTest(question=question):
                self.assertTrue(self.store.lookup(question).matched)

    def test_unknown_topics_miss(self):
        for question in [
            "Who is the current president of Shenzhen University?",
            "Where is the International Office?",
            "What is the cafeteria menu today?",
        ]:
            with self.subTest(question=question):
                self.assertFalse(self.store.lookup(question).matched)

    def test_scope_isolation(self):
        library_context = self.store.lookup("Where is the library?", scope="library").context
        self.assertIn("library", library_context)
        self.assertNotIn("university", library_context)


class TestSkillMatching(unittest.TestCase):
    def setUp(self):
        self.store = KnowledgeStore()

    def test_campus_skill_matching(self):
        skill = CampusSkill(self.store)
        self.assertTrue(skill.matches("What is the SZU motto?"))
        self.assertTrue(skill.matches("When was Shenzhen University founded?"))
        self.assertTrue(skill.matches("Tell me about the campuses"))
        self.assertTrue(skill.matches("深圳大学的校训是什么？"))
        self.assertFalse(skill.matches("Where can I borrow a book?"))

    def test_library_skill_matching(self):
        skill = LibrarySkill(self.store)
        self.assertTrue(skill.matches("Where is the library?"))
        self.assertTrue(skill.matches("library branches"))
        self.assertTrue(skill.matches("图书馆地址"))
        self.assertFalse(skill.matches("What is the motto?"))

    def test_translation_skill_matching(self):
        skill = TranslationSkill()
        self.assertTrue(skill.matches("translate 'hello' into Chinese"))
        self.assertTrue(skill.matches("Translate this sentence"))
        self.assertTrue(skill.matches("把这句话翻译成英文"))
        self.assertFalse(skill.matches("Where is the library?"))
        self.assertFalse(skill.matches("请用中文介绍深圳大学"))
        self.assertFalse(skill.matches("What is the English name of SZU?"))

    def test_fallback_matching(self):
        self.assertTrue(FallbackSkill().matches("Any arbitrary statement"))


class TestSkillExecution(unittest.TestCase):
    def test_campus_skill_execution(self):
        skill = CampusSkill()
        llm = StubLLM("self-reliance, self-discipline, self-improvement")
        result = skill.execute("What is the motto?", llm)
        self.assertEqual(result.text, "self-reliance, self-discipline, self-improvement")
        self.assertEqual(llm.call_count, 1)
        self.assertIn("university", result.context)
        self.assertNotIn("library", result.context)

    def test_library_skill_execution(self):
        skill = LibrarySkill()
        llm = StubLLM("The main branch is Yuehai Campus.")
        result = skill.execute("Where is the library?", llm)
        self.assertEqual(result.text, "The main branch is Yuehai Campus.")
        self.assertEqual(llm.call_count, 1)

    def test_translation_skill_execution(self):
        skill = TranslationSkill()
        llm = StubLLM("欢迎来到深圳大学")
        result = skill.execute("Translate 'Welcome to Shenzhen University' into Chinese", llm)
        self.assertEqual(result.text, "欢迎来到深圳大学")
        self.assertEqual(llm.call_count, 1)
        self.assertFalse(result.verify_grounding)

    def test_fallback_never_calls_the_model(self):
        llm = StubLLM("This should never be produced.")
        result = FallbackSkill().execute("Where is the International Office?", llm)
        self.assertEqual(llm.call_count, 0)
        self.assertEqual(result.status, "refused")
        self.assertEqual(result.text, settings.REFUSAL_MESSAGE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
