import os
import json
import re
import httpx
from langchain.agents import Tool
from langchain.chains import RetrievalQA
from langchain_community.vectorstores.faiss import FAISS
from langchain_openai import ChatOpenAI, OpenAIEmbeddings, AzureChatOpenAI
from langchain.agents import AgentType, initialize_agent
import boto3
import openai
from botocore.client import Config
from langchain.text_splitter import CharacterTextSplitter
# from elastic_search import query_data
# from constants import elasticsearch_index_name
from supabase import create_client
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime
from pdf_ocr_utils import read_pdf
from langchain.chains.question_answering import load_qa_chain
from langchain.llms import OpenAI, AzureOpenAI
from openai_utils import callFunc


supabase_client_url = os.getenv('SUPABASE_CLIENT_URL')
supabase_client_api_key = os.getenv('SUPABASE_CLIENT_API_KEY')
openai_api_key = os.getenv('OPENAI_API_KEY')
aws_access_key=os.getenv('AWS_ACCESS_KEY')
aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY')
aws_region=os.getenv('AWS_REGION')

azure_key=os.getenv('AZURE_OPENAI_KEY')
azure_url=os.getenv('AZURE_OPENAI_ENDPOINT')

supabase = create_client(supabase_client_url,supabase_client_api_key)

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

async def get_all_pdf(database):
    try:
        # data = query_data(index_name=elasticsearch_index_name,query_string=search_string)
        api_key = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imd1bmx4cGNkenhucnFudG56am5sIiwicm9sZSI6ImFub24iLCJpYXQiOjE3MDk0ODEzMTgsImV4cCI6MjAyNTA1NzMxOH0.GX41OzmmlwLhu7d-B9tPrZ1eJIN1F4kKqtTuyYpmwqo'  # Replace 'your_api_key_here' with your actual API key
        headers = {'apikey': api_key}
        async with httpx.AsyncClient() as client:
            response = await client.get(f'https://gunlxpcdzxnrqntnzjnl.supabase.co/rest/v1/{database}?select=metadata,id', headers=headers)
            all_data = response.text

            all_data = json.loads(all_data)

            actual_content = []

            for doc in all_data:
                actual_content.append({
                    "year": doc['metadata']['doc_year'],
                    "name": doc['metadata']['name'] if database == 'finance' else doc['metadata']['institute_name'],
                    "id" : doc['id'],
                    **doc['metadata']
                })
            return actual_content
    except Exception as e:
        error_message = "Error while Fetching All Documents: {}".format(e)
        print(error_message)
        return error_message

def query_doc(query, ids, database):

    print(f"Need to query in Database : {database}")
    print(f"Query: {query}")

    if database == 'college':
        query = f"{query} if found in any of the documents provided."

    try:
            llm = AzureChatOpenAI(
                    openai_api_key=azure_key,
                    azure_endpoint=azure_url,
                    openai_api_version="2023-03-15-preview",
                    temperature=0,
                    model_name="gpt-4o-mini",
                )

            tools = []
            embeddings = OpenAIEmbeddings(api_key=openai_api_key)

            for id in ids:
                response = supabase.table(database).select("*").eq('id', id).execute()
                all_data = response.data

                for doc in all_data:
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
    except Exception as e:
        errorMessage = f"Error While Searching PDF: {e}"
        print(errorMessage)
        return errorMessage
    
def get_presigned_url(s3_path):

    key = s3_path.split('.com')[1][1:]
    s3 = boto3.client('s3',aws_access_key_id=aws_access_key, aws_secret_access_key=aws_secret_access_key, config=Config(signature_version='s3v4'), region_name=aws_region)

    presigned_url = s3.generate_presigned_url(
            'get_object',
            Params={'Bucket': "cld-finance-staging", 'Key': key},
            ExpiresIn=86400
    )

    return presigned_url

def upload_pdf_to_s3(file_path, bucket_name, object_key):
    s3_client = boto3.client('s3',aws_access_key_id=aws_access_key, aws_secret_access_key=aws_secret_access_key)

    try:
        s3_client.upload_file(file_path, bucket_name, object_key)
        url = f"https://{bucket_name}.s3.amazonaws.com/{object_key}"
        return url
    except Exception as e:
        print(f"Error uploading file to S3: {e}")
        return None


