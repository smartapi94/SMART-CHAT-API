import os
import httpx


class ModelUnavailable(Exception):
    pass


async def generate_reply(messages: list[dict], temperature: float, max_tokens: int) -> str:
    api_key = os.getenv('GEMINI_API_KEY', '').strip()
    if not api_key:
        raise ModelUnavailable('GEMINI_API_KEY is missing. Add your own Google AI Studio key in Railway Variables.')
    model = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash').strip()
    system_messages = [m['content'] for m in messages if m['role'] == 'system']
    contents = [{'role': 'model' if m['role'] == 'assistant' else 'user', 'parts': [{'text': m['content']}]} for m in messages if m['role'] != 'system']
    if not contents:
        raise ModelUnavailable('At least one user message is required.')
    payload = {'contents': contents, 'generationConfig': {'temperature': temperature, 'maxOutputTokens': max_tokens}}
    if system_messages:
        payload['systemInstruction'] = {'parts': [{'text': '\n\n'.join(system_messages)}]}
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv('MODEL_TIMEOUT_SECONDS', '90'))) as client:
            response = await client.post(url, headers={'x-goog-api-key': api_key}, json=payload)
            response.raise_for_status()
            data = response.json()
        answer = ''.join(p.get('text', '') for p in data['candidates'][0]['content']['parts']).strip()
        if not answer:
            raise ValueError('Empty Gemini response')
        return answer
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        detail = 'Gemini quota/rate limit reached.' if code == 429 else ('Gemini rejected the API key.' if code in (401,403) else f'Gemini HTTP error {code}.')
        raise ModelUnavailable(detail) from exc
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise ModelUnavailable(f'Gemini unavailable or invalid response ({type(exc).__name__}).') from exc
