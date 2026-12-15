"""One function per AI assistant. Each returns (answer_text, cited_source_urls).

mode="memory": the model answers from what it learned in training (no browsing).
mode="web":    the assistant's own live web search is switched on, the way the
               consumer apps answer shopping questions, and the sources it cites
               are recorded. This is the real-time part of the project.

API keys come from the environment variables named in config.yaml. When keys are
injected by a network proxy instead, set SHELF_PROXY_KEYS=1 and a placeholder is used.
"""
import os


def _key(name):
    return os.environ.get(name) or ("proxy-injected" if os.environ.get("SHELF_PROXY_KEYS") == "1" else None)


def anthropic_ask(model, system, prompt, max_tokens, mode):
    import anthropic
    client = anthropic.Anthropic(api_key=_key("ANTHROPIC_API_KEY"))
    kw = {}
    if mode == "web":
        kw["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}]
        max_tokens *= 2
    r = client.messages.create(model=model, system=system, max_tokens=max_tokens,
                               messages=[{"role": "user", "content": prompt}], **kw)
    text, sources = [], []
    for block in r.content:
        if block.type == "text":
            text.append(block.text)
            for c in getattr(block, "citations", None) or []:
                if getattr(c, "url", None):
                    sources.append(c.url)
        elif block.type == "web_search_tool_result" and isinstance(block.content, list):
            sources += [res.url for res in block.content if getattr(res, "url", None)]
    return "".join(text), sources


def openai_ask(model, system, prompt, max_tokens, mode):
    from openai import OpenAI
    client = OpenAI(api_key=_key("OPENAI_API_KEY"))
    kw = {"tools": [{"type": "web_search"}]} if mode == "web" else {}
    r = client.responses.create(model=model, instructions=system, input=prompt,
                                max_output_tokens=max_tokens * 4, **kw)
    sources = []
    for item in r.output:
        for part in getattr(item, "content", None) or []:
            for ann in getattr(part, "annotations", None) or []:
                if getattr(ann, "url", None):
                    sources.append(ann.url)
    return r.output_text, sources


def gemini_ask(model, system, prompt, max_tokens, mode):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=_key("GEMINI_API_KEY"))
    cfg = dict(system_instruction=system, max_output_tokens=max_tokens * 4)
    if mode == "web":
        cfg["tools"] = [types.Tool(google_search=types.GoogleSearch())]
    r = client.models.generate_content(model=model, contents=prompt,
                                       config=types.GenerateContentConfig(**cfg))
    sources = []
    gm = r.candidates[0].grounding_metadata if r.candidates else None
    for ch in (getattr(gm, "grounding_chunks", None) or []):
        web = getattr(ch, "web", None)
        if web:
            # Gemini returns redirect links; the title holds the real site's domain.
            sources.append(f"https://{web.title}" if web.title and "." in web.title else web.uri)
    return r.text or "", sources


def perplexity_ask(model, system, prompt, max_tokens, mode):
    from openai import OpenAI
    client = OpenAI(api_key=_key("PERPLEXITY_API_KEY"), base_url="https://api.perplexity.ai")
    r = client.chat.completions.create(model=model, max_tokens=max_tokens, messages=[
        {"role": "system", "content": system}, {"role": "user", "content": prompt}])
    extra = r.model_extra or {}
    sources = list(extra.get("citations") or []) + \
        [s.get("url") for s in extra.get("search_results") or [] if s.get("url")]
    return r.choices[0].message.content, list(dict.fromkeys(sources))


ASK = {"anthropic": anthropic_ask, "openai": openai_ask,
       "gemini": gemini_ask, "perplexity": perplexity_ask}
# Perplexity always searches the web; it has no memory-only mode.
WEB_ONLY = {"perplexity"}
