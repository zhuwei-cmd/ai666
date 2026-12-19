from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health():
    response = client.get("/api/system/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_generators():
    response = client.get("/api/system/generators")
    assert response.status_code == 200
    assert "mock" in response.json()["generators"][0]["name"] or response.json()["generators"]


def test_rule_loop():
    project = client.post("/api/projects", json={
        "name": "视觉规则测试项目", "category": "儿童水具", "platform": "淘宝"
    }).json()
    pid = project["id"]

    client.put(f"/api/projects/{pid}/competitor-criteria", json={
        "criteria": {"层级": ["头部", "同价位"], "平台": ["淘宝"]}
    })
    assert client.get(f"/api/projects/{pid}").json()["competitor_criteria"]["层级"] == ["头部", "同价位"]

    rule = client.post(f"/api/projects/{pid}/rules", json={
        "statement": "产品位于右侧视觉中心，左上留白", "layer": "composition"
    }).json()
    assert rule["status"] == "hypothesis"

    client.post(f"/api/projects/{pid}/rules/apply", json={"rule_ids": [rule["id"]]})
    # 两条关联该规则的高点击指标
    client.post(f"/api/projects/{pid}/metrics", json={
        "impressions": 1000, "clicks": 200, "conversions": 40, "rule_ids": [rule["id"]]
    })
    client.post(f"/api/projects/{pid}/metrics", json={
        "impressions": 1000, "clicks": 180, "conversions": 30, "rule_ids": [rule["id"]]
    })
    # 一条低点击对照指标，不关联该规则，用于拉低项目基线
    client.post(f"/api/projects/{pid}/metrics", json={
        "impressions": 1000, "clicks": 20, "conversions": 5
    })

    result = client.post(f"/api/projects/{pid}/rules/validate").json()
    assert result["validation_count"] == 1
    assert result["rule_status"]["validated"] == 1
    rules_after = client.get(f"/api/projects/{pid}/rules").json()
    assert rules_after[0]["status"] == "validated"
    assert len(client.get(f"/api/projects/{pid}/rules/validations").json()) == 1
