"""Generate original synthetic demonstration cards and clips. Requires Pillow and FFmpeg."""
from pathlib import Path
import subprocess
import tempfile
from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parents[1] / 'desk' / 'static'
LABELS = {
    'connect': 'Set a destination',
    'compose': 'Prepare a post',
    'captions': 'Edit each caption',
    'check': 'Review what will be sent',
    'plan': 'Choose a time',
    'delegate': 'Prepare for review',
    'deliver': 'Inspect each result',
}
def card(title, size, index=0):
    w, h = size
    im = Image.new('RGB', size, '#142126')
    draw = ImageDraw.Draw(im)
    for i in range(9):
        x = (i+1)*w//10
        y = h//2 + ((i+index)%5-2)*max(8,h//34)
        r = max(5,w//31)
        draw.ellipse((x-r,y-r,x+r,y+r),fill=('#9ac6aa' if (i+index)%3==0 else '#396458'))
    def font(n):
        try: return ImageFont.truetype('DejaVuSans.ttf', n)
        except OSError: return ImageFont.load_default(size=n)
    draw.text((w//12,h//8),'QFOLD / DRY RUN',font=font(max(12,w//27)),fill='#a5c3c2')
    draw.text((w//12,h*7//10),title,font=font(max(15,w//19)),fill='#f9efda')
    draw.text((w//12,h*8//10),'Synthetic demo • no live posting',font=font(max(11,w//33)),fill='#a5c3c2')
    return im

def video(dest, title, duration, size, temp, index=0):
    src = temp / 'card.png'
    card(title,size,index).save(src)
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-loop','1','-framerate','30',
        '-i',str(src),'-t',str(duration),'-c:v','libx264','-pix_fmt','yuv420p','-threads','1',
        '-map_metadata','-1','-movflags','+faststart'] + (['-b:v','240k','-minrate','240k','-maxrate','240k','-bufsize','480k','-x264-params','nal-hrd=cbr'] if dest.name=='tour.mp4' else []) + [str(dest)],check=True)

def main():
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        for index,(name,title) in enumerate(LABELS.items()):
            card(title,(640,360),index).save(ASSETS/f'{name}-poster.jpg')
            video(ASSETS/f'{name}.mp4',title,6,(640,360),temp,index)
        for index,(name,title,duration,size) in enumerate([
            ('day','An example publishing day',12,(640,360)),
            ('tour','Publishing sample',8,(720,1280)),
            ('wide','From draft to dry run',8,(640,360)),
            ('latte','Sample post export',9,(360,640)),
        ]):
            video(ASSETS/f'{name}.mp4',title,duration,size,temp,index)
        clips=[]
        for index,title in enumerate(['Draft a sample','Review each destination','Simulate delivery']):
            clip=temp/f'step{index}.mp4'
            video(clip,title,9,(360,640),temp,index)
            clips.append(clip)
        (temp/'list').write_text(''.join(f"file '{s.name}'\n" for s in clips))
        subprocess.run(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','1','-i',str(temp/'list'),
            '-c','copy','-map_metadata','-1','-movflags','+faststart',str(ASSETS/'workflow.mp4')],check=True)
        for name,title,size in [('ridge.jpg','Demo setting',(640,360)),('tour.jpg','Publishing sample',(360,640)),
            ('wide.jpg','From draft to dry run',(640,360)),('creator.webp','Sample workspace',(360,360)),
            ('pour.webp','Sample post',(360,640))]:
            card(title,size).save(ASSETS/name)
if __name__ == '__main__':
    main()
