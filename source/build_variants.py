"""Two one-shot SVG animations over the same real contribution calendar.
Optional Pillow/ffmpeg motion previews loop only for side-by-side review.
"""
from pathlib import Path
import argparse,json,math,random,copy,subprocess,xml.etree.ElementTree as E
import generate_grid as g
R=Path(__file__).resolve().parents[1];NS='http://www.w3.org/2000/svg';Q='{'+NS+'}'
E.register_namespace('',NS)
BG=g.BG;LI=g.LI;AM=g.AM;PEARL=g.PEARL;BORDER=g.BORDER
DURATION=9;FPS=24

def clamp(x):return max(0,min(1,x))
def ease(x):x=clamp(x);return x*x*(3-2*x)
def interp(a,b,u):return a+(b-a)*u
def pos(a,b,u):return (interp(a[0],b[0],u),interp(a[1],b[1],u))
def element(tag,attrs=None,body=None):
 e=E.Element(Q+tag,{k:str(v) for k,v in (attrs or {}).items()})
 if body is not None:e.text=body
 return e

def agent_face():
 return E.fromstring(f'<g xmlns="{NS}"><path d="M-6-11H6L12-5V5L6 11H-6L-12 5V-5Z" fill="{BORDER}" stroke="{LI}" stroke-width="1.4"/><path d="M0-11V-17" stroke="{AM}" stroke-width="1.4"/><circle cy="-18" r="2" fill="{LI}"/><circle cx="-4" cy="-1" r="1.6" fill="{PEARL}"/><circle cx="4" cy="-1" r="1.6" fill="{PEARL}"/><path d="M-3 5H3" stroke="{AM}" stroke-width="1.2"/></g>')

def base(cal):
 root=E.fromstring(g.renderer(cal,True));cells=[]
 for e in list(root):
  if e.tag==Q+'rect' and e.find(Q+'title') is not None:
   cells.append(e);root.remove(e)
  elif e.tag==Q+'g' and e.get('transform')=='translate(52 266)':root.remove(e)
 return root,cells

