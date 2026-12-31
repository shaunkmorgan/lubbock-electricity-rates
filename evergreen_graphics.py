"""Render original, reusable 1080px social graphics using local fonts and shapes."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from matplotlib import font_manager

SIZE = 1080
PALETTES = {
    'education': ('#174B70','#B9E5EF','#FFDD75','#FFFFFF','ELECTRICITY 101'),
    'renewal': ('#176653','#D0F3DC','#F9E29C','#FFFFFF','RENEWAL REMINDER'),
    'savings': ('#F3C65D','#503D15','#FFFFFF','#30250D','ENERGY-SAVING TIP'),
    'moving': ('#633F88','#E9D9FF','#F6D27A','#FFFFFF','MOVING TO LUBBOCK'),
}
FONT = font_manager.findfont(font_manager.FontProperties(family='DejaVu Sans'))
BOLD = font_manager.findfont(font_manager.FontProperties(family='DejaVu Sans',weight='bold'))

def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, size)

def wrap(draw, text, face, width):
    lines=[]; line=''
    for word in text.split():
        candidate=(line+' '+word).strip()
        if draw.textlength(candidate,font=face) <= width: line=candidate
        else:
            if not line or draw.textlength(word,font=face)>width: return None
            lines.append(line); line=word
    if line: lines.append(line)
    return lines

def icon(draw, theme, x, y, color):
    # Original line illustrations, no stock assets or emoji font dependencies.
    w=10
    if theme=='education':
        draw.ellipse((x+24,y+4,x+112,y+92),outline=color,width=w)
        draw.line([(x+46,y+86),(x+50,y+111),(x+86,y+111),(x+90,y+86)],fill=color,width=w,joint='curve')
        draw.line([(x+52,y+126),(x+84,y+126)],fill=color,width=w)
        draw.line([(x+68,y-12),(x+68,y-26)],fill=color,width=w)
        draw.line([(x+9,y+22),(x-3,y+10)],fill=color,width=w)
        draw.line([(x+127,y+22),(x+139,y+10)],fill=color,width=w)
    elif theme=='renewal':
        draw.rounded_rectangle((x,y+8,x+142,y+126),radius=15,outline=color,width=w)
        draw.line([(x,y+42),(x+142,y+42)],fill=color,width=w)
        for xx in (x+35,x+108): draw.line([(xx,y-4),(xx,y+25)],fill=color,width=w)
        draw.line([(x+40,y+82),(x+62,y+101),(x+103,y+65)],fill=color,width=w,joint='curve')
    elif theme=='moving':
        draw.line([(x-6,y+59),(x+70,y-3),(x+146,y+59)],fill=color,width=w,joint='curve')
        draw.line([(x+15,y+48),(x+15,y+126),(x+125,y+126),(x+125,y+48)],fill=color,width=w,joint='curve')
        draw.rectangle((x+54,y+78,x+86,y+126),outline=color,width=w)
    else:
        draw.polygon([(x+78,y-4),(x+17,y+72),(x+61,y+72),(x+48,y+136),(x+124,y+50),(x+77,y+50)],fill=color)

def make_evergreen(draft, path):
    background, muted, accent, foreground, label = PALETTES[draft.theme]
    image=Image.new('RGB',(SIZE,SIZE),background)
    draw=ImageDraw.Draw(image)
    # Large simple shapes supply color and movement without distracting from the headline.
    draw.arc((755,-185,1280,340),15,300,fill=muted,width=5)
    draw.arc((815,-125,1220,280),15,300,fill=muted,width=5)
    draw.rounded_rectangle((76,80,146,91),radius=5,fill=accent)
    draw.text((76,119),'LUBBOCK POWER BROKER',font=font(31,True),fill=muted)
    icon(draw,draft.theme,92,224,foreground if draft.theme=='savings' else accent)
    # Fit by actual pixel width, not estimated character counts.
    for size in range(88,46,-2):
        face=font(size,True)
        lines=wrap(draw,draft.headline,face,920)
        if lines and len(lines)*(size+13)<=440:
            break
    else: raise ValueError('Evergreen image headline does not fit; shorten it')
    y=410
    for line in lines:
        draw.text((76,y),line,font=face,fill=foreground,anchor='lt')
        y+=size+13
    draw.line((76,880,1004,880),fill=muted,width=3)
    draw.text((76,910),label,font=font(29,True),fill=muted)
    cta='Free renewal reminder · Link in caption' if draft.category=='renewal' else 'Compare plans · Link in caption'
    draw.text((76,963),cta,font=font(36,True),fill=foreground)
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    image.save(path,format='PNG',optimize=True)
    return path
