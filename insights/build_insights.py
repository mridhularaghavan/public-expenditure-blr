import pandas as pd, numpy as np, re, json
import os
S=os.path.dirname(os.path.abspath(__file__))
RX=re.compile(r'road|pothole|footpath|asphalt|resurfac|white.?topping',re.I)
F={}; B=[]
def add(chart,label,ord,**k): B.append(dict(chart=chart,label=label,ord=ord,**k))
# tenders
t=pd.read_parquet('data/tenders.parquet')
t['pub']=pd.to_datetime(t.publishedDate,errors='coerce',utc=True).dt.tz_localize(None)
city=t.department.str.contains('Mahanagara Palike|City Corporation|Greater Bengaluru Authority',na=False)
w=t[city&(t.pub>='2023-04-01')&(t.pub<'2026-04-01')].copy()
w['road']=(w.title.fillna('')+' '+w.description.fillna('')).str.contains(RX)
w['fy']=np.where(w.pub.dt.month>=4,w.pub.dt.year,w.pub.dt.year-1)
r=w[w.road]
F['tenders_all']=len(w); F['tenders_road']=len(r); F['tenders_road_pct']=round(len(r)/len(w)*100)
bad=r.statusLabel.isin(['Retendered','Recalled','No Bids Received'])
F['tenders_failed_pct']=round(bad.mean()*100)
for i,(fy,g) in enumerate(w.groupby('fy')):
    add('tender_fy',f'{fy}-{str(fy+1)[2:]}',i,count=int(g.road.sum()),other=int((~g.road).sum()))
for i,(s,n) in enumerate(r.statusLabel.value_counts().items()):
    if n>=50: add('tender_status',s,i,count=int(n),flag=int(s in ['Retendered','Recalled','No Bids Received']))
# payments
p=pd.read_parquet('data/payments_live.parquet'); p=p[p.job_number.str.split('-').str[1].isin(['23','24','25','26'])]
desc=p.groupby('job_number').work_description.first().fillna('')
road=desc[desc.str.contains(RX)&~desc.str.contains(r'street ?light|name ?board',case=False)].index
b=p[p.job_number.isin(road)].copy()
F['road_jobs']=len(road); F['road_paid_cr']=round(b.gross_amount.sum()/1e7)
bh=b.groupby('budget_head').agg(jobs=('job_number','nunique'),cr=('gross_amount','sum')).sort_values('cr',ascending=False)
short={'P3877':'P3877 Amruth Nagarothana','P3726':'P3726 Ward maintenance and re-asphalting','P3867':'P3867 SIP: restore roads dug by BWSSB','P2902':'P2902 Arterial road widening','P3914':'P3914 Brand Bengaluru','P1878':'P1878 18% works, new wards'}
tj=bh.jobs.sum(); tc=bh.cr.sum(); o_j=tj; o_c=tc
for i,(code,lab) in enumerate(short.items()):
    row=bh[bh.index.str.startswith(code)].iloc[0]
    add('budget_head',lab,i,jobs=int(row.jobs),amount_cr=round(row.cr/1e7),jobs_pct=round(row.jobs/tj*100,1),money_pct=round(row.cr/tc*100,1))
    o_j-=row.jobs; o_c-=row.cr
add('budget_head','Other 45 heads',6,jobs=int(o_j),amount_cr=round(o_c/1e7),jobs_pct=round(o_j/tj*100,1),money_pct=round(o_c/tc*100,1))
F['p3726_jobs']=int(bh[bh.index.str.startswith('P3726')].jobs.iloc[0])
F['budget_heads']=len(bh)
c=b.groupby('contractor_name').agg(jobs=('job_number','nunique'),cr=('gross_amount','sum')).sort_values('cr',ascending=False)
c['sh']=c.cr/c.cr.sum()*100
F['contractors']=len(c); F['top20_pct']=round(c.sh.head(20).sum()); F['top50_pct']=round(c.sh.head(50).sum())
F['one_job_contractors']=int((c.jobs==1).sum()); F['median_contractors_per_ward']=int(b.groupby('ward_name').contractor_name.nunique().median())
for i,(n,row) in enumerate(c.head(10).iterrows()):
    add('top_contractor',re.sub(r'\s+',' ',n.split(' ',1)[1].strip()).title(),i,jobs=int(row.jobs),amount_cr=round(row.cr/1e7),money_pct=round(row.sh,1))
