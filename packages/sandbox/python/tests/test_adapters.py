import io
import zipfile
from types import SimpleNamespace

import best_sandbox as b
import best_vfs as vfs
import fsspec
import pytest
from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter


@pytest.mark.asyncio
async def test_archive_checks_only_opened_content():
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as z:
        z.writestr("good", b"hello")
        z.writestr("bad", b"damaged")
    vol = vfs.ArchiveVolume(raw.getvalue().replace(b"damaged", b"changed"))
    assert (await vol.stat("bad")).size == 7
    assert await vol.read_range("good", 1, 2) == b"el"
    with pytest.raises(zipfile.BadZipFile):
        await vol.read_range("bad", 0, 1)


@pytest.mark.asyncio
async def test_fsspec_prefix_ranges_and_failures(monkeypatch):
    fs = fsspec.filesystem("memory", skip_instance_cache=True)
    fs.pipe("/data/report", b"12345")
    fs.pipe("/data/empty", b"")
    fs.pipe("/private", b"hidden")
    volume = vfs.FsspecVolume(fs, "/data/")
    sfs = b.VirtualFileSystem({"/assets": volume})
    assert [x.name for x in await sfs.listdir("/assets")] == ["empty", "report"]
    assert await volume.read_range("report", 2, 2) == b"34"
    assert await volume.read("empty") == b""
    with pytest.raises(ValueError):
        await volume.read("report", max_bytes=4)
    with pytest.raises(ValueError):
        await volume.read("../private")
    with pytest.raises(PermissionError):
        await sfs.write_file("/assets/other", "x")
    with pytest.raises(ValueError):
        vfs.FsspecVolume(fsspec.filesystem("file"), "/data")
    for root in ("/", "", "../assets", "s3://bucket"):
        with pytest.raises(ValueError):
            vfs.FsspecVolume(fs, root)
    monkeypatch.setattr(fs, "cat_file", lambda *a, **k: b"too much")
    with pytest.raises(ValueError, match="length"):
        await volume.read_range("report", 1, 1)
    monkeypatch.setattr(
        fs, "ls", lambda *a, **k: [{"name": "/data2/a", "type": "file", "size": 5}]
    )
    with pytest.raises(ValueError, match="prefix"):
        await volume.listdir("")


def test_telemetry_tracks_calls_without_payloads(monkeypatch):
    spans = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(spans))
    reader = InMemoryMetricReader()
    meter = MeterProvider(metric_readers=[reader])
    monkeypatch.setattr(trace, "get_tracer", provider.get_tracer)
    monkeypatch.setattr(metrics, "get_meter", meter.get_meter)
    plugin = b.opentelemetry_plugin()
    event = SimpleNamespace(
        sandbox_id="private",
        call_id="secret",
        kind="bash",
        backend="test",
        code="private",
        status="failed",
        elapsed_ms=3,
        sent_bytes=2,
        received_bytes=1,
    )
    plugin.on_execution_start(event)
    plugin.on_workspace_transfer(event)
    plugin.on_execution_end(event)
    (span,) = spans.get_finished_spans()
    assert span.status.status_code == trace.StatusCode.ERROR
    assert dict(span.attributes) == {
        "sandbox.backend": "test",
        "sandbox.runtime": "bash",
        "sandbox.status": "failed",
    }
    data = reader.get_metrics_data().resource_metrics[0].scope_metrics[0].metrics
    points = {m.name: m.data.data_points for m in data}
    assert points["best_sandbox.execution.duration"][0].sum == 3
    assert {
        p.attributes["sandbox.direction"]: p.value
        for p in points["best_sandbox.workspace.transfer"]
    } == {"sent": 2, "received": 1}
    provider.shutdown()
    meter.shutdown()
