from agents.data_agent import data_agent
from langchain_core.messages import HumanMessage

if __name__ == "__main__":
    human_input=input("Enter your question: ")
    response = data_agent.invoke(
        {"messages":[HumanMessage(content=human_input)],
         "route_response": ""
         ,"final_answer": ""}
    )

    print(response["final_answer"])