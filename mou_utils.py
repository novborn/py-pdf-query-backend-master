import os
import json
import re
from langchain_openai import OpenAIEmbeddings, AzureChatOpenAI
from langchain.agents import AgentType, initialize_agent
from langchain.agents import Tool
from langchain.chains import RetrievalQA
from langchain_community.vectorstores.faiss import FAISS
from supabase import create_client
from dotenv import load_dotenv
load_dotenv()


supabase_client_url = os.getenv('SUPABASE_CLIENT_URL')
supabase_client_api_key = os.getenv('SUPABASE_CLIENT_API_KEY')
openai_api_key = os.getenv('OPENAI_API_KEY')
azure_key=os.getenv('AZURE_OPENAI_KEY')
azure_url=os.getenv('AZURE_OPENAI_ENDPOINT')

supabase = create_client(supabase_client_url, supabase_client_api_key)

def remove_special_characters(input_string):
    # Define a regex pattern to match special characters
    pattern = r'[^a-zA-Z0-9\s]'  # This pattern matches any character that is not a letter, digit, or whitespace

    # Replace special characters with underscores
    output_string = re.sub(pattern, '_', input_string)

    return output_string

def strip_to_length(string, length):
    if len(string) <= length:
        return string
    else:
        return string[:length]

queries = [
    'What is the contract value in the agreement?',
    'What is the Variable Service Fee in the agreement?',
    'List the payment terms in the agreement?',
    'List Annexure A payment terms in the agreement?',
    'List Annexure C payment terms in the agreement?'
]

def fetch_output(doc,database,query):

    llm = AzureChatOpenAI(
                    openai_api_key=azure_key,
                    azure_endpoint=azure_url,
                    openai_api_version="2023-03-15-preview",
                    temperature=0,
                    model_name="gpt-4o-mini",
                )

    tools = []
    embeddings = OpenAIEmbeddings(api_key=openai_api_key)

    texts = doc['content']
    file_name = doc['metadata']['name'] if database == 'finance' else doc['metadata']['s3_file_name']
    year = doc['metadata']['doc_year']
    file_name = "_".join(file_name.split(" "))
    file_name = remove_special_characters(file_name)
    file_name = strip_to_length(file_name, 55)
    if "_" == file_name[-1]:
        file_name = file_name[:-2]
    file_name = f"{file_name}_{year}" if database == 'finance' else f'{file_name}'
    texts = json.loads(texts)

    retriever = FAISS.from_texts(texts=texts, embedding=embeddings).as_retriever()
    tools.append(
        Tool(
            name=file_name,
            description=f"useful when you want to answer questions about {file_name}",
            func=RetrievalQA.from_chain_type(llm=llm, retriever=retriever),
        )
    )

    agent = initialize_agent(
        agent=AgentType.OPENAI_FUNCTIONS,
        tools=tools,
        llm=llm,
        verbose=True,
    )

    result = agent({"input": query})
    return result['output']

def save_mou_output_in_db(item):
    res = supabase.table("finance").select("*").execute()
    total_docs = res.data
    count = 0

    for doc in total_docs:
        for query in queries:
            try:
                count = count + 1
                output = fetch_output(doc, 'finance', query)
                supabase.table('mou_output').insert({
                    "id" : count,
                    "mou_name" : doc['metadata']['name'],
                    "query" : query,
                    "output" : output
                }).execute()
            except Exception as e:
                print("Failed", str(e))

    return "Done"

            
