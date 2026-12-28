"""Read selected installed Source 1 asset names and metadata. Never modify or extract VPK files."""
from pathlib import Path
import struct,sys,re,zlib
from common import BASE as game
cs=game/'csgo'
def index_vpk(blob=None):
    if blob is None:blob=(cs/'pak01_dir.vpk').read_bytes()
    magic, version, tree_size = struct.unpack_from('<3I', blob)
    if (magic, version) != (0x55AA1234, 2):
        raise ValueError('Unexpected VPK format')
    pos, end = 28, 28+tree_size
    def string():
        nonlocal pos
        sep=blob.index(b'\0',pos,end)
        v=blob[pos:sep].decode("utf8")
        pos=sep+1
        return v
    out={}
    while ext:=string():
        while folder:=string():
            while base:=string():
                crc,pre,chunk,off,size,tag=struct.unpack_from('<IHHIIH',blob,pos)
                pos+=18
                if tag!=65535:raise ValueError('entry')
                k=(folder+'/'+base+'.'+ext).lower()
                out[k]=(chunk,off,size,crc,blob[pos:pos+pre],end)
                pos+=pre
    if pos!=end:raise ValueError("tree")
    return out
def content(index,path):
    n,pos,l,crc,head,tree=index[path]
    archive=cs/('pak01_dir.vpk' if n==32767 else f'pak01_{n:03}.vpk')
    if l>50000000:raise ValueError('size')
    with archive.open('rb') as f:
        f.seek(pos+(tree if n==32767 else 0))
        data=head+f.read(l)
    if zlib.crc32(data)!=crc: raise ValueError(path)
    return data
def materials(b):
    def u(o):return struct.unpack_from('<I',b,o)[0]
    def z(o):return b[o:b.index(b'\0',o)].decode('ascii')
    if b[:4]!=b'IDST' or u(204)>128 or u(212)>128:raise ValueError('mdl')
    names=[z(j+u(j)) for j in range(u(208),u(208)+u(204)*64,64)]
    dirs=[z(u(u(216)+i*4)) for i in range(u(212))]
    return u(4),names,dirs
if __name__=='__main__':
    index=index_vpk()
    for k in sorted(index):
        if not re.search(sys.argv[1],k) or not k.endswith(('.vmt','.vtf','.mdl','.txt','.vdf')):continue
        print(k,end=' ')
        b=content(index,k)
        if k.endswith('.mdl'):print(materials(b))
        elif k.endswith('.vtf'):print('VTF',struct.unpack_from('<HH',b,16),struct.unpack_from('<I',b,52)[0])
        elif k.endswith('.vmt') and len(sys.argv)>2:print('\n',b.decode('utf-8','replace')[:1500])
        else:print(len(b))
