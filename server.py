from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pdf_utils import (
    query_doc,
    get_all_pdf,
    get_presigned_url,
    addToS3andSavePDFinSupabase,
    fetch_tagged_pdf,
    fetch_tagged_colleges,
    fetch_tagged_pdf_url,
)

# from elastic_search import put_data, delete_index
from users_utils import (
    login_user,
    signup_user,
    add_user_to_saarthi,
    update_user_password,
    does_user_exists,
    get_user_tab_access,
    fetch_users_tab_access,
    update_tab_access,
    give_dashboard_access,
    update_user,
    fetch_users
)

# from constants import elasticsearch_index_name, elasticsearch_pdf_mapping
import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Optional
import requests
from cld_util import query_pdf_url_cld
from url_utils import fetch_urls_from_db, fetch_data_by_query_url
from save_query_result_utlis import save_query_result, crud_query_responses
from mou_utils import save_mou_output_in_db

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Item(BaseModel):
    query: str
    ids: list
    database: str


class Query(BaseModel):
    matchStr: str


class PdfData(BaseModel):
    database: str


class UserSignUp(BaseModel):
    email: str
    password: str
    name: str
    category: str


class UserUpdate(BaseModel):
    current_email: str
    new_role: str


class User(BaseModel):
    email: str
    password: str
    user_type : str


class S3Url(BaseModel):
    s3_path: str


class CldPdfQuery(BaseModel):
    pdf_url: str
    query: str
    institute_name: str


class UrlItem(BaseModel):
    query: str
    ids: list
    tags: object


class VerifyUser(BaseModel):
    email: str


async def make_function_async(function_to_call, data):
    with ThreadPoolExecutor() as pool:
        result = await asyncio.get_running_loop().run_in_executor(
            pool, function_to_call, data
        )
    return result


@app.post("/query-pdf-cld")
async def query_pdf_cld(item: CldPdfQuery):
    response = await make_function_async(query_pdf_url_cld, item)
    return response


async def async_operation(query, pdf_ids, database):
    with ThreadPoolExecutor() as pool:
        result = await asyncio.get_running_loop().run_in_executor(
            pool, query_doc, query, pdf_ids, database
        )
    return result


async def async_operation2(id, tags):
    with ThreadPoolExecutor() as pool:
        result = await asyncio.get_running_loop().run_in_executor(
            pool, fetch_tagged_pdf, id, tags
        )
    return result


@app.post("/get-pdf")
async def post(data: PdfData):
    database = data.database
    # search_string =data.matchStr
    # pdfs = get_all_pdf(search_string)
    pdfs = await get_all_pdf(database)
    return pdfs


class TaggedPDF(BaseModel):
    id: str
    tags: object


class TaggedURL(BaseModel):
    id: str
    tags: object


class AddSaarthiUser(BaseModel):
    name: str
    email: str
    category: str
    reason_to_apply: Optional[str] = ""


class QueryResult(BaseModel):
    college_id: str
    ids: list
    tags: object
    Type: str
    query: str
    response: str
    sub_page: str
    sub_page_sub_section: str


class CrudDB(BaseModel):
    action: str
    fetched_response_information: object


class InstituteId(BaseModel):
    institute_id: int


class UpdateTabAccess(BaseModel):
    email: str
    tab_access: object


@app.post("/get-tagged-pdf-url")
async def get_tagged_pdf_url(data: InstituteId):
    res = await make_function_async(fetch_tagged_pdf_url, data)
    return res


@app.post("/crud-query-result")
async def crud_query_result(data: CrudDB):
    res = await make_function_async(crud_query_responses, data)
    return res


@app.post("/save-query-response")
async def save_query_response(data: QueryResult):
    res = await make_function_async(save_query_result, data)
    return res


@app.post("/get-tagged-urls")
async def get_tagged_urls(data: TaggedPDF):
    res = await make_function_async(fetch_urls_from_db, data)
    return res


@app.post("/get-tagged-pdf")
async def get_tagged_pdf(data: TaggedURL):
    response = await async_operation2(data.id, data.tags)
    return response


