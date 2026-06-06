from supabase import create_client
from dotenv import load_dotenv
import os
load_dotenv()
from openai_utils import callFunc
import time

supabase_client_url = os.getenv('SUPABASE_CLIENT_URL')
supabase_client_api_key = os.getenv('SUPABASE_CLIENT_API_KEY')

supabase = create_client(supabase_client_url,supabase_client_api_key)

def fetch_data_by_query_url(data):
    try:
        start_time = time.time()
        query, url_ids, tags = data.query, data.ids, data.tags
        result = []
        print("Tags:-")
        print(tags)

        for url_id in url_ids:
            res = supabase.table("url_content").select("*").eq("id", url_id).execute()
            data = res.data[0]

            for tag in tags:
                for subtag in tags[tag]:
                    if tag in data["content"]:
                        if subtag in data["content"][tag]:
                            sub_tag_data = data["content"][tag][subtag]
                            if sub_tag_data != "NO INFORMATION":
                                result.append({subtag:sub_tag_data})
        
        if "page" in data["content"]:
            result.append(data["content"]["page"])
        if "Summary" in data["content"]:
            result.append(data["content"]["Summary"])
        if "content" in data["content"]:
            result.append(data["content"]["content"])
        
        prompt = f"""Based on the information: {result}, Find the solution for Query: {query}.
        Only Share Information which is present in the above, If there is no solution for the query then simply write "NO INFORMATIOM" as the OUTPUT.
        """
        response = callFunc(prompt)
        response.strip()

        print("Output of the Query:")
        print(response)

        end_time = time.time()
        print("Response Time: {}".format(end_time - start_time))
        
        return response
    
    except Exception as e:
        errorMessage = f"Error While Searching URLS: {e}"
        print(errorMessage)
        return errorMessage

def fetch_urls_from_db(data):
    
    try:
        print("Testing Jenkins")
        institute_id, tags = data.id, data.tags
        print("Institute ID:- ", institute_id)
        print("Tags:- ", tags)

        print("Need to find URL with respective Tags and SubTags")
        response = []
        ids = []
        all_sub_tags = []
        for tag in tags:
            print("TAG:- ", tag)
            if len(tags[tag]) > 0:
                print("Need to find document with sub-tags")

                for sub_tag in tags[tag]:
                    print("Sub-tag:", sub_tag)
                    query = supabase.table("url_content").select("*").eq("metadata -> institute_id", institute_id)
                    res =  query.contains('metadata', {"sub-tag": [sub_tag]}).execute()
                    for url in res.data:
                        if len(ids) > 0:
                            if url['id'] in ids:
                                print("URL Already Exists")
                            else:
                                ids.append(url['id'])
                                response.append(url)
                        else:
                            ids.append(url['id'])
                            response.append(url)

        return response
    except Exception as e:
        print("Error",e)
        errorRes = f"Got Error: {e}"
        return errorRes