z=b.groupby(['zone','contractor_name']).gross_amount.sum().reset_index()
zz=z.groupby('zone').apply(lambda d: d.gross_amount.max()/d.gross_amount.sum()*100).sort_values(ascending=False)
for i,(zn,v) in enumerate(zz.items()): add('zone_top1',zn,i,share_pct=round(v,1),count=int((z.zone==zn).sum()))
js=b.groupby('job_number').gross_amount.sum()
F['median_job_lakh']=round(js.median()/1e5)
bins=[0,25e5,1e7,1e8,1e12]; lab=['Under ₹25 L','₹25 L – 1 cr','₹1 – 10 cr','₹10 cr and above']
cut=pd.cut(js,bins,labels=lab)
for i,l in enumerate(lab):
    m=cut==l; add('job_size',l,i,jobs=int(m.sum()),amount_cr=round(js[m].sum()/1e7),jobs_pct=round(m.mean()*100,1),money_pct=round(js[m].sum()/js.sum()*100,1))
F['big_jobs_pct']=round((js>=1e8).mean()*100); F['big_money_pct']=round(js[js>=1e8].sum()/js.sum()*100)
# lag
for col in ['sbr_date','rtgs_date']: b[col]=pd.to_datetime(b[col]).where(lambda s:s>'2010-01-01')
b['lag']=(b.rtgs_date-b.sbr_date).dt.days; L=b[b.lag>=0]
F['bills']=len(L); F['median_wait_days']=int(L.lag.median()); F['wait_over_6m_pct']=round((L.lag>180).mean()*100); F['wait_over_1y_pct']=round((L.lag>365).mean()*100)
F['paid_after_1y_cr']=round(L.loc[L.lag>365,'gross_amount'].sum()/1e7)
F['deduction_pct']=round(b.deduction_amount.sum()/b.gross_amount.sum()*100,1)
for i,(y,g) in enumerate(L.groupby(L.rtgs_date.dt.year)):
    if y>=2022: add('wait_by_year',str(y)+(' (to Jul)' if y==2026 else ''),i,days=int(g.lag.median()),count=len(g))
for i,(lo,hi,l) in enumerate([(0,90,'Under 3 months'),(90,180,'3–6 months'),(180,365,'6–12 months'),(365,730,'1–2 years'),(730,9999,'Over 2 years')]):
    m=(L.lag>=lo)&(L.lag<hi); add('wait_dist',l,i,count=int(m.sum()),share_pct=round(m.mean()*100,1))
cat=L.groupby('category').agg(days=('lag','median'),count=('lag','size'),cr=('gross_amount','sum'))
cat=cat[cat['count']>=40].sort_values('days')
for i,(n,row) in enumerate(cat.iterrows()): add('wait_by_fund',n.replace('  ',' '),i,days=int(row.days),count=int(row['count']))
# DLP
P=pd.read_parquet('data/payments_live.parquet'); P['rtgs_date']=pd.to_datetime(P.rtgs_date)
for col in ['sbr_date']: P[col]=pd.to_datetime(P[col]).where(lambda s:s>'2010-01-01')
g=P.groupby('job_number').agg(first=('rtgs_date','min'),last=('rtgs_date','max'),sbr=('sbr_date','min'))
R=json.load(open('ped-map/data/roads.json'))['roads']
W=pd.DataFrame({w['job_number']:w for rd in R for w in rd['works']}.values()).set_index('job_number')
for k in ['dlp_from','dlp_to','work_order_date']: W[k]=pd.to_datetime(W[k],errors='coerce')
W=W[W.dlp_to.notna()].join(g,how='inner')
F['dlp_works']=len(W); F['dlp_first_after_pct']=round((W['first']>W.dlp_to).mean()*100); F['dlp_last_after_pct']=round((W['last']>W.dlp_to).mean()*100)
F['dlp_bill_after_completion_days']=int((W.sbr-W.dlp_from).dt.days.median()); F['dlp_bill_to_pay_days']=int((W['first']-W.sbr).dt.days.median())
F['dlp_months']=int(round(((W.dlp_to-W.dlp_from).dt.days/30.4).median()))
before=(W['first']<=W.dlp_from).sum(); during=((W['first']>W.dlp_from)&(W['first']<=W.dlp_to)).sum(); after=(W['first']>W.dlp_to).sum()
for i,(l,n) in enumerate([('Before the work was finished',before),('During the defect liability period',during),('After the defect liability period ended',after)]):
    add('dlp_first_pay',l,i,count=int(n),share_pct=round(n/len(W)*100,1))
