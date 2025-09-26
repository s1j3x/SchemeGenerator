#LlmClient.py
from openai import AsyncOpenAI
from config import NVIDIA_API_KEY
import json

client = AsyncOpenAI(
    base_url="https://integrate.api.nvidia.com/v1",
    api_key=NVIDIA_API_KEY
 )


async def LlmCall(model_name: str,  promt_template: str, **kwargs) -> str | None:

    formatted_kwargs = {}
    for key, value in kwargs.items():
        if isinstance(value, (dict, list)):
            formatted_kwargs[key] = json.dumps(value, ensure_ascii=False, indent=2)
        else:
            formatted_kwargs[key] = value

    user_content = promt_template.format(**formatted_kwargs)

    try:
        completion = await client.chat.completions.create(
            model=f"{model_name}",
            messages=[{"role": "user", "content": user_content}],
            temperature=0.2,
            top_p=0.7,
            max_tokens=25000,
            stream=False
        )
        response_text = completion.choices[0].message.content
        return response_text
    except Exception as e:
        print(f"Произошла ошибка при обращении к LLM API: {e}")
        return None

