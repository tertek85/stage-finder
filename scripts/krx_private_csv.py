"""Export KRX data for your own authorized personal analysis. Never publish the CSV."""
import argparse, csv, datetime as dt, getpass, json, math, re, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode
BASE="https://data-dbg.krx.co.kr/svc/apis/"
MARKETS={"KOSPI":("idx/kospi_dd_trd","sto/stk_bydd_trd","코스피"),"KOSDAQ":("idx/kosdaq_dd_trd","sto/ksq_bydd_trd","코스닥")}
HEADER=["date","code","name","market","open","high","low","close","volume"]
def fetch(endpoint,day,key):
    url=BASE+endpoint+"?"+urlencode({"basDd":day.strftime("%Y%m%d")})
    req=Request(url,headers={"AUTH_KEY":key,"Accept":"application/json"})
    with urlopen(req,timeout=30) as response:
        data=json.load(response)
    if not isinstance(data.get("OutBlock_1"),list):
        raise RuntimeError("KRX response missing OutBlock_1; check approval and specification.")
    time.sleep(.4)
    return data["OutBlock_1"]
def convert(row,market,day,index=False):
    keys=("OPNPRC_IDX","HGPRC_IDX","LWPRC_IDX","CLSPRC_IDX") if index else ("TDD_OPNPRC","TDD_HGPRC","TDD_LWPRC","TDD_CLSPRC")
    if str(row.get("BAS_DD",""))!=day.strftime("%Y%m%d"): return None
    code=market if index else str(row.get("ISU_CD",""))
    name=MARKETS[market][2] if index else str(row.get("ISU_NM","")).replace(","," ").replace("\n"," ").replace("\r"," ").replace('"',"")
    if not index and (not re.fullmatch("[0-9A-Z]{6}",code) or not name): return None
    try:
        o,h,l,c=[float(str(row[k]).replace(",","")) for k in keys]
        v=float(str(row.get("ACC_TRDVOL","0" if index else "")).replace(",",""))
        if not all(map(math.isfinite,(o,h,l,c,v))) or min(o,h,l,c)<=0 or h<max(o,l,c) or l>min(o,c) or v<0:return None
    except (KeyError,TypeError,ValueError):return None
    return (day.isoformat(),code,name,market,o,h,l,c,v)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sessions",type=int,default=220)
    p.add_argument("--out",default="krx_private.csv")
    args=p.parse_args()
    if not 180<=args.sessions<=500: p.error("sessions must be 180 to 500")
    out=Path(args.out).resolve()
    if "site" in out.parts or ".git" in out.parts: p.error("Do not save market data inside public site or Git metadata.")
    key=getpass.getpass("Approved KRX API key (not recorded): ").strip()
    if not key: raise SystemExit("API key required.")
    if input("Approved for your own personal analysis, including this execution environment? Type YES: ")!="YES":raise SystemExit("Cancelled.")
    now=dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    day=now.date() if now.hour>=21 else now.date()-dt.timedelta(days=1)
    sessions=0;attempts=0;tmp=out.with_suffix(".part")
    with tmp.open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(HEADER)
        while sessions<args.sessions and attempts<args.sessions*2+60:
            attempts+=1
            if day.weekday()<5:
                daily=[]
                for market,(idx,stock,index_name) in MARKETS.items():
                    indices=fetch(idx,day,key)
                    matching=[r for r in indices if str(r.get("IDX_NM","")).strip() in (index_name,market)]
                    if not matching:
                        if indices:raise RuntimeError(f"Expected {market} index missing on {day}")
                        continue
                    b=convert(matching[0],market,day,True)
                    if not b:raise RuntimeError("Invalid index row")
                    rows=[x for r in fetch(stock,day,key) if (x:=convert(r,market,day))]
                    if not rows:raise RuntimeError(f"Missing {market} shares on {day}")
                    daily.extend([b,*rows])
                if daily:
                    if sum(x[1] in MARKETS for x in daily)!=2:raise RuntimeError("Incomplete market day")
                    w.writerows(daily);sessions+=1
                    if sessions%20==0:print(f"{sessions} trading days processed.")
            day-=dt.timedelta(days=1)
    if sessions!=args.sessions:raise RuntimeError("Not enough complete days; output not finalized")
    tmp.replace(out)
    print(f"Private CSV saved: {out}. Do not upload to GitHub. Import it into Stage Finder in your browser.")
if __name__=="__main__":main()