# completion certs
c=json.load(open('ped-map/data/contracts.json'))['contracts']
cc=pd.DataFrame([{'job':k,**(v.get('completion') or {}),'sanctioned':v.get('sanctioned')} for k,v in c.items()])
ok=cc[(cc.verdict!='rejected')&cc.final_cost.notna()&cc.sanctioned.notna()].copy(); ok['ratio']=ok.final_cost/ok.sanctioned
F['cert_jobs']=len(ok); F['median_final_pct']=round(ok.ratio.median()*100); F['over_pct']=round((ok.ratio>1).mean()*100); F['over5_pct']=round((ok.ratio>1.05).mean()*100,1)
for i,(lo,hi,l) in enumerate([(0,.8,'Under 80%'),(.8,.9,'80–90%'),(.9,1.0,'90–100%'),(1.0,1.05,'100–105%'),(1.05,9,'Over 105%')]):
    m=(ok.ratio>=lo)&(ok.ratio<hi) if l!='90–100%' else (ok.ratio>=.9)&(ok.ratio<=1.0)
    if l=='100–105%': m=(ok.ratio>1.0)&(ok.ratio<=1.05)
    if l=='Over 105%': m=ok.ratio>1.05
    add('final_vs_sanction',l,i,count=int(m.sum()),share_pct=round(m.mean()*100,1),flag=int(lo>=1.0))
d=(W.dlp_from-W.work_order_date).dt.days; d=d[d>=0]
F['time_works']=len(d); F['median_build_days']=int(d.median()); F['build_over_6m_pct']=round((d>180).mean()*100)
F['eot_pct']=round((W.extension_days.fillna(0)>0).mean()*100)
for i,(lo,hi,l) in enumerate([(0,30,'Under 1 month'),(30,90,'1–3 months'),(90,180,'3–6 months'),(180,365,'6–12 months'),(365,99999,'Over 1 year')]):
    m=(d>=lo)&(d<hi); add('build_time',l,i,count=int(m.sum()),share_pct=round(m.mean()*100,1))
pd.DataFrame([{'key':k,'value':v} for k,v in F.items()]).to_csv(f'{S}/data/facts.csv',index=False)
pd.DataFrame(B).to_csv(f'{S}/data/breakdowns.csv',index=False)
print(F); print(pd.DataFrame(B).to_string())
# --- Amrutha Nagarothana (budget head P3877) ---
a=P[P.budget_head.fillna('').str.startswith('P3877')].copy()
a['rtgs_date']=pd.to_datetime(a.rtgs_date)
F['amrutha_package_cr']=6000
F['amrutha_paid_cr']=round(a.gross_amount.sum()/1e7)
F['amrutha_paid_pct']=round(a.gross_amount.sum()/1e7/6000*100)
F['amrutha_jobs']=a.job_number.nunique()
F['amrutha_contractors']=a.contractor_name.nunique()
ar=b[b.budget_head.fillna('').str.startswith('P3877')]
F['amrutha_road_jobs']=ar.job_number.nunique(); F['amrutha_road_cr']=round(ar.gross_amount.sum()/1e7)
F['amrutha_road_wait_days']=int(ar.lag[ar.lag>=0].median())
aj=ar.groupby('job_number').gross_amount.sum(); F['amrutha_median_job_cr']=round(aj.median()/1e7,1)
for i,(y,g) in enumerate(a.groupby(a.rtgs_date.dt.year)):
    add('amrutha_year',str(y)+(' (to Jul)' if y==2026 else ''),i,amount_cr=round(g.gross_amount.sum()/1e7))
