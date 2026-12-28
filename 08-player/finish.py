"""Build single-session material definitions from validated local catalogue selections."""
import json,struct,zlib,hashlib
from pathlib import Path
from resources import index_vpk
from common import read,sha,check,HOME,INDEX_SHA
REGISTRY_SHA='56b5ebf8d96f57504885a813f61e57878e0833e6e431564953bd449b3f83eca1'
def registry():
    b=read(HOME/'paint.json')
    check(sha(b)==REGISTRY_SHA,'涂装清单被更改')
    doc=json.loads(b)
    return ({int(k):v for k,v in doc['guns'].items()},{int(k):v for k,v in doc['paints'].items()},{int(k):v for k,v in doc['knives'].items()})
GUNS,PAINTS,KNIVES=registry()
AK='materials/models/weapons/v_models/rif_ak47/ak47.vmt'
def kind(mid,pid):
    st=PAINTS[pid]['style']
    if mid==515 and pid in (12,1105):return '已见实机花纹'
    if mid in KNIVES and st in (2,3,5,6):return '刀身分区近似'
    if mid==7 and pid in (921,1238):return '已见实机花纹'
    if st in (7,9):return '内置贴图'
    if st==8:return '金属近似'
    return '配色近似'
def variable_texture(pid):
    return PAINTS[pid]['style'] not in (7,8,9)
def overlay_name(mid):
    return 'd7ak' if mid==7 else 'd7knife'
def material(mid,pid,limit,*,embedded=None):
    spec=PAINTS[pid]
    if mid==7 and pid==921:
        own=read(HOME/'gold.vmt')
        check(sha(own)=='48c61016120a00b3e1dbf3c8f660cef41e426a1955a2b55efb254256d0efa713','黄金藤蔓定义已更改')
        raw=b'\n'.join(x.strip() for x in own.splitlines() if b'phongdisablehalflambert' not in x)+b'\n'
    else:
        tex='desk7/'+overlay_name(mid) if variable_texture(pid) else spec['texture'][10:-4]
        if embedded:tex=embedded
        # A short distinctive identifier also distinguishes kits that use one shared pattern.
        lines=['"VertexLitGeneric"','{',f'"$basetexture" "{tex}"']
        if spec['normal']:lines.append('"$bumpmap" "'+spec['normal'][10:-4]+'"')
        metal=spec['style'] in (5,6,8,9)
        lines+=['"$phong" "1"','"$phongexponent" "90"', '"$phongboost" "3"' if metal else '"$phongboost" "1.4"',
                '"$color2" "[1.26 1.26 1.26]"']
        if metal:lines+=['"$envmap" "env_cubemap"','"$envmaptint" "[.11 .11 .11]"']
        lines+=['}',f'// {mid}-{pid}']
        raw=('\n'.join(lines)+'\n').encode('ascii')
    check(len(raw)<=limit and raw.count(b'{')==raw.count(b'}')==1,'本款材质空间不足')
    return raw.ljust(limit,b' ')
def verify(b,expected_size=0):
    magic,ver,t,d,cs,other,sig=struct.unpack_from('<7I',b)
    check((magic,ver,d,other,sig)==(0x55AA1234,2,expected_size,48,0) and 28+t+d+cs+48==len(b),'本地资源索引格式异常')
    for i,part in enumerate((b[28:28+t],b[28+t+d:-48],b[:-16])):
        pos=len(b)-48+16*i
        check(hashlib.md5(part).digest()==b[pos:pos+16],'索引格式检查失败')
    return 28+t
def entry(mid):
    return (GUNS if mid in GUNS else KNIVES)[mid]['material']
