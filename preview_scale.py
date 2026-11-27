"""Fit the decoded 640x360 transport frame to the source aspect ratio and UI."""
from PIL import Image

def fit_size(w,h,max_w,max_h):
    factor=min(max_w/w,max_h/h)
    return max(1,round(w*factor)),max(1,round(h*factor))

def preview_image(raw, source_size, viewport):
    image=Image.frombytes('RGB',(640,360),raw)
    try:
        sw,sh=map(int,source_size)
        if sw>0 and sh>0:
            w,h=fit_size(sw,sh,640,360)
            # The decoder pads to 640x360; remove only its known padding.
            x,y=(640-w)//2,(360-h)//2
            image=image.crop((x,y,x+w,y+h))
    except (TypeError,ValueError,ZeroDivisionError): pass
    return image.resize(fit_size(*image.size,max(1,viewport[0]),max(1,viewport[1])),Image.Resampling.BILINEAR)