z=a.groupby('zone').agg(jobs=('job_number','nunique'),cr=('gross_amount','sum')).sort_values('cr',ascending=False)
for i,(zn,row) in enumerate(z.iterrows()): add('amrutha_zone',zn,i,jobs=int(row.jobs),amount_cr=round(row.cr/1e7))
# plan, from the BBMP order split published on OpenCity
plan=pd.read_csv('ped-map/insights/data/amrutha_split_opencity.csv',header=None,names=['item','cr'])
plan['cr']=plan.cr.astype(str).str.replace(',','').astype(float)
plan=plan[~plan.item.str.startswith(('Mukhyamanthri','Total'))]
grp=[('Works in 28 constituencies','Distribute to 28'),('Road infrastructure development','Road infrastructure'),('Grade separators','Grade separators'),('Solid waste management','Solid waste'),('Lakes development','Lakes'),('BBMP schools and colleges','Schools'),('Hospitals and maternity homes','ospital'),('TenderSURE roads','TenderSure')]
used=pd.Series(False,index=plan.index)
for i,(lab,k) in enumerate(grp):
    m=plan.item.str.contains(k,case=False)&~used; used|=m
    add('amrutha_plan',lab,i,amount_cr=round(plan.cr[m].sum(),1))
add('amrutha_plan','Other named works',len(grp),amount_cr=round(plan.cr[~used].sum(),1))
print({k:v for k,v in F.items() if k.startswith('amrutha')})
print(plan[~used].to_string())
pd.DataFrame([{'key':k,'value':v} for k,v in F.items()]).to_csv(f'{S}/data/facts.csv',index=False)
pd.DataFrame(B).to_csv(f'{S}/data/breakdowns.csv',index=False)
print(pd.DataFrame(B).query("chart.str.startswith('amrutha')",engine='python')[['chart','label','jobs','amount_cr']].to_string())

# --- Length of road worked on, and what the works include ---
seg=pd.DataFrame([(rd['road_id'],w['job_number'],sg.get('n'),sg.get('len') or 0) for rd in R for w in rd['works'] for sg in w.get('segments_here',[])],columns=['road','job','n','len'])
u=seg.drop_duplicates(['job','n'])  # a segment can sit on two roads; count it once
F['km_works']=u.job.nunique(); F['km_total']=round(u.len.sum()/1000)
F['km_median_job_m']=int(round(u.groupby('job').len.sum().median(),-1))
rw=pd.DataFrame([dict(road=rd['road_id'],job=w['job_number'],wo=w.get('work_order_date'),dlp_from=w.get('dlp_from'),dlp_to=w.get('dlp_to'),len=sum(sg.get('len') or 0 for sg in w.get('segments_here',[]))) for rd in R for w in rd['works']])
for k in ['wo','dlp_from','dlp_to']: rw[k]=pd.to_datetime(rw[k],errors='coerce')
nj=rw.groupby('road').job.nunique(); mx=rw.groupby('road').len.max()
F['roads_total']=len(nj); F['roads_multi']=int((nj>1).sum()); F['roads_multi_km']=round(mx[nj>1].sum()/1000)
hit=set()
for road,d in rw[rw.road.isin(nj[nj>1].index)].groupby('road'):
    for a in d.itertuples():
        if any((b.job!=a.job) and pd.notna(b.wo) and pd.notna(a.dlp_from) and a.dlp_from<b.wo<=a.dlp_to for b in d.itertuples()): hit.add(road)
F['roads_dlp_rework']=len(hit); F['roads_dlp_rework_km']=round(mx[list(hit)].sum()/1000)
jd=b.groupby('job_number').agg(desc=('work_description','first'),cr=('gross_amount','sum')); jd['desc']=jd.desc.fillna('')
KIND=[('Drains',r'drain|swd|culvert|vent|slab'),('Footpaths and kerbs',r'footpath|foot path|pedestrian|kerb|curb'),('Comprehensive development',r'comprehensive'),('Asphalting and resurfacing',r'asphalt|resurfac|bituminous|re-?carpet|tarring'),('Concrete (CC) roads',r'\bcc\b|c\.c|cement concrete'),('Potholes and patches',r'pothole|patch'),('Restoring dug-up roads',r'restor|dug|trench|bwssb|bescom|ofc'),('White-topping',r'white.?topping'),('Junctions, medians, signals',r'junction|signal|median'),('Also parks or buildings',r'park|building|school|hospital|lake')]
for i,(lab,rx) in enumerate(KIND):
    m=jd.desc.str.contains(rx,case=False,regex=True)
    add('work_kind',lab,i,jobs=int(m.sum()),jobs_pct=round(m.mean()*100,1),money_pct=round(jd.cr[m].sum()/jd.cr.sum()*100,1))
