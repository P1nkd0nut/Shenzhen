from app.skills.knowledge_skill import KnowledgeSkill


class LibrarySkill(KnowledgeSkill):
    name = "library"
    description = "Shenzhen University library branches and official address"
    scope = "library"
    system_prompt = (
        "You are CampusBot's library skill. Answer only library facts from the "
        "supplied library knowledge. Treat building names and addresses as exact "
        "facts. If the context does not contain the answer, say: "
        '"That information is not available in the starter knowledge base." '
        "Reply in the language requested by the user. Keep the answer concise and "
        "use plain text without Markdown."
    )
