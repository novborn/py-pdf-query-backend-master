import uuid
from supabase import create_client
from dotenv import load_dotenv
import os
load_dotenv()

supabase_client_url = os.getenv('SUPABASE_CLIENT_URL')
supabase_client_api_key = os.getenv('SUPABASE_CLIENT_API_KEY')

supabase = create_client(supabase_client_url,supabase_client_api_key)

def crud_query_responses(data):
    action = data.action
    data_obj = data.fetched_response_information
    if action == "get":
        if "id" in data_obj:
            id = data_obj["id"]
            response = supabase.table("query_result").select("*").eq("id", id).execute()
            result_table_data = response.data[::-1]
            for result in result_table_data:
                metadata_response = result["metadata"]
                ids_list = metadata_response["ids"]
                Type = metadata_response["type"]
                links_list = []
                if Type == "URL":
                    for id in ids_list:
                        url_content_responses = supabase.table("url_content").select("metadata -> main_url").eq("id", id).execute()
                        print("Testing the Error:", url_content_responses.data[0]["main_url"])
                        links_list.append(url_content_responses.data[0]["main_url"])
                else:
                    for id in ids_list:
                        pdf_content_responses = supabase.table("college").select("metadata -> institute_brochure_url").eq("id", id).execute()
                        links_list.append(pdf_content_responses.data[0]["institute_brochure_url"])
                result["metadata"]["content"] = links_list
                links_list = []
            return result_table_data

        response = supabase.table("query_result").select("*").execute()
        result_table_data = response.data[::-1]
        for result in result_table_data:
            metadata_response = result["metadata"]
            ids_list = metadata_response["ids"]
            Type = metadata_response["type"]
        return result_table_data
    
    elif action == "delete":
        if "id" in data_obj:
            id = data_obj["id"]
            result = supabase.table("query_result").delete().eq("id", id).execute()
            return "200"
        else:
            return "Please share the ID To Delete the Query Response."
    
    elif action == "update":
        if "id" in data_obj and "query" in data_obj and "response" in data_obj:
            id = data_obj["id"]
            query = data_obj["query"]
            response = data_obj["response"]
            result = supabase.table("query_result").update({"query": query, "response": response}).eq("id", id).execute()
            return "200"
        elif "id" not in data_obj:
            return "Please share the Id to Update the Query Response."
        elif "query" not in data_obj:
            return "Please share the Query to Update the Query Response."
        elif "response" not in data_obj:
            return "Please share the Updated Responnse for the Query Response."
        return 400


def check_existing_entry(query, college_id, ids, tags, type_response, sub_page, sub_page_sub_section):
    query = supabase.table("query_result").select("*").eq("query", query)
    result =  query.contains('metadata', {"college_id": college_id,
                                          "ids": ids,
                                          "tags": tags,
                                          "type": type_response,
                                          "sub_page": sub_page,
                                          "sub_page_sub_section": sub_page_sub_section}).execute()

    return len(result.data)

def save_query_result(data):
    try:
        ids, tags, type, query, response, college_id, sub_page, sub_page_sub_section = data.ids, data.tags, data.Type, data.query, data.response, data.college_id, data.sub_page, data.sub_page_sub_section
        if check_existing_entry(query, college_id, ids, tags, type, sub_page, sub_page_sub_section):
            return "300"
        else:    
            college_id = int(college_id)
            new_uuid = uuid.uuid4()
            data, count = supabase.table('query_result').insert({"id": str(new_uuid), "query": query, "response": response, "metadata":{
                            "college_id": college_id,
                            "ids": ids,
                            "tags": tags,
                            "type": type,
                            "sub_page": sub_page, 
                            "sub_page_sub_section": sub_page_sub_section
                        }}).execute()
            return "200"
        return "400"
    
    except Exception as e:
        errorMessage = f"Failed to Add in Database: {e}"
        print(errorMessage)
        return "400"