@app.post("/query-url")
async def query_url(item: UrlItem):
    try:
        result = await make_function_async(fetch_data_by_query_url, item)
        return result
    except Exception as e:
        return e


@app.get("/get-tagged-colleges")
async def get_tagged_colleges():
    try:
        result = fetch_tagged_colleges()
        return result
    except Exception as e:
        return e


@app.post("/query-pdf")
async def query_pdf(item: Item):
    try:
        query = item.query
        pdf_ids = item.ids
        database = item.database
        result = await async_operation(query, pdf_ids, database)
        return result
    except Exception as e:
        return e


@app.post("/make-presigned-s3-url")
async def make_presigned_s3_url(item: S3Url):
    s3_path = item.s3_path
    presigned_url = get_presigned_url(s3_path)
    return presigned_url


@app.post("/login")
async def post(data: User):
    response = login_user(data.email, data.password, data.user_type)
    print(response)
    return response


@app.post("/signup")
async def post(data: UserSignUp):
    response = signup_user(data)
    return response


class AiDashboardUser(BaseModel):
    email: str
    password: str
    name: str

class UpdateUser(BaseModel):
    is_active : bool
    email_id : str

@app.post("/add-user-in-ai-dashboard")
async def add_user_in_ai_dashboard(item: AiDashboardUser):
    response = give_dashboard_access(item)
    return response


@app.get('/fetch-all-users')
async def fetch_all_users():
    try:
        response = fetch_users()
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post('/update-user')
async def update_user_api(data: UpdateUser):
    response = update_user(data)
    return response

@app.post("/get-tab-access")
async def get_tab_access(data: VerifyUser):
    response = get_user_tab_access(data.email)
    return response


@app.get("/fetch-all-users-tab-access")
async def fetch_data():
    response = fetch_users_tab_access()
    return response


@app.post("/update-user-tab-access")
async def update_user_tab_access(data: UpdateTabAccess):
    response = update_tab_access(data)
    return response


@app.post("/add-users-to-saarthi")
async def post(data: AddSaarthiUser):
    try:
        response = add_user_to_saarthi(data)
        return response
    except Exception as e:
        raise e


@app.post("/update-password")
async def update_password(data: User):
    response = update_user_password(data)
    return response


@app.post("/verify-user-email")
async def verify_user_email(data: VerifyUser):
    response = does_user_exists(data.email)
    return response


@app.post("/add-pdf")
async def add_pdf(
    instituteName: str = Form(...),
    instituteId: str = Form(...),
    pdfUrl: Optional[str] = Form(None),
    pdfFile: Optional[UploadFile] = File(None),
):
    response = ""

    if pdfFile:
        name = "_".join(instituteName.split())
        fileName = f"{name}.pdf"
        with open(fileName, "wb") as file_object:
            file_object.write(pdfFile.file.read())

        response = addToS3andSavePDFinSupabase(
            filepath=fileName,
            instituteId=instituteId,
            instituteName=instituteName,
            pdfUrl="",
        )

    if pdfUrl:
        response = requests.get(pdfUrl)
        name = "_".join(instituteName.split())
        fileName = f"{name}.pdf"
        if response.status_code == 200:
            with open(fileName, "wb") as f:
                f.write(response.content)

            response = addToS3andSavePDFinSupabase(
                filepath=fileName,
                instituteId=instituteId,
                instituteName=instituteName,
                pdfUrl=pdfUrl,
            )
        else:
            response = "Unable to download File From URL"

    return response


@app.get("/save-mou-output")
async def save_mou_output():
    response = await make_function_async(save_mou_output_in_db, "")
    return response


# @app.post('/put-data-in-elasticsearch')
# async def put_data_in_elasticsearch():
#     response = put_data(index_name=elasticsearch_index_name, mapping=elasticsearch_pdf_mapping)
#     return response


# @app.delete('/delete-index-from-elasticsearch')
# async def delete_index_from_elasticsearch():
#     delete_index(index_name=elasticsearch_index_name)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="0.0.0.0", port=3001)
