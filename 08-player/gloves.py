"""Local first person glove preview. Use existing model streams in place."""
import json,re,struct,zlib
from common import HOME,read,sha,check
from resources import content
meta=read(HOME/'gloves.json')
check(sha(meta)=='6b8562259f4b9c54711d4a6fab3b120e8f2417d9395106e622eda71a744aaa5b','手套目录校验失败')
doc=json.loads(meta)
TYPES={int(k):v for k,v in doc['types'].items()}
KITS={int(k):v for k,v in doc['kits'].items()}
DEFAULTS=tuple(doc['defaults'])
STREAMS=('.mdl','.dx90.vtx','.vvd','.ani')

def params(idx,path):
    text=re.sub(r'//[^\r\n]*','',content(idx,path).decode('latin1'))
    text=re.sub(r'(?<!")\$(\w+)\b',r'"$\1"',text)
    return {k.lower():v.strip('"').lower().replace('\\','/') for k,v in re.findall(r'"\$(\w+)"\s*("[^"]*"|\S+)',text)}
def values(s):
    return [float(v) for v in re.findall(r'-?(?:\d*\.)?\d+',s)]
def maps(idx,pid):
    p=params(idx,KITS[pid][1])
    palette=[values(p['palettecolor'+str(i)])[:3] for i in range(1,9)]
    check(all(len(v)==3 for v in palette),'色板缺失')
    def ref(key):
        name=p[key].lstrip('/').removesuffix('.vtf')
        path='materials/'+name+'.vtf'
        check(path in idx,'手套纹理缺失 '+name)
        return path
    return p,palette,ref('materialmask'),ref('ao'),ref('pattern') if 'pattern' in p else None

def decode(idx,path,dim):
    from PIL import Image
    b=content(idx,path)
    w,h=struct.unpack_from('<HH',b,16)
    fmt=struct.unpack_from('<I',b,52)[0]
    check(b[:4]==b'VTF\0' and 4<=w<=4096 and 4<=h<=4096 and fmt in (13,15) and struct.unpack_from('<H',b,24)[0]==1,'手套贴图格式不符')
    size=w*h//(2 if fmt==13 else 1)
    img=Image.frombytes('RGBA',(w,h),b[-size:],'bcn',(1 if fmt==13 else 3,))
    # The alpha of these masks carries palette IDs, not opacity.
    if img.size!=(dim,dim):
        img=Image.merge('RGBA',[ch.resize((dim,dim),Image.Resampling.BILINEAR) for ch in img.split()])
    return img

def colour(idx,pid,seed):
    import numpy as np
    from PIL import Image
    from patterns import encode_rgb
    p,pal,mask,ao,pattern=maps(idx,pid)
    n=1024
    palette=np.asarray(pal,dtype=np.float32)
    alpha=np.asarray(decode(idx,mask,n).getchannel('A'),dtype=np.float32)
    zones=np.clip(np.rint((alpha-18)/30),0,7).astype('uint8')
    rgb=palette[zones]
    if pattern:
        scale=max(.5,min(12.,values(p.get('patternscale','1'))[0]))
        tile=max(64,round(n/scale))
        pat=np.asarray(decode(idx,pattern,tile).convert('RGB'),dtype=np.float32)
        axis=np.arange(n)
        pat=pat[(axis[:,None]+seed*83)%tile,(axis[None,:]+seed*167)%tile]
        indices=[int(k)-1 for k in values(p.get('patterncolorindices',''))]
        if len(indices)==4 and all(0<=k<8 for k in indices):
            blend=palette[indices[0]]
            for j in range(3):
                a=pat[:,:,j:j+1]/255.
                blend=blend*(1.-a)+palette[indices[j+1]]*a
        else:blend=pat
        zone=int(float(p['patternreplaceindex']))-1
        select=zones==zone
        rgb[select]=blend[select]
    shade=np.asarray(decode(idx,ao,n).getchannel('G'),dtype=np.float32)
    rgb*= (.55+.55*shade/255.)[:,:,None]
    return encode_rgb(Image.fromarray(np.clip(rgb,0,255).astype('uint8')))

def record_pos(raw,end,idx,path):
    num,off,size,crc,pre,_=idx[path]
    marker=struct.pack('<IHHIIH',crc,len(pre),num,off,size,65535)
    basename=path.rsplit('/',1)[1].rsplit('.',1)[0].encode()+b'\0'
    token=basename+marker
    pos=raw.find(token,28,end)
    check(pos>=28 and raw.find(token,pos+1,end)==-1,'手套记录定位失败 '+path)
    return pos+len(basename)

def patch(raw,end,out,idx,item,assets):
    from finish import _dxt1_vtf
    mid,pid,seed=item['model_id'],item['paint_id'],item['seed']
    check(type(mid)==type(pid)==type(seed)==int and mid in TYPES and pid in KITS and KITS[pid][0]==mid and 0<=seed<=1000,'手套选择无效')
    tex=_dxt1_vtf(colour(idx,pid,seed))
    stem='desk9_g'+str(pid)+'_'+sha(tex)[:12]
    base='models/weapons/customization/paints/custom/'+stem
    check('materials/'+base+'.vtf' not in idx,'手套纹理名称冲突')
    assets[stem]=tex
    aliases={}
    for family in DEFAULTS:
        for suffix in STREAMS:
            dst=family+suffix
            src=TYPES[mid]['model']+suffix
            pos=record_pos(raw,end,idx,dst)
            num,off,size,crc,head,_=idx[src]
            check(not head and not idx[dst][4] and num!=32767 and size>0,'不支持的手套模型索引')
            struct.pack_into('<IHHIIH',out,pos,crc,0,num,off,size,65535)
            aliases[dst]=src
    for path in TYPES[mid]['materials']:
        num,off,size,crc,pre,_=idx[path]
        check(num==32767 and not size and zlib.crc32(pre)==crc,'手套材质格式不符')
        bump=params(idx,path)['bumpmap']
        check('materials/'+bump+'.vtf' in idx,'缺少手套法线')
        vmt=('"VertexLitGeneric"\n{\n"$basetexture" "'+base+'"\n"$bumpmap" "'+bump+'"\n'
             '"$phong" "1"\n"$phongexponent" "18"\n"$phongboost" ".45"\n"$color2" "[1.25 1.25 1.25]"\n}\n').encode()
        check(len(vmt)<=len(pre),'手套材质空间不足')
        vmt=vmt.ljust(len(pre),b' ')
        pos=record_pos(raw,end,idx,path)
        struct.pack_into('<I',out,pos,zlib.crc32(vmt))
        out[pos+18:pos+18+len(pre)]=vmt
    return aliases,set(TYPES[mid]['materials'])

