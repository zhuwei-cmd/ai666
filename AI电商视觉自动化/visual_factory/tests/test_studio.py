from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

client = TestClient(app)


def project():
    data = {"name": "测试扑克", "product_facts": {"颜色": ["红", "蓝"], "单盒内容": "待确认"}}
    return "/api/projects/" + client.post("/api/projects", json=data).json()["id"]


def jpeg():
    output = BytesIO()
    Image.new("RGB", (720, 480), "navy").save(output, "JPEG")
    return output.getvalue()


def test_photos_drafts_and_conflicts():
    first, second = project(), project()
    upload = first + "/assets?kind=detail&image_only=true"
    assert client.post(upload, files={"file": ("broken.jpg", b"broken")}).status_code == 422
    asset = client.post(upload, files={"file": ("photo.jpg", jpeg())}).json()
    assert asset["kind"] == "detail"
    path = "/studio/assets/" + asset["id"]
    assert client.get(first + path).content == jpeg()
    assert Image.open(BytesIO(client.get(first + path + "?thumb=true").content)).size == (240, 160)
    assert client.get(second + path).status_code == 404
    layer = dict(asset=asset["id"], x=.5, y=.5, scale=.7, angle=0, cut=True, shadow=False, top=5, bottom=0)
    page = dict(width=800, height=800, title="牌面", subtitle="", align="left",
                background="#f6f1e8", layers=[layer], specId="")
    draft = {"revision": 0, "pages": [page]}
    assert client.put(second + "/studio/draft", json=draft).status_code == 422
    url = first + "/studio/draft"
    assert client.put(url, json=draft).json() == {"revision": 1}
    assert client.put(url, json=draft).status_code == 409
    draft["revision"] = 1
    assert client.get(url).json() == draft
    assert client.put(url, json=draft).json() == {"revision": 2}
    assert client.put(url, json=draft).status_code == 409
    assert client.get(second + "/studio/draft").json() is None


def test_ordered_zip():
    url = project() + "/studio/zip"
    files = [("files", ("../红蓝.jpg", jpeg(), "image/jpeg"))] * 2
    with ZipFile(BytesIO(client.post(url, files=files).content)) as archive:
        assert archive.namelist() == ["01_红蓝.jpg", "02_红蓝.jpg"]
        assert archive.testzip() is None
    assert client.post(url, files={"files": ("empty.jpg", b"")}).status_code == 422


def test_brief_preserves_project_specs_and_array_facts():
    base = project()
    result = client.post(base + "/brief").json()
    assert result["image_spec_count"] == 8
    content = Path(result["brief_path"]).read_text(encoding="utf-8")
    assert "孩子" not in content and "父母" not in content and "单盒内容" in content
    original = client.get(base + "/image-specs").json()
    client.post(base + "/brief").raise_for_status()
    assert client.get(base + "/image-specs").json() == original

    custom = project()
    spec = client.post(custom + "/image-specs", json={"image_no": "M01", "role": "包装对照"}).json()
    assert client.post(custom + "/brief").json()["image_spec_count"] == 1
    assert client.get(custom + "/image-specs").json() == [spec]
