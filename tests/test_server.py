import pytest
from fastapi.testclient import TestClient

from server import FILTER_PARAMETERS, create_app
from stab.filters import FILTERS
from stab.synth import apply_shake, generate_shake

FRAME_COUNT = 30


@pytest.fixture
def client(tmp_video, tmp_path):
    data_folder = tmp_path / "data"
    data_folder.mkdir()
    apply_shake(tmp_video(FRAME_COUNT), str(data_folder / "shaky.mp4"), generate_shake(FRAME_COUNT, 25.0, seed=0))
    (data_folder / "notes.txt").write_text("not a video")
    app = create_app(
        data_folder=str(data_folder),
        output_folder=str(tmp_path / "output"),
        cache_folder=str(tmp_path / "cache"),
    )
    return TestClient(app)


def default_parameters(filter_name):
    return {parameter["name"]: parameter["default"] for parameter in FILTER_PARAMETERS[filter_name]}


def test_clips_lists_only_videos_with_info(client):
    clips = client.get("/api/clips").json()
    assert [clip["name"] for clip in clips] == ["shaky.mp4"]
    assert clips[0]["frames"] == FRAME_COUNT
    assert clips[0]["width"] == 640


def test_filters_describe_every_filter():
    assert set(FILTER_PARAMETERS) == set(FILTERS)
    for parameters in FILTER_PARAMETERS.values():
        for parameter in parameters:
            assert parameter["min"] <= parameter["default"] <= parameter["max"]


def test_filters_endpoint(client):
    assert client.get("/api/filters").json() == FILTER_PARAMETERS


@pytest.mark.parametrize("filter_name", sorted(FILTERS))
def test_stabilize_returns_video_charts_and_metrics(client, filter_name):
    response = client.post(
        "/api/stabilize",
        json={"clip": "shaky.mp4", "filter": filter_name, "parameters": default_parameters(filter_name)},
    )
    assert response.status_code == 200, response.text
    result = response.json()

    video = client.get(result["comparison_url"])
    assert video.status_code == 200
    assert video.headers["content-type"] == "video/mp4"

    for series in ("raw", "smooth"):
        for column in ("x", "y", "angle"):
            assert len(result["path"][series][column]) == FRAME_COUNT
    spectrum = result["spectrum"]
    assert len(spectrum["frequency"]) == len(spectrum["raw"]) == len(spectrum["stabilized"]) > 0
    for version in ("raw", "stabilized"):
        assert set(result["metrics"][version]) == {"stability_score", "shake_rms_px", "distortion"}
    assert result["metrics"]["zoom_needed"] >= 1.0
    assert isinstance(result["metrics"]["borders_show"], bool)


def test_stabilize_removes_shake(client):
    result = client.post(
        "/api/stabilize", json={"clip": "shaky.mp4", "filter": "gaussian", "parameters": {"sigma": 3.0}}
    ).json()
    assert result["metrics"]["stabilized"]["shake_rms_px"] < result["metrics"]["raw"]["shake_rms_px"]


@pytest.mark.parametrize("clip", ["missing.mp4", "../shaky.mp4", "notes.txt"])
def test_stabilize_unknown_clip_is_404(client, clip):
    response = client.post("/api/stabilize", json={"clip": clip, "filter": "gaussian", "parameters": {"sigma": 2}})
    assert response.status_code == 404


def test_stabilize_unknown_filter_is_400(client):
    response = client.post("/api/stabilize", json={"clip": "shaky.mp4", "filter": "magic", "parameters": {}})
    assert response.status_code == 400


def test_stabilize_unknown_parameter_is_400(client):
    response = client.post(
        "/api/stabilize", json={"clip": "shaky.mp4", "filter": "gaussian", "parameters": {"window": 3}}
    )
    assert response.status_code == 400


def test_stabilize_parameter_out_of_range_is_400(client):
    response = client.post(
        "/api/stabilize", json={"clip": "shaky.mp4", "filter": "gaussian", "parameters": {"sigma": -1}}
    )
    assert response.status_code == 400


