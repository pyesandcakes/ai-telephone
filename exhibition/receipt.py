"""Monochrome supermarket-style receipt. Preview bytes are also the print bytes."""
import io
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

LOCATION = 'Atlas demo day artifice squad'
GROUP = 'Group 4 / CBL3'
FONTS = Path(__file__).with_name('fonts')


def _font(size, bold=False, custom=None):
    path = Path(custom) if custom else FONTS / ('DejaVuSansMono-Bold.ttf' if bold else 'DejaVuSansMono.ttf')
    return ImageFont.truetype(str(path), size) if path.is_file() else ImageFont.load_default(size=size)


def _wrap(draw, value, font, width):
    """Wrap long words too, without inserting spaces inside their text."""
    lines, line = [], ''
    for word in value.split():
        candidate = (line+' '+word).strip()
        if draw.textlength(candidate, font=font) <= width:
            line = candidate
            continue
        if line:
            lines.append(line); line = ''
        for character in word:
            if line and draw.textlength(line+character, font=font) > width:
                lines.append(line); line = ''
            line += character
    if line:
        lines.append(line)
    return lines


def _barcode(draw, code, y, width):
    # Import lazily to keep the receipt renderer independently importable.
    from .collection import PATTERNS
    values = [105] + [int(code[i:i+2]) for i in range(0, len(code), 2)]
    values += [(105+sum(i*v for i,v in enumerate(values[1:], 1))) % 103, 106]
    modules = 40 + sum(sum(int(w) for w in PATTERNS[value]) for value in values)
    scale = max(1, width//modules)
    x = (width-modules*scale)//2 + 20*scale
    for value in values:
        for i, size in enumerate(PATTERNS[value]):
            size = int(size)*scale
            if i % 2 == 0:
                draw.rectangle((x,y,x+size-1,y+49), fill='black')
            x += size
    return y+50


def render_receipt(image_bytes, initial, prompt, iteration, font_path=None, *,
                   issued_at=None, receipt_number='PREVIEW', session_label='',
                   collection_code=None, location=LOCATION, group=GROUP):
    return render_receipt_pages([{'image': image_bytes, 'prompt': prompt, 'iteration': iteration}], initial,
        font_path, issued_at=issued_at, receipt_number=receipt_number, session_label=session_label,
        collection_code=collection_code, location=location, group=group)[0]


def render_receipt_pages(items, initial, font_path=None, *, issued_at=None,
                         receipt_number='PREVIEW', session_label='', collection_code=None,
                         location=LOCATION, group=GROUP):
    """Use the PC's local clock at preview creation; never change time at print."""
    stamp = issued_at if issued_at is not None else datetime.now().astimezone()
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError('Receipt time must include a timezone')
    if collection_code is not None and (not isinstance(collection_code,str)
            or len(collection_code)!=40 or not collection_code.isascii() or not collection_code.isdigit()):
        raise ValueError('Invalid receipt collection barcode')
    width, margin, y = 384, 18, 22
    inner = width-2*margin
    canvas = Image.new('RGB',(width,2400),'white')
    draw = ImageDraw.Draw(canvas)
    pages = []

    def flush():
        nonlocal canvas, draw, y
        if y:
            output = io.BytesIO()
            canvas.crop((0,0,width,min(y,2400))).convert('1',dither=Image.Dither.NONE).save(output,'PNG')
            pages.append(output.getvalue())
        canvas = Image.new('RGB',(width,2400),'white')
        draw = ImageDraw.Draw(canvas)
        y = 0

    def ensure(height):
        if y+height > 2400:
            flush()

    body = _font(17,custom=font_path)
    small = _font(14,custom=font_path)
    label = _font(15,bold=True,custom=font_path)
    bold = _font(20,bold=True,custom=font_path)
    title = _font(32,bold=True,custom=font_path)

    def center(value, font=small, height=22):
        nonlocal y
        for line in _wrap(draw,str(value),font,inner):
            ensure(height)
            draw.text(((width-draw.textlength(line,font=font))/2,y),line,font=font,fill='black',anchor='lt')
            y += height

    def row(left,right,font=small,height=23):
        nonlocal y
        ensure(height)
        draw.text((margin,y),left,font=font,fill='black',anchor='lt')
        draw.text((width-margin-draw.textlength(right,font=font),y),right,font=font,fill='black',anchor='lt')
        y += height

    def rule():
        nonlocal y
        ensure(21)
        y += 6
        for x in range(margin,width-margin,9):
            draw.line((x,y,min(x+4,width-margin),y),fill='black',width=1)
        y += 15

    def paragraph(value):
        nonlocal y
        text = ' '.join(str(value).split())
        if len(text)>320:
            text = text[:317].rsplit(' ',1)[0]+'...'
        for line in _wrap(draw,text,body,inner):
            ensure(22)
            draw.text((margin,y),line,font=body,fill='black',anchor='lt')
            y += 22
        y += 10

    center('ARTIFICE',title,39)
    center('AI TELEPHONE',label,25)
    center(group.upper(),small,22)
    center(location,small,22)
    rule()
    row('DATE',stamp.strftime('%d/%m/%Y'))
    offset = stamp.strftime('%z')
    offset = offset[:3]+':'+offset[3:] if len(offset)==5 else offset
    row('TIME',stamp.strftime('%H:%M:%S')+' '+offset)
    row('RECEIPT',str(receipt_number).upper()[:16])
    if session_label:
        row('SESSION',str(session_label).upper()[:16])
    rule()
    row('QTY  DESCRIPTION','',label)
    for index, item in enumerate(items):
        iteration, image_bytes, prompt = item['iteration'], item['image'], item['prompt']
        row(' 1   '+('GENERATED IMAGE' if iteration>1 else 'UPLOADED IMAGE'),f'{max(0,iteration-1):02d}',body,27)
        y += 4
        with Image.open(io.BytesIO(image_bytes)) as source:
            image = ImageOps.exif_transpose(source).convert('L')
            image.thumbnail((inner,430),Image.Resampling.LANCZOS)
            image = image.convert('1',dither=Image.Dither.FLOYDSTEINBERG).convert('RGB')
            ensure(image.height+12)
            canvas.paste(image,((width-image.width)//2,y))
            y += image.height+12
        if index == 0:
            rule()
            row('INITIAL INTERPRETATION','',label,25)
            paragraph(initial or 'No interpretation available.')
        rule()
        row('SELECTED GENERATION PROMPT','',label,25)
        paragraph(prompt or 'Uploaded photograph; no written prompt.')
        if index+1 < len(items):
            rule()
    rule()
    row('ITEMS',str(len(items)),body,28)
    row('TOTAL',str(len(items))+(' PRINT' if len(items)==1 else ' PRINTS'),bold,33)
    rule()
    center('THANK YOU FOR TAKING PART',label,24)
    center('One input. Multiple interpretations.',small,23)
    if collection_code is not None:
        ensure(110)
        y += 10
        y = _barcode(draw,collection_code,y,width)+8
        center(collection_code[:20],small,19)
        center(collection_code[20:],small,19)
    y += 12
    center('Come back again',small,22)
    y += 16
    flush()
    return pages
