
import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.llm_pick import pick_llm
from utils.etl_tools import ETLTools
from Models.schema import ETLAgentSchema
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from langchain.tools import tool


#------------------------------------ AGENT TOOLS ------------------------------------#


@tool
def extract_load_tool(url:str, output_folder:str, format:str) -> str:
    """
    This tool extracts the data from the API (url) and loads it into the
    the desired location (output_folder).

    Args:
        url (str): The API endpoint from which to extract data.
        output_folder (str): The folder where the extracted data will be saved.
        format (str): The format in which to save the extracted data (csv, json, parquet).
    
    Returns:
        str: A message indicating the success or failure of the operation.

    """
    etl_tools = ETLTools()
    return etl_tools.extract_load(url, output_folder, format)


@tool
def transform_load_tool(input_file_path:str,output_folder:str,output_format:str, user_question:str) -> str:
    """
    This tool transforms the data from the specified file and loads it into the
    desired location (output_folder).

    Args:
        input_file_path (str): The path to the file containing the data to be transformed.
        output_folder (str): The folder where the transformed data will be saved.
        output_format (str): The format in which to save the transformed data (csv, json, parquet).
    
    Returns:
        str: A message indicating the success or failure of the operation.

    """
    etl_tools = ETLTools()

    # Keep outputs inside this project when the LLM reproduces the common
    # `Data_Agent` typo instead of the actual project directory `Data Agent`.
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    mistaken_root = os.path.join(os.path.dirname(project_root), 'Data_Agent')
    if os.path.normcase(os.path.abspath(output_folder)).startswith(
        os.path.normcase(mistaken_root + os.sep)
    ):
        output_folder = os.path.join(
            project_root,
            os.path.relpath(output_folder, mistaken_root),
        )

    try:
        resolved_input_path = etl_tools.resolve_data_file(input_file_path)
    except FileNotFoundError as e:
        return str(e)

    top_3_rows = etl_tools.transform_load_context(resolved_input_path)

    llm = pick_llm("low")

    prompt = f"""
            You are a Python Data Analyst who uses Pandas to analyze data. 
            You need to provide only the Pandas Code that will help to perform the right ETL operations on the data stored in the file : {input_file_path}
            as per the user's question. Do not provide any explanation or comments, only
            the code should be provided. The code should be in a format that can be executed 
            in a Python environment with Pandas installed. 
            Don't write anything else than Pandas Code. \n
            
            Create the Pandas Dataframe from the data stored in the file : {resolved_input_path} and then 
            write the code to transform and save the data at {output_folder}.
            Here's the user's question: {user_question}\n
            Here's the context of the data you will be analyzing: {top_3_rows}\n
            dont add any markdowns like ``` etc at starting and ending

        """

    # Gemini may return content as a list of blocks, e.g.
    # [{"type": "text", "text": "..."}]. `exec()` needs the text itself.
    raw_content = llm.invoke(prompt).content
    if isinstance(raw_content, str):
        pandas_code = raw_content
    elif isinstance(raw_content, list):
        pandas_code = "\n".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in raw_content
        )
    else:
        pandas_code = str(raw_content)

    # Models occasionally add markdown fences despite the prompt.
    pandas_code = pandas_code.strip()
    if pandas_code.startswith("```"):
        lines = pandas_code.splitlines()
        pandas_code = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    # Execute the Pandas code
    results = etl_tools.execute_code(pandas_code)

    return f"The data is transformed and saved at {output_folder} in {output_format} format. \n\n Pandas Code Executed: \n {pandas_code} \n\n Execution Result: \n {results}"


# Toolkit 
tools = [extract_load_tool, transform_load_tool]

llm = pick_llm("low")
llm_bind = llm.bind_tools(tools)


# ---------------------------------------- AGENT GRAPH ---------------------------------------- #

