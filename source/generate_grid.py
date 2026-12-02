#!/usr/bin/env python3
"""Public GitHub contribution calendar -> self-contained animated SVG.
No credentials required for reading the public calendar. Uses Python stdlib only.
Glyph outlines are precompiled in font-paths.json, so fontTools is not needed here.
"""
from __future__ import annotations
import argparse,json,re,urllib.request
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from datetime import date,timedelta,datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
BG='#19151E';BORDER='#392D42';AM='#8C7498';LI='#C4ABCE';PEARL='#F4EFF5'
PALETTE=['#302737',BORDER,AM,LI,PEARL]
START=.7;SWEEP=5.2;ROW_LAG=.045;SETTLE=.38;HOME=7.4
MONTHS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']

class CalendarParser(HTMLParser):
 def __init__(self):
  super().__init__();self.cells={};self.tips={};self.tip=None;self.header=False;self.header_text='';self.days_header=0
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='td' and a.get('data-date'):
   self.cells[a['id']]={'date':a['data-date'],'level':int(a['data-level'])}
  if tag=='tool-tip':self.tip=a.get('for');self.tips[self.tip]=''
  if tag=='h2' and a.get('id')=='js-contribution-activity-description':self.header=True
 def handle_data(self,data):
  if self.tip is not None:self.tips[self.tip]+=data
  if self.header:self.header_text+=data
 def handle_endtag(self,tag):
  if tag=='tool-tip':self.tip=None
  if tag=='h2':self.header=False
 def calendar(self,username):
  days=[]
  for ident,d in self.cells.items():
   text=self.tips.get(ident,'').strip()
   if text.startswith('No contributions'):n=0
   else:
    m=re.match(r'([\d,]+) contributions?\b',text)
    if not m:raise ValueError('Missing or unrecognized contribution count for '+d['date'])
    n=int(m.group(1).replace(',',''))
   if not 0<=d['level']<=4:raise ValueError('Unknown contribution level')
   days.append(dict(d,count=n))
  days.sort(key=lambda d:d['date'])
  if not 350<=len(days)<=380:raise ValueError(f'Unexpected calendar size: {len(days)}')
  dates=[date.fromisoformat(d['date']) for d in days]
  if len(set(dates))!=len(dates) or any(b-a!=timedelta(days=1) for a,b in zip(dates,dates[1:])):raise ValueError('Calendar dates are not unique and consecutive')
  m=re.search(r'([\d,]+)\s+contributions?\s+in',self.header_text)
  if not m:raise ValueError('Contribution total missing')
  total=int(m.group(1).replace(',',''))
  if total!=sum(d['count'] for d in days):raise ValueError('Calendar total does not match the daily counts')
  return {'username':username,'source':'public GitHub contribution calendar','fetched_at':datetime.now(timezone.utc).isoformat(),'total':total,'days':days}

def fetch(username):
 if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})',username):raise ValueError('Invalid GitHub username')
 req=urllib.request.Request('https://github.com/users/'+username+'/contributions',headers={'User-Agent':'DOT-profile-contribution-grid','Accept-Language':'en-US,en;q=0.9'})
 with urllib.request.urlopen(req,timeout=30) as resp:html=resp.read().decode('utf-8')
 p=CalendarParser();p.feed(html);return p.calendar(username)