def test_upload_adds_clip(client, tmp_video):
    with open(tmp_video(10), "rb") as video_file:
        response = client.post("/api/upload", params={"name": "my clip.mp4"}, content=video_file.read())
    assert response.status_code == 200, response.text
    name = response.json()["name"]
    assert name in [clip["name"] for clip in client.get("/api/clips").json()]


def test_upload_keeps_files_inside_data_folder(client, tmp_video):
    with open(tmp_video(10), "rb") as video_file:
        content = video_file.read()
    name = client.post("/api/upload", params={"name": "../../evil.mp4"}, content=content).json()["name"]
    assert "/" not in name and ".." not in name


def test_upload_does_not_overwrite(client, tmp_video):
    with open(tmp_video(10), "rb") as video_file:
        content = video_file.read()
    first = client.post("/api/upload", params={"name": "same.mp4"}, content=content).json()["name"]
    second = client.post("/api/upload", params={"name": "same.mp4"}, content=content).json()["name"]
    assert first != second


@pytest.mark.parametrize("name", ["notes.txt", "noextension"])
def test_upload_rejects_non_video_names(client, name):
    assert client.post("/api/upload", params={"name": name}, content=b"data").status_code == 400


def test_upload_rejects_broken_video(client):
    response = client.post("/api/upload", params={"name": "broken.mp4"}, content=b"not a video")
    assert response.status_code == 400
    assert "broken.mp4" not in [clip["name"] for clip in client.get("/api/clips").json()]


def test_shake_creates_clip_and_recovers_shake(client):
    response = client.post(
        "/api/shake", json={"clip": "shaky.mp4", "amp_px": 4.0, "max_rot_deg": 1.0, "seed": 3}
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["clip"] in [clip["name"] for clip in client.get("/api/clips").json()]
    for series in ("shake", "recovered"):
        for column in ("x", "y", "angle"):
            assert len(result[series][column]) == FRAME_COUNT
    assert result["error_xy_px"] >= 0
    assert result["frame_error_xy_px"] >= 0
    assert result["error_angle_deg"] >= 0
    for key in ("comparison_url", "shaken_url"):
        video = client.get(result[key])
        assert video.status_code == 200
        assert video.headers["content-type"] == "video/mp4"


def test_shake_unknown_clip_is_404(client):
    response = client.post("/api/shake", json={"clip": "missing.mp4", "amp_px": 4, "max_rot_deg": 1, "seed": 0})
    assert response.status_code == 404


def test_shake_amplitude_out_of_range_is_400(client):
    response = client.post("/api/shake", json={"clip": "shaky.mp4", "amp_px": 0, "max_rot_deg": 1, "seed": 0})
    assert response.status_code == 400


def test_results_list_runs_for_a_clip(client):
    assert client.get("/api/results", params={"clip": "shaky.mp4"}).json() == []
    for sigma in (2.0, 3.0):
        client.post("/api/stabilize", json={"clip": "shaky.mp4", "filter": "gaussian", "parameters": {"sigma": sigma}})

    results = client.get("/api/results", params={"clip": "shaky.mp4"}).json()

    assert len(results) == 2
    assert {result["parameters"]["sigma"] for result in results} == {2.0, 3.0}
    for result in results:
        assert result["filter"] == "gaussian"
        assert "shake_rms_px" in result["metrics"]["stabilized"]
        for key in ("stabilized_url", "comparison_url"):
            assert client.get(result[key]).status_code == 200


def test_same_run_twice_is_one_result(client):
    request = {"clip": "shaky.mp4", "filter": "gaussian", "parameters": {"sigma": 2.0}}
    client.post("/api/stabilize", json=request)
    client.post("/api/stabilize", json=request)
    assert len(client.get("/api/results", params={"clip": "shaky.mp4"}).json()) == 1
