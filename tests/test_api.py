from http.client import HTTPConnection
import json
import threading

from quartzlab.recording import load
from quartzlab.server import server
from quartzlab.synthetic import demo


def test_read_only_api(tmp_path):
    path = demo(tmp_path / "controlled")
    metadata = json.loads(path.read_text())
    metadata["global"]["core:author"] = "private label"
    path.write_text(json.dumps(metadata))
    with server(load(path)) as http:
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()

        def get(path, status=200, headers=None, method="GET"):
            connection = HTTPConnection(*http.server_address, timeout=5)
            connection.request(method, path, headers=headers or {})
            response = connection.getresponse()
            assert response.status == status
            raw = response.read()
            connection.close()
            return raw

        try:
            doc = json.loads(get("/v1/summary"))
            assert doc["frame_count"] == 128 and doc["missing_samples"] == 2048
            frame = json.loads(get("/v1/frames/32"))
            assert frame["flags"] == ["receiver drift"] and len(frame["spectrum"]) == 1024
            all_rows = get("/v1/replay")
            assert b"private label" not in all_rows
            assert json.loads(all_rows)["frames"][32] == frame
            get("/v1/frames/128", 404)
            get("/../signal.sigmf-data", 404)
            get("/v1/summary", 403, {"Host": "other.domain"})
            get("/v1/summary", 403, {"Origin": "https://other.domain"})
            get("/v1/replay", 501, method="POST")
            assert b"QuartzLab" in get("/")
            assert len(get("/app.js")) > 100
            assert len(get("/app.css")) > 100
            assert len(get("/DM-Sans.ttf")) > 10000
        finally:
            http.shutdown()
            thread.join()
