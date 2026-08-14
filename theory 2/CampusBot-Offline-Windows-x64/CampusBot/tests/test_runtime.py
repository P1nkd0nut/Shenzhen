import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import unittest
from app.runtime.router import SkillRouter
from app.skills.campus import CampusSkill
from app.skills.library import LibrarySkill
from app.skills.translation import TranslationSkill
from app.skills.default import DefaultSkill

class TestRuntime(unittest.TestCase):
    def setUp(self):
        self.router = SkillRouter()

    def test_router_single_skill_campus(self):
        skills = self.router.route("What is the motto of Shenzhen University?")
        self.assertEqual(len(skills), 1)
        self.assertIsInstance(skills[0], CampusSkill)

    def test_router_single_skill_library(self):
        skills = self.router.route("Where are the library branches?")
        self.assertEqual(len(skills), 1)
        self.assertIsInstance(skills[0], LibrarySkill)

    def test_router_single_skill_translation(self):
        skills = self.router.route("Translate this text please")
        self.assertEqual(len(skills), 1)
        self.assertIsInstance(skills[0], TranslationSkill)

    def test_router_fallback_to_default(self):
        skills = self.router.route("Who is the prime minister of Canada?")
        self.assertEqual(len(skills), 1)
        self.assertIsInstance(skills[0], DefaultSkill)

    def test_router_skill_composition(self):
        # Cooperating skills (motto retrieval + translation) (Bonus 3)
        skills = self.router.route("What is the motto of SZU and translate it to Chinese")
        self.assertEqual(len(skills), 2)
        self.assertIsInstance(skills[0], CampusSkill)
        self.assertIsInstance(skills[1], TranslationSkill)

        # Cooperating skills (library retrieval + translation)
        skills = self.router.route("Where is the library and translate it to Chinese")
        self.assertEqual(len(skills), 2)
        self.assertIsInstance(skills[0], LibrarySkill)
        self.assertIsInstance(skills[1], TranslationSkill)

if __name__ == "__main__":
    unittest.main()
