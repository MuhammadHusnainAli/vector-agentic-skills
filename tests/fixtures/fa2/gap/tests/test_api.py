def test_list(client):
    assert client.get("/api/v1/items/").status_code == 200


def test_create(client):
    assert client.post("/api/v1/items", json={"name": "a"}).status_code == 201


def test_read(client, item):
    assert client.get(f"/api/v1/items/{item.id}").status_code == 200


def test_patch(client):
    assert client.request("PATCH", "/api/v1/items/1", json={}).status_code == 200


def test_me(client):
    assert client.get("http://testserver/api/v1/users/me?expand=1").status_code == 200


def test_live(client):
    with client.websocket_connect("/api/v1/items/live"):
        pass


def test_health(client):
    url = "/healthz"
    assert client.get(url).status_code == 200
