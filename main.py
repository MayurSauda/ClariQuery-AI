# C:\Users\mayur\OneDrive\Coding files\Project\TextToSqlWithClarificationEngine
from src.pipeline import answer_question

print("Ask a question about your data (type 'exit' to quit).")


def show(result):
    if result["status"] == "success":
        print("SQL:", result["sql"])
        print(result["table"])
    elif result["status"] == "unanswerable":
        print("That information is not available in the database.")
    else:
        print("Sorry, I could not answer that.")
        print("Last SQL:", result["sql"])
        print("Problem:", result["message"])


while True:
    question = input("\nQuestion: ").strip()
    if question.lower() in ("exit", "quit"):
        break

    result = answer_question(question)

    if result["status"] == "clarify":
        print("Assistant:", result["message"])
        reply = input("Your answer: ").strip()
        full_question = (
            f"{question}. Clarification asked: {result['message']} "
            f"User answered: {reply}"
        )
        result = answer_question(full_question, skip_clarify=True)

    show(result)