def model(cal):
 root,raw=base(cal);cols=sorted(set(float(e.get('x')) for e in raw));colindex={x:i for i,x in enumerate(cols)}
 splits=[(i*len(cols)//4,(i+1)*len(cols)//4) for i in range(4)]
 rng=random.Random(908);cells=[]
 for e in raw:
  x=float(e.get('x'));y=float(e.get('y'));ci=colindex[x];row=round((y-112)/18)
  section=next(i for i,(lo,hi) in enumerate(splits) if lo<=ci<hi);lo,hi=splits[section]
  sweep=(ci-lo)/max(1,hi-lo-1)
  sx=rng.uniform(111,1040);sy=rng.uniform(114,226)
  begin=.7+rng.random()*2.5+abs(sx-576)/1000*.6
  cells.append({'e':e,'x':x,'y':y,'ci':ci,'row':row,'section':section,'local':sweep,'swarm_start':1.0+sweep*3.6+row*.055,'star_start':begin,'sx':sx,'sy':sy,'fill':e.get('fill')})
 return root,cells,cols,splits

def cellstate(mode,c,t):
 target=(c['x'],c['y'])
 if mode=='swarm':
  p=clamp((t-c['swarm_start'])/.48);u=ease(p)
  start=(target[0],86)
  return (*pos(start,target,u),interp(4,13,u),p)
 p=clamp((t-c['star_start'])/2.15);u=ease(p)
 # Slight coherent swirl turns loose stars into their fixed calendar slots.
 x,y=pos((c['sx'],c['sy']),target,u)
 x+=math.sin(math.pi*u)*(c['y']-172)*.35
 y+=math.sin(math.pi*u)*(c['x']-576)*.035
 alpha=ease(t/.6)*(.42+.58*u)
 return x,y,interp(3.8,13,u),alpha

def workerstate(i,t,cols,splits):
 lo,hi=splits[i];a=(cols[lo]+6,65);b=(cols[hi-1]+6,65);hub=(52,266)
 if t<1:return (*pos(hub,a,ease(t)),clamp(t*3))
 if t<4.6:return (*pos(a,b,clamp((t-1)/3.6)),1)
 if t<5.4:return (*b,1)
 if t<6.8:
  u=ease((t-5.4)/1.4);end=(52+(i-1.5)*3,266)
  return (*pos(b,end,u),1-clamp((t-6.45)/.35))
 return (*hub,0)

def add_animated(root,mode,cells,cols,splits):
 root.find(Q+'title').text=('Swarm assembly' if mode=='swarm' else 'Pixel constellation')+' — pratmegs contribution activity'
 for c in cells:
  start=c['swarm_start'] if mode=='swarm' else c['star_start'];dur=.48 if mode=='swarm' else 2.15
  group=element('g');rect=copy.deepcopy(c['e']);x,y,size,alpha=cellstate(mode,c,0)
  for k,v in [('x',x),('y',y),('width',size),('height',size),('opacity',alpha)]:rect.set(k,f'{v:.3f}')
  for attr,idx in [('x',0),('y',1),('width',2),('height',2),('opacity',3)]:
   if mode=='constellation' and attr=='opacity':
    samples=[cellstate(mode,c,(start+dur)*j/60)[3] for j in range(61)]
    rect.append(element('animate',{'attributeName':attr,'values':';'.join(f'{v:.3f}' for v in samples),'begin':'0s','dur':f'{start+dur:.3f}s','fill':'freeze'}));continue
   samples=[cellstate(mode,c,start+dur*j/40)[idx] for j in range(41)]
   rect.append(element('animate',{'attributeName':attr,'values':';'.join(f'{v:.3f}' for v in samples),'begin':f'{start:.3f}s','dur':f'{dur:.3f}s','fill':'freeze'}))
  group.append(rect);root.append(group)
 if mode=='swarm':
  for i in range(4):
   group=agent_face();st=workerstate(i,0,cols,splits);group.set('transform',f'translate({st[0]} {st[1]})');group.set('opacity','0')
   states=[workerstate(i,6.8*j/204,cols,splits) for j in range(205)]
   group.append(element('animateTransform',{'attributeName':'transform','type':'translate','values':';'.join(f'{x:.3f} {y:.3f}' for x,y,a in states),'dur':'6.8s','fill':'freeze'}))
   group.append(element('animate',{'attributeName':'opacity','values':';'.join(f'{a:.3f}' for x,y,a in states),'dur':'6.8s','fill':'freeze'}));root.append(group)
  dock=agent_face();dock.set('transform','translate(52 266)');dock.set('opacity','0');dock.append(element('animate',{'attributeName':'opacity','from':'0','to':'1','begin':'6.5s','dur':'.3s','fill':'freeze'}));root.append(dock)
 return root

def render_preview(mode,cells,cols,splits,basepng):
 from PIL import Image,ImageDraw
 S=2
 background=Image.open(basepng).convert('RGB')
 def draw_agent(d,x,y,alpha):
  if alpha<=0:return
  def C(h):return tuple(round(int(h[j:j+2],16)*alpha+int(BG[j:j+2],16)*(1-alpha)) for j in (1,3,5))
  poly=[(-6,-11),(6,-11),(12,-5),(12,5),(6,11),(-6,11),(-12,5),(-12,-5)]
  pts=[((x+xx)*S,(y+yy)*S) for xx,yy in poly]
  d.polygon(pts,fill=C(BORDER));d.line(pts+[pts[0]],fill=C(LI),width=3,joint='curve')
  d.line((x*S,(y-11)*S,x*S,(y-17)*S),fill=C(AM),width=3)
  d.ellipse((x*S-4,(y-18)*S-4,x*S+4,(y-18)*S+4),fill=C(LI))
  for dx in [-4,4]:d.ellipse(((x+dx)*S-3,(y-1)*S-3,(x+dx)*S+3,(y-1)*S+3),fill=C(PEARL))
  d.line(((x-3)*S,(y+5)*S,(x+3)*S,(y+5)*S),fill=C(AM),width=2)
 out=R/'assets'/f'{mode}-preview.mp4'
 proc=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pixel_format','rgb24','-video_size','1200x300','-framerate',str(FPS),'-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','18',str(out)],stdin=subprocess.PIPE)
 for i in range(DURATION*FPS):
  t=i/FPS;im=background.copy();layer=Image.new('RGBA',im.size);d=ImageDraw.Draw(layer)
  for c in cells:
   x,y,size,alpha=cellstate(mode,c,t)
   if alpha<.01:continue
   fill=tuple(int(c['fill'][j:j+2],16) for j in (1,3,5))+(round(255*alpha),)
   d.rounded_rectangle((x*S,y*S,(x+size)*S,(y+size)*S),radius=min(4,size*S/3),fill=fill)
  im=Image.alpha_composite(im.convert('RGBA'),layer).convert('RGB');d=ImageDraw.Draw(im)
  if mode=='swarm':
   for j in range(4):draw_agent(d,*workerstate(j,t,cols,splits))
   if t>6.5:draw_agent(d,52,266,clamp((t-6.5)/.3))
  if i in [round(2.8*FPS),round(7.5*FPS)]:im.resize((1200,300),Image.Resampling.LANCZOS).save(R/'assets'/f'{mode}-stage-{i}.png')
  proc.stdin.write(im.resize((1200,300),Image.Resampling.LANCZOS).tobytes())
 proc.stdin.close();assert proc.wait()==0
 subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(out),'-vf','split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4','-loop','0',str(R/'assets'/f'{mode}-preview.gif')],check=True)
 print('Rendered',mode,'motion preview',flush=True)

def main():
 p=argparse.ArgumentParser();p.add_argument('--live',action='store_true');p.add_argument('--previews',action='store_true');p.add_argument('--mode',choices=['swarm','constellation','both'],default='both');a=p.parse_args()
 cal=g.fetch('pratmegs') if a.live else json.loads((R/'data/calendar.json').read_text())
 root,cells,cols,splits=model(cal)
 assert len(cells)==len(cal['days']) and cal['total']==sum(d['count'] for d in cal['days'])
 basepath=R/'assets/preview-background.svg';E.ElementTree(root).write(basepath)
 if a.previews:
  subprocess.run(['inkscape',str(basepath),'--export-type=png','--export-width=2400','--export-filename='+str(R/'assets/preview-background.png')],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 for mode in ['swarm','constellation'] if a.mode=='both' else [a.mode]:
  svgroot=add_animated(copy.deepcopy(root),mode,cells,cols,splits)
  E.ElementTree(svgroot).write(R/'assets'/f'{mode}-grid.svg',encoding='utf-8',xml_declaration=True)
  for c in cells:
   final=cellstate(mode,c,9)
   assert abs(final[0]-c['x'])<.0001 and abs(final[1]-c['y'])<.0001 and final[2]==13 and final[3]==1
  if a.previews:render_preview(mode,cells,cols,splits,R/'assets/preview-background.png')
 print('Both animations preserve all real daily counts, final positions, and colors.',flush=True)
if __name__=='__main__':main()