dr=jd.desc.str.contains(KIND[0][1],case=False); fp=jd.desc.str.contains(KIND[1][1],case=False); cm=jd.desc.str.contains('comprehensive',case=False)
F['kind_road_only_pct']=round((~dr&~fp&~cm).mean()*100); F['kind_drain_pct']=round(dr.mean()*100); F['kind_footpath_pct']=round(fp.mean()*100)
F['kind_whitetopping_jobs']=int(jd.desc.str.contains('white.?topping',case=False).sum())
pd.DataFrame([{'key':k,'value':v} for k,v in F.items()]).to_csv(f'{S}/data/facts.csv',index=False)
pd.DataFrame(B).to_csv(f'{S}/data/breakdowns.csv',index=False)
print({k:v for k,v in F.items() if k.startswith(('km','roads','kind'))})
print(pd.DataFrame(B).query("chart=='work_kind'")[['label','jobs','jobs_pct','money_pct']].to_string())

# --- Spread across the city (243-ward map) and share of the road network ---
import math
LAT0=12.97; KX=111.320*math.cos(math.radians(LAT0)); KY=110.574
def rings(geom):
    if geom['type']=='Polygon': return [geom['coordinates']]
    return geom['coordinates']
def area_km2(geom):
    a=0
    for poly in rings(geom):
        for k,r in enumerate(poly):
            s=sum((r[i][0]*KX)*(r[i+1][1]*KY)-(r[i+1][0]*KX)*(r[i][1]*KY) for i in range(len(r)-1))/2
            a+= abs(s) if k==0 else -abs(s)
    return a
def inside(pt,geom):
    x,y=pt; hit=False
    for poly in rings(geom):
        c=False
        for k,r in enumerate(poly):
            ins=False
            for i in range(len(r)-1):
                (x1,y1),(x2,y2)=r[i][:2],r[i+1][:2]
                if (y1>y)!=(y2>y) and x<(x2-x1)*(y-y1)/(y2-y1)+x1: ins=not ins
            if k==0: c=ins
            elif ins: c=False
        hit|=c
    return hit
W=json.load(open('data/wards_raw/datameet_BBMP_243.geojson'))['features']
W=[w for w in W if w['geometry']]
bbox=[]
for w in W:
    xs=[p[0] for poly in rings(w['geometry']) for p in poly[0]]; ys=[p[1] for poly in rings(w['geometry']) for p in poly[0]]
    bbox.append((min(xs),max(xs),min(ys),max(ys)))
seen=set(); rows=[]
for rd in R:
  for g in rd['geometry']:
    key=(g['job'],g['n'])
    if key in seen: continue
    seen.add(key)
    m=((g['a'][0]+g['b'][0])/2,(g['a'][1]+g['b'][1])/2)
    ward=None
    for i,w in enumerate(W):
        bx=bbox[i]
        if bx[0]<=m[0]<=bx[1] and bx[2]<=m[1]<=bx[3] and inside(m,w['geometry']): ward=i; break
    L=math.hypot((g['a'][0]-g['b'][0])*KX,(g['a'][1]-g['b'][1])*KY)
    rows.append((g['job'],g['n'],ward,L))
D=pd.DataFrame(rows,columns=['job','n','ward','straight_km'])
A=pd.Series([area_km2(w['geometry']) for w in W])
hit=D.ward.dropna().astype(int).unique()
jw=D.dropna().groupby(D.ward.dropna().astype(int)).job.nunique()
F['city_area_km2']=round(A.sum()); F['wards_total']=len(W); F['wards_touched']=len(hit)
F['wards_area_pct']=round(A[hit].sum()/A.sum()*100); F['wards_5plus']=int((jw>=5).sum())
F['wards_none']=len(W)-len(hit)
# City road network: 12,878 km (1,344 km arterial and sub-arterial, 11,543 km ward roads), BBMP figure reported by Deccan Herald, Dec 2024
NETWORK_KM=12878
F['network_km']=NETWORK_KM; F['network_pct']=round(F['km_total']/NETWORK_KM*100,1); F['network_one_in']=round(NETWORK_KM/F['km_total'])
pd.DataFrame([{'key':k,'value':v} for k,v in F.items()]).to_csv(f'{S}/data/facts.csv',index=False)
print({k:F[k] for k in ['city_area_km2','wards_total','wards_touched','wards_area_pct','wards_5plus','wards_none','network_km','network_pct','network_one_in']})
