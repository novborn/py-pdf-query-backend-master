# from elasticsearch import Elasticsearch
# from supabase import create_client
# import os
# from dotenv import load_dotenv
# load_dotenv()

# supabase_client_url = os.getenv('SUPABASE_CLIENT_URL')
# supabase_client_api_key = os.getenv('SUPABASE_CLIENT_API_KEY')
# openai_api_key = os.getenv('OPENAI_API_KEY')
# elasticsearch_host= os.getenv('ELASTICSEARCH_HOST')

# supabase = create_client(supabase_client_url,supabase_client_api_key)
# es = Elasticsearch(elasticsearch_host)

# def put_data(index_name,mapping):
#     try:
#         res = supabase.table('finance').select("metadata, id").execute()
#         index_exists = es.indices.exists(index=index_name)
#         if index_exists:
#             print("Index exists")
#         else:
#             es.indices.create(index=index_name, mappings=mapping)
#         a = 0
#         for doc in res.data:
#             a = a + 1
#             name = doc['metadata']['name']
#             year = doc['metadata']['doc_year']
#             id = doc['id']
#             es.index(
#                 index=index_name,
#                 id=a,
#                 document={
#                     "name": name,
#                     "year": year,
#                     "doc_id" : id
#                 }
#             )
#             print(f"Done For: {name}")
#         return "Added data to Elastic Search Successfully."
#     except Exception as e:
#         error = f'Got Error while adding data to Elastic Search: {e}'
#         return error

# def delete_data(index_name,id):
#     es.delete(index=index_name, id=id)
#     print("Deleted Successfully")


# def query_data(index_name, query_string):
#         query = {
#             "query": {
#                 "match_phrase_prefix": {
#                     "name": {
#                         "query": query_string,
#                         "max_expansions": 10
#                     }
#                 }
#             }
#         }

#         result = es.search(index=index_name, body=query)
#         data = []
#         for hit in result['hits']['hits']:
#             if hit['_source']:
#                 doc = hit['_source']
#                 data.append({
#                     "name" : doc['name'],
#                     "year" : doc['year'],
#                     "id" : doc['doc_id'],
#                 })

#         return data

# def delete_index(index_name):
#     if es.indices.exists(index=index_name):
#         # Delete the index
#         es.indices.delete(index=index_name)
#         print(f"The index '{index_name}' has been successfully deleted.")
#     else:
#         print(f"The index '{index_name}' does not exist.")


# def list_all_indexes():
#     indices = es.indices.get_alias()

#     # Print the list of indices
#     print("List of indices:")
#     for index in indices:
#         print("index_name", index)