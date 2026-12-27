from io import BytesIO
from uuid import uuid4
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

client = TestClient(app)


def project():
    item = client.post("/api/projects", json={"name": "套图测试"}).json()
    return "/api/projects/" + item["id"]


def image(size=(800, 800)):
    buf = BytesIO()
    Image.new("RGB", size, "navy").save(buf, "JPEG")
    return buf.getvalue()


def upload(url, name="11_蓝盒正面.jpg"):
    return client.post(url + "/assets?kind=auto&image_only=true", files={"file": (name, image())}).json()


def page(url):
    layer = dict(asset=upload(url)["id"], x=.3, y=.6, scale=.45, angle=5, cut=True,
                 hidden=False, locked=True, opacity=.8, shadow=True, top=5, bottom=0)
    return dict(pageId="a1", kind="sku", width=800, height=800, title="蓝盒", subtitle="",
                align="center", background="#ffffff", layers=[layer])


def test_catalog_and_batch_scope():
    url, other = project(), project()
    first = upload(url)
    upload(url, "02_SKU红盒.jpg")
    upload(url, "竞品主图.jpg")
    upload(url, "IMG_7841.jpg")
    rows = client.get(url + "/studio/catalog").json()
    assert [r["kind"] for r in rows] == ["packaging", "sku", "reference", "other"]
    assert rows[0]["source"] == 11 and rows[0]["code"] == "A001"
    tags = {"ids": [first["id"]], "kind": "detail"}
    assert client.patch(other + "/studio/catalog", json=tags).status_code == 404
    row = client.patch(url + "/studio/catalog", json=tags).json()[0]
    assert row["kind"] == "detail" and row["code"] == "A001"
    assert client.patch(url + "/studio/catalog", json={**tags, "kind":"auto"}).json()[0] == rows[0]


def test_shared_template_never_copies_product_data():
    url, other = project(), project()
    data = dict(page(url), name="组合" + uuid4().hex)
    path = url + "/studio/templates"
    result = client.post(path, json=data).json()
    assert client.post(path, json=data).status_code == 409
    assert result in client.get(other + "/studio/templates").json()
    assert "title" not in result["layout"] and "asset" not in result["layout"]["layers"][0]
    assert client.delete(path + "/" + result["id"]).is_success
    data["layers"][0].update(top=60, bottom=40)
    assert client.post(path, json=data).status_code == 422


def test_snapshot_and_review_scope():
    url, other = project(), project()
    p = page(url)
    base = url + "/studio"
    draft = {"revision":0, "pages":[p]}
    assert client.put(base + "/draft", json={**draft, "pages":[p,p]}).status_code == 422
    assert client.put(base + "/draft", json=draft).is_success
    review = dict(pageId="a1", reviewer="设计", decision="rework", revision=1, notes="")
    assert client.post(base + "/reviews", json=review).status_code == 422
    for key in ("rework", "submitted", "approved"):
        review.update(decision=key, notes="调整裁切")
        assert client.post(base + "/reviews", json=review).is_success
    assert client.get(base + "/reviews").json()[0]["current"]
    draft.update(revision=1, pages=[p,dict(p,pageId="a2")])
    assert client.put(base + "/draft", json=draft).is_success
    assert client.get(base + "/reviews").json()[0]["current"]
    assert not client.get(base + "/reviews?revision=1").json()[0]["current"]
    draft.update(revision=2, pages=[dict(p,title="新版")])
    assert client.put(base + "/draft", json=draft).is_success
    assert client.post(base + "/reviews", json=review).status_code == 409
    assert not client.get(base + "/reviews").json()[0]["current"]
    assert client.get(base + "/versions/1").json()["pages"] == [p]
    assert [v["revision"] for v in client.get(base + "/versions").json()] == [3, 2, 1]
    assert client.get(other + "/studio/versions/1").status_code == 404
    assert not client.get(other + "/studio/reviews").json()


def test_platform_zip_and_limits():
    url = project() + "/studio"
    config = client.get(url + "/platforms").json()
    files = []
    for platform, sizes in config.items():
        for kind in ("main","detail","sku"):
            size = sizes.get(kind, sizes["main"])
            files.extend([("platforms",(None, platform)), ("kinds",(None,kind)),
                          ("files",("样张.jpg",image((size["width"],size["height"]))))])
    response = client.post(url + "/zip",files=files)
    with ZipFile(BytesIO(response.content)) as result:
        assert len(result.namelist()) == len(config)*3
        assert "1688/SKU/03_样张.jpg" in result.namelist()
        assert result.testzip() is None
    assert client.post(url + "/zip",files=files[1:]).status_code == 422
    files[2] = ("files",("尺寸错误.jpg", image((421,421))))
    assert client.post(url + "/zip",files=files).status_code == 422
