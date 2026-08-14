import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import unittest
from unittest.mock import MagicMock
from app.skills.campus import CampusSkill
from app.skills.library import LibrarySkill
from app.skills.translation import TranslationSkill
from app.skills.default import DefaultSkill
from app.llm.client import LLMClient

class TestSkills(unittest.TestCase):
    def setUp(self):
        self.mock_llm = MagicMock(spec=LLMClient)

    def test_campus_skill_matching(self):
        skill = CampusSkill()
        self.assertTrue(skill.matches("What is the SZU motto?"))
        self.assertTrue(skill.matches("When was Shenzhen University founded?"))
        self.assertTrue(skill.matches("Tell me about the campuses"))
        self.assertTrue(skill.matches("深圳大学的校训是什么？"))
        self.assertFalse(skill.matches("Where can I borrow a book?"))

    def test_campus_skill_execution(self):
        skill = CampusSkill()
        self.mock_llm.query.return_value = "self-reliance, self-discipline, self-improvement"
        
        res = skill.execute("What is the motto?", self.mock_llm)
        self.assertEqual(res, "self-reliance, self-discipline, self-improvement")
        self.mock_llm.query.assert_called_once()

    def test_library_skill_matching(self):
        skill = LibrarySkill()
        self.assertTrue(skill.matches("Where is the library?"))
        self.assertTrue(skill.matches("library branches"))
        self.assertTrue(skill.matches("图书馆地址"))
        self.assertFalse(skill.matches("What is the motto?"))

    def test_library_skill_execution(self):
        skill = LibrarySkill()
        self.mock_llm.query.return_value = "The main branch is Yuehai Campus."
        
        res = skill.execute("Where is the library?", self.mock_llm)
        self.assertEqual(res, "The main branch is Yuehai Campus.")
        self.mock_llm.query.assert_called_once()

    def test_translation_skill_matching(self):
        skill = TranslationSkill()
        self.assertTrue(skill.matches("translate 'hello' into Chinese"))
        self.assertTrue(skill.matches("Translate this sentence"))
        self.assertTrue(skill.matches("把这句话翻译成英文"))
        self.assertFalse(skill.matches("Where is the library?"))

    def test_translation_skill_execution(self):
        skill = TranslationSkill()
        self.mock_llm.query.return_value = "欢迎来到深圳大学"
        
        res = skill.execute("Translate 'Welcome to Shenzhen University' into Chinese", self.mock_llm)
        self.assertEqual(res, "欢迎来到深圳大学")
        self.mock_llm.query.assert_called_once()

    def test_default_skill_matching(self):
        skill = DefaultSkill()
        self.assertTrue(skill.matches("Any arbitrary statement"))

if __name__ == "__main__":
    unittest.main()