def _dxt1_vtf(blob):
    # Match the local VTF 7.5 resource table and pack 1024px textures
    # into the directory data section, without modifying any numbered archives.
    import io
    from PIL import Image
    check(len(blob)==4194383 and blob[:4]==b'VTF\0' and struct.unpack_from('<HH',blob,16)==(1024,1024)
          and struct.unpack_from('<I',blob,52)[0]==2,'预览贴图尺寸或格式不符')
    base=Image.frombytes('RGB',(1024,1024),blob[-3145728:])
    chunks=[]
    for n in (1,2,4,8,16,32,64,128,256,512,1024):
        im=base.resize((n,n),Image.Resampling.BOX) if n!=1024 else base
        if n<4:im=im.resize((4,4),Image.Resampling.NEAREST)
        buf=io.BytesIO()
        im.save(buf,format='DDS',pixel_format='DXT1')
        data=buf.getvalue()
        check(data[84:88]==b'DXT1' and len(data)==128+max(8,n*n//2),'贴图压缩格式异常')
        chunks.append(data[128:])
    header=bytearray(104)
    struct.pack_into('<4sIIIHHIHH',header,0,b'VTF\0',7,5,104,1024,1024,0,1,0)
    struct.pack_into('<fff',header,32,.24,.15,.12)
    struct.pack_into('<fIBiBBH',header,48,1.,13,11,13,16,16,1)
    pixels=b''.join(chunks)
    struct.pack_into('<I',header,68,3)
    struct.pack_into('<6I',header,80,1,104,48,232,0x02435243,zlib.crc32(pixels))
    return bytes(header)+chunks[4]+pixels

def _attach(out,end,assets):
    folder=b'materials/models/weapons/customization/paints/custom\0'
    start=out.index(b'\0vtf\0',28,end)+5
    pos=out.index(folder,start,end)+len(folder)
    check(out[pos:pos+10]==b'xray_p250\0','预览贴图索引位置不符')
    entries=bytearray()
    data=bytearray()
    for stem,blob in assets.items():
        entries.extend(stem.encode('ascii')+b'\0'+struct.pack('<IHHIIH',zlib.crc32(blob),0,32767,len(data),len(blob),65535))
        data.extend(blob)
    out[end:end]=data
    out[pos:pos]=entries
    end+=len(entries)
    struct.pack_into('<II',out,8,end-28,len(data))
    check(len(out)<=42*1024*1024,'预览贴图超过本地大小限制')
    return end

def default_knife(raw,end,out,idx,item):
    """Redirect first-person default models only. Do not touch the GG gold knife."""
    from common import require
    from gloves import record_pos
    require(HOME/'knife_variants.py','3a43b0ade042b1024a1043f315354a161ac48d60306779b52712d087bdea8f8d')
    from knife_variants import _KNIVES
    mid=item['model_id']
    team=item.get('preview_team','T')
    check(team in ('T','CT','ALL') and mid in _KNIVES,'刀具阵营或刀型错误')
    spec=_KNIVES[mid]
    check(spec.entity.decode()==KNIVES[mid]['entity'],'刀具模型清单不匹配')
    donor=spec.view_model.decode('ascii').removesuffix('.mdl')
    aliases={}
    for side in (('t','ct') if team=='ALL' else (team.lower(),)):
        base='models/weapons/v_knife_default_'+side
        for suffix in ('.mdl','.dx90.vtx','.vvd','.ani'):
            dst,src=base+suffix,donor+suffix
            pos=record_pos(raw,end,idx,dst)
            num,off,size,crc,pre,_=idx[src]
            check(not pre and not idx[dst][4] and num!=32767 and size>0,'刀具资源格式异常')
            struct.pack_into('<IHHIIH',out,pos,crc,0,num,off,size,65535)
            aliases[dst]=src
    return aliases

def build(raw,items,*,texture=True):
    check(sha(raw)==INDEX_SHA,'资源包版本不同，未写入')
    end=verify(raw)
    a=index_vpk(raw)
    out=bytearray(raw)
    changed=set()
    assets={}
    from common import catalogue
    _,pairs=catalogue()
    added=set()
    import gloves
    aliases={}
    for item in items:
        mid,pid,seed=item['model_id'],item['paint_id'],item['seed']
        if mid in gloves.TYPES:
            check(not aliases and (mid,pid) in pairs and texture,'手套组合无效')
            aliases,mats=gloves.patch(raw,end,out,a,item,assets)
            changed.update(mats)
            added.update('materials/models/weapons/customization/paints/custom/'+n+'.vtf' for n in assets)
            continue
        check(type(mid)==type(pid)==int and (mid,pid) in pairs and (mid in GUNS or mid in KNIVES),'枪械或刀具组合无效')
        target=entry(mid)
        check(target not in changed and type(seed)==int and 0<=seed<=1000,'装备冲突')
        changed.add(target)
        spec=PAINTS[pid]
        for key in ('texture','normal'):
            if spec[key]:check(spec[key] in a,'缺少内置贴图')
        num,off,size,crc,old,_=a[target]
        check(num==32767 and not size and zlib.crc32(old)==crc,'材质不是独立内嵌定义')
        pos=raw.index(old,28,end)
        check(raw.count(old)==1 and struct.unpack_from('<IHHIIH',raw,pos-18)==(crc,len(old),num,off,0,65535),'材质位置不唯一')
        embedded=None
        if texture and variable_texture(pid):
            from patterns import colour_texture
            payload=_dxt1_vtf(colour_texture(a,spec,seed,mid,pid))
            stem='desk7_k'+str(mid)+'_'+str(pid)+'_'+sha(payload)[:12]
            embedded='models/weapons/customization/paints/custom/'+stem
            asset='materials/'+embedded+'.vtf'
            check(asset not in a,'预览贴图命名冲突')
            assets[stem]=payload
            added.add(asset)
        new=material(mid,pid,len(old),embedded=embedded)
        out[pos:pos+len(old)]=new
        struct.pack_into('<I',out,pos-18,zlib.crc32(new))
    blades=[i for i in items if i['model_id'] in KNIVES]
    check(len(blades)<=1,'刀具数量异常')
    if blades:aliases.update(default_knife(raw,end,out,a,blades[0]))
    check(1<=len(changed)<=37,'装备数量异常')
    if assets:end=_attach(out,end,assets)
    out[-48:-32]=hashlib.md5(out[28:end]).digest()
    out[-16:]=hashlib.md5(out[:-16]).digest()
    b=bytes(out)
    verify(b,sum(map(len,assets.values())))
    table=index_vpk(b)
    check(len(a)==133676 and (a.keys() | added)==table.keys() and {p for p in a if a[p][:5]!=table[p][:5]}==(changed|set(aliases)),'非目标记录发生变化')
    for dst,src in aliases.items():check(table[dst][:5]==a[src][:5],'第一人称模型回读失败')
    for name in changed:check(table[name][3]==zlib.crc32(table[name][4]),'回读失败')
    offset=0
    for stem,blob in assets.items():
        asset='materials/models/weapons/customization/paints/custom/'+stem+'.vtf'
        check(table[asset]==(32767,offset,len(blob),zlib.crc32(blob),b'',end) and b[end+offset:end+offset+len(blob)]==blob,'贴图回读失败')
        offset+=len(blob)
    return b,{}