def renderer(calendar,static=False):
 glyphs=json.loads((Path(__file__).parent/'font-paths.json').read_text())
 defs=[];defined=set()
 def text(s,x,y,size=12,fill=LI,tracking=0,anchor='start'):
  width=sum(glyphs[c]['width'] for c in s)*size/1000+tracking*max(0,len(s)-1)
  if anchor=='end':x-=width
  if anchor=='middle':x-=width/2
  out=[]
  for c in s:
   g=glyphs[c];ident='char'+str(ord(c))
   if ident not in defined:
    defined.add(ident);defs.append(f'<path id="{ident}" d="{g["d"]}"/>')
   if c!=' ':out.append(f'<use href="#{ident}" transform="translate({x:.3f} {y}) scale({size/1000} {-size/1000})"/>')
   x+=g['width']*size/1000+tracking
  return f'<g fill="{fill}">'+''.join(out)+'</g>'
 def reveal(body,begin,dur=.25):
  if static:return body
  return f'<g opacity="0">{body}<animate attributeName="opacity" from="0" to="1" begin="{begin:.3f}s" dur="{dur}s" fill="freeze"/></g>'
 days=calendar['days'];first=date.fromisoformat(days[0]['date']);sunday=first-timedelta(days=(first.weekday()+1)%7)
 weeks=1+(date.fromisoformat(days[-1]['date'])-sunday).days//7
 GX,GY,CELL,STEP=102,112,13,18;RIGHT=GX+(weeks-1)*STEP+CELL
 if weeks>54:raise ValueError('Calendar is wider than supported')
 total=calendar['total'];assert total==sum(d['count'] for d in days)
 content=f'<rect x="1" y="1" width="1198" height="298" rx="18" fill="{BG}" stroke="{BORDER}"/>'
 content+=text('CONTRIBUTION ACTIVITY',40,38,13,PEARL,tracking=1.3)
 content+=text(calendar['username'].upper(),1160,38,11,AM,tracking=1,anchor='end')
 # Faint panel gives empty cells sufficient separation from the card background.
 content+=f'<rect x="{GX-10}" y="{GY-12}" width="{RIGHT-GX+24}" height="{6*STEP+CELL+24}" rx="8" fill="#211B28"/>'
 for row,label in [(1,'Mon'),(3,'Wed'),(5,'Fri')]:content+=text(label,76,GY+row*STEP+10,10,AM,anchor='end')
 month_labels=[];last_month=None
 for d in days:
  dt=date.fromisoformat(d['date']);wi=(dt-sunday).days//7;row=(dt.weekday()+1)%7;x=GX+wi*STEP;y=GY+row*STEP
  begin=START+SWEEP*wi/max(1,weeks-1)+row*ROW_LAG
  # Omit a squeezed partial first month; labels use the first calendar day of each month.
  if dt.day==1:
   if not month_labels or wi-month_labels[-1][0]>=2:
    month_labels.append((wi,dt.month))
  title=escape(d['date']+': '+str(d['count'])+(' contribution' if d['count']==1 else ' contributions'))
  rect=f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{PALETTE[d["level"]]}" stroke="{AM}" stroke-opacity=".10" stroke-width=".5"><title>{title}</title></rect>'
  if static:content+=rect
  else:
   content+=f'<g opacity="0" transform="translate(0 4)">{rect}<animate attributeName="opacity" from="0" to="1" begin="{begin:.3f}s" dur=".16s" fill="freeze"/><animateTransform attributeName="transform" type="translate" values="0 4;0 -1;0 0" keyTimes="0;.7;1" begin="{begin:.3f}s" dur="{SETTLE}s" fill="freeze"/></g>'
 for wi,month in month_labels:content+=reveal(text(MONTHS[month-1],GX+wi*STEP,92,10,AM),max(0,START+SWEEP*wi/max(1,weeks-1)-.18),.3)
 # A narrow vertical wave follows the agent and trails gently down each row.
 if not static:
  for row in range(7):
   yy=GY+row*STEP
   wave=f'<rect x="-16" y="{yy-1}" width="35" height="15" rx="3" fill="{LI}" opacity=".06"/><rect x="0" y="{yy+3}" width="3" height="7" rx="1" fill="{PEARL}" opacity=".5"/>'
   t=START+row*ROW_LAG
   content+=f'<g opacity="0">{wave}<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.035;.94;1" begin="{t:.3f}s" dur="{SWEEP}s" fill="freeze"/><animateTransform attributeName="transform" type="translate" from="{GX+6} 0" to="{RIGHT-6} 0" begin="{t:.3f}s" dur="{SWEEP}s" fill="freeze"/></g>'
 # Summary and legend resolve once, then remain fixed.
 content+=reveal(text(f'{total} contributions',78,271,13,PEARL)+text('PUBLIC CALENDAR / LAST 12 MONTHS',395,271,10,AM),HOME+.1,.35)
 legend=text('less',952,271,10,AM,anchor='end')
 for i,c in enumerate(PALETTE):legend+=f'<rect x="{966+i*21}" y="259" width="13" height="13" rx="2" fill="{c}"/>'
 legend+=text('more',1080,271,10,AM)
 content+=reveal(legend,HOME+.1,.35)
 # The agent leads the scan and finally docks beside the actual total.
 face=f'<path d="M-6-11H6L12-5V5L6 11H-6L-12 5V-5Z" fill="{BORDER}" stroke="{LI}" stroke-width="1.4"/><path d="M0-11V-17" stroke="{AM}" stroke-width="1.4"/><circle cy="-18" r="2" fill="{LI}"/>'
 eyes=''
 for dx in [-4,4]:
  eyes+=f'<ellipse cx="{dx}" cy="-1" rx="1.6" ry="1.6" fill="{PEARL}">'
  if not static:eyes+=f'<animate attributeName="ry" values="1.6;1.6;.3;1.6;1.6" keyTimes="0;.9;.92;.94;1" begin="{HOME+1}s" dur="6.5s" repeatCount="indefinite"/>'
  eyes+='</ellipse>'
 face+=eyes+f'<path d="M-3 5H3" stroke="{AM}" stroke-width="1.2"/>'
 if static:content+=f'<g transform="translate(52 266)">{face}</g>'
 else:
  # Linear horizontal travel agrees exactly with column reveal times.
  vals=f'{GX+6} 65;{GX+6} 65;{RIGHT-6} 65;{RIGHT+22} 65;{RIGHT+22} 266;52 266'
  keys=f'0;{START/HOME:.5f};{(START+SWEEP)/HOME:.5f};.84;.90;1'
  content+=f'<g transform="translate({GX+6} 65)">{face}<animateTransform attributeName="transform" type="translate" values="{vals}" keyTimes="{keys}" begin="0s" dur="{HOME}s" fill="freeze"/></g>'
 title=escape(calendar['username']+' GitHub contribution activity')
 description=escape(f'{total} contributions from {days[0]["date"]} through {days[-1]["date"]}. An agent reveals each week once; the completed calendar stays fixed.')
 return f'<svg xmlns="http://www.w3.org/2000/svg" width="2400" height="600" viewBox="0 0 1200 300" role="img" aria-labelledby="title desc"><title id="title">{title}</title><desc id="desc">{description}</desc><defs>'+''.join(defs)+'</defs>'+content+'</svg>'

def main():
 p=argparse.ArgumentParser();p.add_argument('--username',default='pratmegs');p.add_argument('--input');p.add_argument('--html');p.add_argument('--output',default=str(ROOT/'assets/contribution-grid.svg'));p.add_argument('--snapshot');p.add_argument('--static',action='store_true');a=p.parse_args()
 if a.input:cal=json.loads(Path(a.input).read_text())
 elif a.html:
  parser=CalendarParser();parser.feed(Path(a.html).read_text());cal=parser.calendar(a.username)
 else:cal=fetch(a.username)
 if cal['username'].lower()!=a.username.lower():raise ValueError('Snapshot belongs to a different account')
 out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(renderer(cal,a.static))
 if a.snapshot:Path(a.snapshot).write_text(json.dumps(cal,indent=2))
 print(f'Generated {out}: {len(cal["days"])} days / {cal["total"]} contributions / {cal["username"]}')
if __name__=='__main__':main()
