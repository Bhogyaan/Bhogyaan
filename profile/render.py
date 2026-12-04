#!/usr/bin/env python3
from __future__ import annotations
import json, os, sys, html, urllib.request
from pathlib import Path
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]; CARDS=ROOT/"profile"/"cards"
CFG=json.loads((ROOT/"config.json").read_text(encoding="utf-8"))
STATIC=os.getenv("STATIC","0")=="1"; TOKEN=os.getenv("GITHUB_TOKEN","")
USER=CFG["github"]["username"]
C={"bg":"#0B0D10","card":"#12161B","secondary":"#191F25","border":"#292F36","text":"#F4F1E9","muted":"#9BA3AC","orange":"#FF914D","gold":"#FFD166","sage":"#8FD694","pink":"#FF9EB1","blue":"#8CB8FF"}
def E(v): return html.escape(str(v),quote=True)
def T(x,y,s,n=13,c=None,w=400,f="Arial, sans-serif",extra=""):
 return f'<text x="{x}" y="{y}" fill="{c or C["text"]}" font-size="{n}" font-weight="{w}" font-family="{f}" {extra}>{E(s)}</text>'
def R(x,y,w,h,fill=None,rx=13,stroke=None,sw=1):
 return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill or C["card"]}" stroke="{stroke or C["border"]}" stroke-width="{sw}"/>'
def L(x1,y1,x2,y2,c=None,sw=1,extra=""):
 return f'<path d="M{x1} {y1} L{x2} {y2}" fill="none" stroke="{c or C["border"]}" stroke-width="{sw}" {extra}/>'
def base(title,sub,body,h=300):
 return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{h}" viewBox="0 0 1000 {h}" role="img" aria-labelledby="title desc">