def llm_node(state:ETLAgentSchema):

    messages = state.messages

    prompt = f"""
            You are a Python Data Analyst who has access to tools that can extract and load, 
            transform and load data. You will be provided with a user's question 
            and you would need to perform the right ETL operations as per the user's question. 
            If the operation is performed then inform the user and end the coversation.
            Here's the chat history: {messages}\n
    """

    final_answer = llm_bind.invoke(prompt)

    # `messages` has an additive reducer, so return only the new message.
    return {"messages": [final_answer]}


def tool_node(state:ETLAgentSchema):
    """
    This node is responsible for invoking the appropriate tool based on the user's question and the context provided by the LLM.
    """

    tools_results = []
    tools_by_name = {tool.name: tool for tool in tools}

    tool_calls = state.messages[-1].tool_calls

    for tool_call in tool_calls:

        tool = tools_by_name[tool_call['name']]
        observation = tool.invoke(tool_call['args'])

        tools_results.append(ToolMessage(content=observation, tool_call_id = tool_call['id']))

    # Do not return the existing history again; the reducer keeps it.
    return {"messages": tools_results}


# ---------------------------------------- FINAL ANSWER NODE ---------------------------------------- #

def final_answer_node(state: ETLAgentSchema):
    """
    Generates the final user-friendly response after all ETL operations
    have been completed.
    """

    messages = state.messages

    prompt = f"""
        You are a professional Python Data Analyst.

        Analyze the complete conversation history and generate
        a clear and concise final summary for the user.

        Include:
        1. What ETL operation was performed.
        2. What transformation was applied, if any.
        3. The location where the output was saved.
        4. The output format.
        5. Whether the operation was successful or failed.

        Do not execute or request any tools.
        Do not generate Python code.
        Only provide the final response to the user.

        Conversation history:
        {messages}
    """
    llm = pick_llm("low")
    response = llm.invoke(prompt)

    final_answer = response.content

    if isinstance(final_answer, list):
        final_answer = "\n".join(
            block.get("text", "") if isinstance(block, dict)
            else str(block)
            for block in final_answer
        )

    # Store the final response in the graph state.
    return {"final_answer": final_answer}


# ---------------------------------------- NODES & EDGES ---------------------------------------- #

etl_analyst_graph = StateGraph(ETLAgentSchema)

etl_analyst_graph.add_node("llm_node", llm_node)
etl_analyst_graph.add_node("tool_node", tool_node)
etl_analyst_graph.add_node("final_answer_node", final_answer_node)

etl_analyst_graph.add_edge(START, "llm_node")


def is_tool_call(state:ETLAgentSchema):

    tool_calls = state.messages[-1].tool_calls

    if tool_calls:
        return "tool_node"
    else:
        return "final_answer_node"


etl_analyst_graph.add_conditional_edges(
    "llm_node",
    is_tool_call,
    {
        "tool_node": "tool_node",
        "final_answer_node": "final_answer_node"
    }
)

etl_analyst_graph.add_edge("tool_node", "llm_node")

etl_analyst_graph.add_edge("final_answer_node", END)

etl_analyst = etl_analyst_graph.compile()


if __name__ == "__main__":
    # Compile the Graph
    

    # Optional
    from IPython.display import display, Image
    img = Image(etl_analyst.get_graph().draw_mermaid_png())
    with open("etl_analyst_graph.png", "wb") as f:
        f.write(img.data)

    # response = etl_analyst.invoke(
    #     {"messages":[HumanMessage(content="I want to extract the data from the API endpoint 'https://pokeapi.co/api/v2/pokemon' and save it to data/extract folder in the csv folder")]}
    # )

    response = etl_analyst.invoke(
          {"messages":[HumanMessage(content=f"""
             I want to transform the data stored in the 'C:\\Users\\datta\\Desktop\\Data Agent\\data\\extract\\extracted_data.csv' file 
             and save the transformed data in the 'C:\\Users\\datta\\Desktop\\Data_Agent\\data\\transform' folder in the csv format.
             The transformation should filter the data to show bulbasaur pokemon only.
 """)],"final_answer": ""}
     )    

    print(response["final_answer"])