def addToS3andSavePDFinSupabase(filepath, instituteId,instituteName,pdfUrl):
    try:
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        file_name_without_extension = os.path.splitext(filepath)[0]
        new_file_name = f"{file_name_without_extension}_{timestamp}.pdf"

        bucket_name = 'cld-data-extraction'
        object_key = new_file_name

        url = upload_pdf_to_s3(file_path=filepath, bucket_name=bucket_name, object_key=object_key)

        data = {}
        data['institute_id'] = instituteId
        data['institute_name'] = instituteName
        data['institute_url'] = ""
        data['institute_brochure_url'] = pdfUrl if pdfUrl else url
        data['s3_file_link'] = url
        data['s3_file_name'] = object_key.split("/")[-1]

        raw_text = read_pdf(file_path=f"./{filepath}")

        database = 'college'

        text_splitter = CharacterTextSplitter(
                separator = "\n",
                chunk_size = 1000,
                chunk_overlap  = 200,
                length_function = len,
            )
        texts = text_splitter.split_text(raw_text)

        response = openai.embeddings.create(input=texts,model="text-embedding-ada-002")
        embeddings = response.data[0].embedding

        res = supabase.table(database).select('id').order(column="id", desc=True).limit(1).execute()
        last_row_id = res.data[0]['id']
        

        supabase.table(database).insert({
            "id" : last_row_id + 1,
            "content" : texts,
            "embedding": embeddings,
            "metadata" : {
                "doc_year" : "null",
                **data
            }
        }).execute()
        print(f"Added file {filepath} to {database}")

        if os.path.exists("./output.pdf"):
            os.remove('./output.pdf')
        
        if os.path.exists(f"./{filepath}"):
            os.remove(f"./{filepath}")

        return "Added File Successfully"
    except Exception as e:
        errorMsg = f"Error while adding pdf: {e}"
        return errorMsg

def fetch_tagged_pdf(id, tags):

    try:
        print("Document Id:- ", id)
        print("Document Tags:- ", tags)
        if len(tags) == 0:
            print("Need to Find All Document respective to the institute Id")
            res = supabase.table('college').select('id, metadata').eq('metadata -> institute_id', id).execute()
            return res.data
        else:
            print("Need to find documents with respective Tags and SubTags")
            response = []
            ids = []
            all_sub_tags = []
            for tag in tags:
                print("TAG:- ", tag)
                if len(tags[tag]) > 0:
                    print("Need to find document with sub-tags")

                    # query = query.contains('metadata', {"category": [tag]})

                    # for sub_tag in tags[tag]:
                    #     all_sub_tags.append(sub_tag)
                    
                    # Document Should each Tags:
                    for sub_tag in tags[tag]:
                        print("Sub-tag:", sub_tag)
                        query = supabase.table('college').select('id, metadata').eq('metadata -> institute_id', id)
                        res =  query.contains('metadata', {"sub_category": [sub_tag]}).execute()
                        for doc in res.data:
                            if len(ids) > 0:
                                if doc['id'] in ids:
                                    print("Doc Already Exists")
                                else:
                                    ids.append(doc['id'])
                                    response.append(doc)
                            else:
                                ids.append(doc['id'])
                                response.append(doc)
                else:
                    print("Need to find document with Only Tag")
                    # query = supabase.table('college').select('id, metadata').eq('metadata -> institute_id', id)
                    # res = query.contains('metadata', {"category": [tag]}).execute()
                    # for doc in res.data:
                    #     if len(ids) > 0:
                    #         if doc['id'] in ids:
                    #             print("Doc Already Exists")
                    #         else:
                    #             ids.append(doc['id'])
                    #             response.append(doc)
                    #     else:
                    #         ids.append(doc['id'])
                    #         response.append(doc)

            # Document Should Have ALL the Sub-Tags:
            # query = supabase.table('college').select('id, metadata').eq('metadata -> institute_id', id)
            # res =  query.contains('metadata', {"sub_category": all_sub_tags}).execute()
            # for doc in res.data:
            #     if len(ids) > 0:
            #         if doc['id'] in ids:
            #             print("Doc Already Exists")
            #         else:
            #             ids.append(doc['id'])
            #             response.append(doc)
            #     else:
            #         ids.append(doc['id'])
            #         response.append(doc)

            return response
    except Exception as e:
        print("Error",e)
        errorRes = f"Got Error: {e}"
        return errorRes
    

