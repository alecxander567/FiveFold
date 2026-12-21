def test_openapi_schema_is_available(client):
    response = client.get("/api/schema/")

    assert response.status_code == 200


def test_swagger_ui_is_available(client):
    response = client.get("/api/docs/")

    assert response.status_code == 200
