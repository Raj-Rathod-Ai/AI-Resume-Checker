from langgraph_workflow import app


# ==================================================
# CHAT APPLICATION
# ==================================================

messages = []


while True:

    user_input = input("\nYou: ").strip()

    if user_input.lower() in ["exit", "quit"]:
        print("Goodbye!")
        break

    if not user_input:
        continue

    messages.append({
        "role": "user",
        "content": user_input
    })

    try:

        result = app.invoke({
            "messages": messages
        })

        messages = result["messages"]

        print("\nAI:", messages[-1].content)

    except Exception as e:

        print(f"\nApplication error: {e}")