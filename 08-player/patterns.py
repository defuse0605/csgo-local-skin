"""Colour procedural masks locally for the duration of a single preview."""
import struct

def _knife_zones(index, mid, n):
    # Use the selected model's UV layout. No image files leave the session.
    import numpy as np
    from PIL import Image
    from resources import content
    from finish import entry
    surface=entry(mid)
    folder=surface.split('/')[-2]
    mask_path=f'materials/models/weapons/customization/{folder}/{folder}_masks.vtf'
    def decode(path):
        data=content(index,path)
        w,h=struct.unpack_from('<HH',data,16)
        fmt=struct.unpack_from('<I',data,52)[0]
        if (data[:4]!=b'VTF\0' or fmt not in (13,15) or not (4<=w<=4096 and 4<=h<=4096)
                or w%4 or h%4 or struct.unpack_from('<H',data,24)[0]!=1):
            raise ValueError('本机刀具分区贴图格式不符')
        size=w*h//(2 if fmt==13 else 1)
        if len(data)<size+64:raise ValueError('刀具分区贴图不完整')
        im=Image.frombytes('RGBA',(w,h),data[-size:],'bcn',(1 if fmt==13 else 3,))
        return np.asarray(im.convert('RGB').resize((n,n),Image.Resampling.BILINEAR),dtype=np.float32)
    zone=decode(mask_path)/255.
    stock=decode(surface[:-3]+'vtf')
    # Exclude mixed channels used for trim and fasteners.
    blade=np.clip(zone[:,:,:1]-np.maximum(zone[:,:,1:2],zone[:,:,2:3]),0.,1.)
    return stock,blade

def colour_texture(index,spec,seed,mid,pid):
    import numpy as np
    from PIL import Image
    from resources import content
    n=1024
    style=spec['style']
    colours=np.asarray(spec['colors'],dtype=np.float32)
    base=spec['texture']
    if base:
        data=content(index,base)
        w,h=struct.unpack_from('<HH',data,16)
        fmt=struct.unpack_from('<I',data,52)[0]
        if data[:4]!=b'VTF\0' or fmt not in (3,12,13,15) or not (4<=w<=4096 and 4<=h<=4096):
            raise ValueError('当前纹理格式未适配')
        size=w*h//(2 if fmt==13 else 1)
        # The local archive has one frame, one surface and full mip chains.
        if struct.unpack_from('<H',data,24)[0]!=1:raise ValueError('不支持动画纹理')
        if fmt in (3,12):
            size=w*h*(3 if fmt==3 else 4)
            if len(data)<size+64:raise ValueError('图案数据不完整')
            source=Image.frombytes('RGB',(w,h),data[-size:],'raw','BGR' if fmt==3 else 'BGRX')
        else:
            source=Image.frombytes('RGBA',(w,h),data[-size:],'bcn',(1 if fmt==13 else 3,))
        aligned=mid==7 and pid in (14,172,226,1070)
        scale=1 if aligned else min(12,max(.65,spec['scale']))
        tile=max(32,round(n/scale))
        source=source.convert('RGB').resize((tile,tile),Image.Resampling.LANCZOS)
        shift=0 if aligned else seed
        xc=(np.arange(n)+shift*167)%tile
        yc=(np.arange(n)+shift*83)%tile
        mask=np.asarray(source)[yc[:,None],xc[None,:]].astype(np.float32)/255.
        # Four-colour approximation. Each channel blends in another colour.
        rgb=colours[0]
        for i in range(3):
            alpha=mask[:,:,i:i+1]
            rgb=rgb*(1-alpha)+colours[i+1]*alpha
        if style in (5,6):
            rgb=rgb*(1.45+1.45*mask[:,:,:1])
    else:
        rgb=np.broadcast_to(colours[0],(n,n,3))
    from finish import KNIVES
    if mid in KNIVES and style in (2,3,5,6):
        stock,blade=_knife_zones(index,mid,n)
        # Keep the handle, hinges and their shading. Lift dark hydrographic colours.
        painted=rgb*(1.55 if style in (2,3) else 1.)
        rgb=stock+(painted-stock)*blade
    image=Image.fromarray(np.clip(rgb,0,255).astype('uint8'))
    return encode_rgb(image)

def encode_rgb(image):
    from PIL import Image
    n=image.width
    levels=[]
    while True:
        levels.append(image.tobytes())
        if image.width==1:break
        image=image.resize((image.width//2,)*2,Image.Resampling.BOX)
    header=bytearray(80)
    struct.pack_into('<4sIIIHHIHH',header,0,b'VTF\0',7,2,80,n,n,0,1,0)
    struct.pack_into('<fff',header,32,.35,.35,.35)
    struct.pack_into('<fIBiBBH',header,48,1.,2,len(levels),-1,0,0,1)
    return bytes(header)+b''.join(reversed(levels))