<title id="title">{E(title)}</title><desc id="desc">{E(sub)}</desc>
<defs><linearGradient id="wash"><stop stop-color="{C["orange"]}" stop-opacity=".15"/><stop offset="1" stop-color="{C["sage"]}" stop-opacity=".015"/></linearGradient>
<linearGradient id="metal"><stop stop-color="#39434D"/><stop offset="1" stop-color="#171D23"/></linearGradient>
<pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><path d="M28 0H0V28" fill="none" stroke="{C["border"]}" stroke-width=".65"/></pattern>
<style>
.pulse{{animation:pulse 3s ease-in-out infinite}}.spin{{transform-box:fill-box;transform-origin:center;animation:spin 24s linear infinite}}.dash{{stroke-dasharray:8 10;animation:dash 8s linear infinite}}
@keyframes pulse{{50%{{opacity:.4}}}}@keyframes spin{{to{{transform:rotate(360deg)}}}}@keyframes dash{{to{{stroke-dashoffset:-180}}}}
@media(prefers-reduced-motion:reduce){{.pulse,.spin,.dash{{animation:none}}}}
</style></defs>
{R(0,0,1000,{h},C["bg"],20,C["border"])}<rect x="1" y="1" width="998" height="{h-2}" rx="20" fill="url(#grid)"/><rect width="1000" height="{h}" rx="20" fill="url(#wash)"/>
{T(30,38,title.upper(),11,C["orange"],700,"monospace",'letter-spacing="2"')}{T(30,67,sub,21,C["text"],700)}
{body}{T(970,h-17,"NRB / ENGINEERING PROFILE",9,C["muted"],500,"monospace",'text-anchor="end"')}</svg>'''
def save(name,svg):
 p=CARDS/name;p.write_text(svg,encoding="utf-8");ET.parse(p)
def metrics():
 d={"repositories":None,"stars":None,"followers":None,"contributions":None,"days":[],"languages":[],"source":"Unavailable"}
 if STATIC:return d
 headers={"User-Agent":"Bhogyaan-Profile-Renderer","Accept":"application/vnd.github+json"}
 if TOKEN:headers["Authorization"]="Bearer "+TOKEN
 def get(url):
  req=urllib.request.Request(url,headers=headers)
  with urllib.request.urlopen(req,timeout=20) as r:return json.loads(r.read())
 try:
  u=get(f"https://api.github.com/users/{USER}");rs=get(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner")
  d.update(repositories=u.get("public_repos"),followers=u.get("followers"),stars=sum(x.get("stargazers_count",0) for x in rs),languages=sorted({x["language"] for x in rs if x.get("language")}),source="GitHub REST API")
  if TOKEN:
   q='query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}'
   payload=json.dumps({"query":q,"variables":{"login":USER}}).encode()
   req=urllib.request.Request("https://api.github.com/graphql",data=payload,headers={**headers,"Content-Type":"application/json"})
   with urllib.request.urlopen(req,timeout=25) as r:g=json.loads(r.read())
   cal=g.get("data",{}).get("user",{}).get("contributionsCollection",{}).get("contributionCalendar",{})
   d["contributions"]=cal.get("totalContributions");d["days"]=[x for week in cal.get("weeks",[]) for x in week.get("contributionDays",[])];d["source"]="GitHub REST + GraphQL APIs"
 except Exception as ex:print("GitHub API unavailable:",type(ex).__name__,file=sys.stderr)
 return d
def hero(g):
 p=CFG["profile"];b=R(30,90,455,155)+R(30,90,455,30,C["secondary"])
 b+=''.join(f'<circle cx="{x}" cy="105" r="4" fill="{c}"/>' for x,c in [(49,C["pink"]),(64,C["gold"]),(79,C["sage"])])
 b+=T(50,145,"~/developer $ whoami",12,C["sage"],500,"monospace")+T(50,178,p["name"],28,C["text"],700)
 b+=T(50,203,p["headline"],14,C["orange"],600)+T(50,226,f'{p["designation"]} @ {p["company"]}',12,C["muted"],500,"monospace")+T(50,240,p["location"],11,C["muted"])
 b+='<g class="spin"><circle cx="748" cy="167" r="92" fill="none" stroke="#292F36" stroke-dasharray="3 8"/><circle cx="748" cy="167" r="63" fill="none" stroke="#FF914D" stroke-width="1.5" stroke-dasharray="22 14"/></g>'
 b+=f'<circle cx="748" cy="167" r="31" fill="url(#metal)" stroke="{C["gold"]}"/>'+T(748,174,"{ }",19,C["gold"],700,"monospace",'text-anchor="middle"')
 for x,y,l,c in [(650,115,"UI",C["sage"]),(843,104,"3D",C["pink"]),(856,220,"API",C["orange"]),(649,228,"CI",C["blue"])]:
  b+=L(748,167,x,y,c,1.2,'class="dash"')+f'<circle cx="{x}" cy="{y}" r="18" fill="{C["secondary"]}" stroke="{c}"/>'+T(x,y+4,l,10,c,700,"monospace",'text-anchor="middle"')
 for i,(lab,val) in enumerate([("REPOSITORIES",g["repositories"]),("STARS",g["stars"]),("FOLLOWERS",g["followers"]),("CONTRIBUTIONS",g["contributions"])]):
  x=30+i*235;b+=T(x,285,lab,9,C["muted"],600,"monospace")+T(x+190,286,str(val) if val is not None else "—",16,C["text"],700,"monospace",'text-anchor="end"')
 return base("01 / Developer identity","Building Experiences. Engineering Possibilities.",b,310)
def about():
 b=R(30,92,940,174)+R(30,92,940,30,C["secondary"])+T(50,112,"$ cat developer-profile.json",11,C["sage"],600,"monospace")
 b+=T(50,151,"N R Bhogyaan — a frontend-focused engineer building practical, polished web products.",15,C["text"],600)
 pts=["Reusable interfaces and maintainable component systems","Frontend performance and scalable application architecture","Interactive experiences, 3D scenes and browser media processing","Real-world product development and thoughtful delivery"]
 for i,s in enumerate(pts):b+=f'<circle cx="57" cy="{179+i*21}" r="3" fill="{C["orange"]}"/>'+T(70,183+i*21,s,12,C["muted"])
 b+=T(690,146,"CURRENT INTERESTS",10,C["orange"],700,"monospace")
 for i,s in enumerate(CFG["learning"]):b+=T(690,173+i*23,s,11)
 return base("02 / About the engineer","A product-minded frontend engineer with a creative systems mindset.",b)
def architecture():
 b=""
 nodes=[(65,"CLIENT","React.js · Next.js",C["sage"]),(300,"API LAYER","REST · Axios",C["orange"]),(535,"APPLICATION","Node · Express · PHP",C["pink"]),(770,"DATA","MongoDB · MySQL",C["blue"])]
 for x,a,z,c in nodes:b+=R(x,125,165,72,C["card"],12,c,1.4)+T(x+14,153,a,11,c,700,"monospace")+T(x+14,177,z,10,C["muted"])
 for x in [230,465,700]:b+=L(x,161,x+70,161,C["gold"],2,'class="dash"')
 b+=R(305,225,390,45,C["secondary"])+T(325,253,"GITHUB  →  ACTIONS  →  BUILD  →  HOSTING",11,C["text"],600,"monospace")
 b+=T(65,250,"AUTHENTICATION / REQUEST-RESPONSE / CRUD / DEPLOYMENT",10,C["muted"],600,"monospace")
 return base("03 / Application architecture","A practical view of the systems and integrations I work with.",b)
def tech():
 b=""
 for i,(group,items) in enumerate(CFG["technologies"].items()):
  x=30+(i%2)*475;y=90+(i//2)*56
  b+=R(x,y,445,46)+T(x+14,y+18,group.upper(),9,C["orange"],700,"monospace")+T(x+14,y+36," · ".join(items),11)
 return base("04 / Engineering ecosystem","Tools and technologies grounded in my professional profile.",b,330)
def creative():
 b=R(30,90,940,174)
 for i in range(7):b+=L(520+i*55,110,420+i*18,248)+L(470,120+i*20,900,120+i*20)
 b+='<g class="spin" transform="translate(260 175)"><ellipse rx="125" ry="43" fill="none" stroke="#FF914D"/><ellipse rx="125" ry="43" fill="none" stroke="#8FD694" transform="rotate(60)"/><ellipse rx="125" ry="43" fill="none" stroke="#8CB8FF" transform="rotate(120)"/></g>'
 b+=R(230,140,60,60,"url(#metal)",8,C["gold"],1.5)+T(260,176,"3D",17,C["gold"],700,"monospace",'text-anchor="middle"')
 b+=T(520,132,"SCENE WORKFLOW",10,C["orange"],700,"monospace")
 for i,s in enumerate(["Object transforms & gizmos","Scene and asset management","Camera paths and keyframes","Field-of-view simulation","Rigged character playback"]):b+=T(540,161+i*20,s,12)
 b+=T(520,253,"THREE.JS / REACT THREE FIBER / JAVASCRIPT",10,C["muted"],600,"monospace")
 return base("05 / 3D & creative engineering","Spatial interfaces, scene systems and interactive visualization.",b)
def video():
 b=R(30,90,940,174)+R(48,108,590,116,C["secondary"],10)+T(64,129,"LOCAL MEDIA WORKSPACE",9,C["orange"],700,"monospace")
 for i in range(5):
  b+=R(64+i*108,140,96,32,["#34414B","#4A3B36","#3C4A43","#343F50","#51443A"][i],5)+L(72+i*108,157,150+i*108,C["muted"])
 b+=R(64,181,548,8,C["border"],4)
 for i in range(22):b+=R(66+i*24,183,12,4,C["sage"] if i%4 else C["orange"],2,"none")
 b+=L(300,135,300,214,C["pink"],2,'class="pulse"')+T(680,125,"ENCODING PIPELINE",10,C["orange"],700,"monospace")
 for i,s in enumerate(["Timeline → Frame processing","WebCodecs / FFmpeg.wasm","Mediabunny → Export"]):b+=R(680,140+i*28,250,22,C["secondary"],6)+T(691,155+i*28,s,10,C["text"],500,"monospace")
 b+=T(680,245,"480p · 720p · 1080p · 4K / FPS PRESETS",9,C["muted"],600,"monospace")+T(50,251,"Browser-based video rendering and encoding without server uploads.",11,C["sage"],600)
 return base("06 / Browser video engineering","Media processing and export workflows executed in the browser.",b)
def backend():
 b=""
 for i,(a,z,c) in enumerate([("REQUEST","REST / Axios",C["sage"]),("LOGIC","Node / Express / PHP",C["orange"]),("DATA","MongoDB / MySQL",C["blue"])]):
  x=75+i*310;b+=R(x,112,230,90,C["card"],13,c,1.3)+T(x+18,145,a,11,c,700,"monospace")+T(x+18,174,z,13)
  if i<2:b+=L(x+230,157,x+310,157,C["gold"],2,'class="dash"')
 b+=T(75,245,"API INTEGRATION / AUTHENTICATION / CRUD / DATA EXCHANGE",10,C["muted"],600,"monospace")+T(75,265,"Backend exposure and integration experience — not positioned as a backend specialization.",11,C["muted"])
 return base("07 / Backend & data engineering","Connecting interfaces to APIs, application logic and data stores.",b)
def devops():
 b=""
 for i,(n,label) in enumerate([("01","DEVELOPER"),("02","GITHUB"),("03","ACTIONS"),("04","BUILD"),("05","HOSTING"),("06","LIVE APP")]):
  x=30+i*158;c=C["sage"] if i in [0,5] else C["orange"]
  b+=R(x,95,132,55,C["card"],10,c,1.2)+T(x+12,117,n,9,c,700,"monospace")+T(x+12,136,label,11,C["text"],700,"monospace")
  if i<5:b+=L(x+132,122,x+158,122,C["gold"],1.5,'class="dash"')
 b+=R(30,177,450,85)+T(48,200,"HOSTINGER hPANEL",11,C["orange"],700,"monospace")+T(48,222,"File Manager · FTP · Domains · DNS · Email",10)+T(48,242,"React/Vite builds · deployment · maintenance",10,C["muted"])
 b+=R(500,177,470,85)+T(518,200,"DELIVERY TOOLCHAIN",11,C["sage"],700,"monospace")+T(518,222,"Git branches · Pull requests · CI/CD workflows",10)+T(518,242,"AWS · Vercel · Netlify · Render",10,C["muted"])
 return base("08 / DevOps, CI/CD & hosting","Production delivery practices, deployment and hosting operations.",b)
def projects():
 b=""
 for i,p in enumerate(CFG["projects"]):
  x=30+(i%2)*475;y=88+(i//2)*100
  b+=R(x,y,445,86)+T(x+14,y+20,p["tag"],8,C["orange"],700,"monospace")+T(x+14,y+42,p["name"][:55],13,C["text"],700)+T(x+14,y+62," · ".join(p["stack"][:5]),9,C["muted"],500,"monospace")
  b+=T(x+14,y+78,"LINKS CONFIGURED" if p["repo_url"] or p["demo_url"] else "REPOSITORY / DEMO NOT CONFIGURED",8,C["sage"] if p["repo_url"] else C["muted"],600,"monospace")
 return base("09 / Selected product work","Four product directions spanning commerce, 3D, career tools and media.",b,310)
def stats(g):
 b=""
 for i,(lab,val) in enumerate([("PUBLIC REPOSITORIES",g["repositories"]),("STARS",g["stars"]),("FOLLOWERS",g["followers"]),("CONTRIBUTIONS",g["contributions"])]):
  x=30+i*235;b+=R(x,105,215,112)+T(x+16,135,lab,9,C["muted"],700,"monospace")+T(x+16,181,str(val) if val is not None else "Unavailable",23,C["text"],700)
  b+=R(x+16,195,180,4,C["border"],2)
 b+=T(30,250,"Source: "+g["source"]+" · PR / issue / commit totals are not fabricated.",10,C["muted"],500,"monospace")
 b+=T(30,274,"LANGUAGES / "+(" · ".join(g["languages"][:10]) or "Unavailable"),10,C["sage"],600,"monospace")
 return base("10 / GitHub engineering dashboard","Live account data where available; unavailable metrics stay explicitly unavailable.",b,310)
def contributions(g):
 b="";days=g["days"][-371:]
 if days:
  days=[{"contributionCount":0,"date":""}]*(371-len(days))+days;mx=max([x.get("contributionCount",0) for x in days] or [1]) or 1
  cols=["#20262D","#294137","#386B4C","#5D9A66",C["sage"]]
  for i,d in enumerate(days):
   count=d.get("contributionCount",0);level=0 if count==0 else min(4,1+int(count/mx*3))
   b+=f'<rect x="{45+(i//7)*17}" y="{98+(i%7)*19}" width="12" height="12" rx="2" fill="{cols[level]}" class="{"pulse" if d.get("date")==datetime.now(timezone.utc).date().isoformat() else ""}"/>'
  peak=max(days,key=lambda x:x.get("contributionCount",0))
  b+=T(45,254,"53 × 7 CONTRIBUTION GRID · TODAY HIGHLIGHTED",9,C["muted"],600,"monospace")+T(650,132,"ACTIVITY SNAPSHOT",10,C["orange"],700,"monospace")
  b+=T(650,165,f'{g["contributions"]} contributions in returned calendar',14)+T(650,194,"Highest activity day",11,C["muted"])+T(650,218,f'{peak.get("date") or "Unavailable"} · {peak.get("contributionCount",0)} contributions',12,C["sage"],600,"monospace")
 else:
  b+=R(45,105,580,112)+T(68,148,"CONTRIBUTION DATA UNAVAILABLE",13,C["orange"],700,"monospace")+T(68,177,"Configure GITHUB_TOKEN with contribution read access.",11,C["muted"])+T(650,145,"NO SYNTHETIC ACTIVITY",10,C["sage"],700,"monospace")+T(650,174,"Static/tokenless mode does not invent data.",12)
 return base("11 / Contribution activity","A real 53 × 7 calendar when authenticated GraphQL data is available.",b,290)
def timeline():
 b=L(90,110,90,252,C["orange"],2)
 for i,e in enumerate(CFG["experience"]):
  y=125+i*85;b+=f'<circle cx="90" cy="{y-4}" r="6" fill="{C["gold"]}"/>'+T(120,y-4,e["period"],10,C["orange"],600,"monospace")+T(120,y+19,e["role"]+" / "+e["company"],15,C["text"],700)+T(120,y+41," · ".join(e["details"][:3]),10,C["muted"])
 b+=T(120,292,"EDUCATION / MCA 2023–2025 · B.Sc CS 2019–2022",10,C["sage"],600,"monospace")
 return base("12 / Professional journey","A concise timeline of employment and academic foundations.",b,320)
def achievements():
 b=""
 for i,a in enumerate(CFG["achievements"]):
  x=35+(i%2)*470;y=100+(i//2)*45;b+=f'<circle cx="{x+8}" cy="{y-4}" r="4" fill="{[C["orange"],C["sage"],C["gold"]][i%3]}"/>'+T(x+23,y,a,12,C["text"],600)
 b+=T(35,270,"Resume-reported outcomes; no unsupported awards or ranks.",10,C["muted"],500,"monospace")
 return base("13 / Engineering outcomes","Selected impact statements from the supplied professional profile.",b)
def connect():
 p=CFG["profile"];links=[("GITHUB",p["github_url"]),("LINKEDIN",p["linkedin_url"]),("EMAIL","mailto:"+p["email"]),("PORTFOLIO",p["portfolio_url"]),("LEETCODE",p["leetcode_url"]),("CODECHEF",p["codechef_url"]),("GEEKSFORGEEKS",p["geeksforgeeks_url"]),("HACKERRANK",p["hackerrank_url"])]
 b=""
 for i,(lab,url) in enumerate(links):
  x=35+(i%4)*235;y=110+(i//4)*65
  b+=R(x,y,210,42,C["card"] if url else C["secondary"],10,C["orange"] if url else C["border"],1.2)+T(x+14,y+26,lab if url else lab+" · NOT SET",9 if not url else 10,C["text"] if url else C["muted"],700,"monospace")
 b+=T(35,265,"Thanks for exploring my engineering space. Let's build something meaningful.",13,C["text"],600)
 return base("14 / Connect","Open a conversation, explore the work or find me on developer platforms.",b)
def make_readme():
 p=CFG["profile"];out=f'''<!-- Generated by profile/render.py. Edit config.json for profile data. -->
