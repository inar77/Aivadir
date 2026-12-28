"""Bounded precompression of immutable public static assets only.

This is deliberately *not* an API gzip middleware. We reuse Starlette's
path resolution, identity FileResponse and conditional response behavior.
Only a size-bounded snapshot of known compressible asset extensions gets an
alternative representation, with its own ETag and explicit negotiation.
"""
from dataclasses import dataclass
import gzip
from hashlib import sha256
import os
from pathlib import Path
import re
from types import MappingProxyType

from starlette.datastructures import Headers
from starlette.responses import FileResponse, Response
from starlette.staticfiles import NotModifiedResponse, StaticFiles

ASSET_TYPES = frozenset({'.css','.js','.mjs','.svg','.ttf','.otf'})
MAX_FILE_BYTES = 512 * 1024
MAX_TOTAL_BYTES = 4 * 1024 * 1024
MAX_ASSETS = 128
MIN_GAIN_BYTES = 128
_CODING = re.compile(r"[!#$%&'*+.^_`|~0-9a-zA-Z-]+\Z")
_QVALUE = re.compile(r'(0(?:\.[0-9]{0,3})?|1(?:\.0{0,3})?)\Z')


def _qualities(headers: Headers) -> tuple[int,int] | None:
    """Return gzip/identity qualities from valid lists; ambiguity => identity.

    Use integer thousandths and exact coding names; wildcard does not override
    an explicit encoding. In the absence of an explicit gzip offer or wildcard,
    stay with identity. Mixed or malformed quality parameters fail conservatively
    to identity rather than accidentally sending compressed bytes.
    """
    lines=headers.getlist('accept-encoding')
    if not lines:return (0,1000)
    if sum(map(len,lines))>4096:return None
    qualities={}
    for value in ','.join(lines).split(','):
        if not value.strip():continue  # empty members in HTTP lists are permitted
        segments=[x.strip() for x in value.split(';')];coding=segments[0].lower()
        if not _CODING.fullmatch(coding) or len(segments)>2:return None
        q=1000
        if len(segments)==2:
            name,sep,number=segments[1].partition('=');number=number.strip()
            if not sep or name.strip().lower()!='q' or not _QVALUE.fullmatch(number):return None
            whole,_,fraction=number.partition('.');q=int(whole)*1000+int((fraction+'000')[:3])
        if coding in qualities and qualities[coding]!=q:return None
        qualities[coding]=q
    wildcard=qualities.get('*',0)
    # Identity remains acceptable unless explicitly excluded, or excluded by *;q=0.
    identity=qualities.get('identity',0 if qualities.get('*')==0 else 1000)
    return qualities.get('gzip',wildcard),identity


def _fingerprint(st: os.stat_result) -> tuple[int,...]:
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns


@dataclass(frozen=True)
class _Variant:
    fingerprint: tuple[int,...]
    body: bytes
    etag: str


def _snapshot(directory: Path):
    """Read once at startup, capped by both file count and source byte budget."""
    base=directory.resolve();variants={};read_bytes=0;files=0
    for path in base.rglob('*'):
        if path.suffix.lower() not in ASSET_TYPES or path.is_symlink():continue
        try:
            if not path.is_file() or not path.resolve().is_relative_to(base):continue
            original=path.stat()
            if not 0<original.st_size<=MAX_FILE_BYTES:continue
            if files>=MAX_ASSETS or original.st_size+read_bytes>MAX_TOTAL_BYTES:break
            files+=1;read_bytes+=original.st_size
            # Bound actual read in case the file grows between stat and read.
            with path.open('rb') as file:source=file.read(original.st_size+1)
            if len(source)!=original.st_size or _fingerprint(original)!=_fingerprint(path.stat()):continue
            compressed=gzip.compress(source,compresslevel=6,mtime=0)
            if len(source)-len(compressed)<MIN_GAIN_BYTES:continue
            variants[str(path.resolve())]=_Variant(_fingerprint(original),compressed,'"'+sha256(compressed).hexdigest()+'-gzip"')
        except OSError:
            # StaticFiles remains responsible for lookup/errors. A failed
            # precompression never prevents serving its identity representation.
            continue
    return MappingProxyType(variants)


class PublicStaticFiles(StaticFiles):
    """StaticFiles with precomputed gzip alternatives for trusted local assets."""
    def __init__(self, *, directory: Path):
        super().__init__(directory=directory)
        self.variants=_snapshot(directory)

    def file_response(self,full_path,stat_result,scope,status_code=200):
        def identity(vary=False):
            response=super(PublicStaticFiles,self).file_response(full_path,stat_result,scope,status_code)
            if vary:response.headers.add_vary_header('Accept-Encoding')
            return response

        alternative=self.variants.get(os.fspath(full_path))
        if not alternative or status_code!=200:return identity()
        request=Headers(scope=scope);preferences=_qualities(request)
        if alternative.fingerprint!=_fingerprint(stat_result):
            # Never serve stale gzip bytes, even if a client accepts only gzip.
            if preferences is not None and not preferences[1]:
                return Response(status_code=406,headers={'Vary':'Accept-Encoding'})
            return identity(True)
        if preferences is None:return identity(True)
        gzip_quality,identity_quality=preferences
        if not (gzip_quality or identity_quality):
            # We have two representations and the request excludes both. This
            # applies only to known precompressed public assets, not the API.
            return Response(status_code=406,headers={'Vary':'Accept-Encoding'})
        if not gzip_quality or gzip_quality<identity_quality:return identity(True)
        if ('range' in request or 'if-range' in request) and identity_quality:
            # FileResponse handles byte ranges and conditional If-Range over
            # identity. If the client forbids identity, HTTP permits ignoring
            # Range and returning the full selected gzip representation instead.
            return identity(True)
        headers=dict(FileResponse(full_path,stat_result=stat_result).headers)
        headers.update({'content-encoding':'gzip','content-length':str(len(alternative.body)),
                        'etag':alternative.etag,'accept-ranges':'none','vary':'Accept-Encoding'})
        # Never pass identity tags through compressed representations. A weak
        # matching tag is still a valid If-None-Match for GET/HEAD. Inherit
        # Starlette's date comparison and add the wildcard against this variant.
        if request.get('if-none-match','').strip()=='*' or self.is_not_modified(Headers(headers),request):
            return NotModifiedResponse(Headers(headers))
        body=b'' if scope['method']=='HEAD' else alternative.body
        return Response(body,headers=headers,status_code=200)
