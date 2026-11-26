"""断点下载回归：不访问网络，也不下载真实权重。"""
import importlib.util
import io
import json
from pathlib import Path
from unittest.mock import patch

import pytest

spec = importlib.util.spec_from_file_location(
    'model_download', Path(__file__).resolve().parents[1] / 'download_original_models.py'
)
download = importlib.util.module_from_spec(spec)
spec.loader.exec_module(download)


class Response(io.BytesIO):
    status = 206

    def __init__(self, body, content_range):
        super().__init__(body)
        self.headers = {'Content-Range': content_range}


def prepare(target, total=10):
    target.with_name(target.name + '.part').write_bytes(b'abc')
    parts = target.with_name(target.name + '.parts')
    parts.mkdir()
    (parts / 'state.json').write_text(json.dumps({'base': 3, 'total': total}))
    (parts / '3').write_bytes(b'de')
    return parts


def test_resume_preserves_downloaded_bytes_and_merges(tmp_path):
    target = tmp_path / 'model.bin'
    prepare(target)
    ranges = []

    def open_request(request, **kwargs):
        value = request.get_header('Range')
        ranges.append(value)
        if value == 'bytes=0-0':
            return Response(b'a', 'bytes 0-0/10')
        assert value == 'bytes=5-9'
        return Response(b'fghij', 'bytes 5-9/10')

    with patch.object(download.urllib.request, 'urlopen', side_effect=open_request):
        assert download.parallel_download('https://example.test/model.bin', target)
    assert target.read_bytes() == b'abcdefghij'
    assert ranges == ['bytes=0-0', 'bytes=5-9']
    assert not target.with_name(target.name + '.parts').exists()


def test_changed_remote_size_does_not_mix_models(tmp_path):
    target = tmp_path / 'model.bin'
    prepare(target, total=11)
    with patch.object(download.urllib.request, 'urlopen', return_value=Response(b'a', 'bytes 0-0/10')):
        with pytest.raises(RuntimeError, match='size changed'):
            download.parallel_download('https://example.test/model.bin', target)
    assert not target.exists()
    assert target.with_name(target.name + '.part').read_bytes() == b'abc'


def test_wrong_range_does_not_append_invalid_bytes(tmp_path):
    target = tmp_path / 'model.bin'
    parts = prepare(target)

    def open_request(request, **kwargs):
        if request.get_header('Range') == 'bytes=0-0':
            return Response(b'a', 'bytes 0-0/10')
        return Response(b'abcdefghij', 'bytes 0-9/10')

    with patch.object(download.urllib.request, 'urlopen', side_effect=open_request), patch.object(download.time, 'sleep'):
        with pytest.raises(OSError, match='range mismatch'):
            download.parallel_download('https://example.test/model.bin', target)
    assert not target.exists()
    assert (parts / '3').read_bytes() == b'de'
