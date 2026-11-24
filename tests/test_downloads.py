import io
import json
import pytest
import common

class Response:
    def __init__(self,data,status=200,headers=None,interrupt=False):
        self.stream=io.BytesIO(data);self.status=status;self.headers=headers or {'Content-Length':str(len(data)),'ETag':'"fixture"'}
        self.interrupt=interrupt;self.calls=0
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def read(self,size):
        self.calls+=1
        if self.interrupt and self.calls>1:raise IOError('synthetic interrupted transfer')
        return self.stream.read(2 if self.interrupt else size)

@pytest.fixture
def workspace(tmp_path,monkeypatch):
    monkeypatch.setattr(common,'ROOT',tmp_path)
    (tmp_path/'configs').mkdir()
    (tmp_path/'configs/dataset_config.yaml').write_text('raw_download_budget_bytes: 1000\nminimum_free_bytes: 0\n')
    return tmp_path

def test_manifest_atomic_hash_and_reuse(workspace):
    dest=workspace/'raw/file.bin'
    common.download('https://example.invalid/test',dest,opener=lambda *a,**k:Response(b'abcdef'))
    manifest=common.read_json(workspace/'data/interim/download_manifests/files.json')
    assert manifest['raw\\file.bin' if 'raw\\file.bin' in manifest else 'raw/file.bin']['status']=='complete'
    assert dest.read_bytes()==b'abcdef'
    common.download('https://example.invalid/test',dest,opener=lambda *a,**k:pytest.fail('Must use verified cache'))
    dest.write_bytes(b'changed')
    with pytest.raises(FileExistsError):common.download('https://example.invalid/test',dest)

def test_resume_interrupted_transfer(workspace):
    dest=workspace/'raw/file.bin'
    with pytest.raises(IOError):common.download('https://example.invalid/test',dest,opener=lambda *a,**k:Response(b'abcdef',interrupt=True))
    assert not dest.exists()
    def resumed(req,**kwargs):
        assert req.get_header('Range')=='bytes=2-'
        assert req.get_header('If-range')=='"fixture"'
        return Response(b'cdef',206,{'Content-Length':'4','Content-Range':'bytes 2-5/6','ETag':'"fixture"'})
    common.download('https://example.invalid/test',dest,opener=resumed)
    assert dest.read_bytes()==b'abcdef'

def test_server_ignoring_range_restarts(workspace):
    dest=workspace/'raw/file.bin'
    with pytest.raises(IOError):common.download('https://example.invalid/test',dest,opener=lambda *a,**k:Response(b'abcdef',interrupt=True))
    common.download('https://example.invalid/test',dest,opener=lambda *a,**k:Response(b'abcdef'))
    assert dest.read_bytes()==b'abcdef'

def test_checksum_failure_never_complete(workspace):
    dest=workspace/'raw/file.bin'
    with pytest.raises(ValueError):common.download('https://example.invalid/test',dest,expected_sha256='bad',opener=lambda *a,**k:Response(b'test'))
    assert not dest.exists()

def test_shared_budget(workspace):
    common.download('https://example.invalid/a',workspace/'raw/a',opener=lambda *a,**k:Response(b'a'*700))
    with pytest.raises(ValueError):common.download('https://example.invalid/b',workspace/'raw/b',opener=lambda *a,**k:Response(b'b'*400))
