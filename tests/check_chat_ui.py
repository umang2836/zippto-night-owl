import os,json,urllib.error,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from unittest.mock import patch,MagicMock
from streamlit.testing.v1 import AppTest
from src.chatbot import _base

def response(plans):
    r=MagicMock()
    r.read.return_value=json.dumps({"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":json.dumps({"plans":plans})}]}}]}).encode()
    return r

os.environ["GEMINI_API_KEY"]="mock-key-for-testing"
app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=45).run(timeout=45)
assert not app.exception, app.exception
with patch("src.chatbot.urllib.request.urlopen") as url:
    url.return_value.__enter__.return_value=response([_base("overview")])
    app.chat_input[0].set_value("Tell me about Zippto").run(timeout=45)
    assert not app.exception, app.exception
    assert any("Zippto is a 10-minute grocery" in m.value for m in app.markdown), [m.value for m in app.markdown]
    assert any("Gemini · gemini-helium" in c.value for c in app.caption)
    url.return_value.__enter__.return_value=response([_base(metrics=["aov"],group_by="band"),_base("novelty")])
    app.chat_input[0].set_value("Compare night and day AOV; did the offer wear off?").run(timeout=45)
    assert not app.exception, app.exception
    assert any("475.08" in m.value and "575.30" in m.value for m in app.markdown)
    assert any("36.57%" in m.value for m in app.markdown)
    url.side_effect=urllib.error.HTTPError("https://example.invalid",429,"nope",{},None)
    app.chat_input[0].set_value("Which city has the lowest night margin?").run(timeout=45)
    assert not app.exception, app.exception
    assert any("HTTP 429" in c.value and "not Gemini" in c.value for c in app.warning)
    assert any("Hyderabad" in m.value and "-52.14" in m.value for m in app.markdown)
    assert any("Rule-based fallback" in c.value for c in app.caption)
    assert url.call_count==3, url.call_count
print("Streamlit UI integration: PASS (Gemini overview, compound request, labeled provider-error fallback; mocked provider)")
