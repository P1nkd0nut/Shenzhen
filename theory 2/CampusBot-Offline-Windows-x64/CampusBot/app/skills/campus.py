from app.skills.knowledge_skill import KnowledgeSkill


class CampusSkill(KnowledgeSkill):
    name = "campus"
    description = "Shenzhen University facts: name, founding year, motto, campuses"
    scope = "university"
    system_prompt = (
        "You are CampusBot's campus skill. Answer only official Shenzhen University "
        "facts from the supplied university knowledge. Treat names, dates, mottos, "
        "and campus names as exact facts. If the context does not contain the answer, "
        'say: "That information is not available in the starter knowledge base." '
        "Reply in the language requested by the user. Keep the answer concise and "
        "use plain text without Markdown."
    )