def make_data(data,res,data_type):

    str_check_sub_category = ""
    str_check_category = ""

    if data_type == 'PDF':
        str_check_sub_category = 'sub_category'
        str_check_category = 'category'
    else:
        str_check_sub_category = 'sub-tag'
        str_check_category = 'tag'

    for pdf in res.data:
        metadata = pdf['metadata']
        if f'{str_check_sub_category}' in metadata:
            institute_id = str(metadata['institute_id'])

            if institute_id in data:
                isDataAlreadyPresent = True
            else:
                isDataAlreadyPresent = False

            if isDataAlreadyPresent:
                sub_category = metadata[str_check_sub_category]
                if len(sub_category) > 0:
                    for sub in sub_category:
                        data[institute_id]['sub_category'].add(sub)
                    
                    if data_type == 'PDF':
                        for cat in metadata[str_check_category]:
                            data[institute_id]['category'].add(cat)
                    else:
                        if type(metadata[str_check_category]) == str:
                            data[institute_id]['category'].add(metadata[str_check_category])
                        else:
                            for cat in metadata[str_check_category]:
                                data[institute_id]['category'].add(cat)

            else:
                sub_category = metadata[str_check_sub_category]
                if len(sub_category) > 0:
                    data[institute_id] = {
                        "name" : metadata['institute_name'] if data_type == 'PDF' else metadata['name'],
                        "sub_category" : set(metadata[str_check_sub_category]),
                    }
                    if data_type == 'PDF':
                        data[institute_id]['category'] = set(metadata[str_check_category])
                    else:
                        if type(metadata[str_check_category]) == str:
                            data[institute_id]['category'] = set([metadata[str_check_category]])
                        else:
                            data[institute_id]['category'] = set(metadata[str_check_category])

def fetch_tagged_colleges():

    try:
        pdf_res = supabase.table('college').select('metadata').execute()
        url_res = supabase.table('url_content').select('metadata').execute()
        data = {}

        make_data(data,pdf_res,'PDF')
        make_data(data,url_res,'URL')

        # Convert category and sub_category to arrays
        for key, value in data.items():
            value['category'] = list(value['category'])
            value['sub_category'] = list(value['sub_category'])

        # Convert the updated dictionary back to JSON
        updated_json = json.dumps(data, indent=4)
        updated_json = json.loads(updated_json)

        return updated_json

    except Exception as e:
        print("Error",e)
        errorRes = f"Got Error: {e}"
        return errorRes
    

def fetch_tagged_pdf_url(data):

    try:
        institute_id = data.institute_id

        pdf_res = supabase.table('college').select('metadata').eq('metadata -> institute_id', institute_id).execute()
        url_res = supabase.table('url_content').select('metadata').eq('metadata -> institute_id', institute_id).execute()
        
        response = []

        for data in pdf_res.data:
            metadata = data['metadata']

            if 'sub_category' in metadata:
                temp_obj = metadata
                temp_obj['type'] = 'PDF'
                if 'headings' in metadata:
                    if type(metadata['headings']) == str:
                        temp_obj['headings'] = [metadata['headings']]

                response.append(temp_obj)

        for data in url_res.data:
            metadata = data['metadata']

            temp_obj = metadata
            temp_obj['type'] = 'URL'

            temp_obj['sub_category'] = metadata['sub-tag']
            if type(metadata['tag']) == str:
                temp_obj['category'] = [metadata['tag']]
            else:
                temp_obj['category'] = metadata['tag']

            response.append(temp_obj)

        return response
    except Exception as e:
        print("Error",e)
        errorRes = f"Got Error: {e}"
        return errorRes