<div align="center">

# {p["name"]}
### {p["headline"]} · {p["designation"]} @ {p["company"]}
**{p["location"]}** · {p["experience"]}

</div>

'''
 names=["01-hero","02-about","03-architecture","04-frontend","05-creative-engineering","06-video-engineering","07-backend","08-devops-hosting","09-projects","10-github-stats","11-contributions","12-career-timeline","13-achievements","14-connect"]
 for n in names:out+=f'<img src="profile/cards/{n}.svg" alt="{n.replace("-"," ").title()}" width="100%"/>\\n\\n'
 out+="## Engineering focus\\n\\n"
 for group,items in CFG["technologies"].items():out+=f'**{group}:** '+", ".join(items)+"  \\n"
 out+="\\n## Selected projects\\n\\n"
 for pjt in CFG["projects"]:
  out+=f'### {pjt["name"]}\\n\\n{pjt["tag"]}  \\n**Stack:** '+", ".join(pjt["stack"])+"  \\n\\n"
  out+="\\n".join("- "+x for x in pjt["features"])+"\\n\\n"
  out+=f'[Repository]({pjt["repo_url"]})  ' if pjt["repo_url"] else "_Repository link not configured._  "
  out+=f'[Live demo]({pjt["demo_url"]})' if pjt["demo_url"] else "_Live demo not configured._"
  out+="\\n\\n"
 out+="## Professional experience\\n\\n"
 for e in CFG["experience"]:out+=f'**{e["role"]} — {e["company"]}**  \\n{e["period"]}\\n\\n'+"\\n".join("- "+x for x in e["details"])+"\\n\\n"
 out+="## Education\\n\\n"
 for e in CFG["education"]:out+=f'**{e["degree"]} — {e["institution"]}** · {e["period"]} · {e["result"]}  \\n'
 out+=f'\\n## Contact\\n\\nEmail: [{p["email"]}](mailto:{p["email"]}) · [GitHub]({p["github_url"]})\\n\\n---\\n\\n<sub>GitHub metrics are sourced from GitHub APIs when available. Unavailable values are never fabricated.</sub>\\n'
 (ROOT/"README.md").write_text(out,encoding="utf-8")
def main():
 CARDS.mkdir(parents=True,exist_ok=True);g=metrics()
 cards=[("01-hero.svg",lambda:hero(g)),("02-about.svg",about),("03-architecture.svg",architecture),("04-frontend.svg",tech),("05-creative-engineering.svg",creative),("06-video-engineering.svg",video),("07-backend.svg",backend),("08-devops-hosting.svg",devops),("09-projects.svg",projects),("10-github-stats.svg",lambda:stats(g)),("11-contributions.svg",lambda:contributions(g)),("12-career-timeline.svg",timeline),("13-achievements.svg",achievements),("14-connect.svg",connect)]
 for name,fn in cards:save(name,fn())
 make_readme();print(f"Generated {len(cards)} SVG cards and README.md. GitHub source: {g['source']}")
if __name__=="__main__":main()
