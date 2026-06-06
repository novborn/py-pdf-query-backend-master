from openai import OpenAI
import os
from dotenv import load_dotenv
load_dotenv()

openai_api_key = os.getenv('OPENAI_API_KEY')
client = OpenAI(api_key=openai_api_key)

def callFunc(prompt):
    completion = client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {
                    "role": "user",
                    "content": prompt
                    },
                    {
                    "role": "assistant",
                    "content": ""
                    }
                ],
                temperature=0.2,
                max_tokens=4096
                )

    return completion.choices[0].message.content