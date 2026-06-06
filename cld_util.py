import requests
from pdf_utils import read_pdf
from dotenv import load_dotenv
load_dotenv()
import os
from langchain.text_splitter import CharacterTextSplitter
from langchain_community.vectorstores.faiss import FAISS
from langchain_openai import ChatOpenAI,OpenAIEmbeddings
import json
from langchain.agents import AgentType, initialize_agent
from langchain.agents import Tool
from langchain.chains import RetrievalQA

openai_api_key = os.getenv('OPENAI_API_KEY')

def query_pdf_url_cld(data):

    url = data.pdf_url
    query = data.query
    institute_name = data.institute_name

    try:
        response = requests.get(url)
        name = "_".join(institute_name.split())
        fileName = f"{name}.pdf"
        if response.status_code == 200:
            with open(fileName, 'wb') as f:
                f.write(response.content)

            raw_text = read_pdf(fileName)

            llm = ChatOpenAI(
            temperature=0,
            model="gpt-4-turbo-preview",
            )

            tools = []
            embeddings = OpenAIEmbeddings(api_key=openai_api_key)


            text_splitter = CharacterTextSplitter(
                    separator = "\n",
                    chunk_size = 1000,
                    chunk_overlap  = 200,
                    length_function = len,
                )
            texts = text_splitter.split_text(raw_text)

            retriever = FAISS.from_texts(texts=texts, embedding=embeddings).as_retriever()
            tools.append(
                Tool(
                    name=name,
                    description=f"useful when you want to answer questions about {name}",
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
            

            if os.path.exists("./output.pdf"):
                os.remove('./output.pdf')
        
            if os.path.exists(f"./{fileName}"):
                os.remove(f"./{fileName}")

            return result['output']

    except Exception as e:
        errResponse = f'Error occured while querying PDF: {e}'
        print(errResponse)
        return errResponse
