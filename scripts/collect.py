"""Collect only when authorized to retrieve and publicly redistribute provider data."""
import datetime as dt, json, os, time, re, math
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError

OUT=Path(__file__).resolve().parents[1]/"site/data/snapshot.json"
MARKETS={"KOSPI":"코스피","KOSDAQ":"코스닥"}
def save(payload):
    OUT.parent.mkdir(parents=True,exist_ok=True)
    tmp=OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    tmp.replace(OUT)
def request(url):
    time.sleep(1.3)
    with urlopen(Request(url,headers={"User-Agent":"StageFinderResearch/3.0","Accept":"application/json"}),timeout=20) as r:
        if urlsplit(r.geturl()).hostname not in ("m.stock.naver.com","api.stock.naver.com"):
            raise ValueError("Unexpected redirect")
        raw=r.read(8000001)
    if len(raw)>8000000: raise ValueError("Response too large")
    return json.loads(raw)
def candles(raw):
    if isinstance(raw,list):
        if raw and isinstance(raw[0],dict) and "localDate" in raw[0]: return raw
        for x in raw:
            found=candles(x)
            if found: return found
    elif isinstance(raw,dict):
        for x in raw.values():
            found=candles(x)
            if found: return found
    return []
def chart(code,name,market,end):
    start=end-dt.timedelta(days=800)
    kind="index" if code in MARKETS else "item"
    raw=request(f"https://api.stock.naver.com/chart/domestic/{kind}/{code}?periodType=dayCandle&startDateTime={start:%Y%m%d}&endDateTime={end:%Y%m%d}")
    rows={}
    for x in candles(raw):
        try:
            date=dt.datetime.strptime(str(x["localDate"]).replace("-","")[:8],"%Y%m%d").date()
            if date>end: continue
            o,h,l,c=[float(str(x[k]).replace(",","")) for k in ("openPrice","highPrice","lowPrice","closePrice")]
            v=float(str(x.get("accumulatedTradingVolume",0 if code in MARKETS else None)).replace(",",""))
            if not all(map(math.isfinite,(o,h,l,c,v))) or min(o,h,l,c)<=0 or h<max(o,l,c) or l>min(o,c) or v<0: continue
        except (KeyError,ValueError,TypeError): continue
        key=date.isoformat()
        rows[key]=dict(date=key,code=code,name=name,market=market,open=o,high=h,low=l,close=c,volume=v)
    if len(rows)<180: raise ValueError(f"{code}: only {len(rows)} sessions")
    return [rows[k] for k in sorted(rows)]
def main():
    if os.getenv("NAVER_DATA_AUTHORIZED")!="true":
        save(dict(status="disabled",message="네이버증권 자동 수집 및 공개 재배포 권한 확인 전입니다. CSV 또는 가상 데이터 체험을 이용하세요."))
        return
    limit=int(os.getenv("MARKET_LIMIT") or "20")
    if limit not in (10,20,50): raise ValueError("MARKET_LIMIT must be 10,20,50")
    now=dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    end=now.date() if now.hour>=21 else now.date()-dt.timedelta(days=1)
    series={};failed=[];requested=0
    for market,name in MARKETS.items():
        index=chart(market,name,market,end);series[market]=index
        raw=request(f"https://m.stock.naver.com/api/stocks/marketValue/{market}?page=1&pageSize={limit}")
        stocks=[(str(x.get("itemCode","")),str(x.get("stockName",""))) for x in raw.get("stocks",[])[:limit]]
        stocks=[(c,n) for c,n in stocks if re.fullmatch("[0-9A-Z]{6}",c) and n]
        if not stocks: raise ValueError("Empty stock list")
        dates={x["date"] for x in index}
        requested+=len(stocks)
        for code,stock in stocks:
            try:
                a=chart(code,stock,market,end)
                if a[-1]["date"]!=index[-1]["date"] or any(a[-1-k]["date"] not in dates for k in (20,120)): raise ValueError("Benchmark date mismatch")
                series[code]=a
            except HTTPError as e:
                if e.code in (403,429): raise RuntimeError("Provider restricted access; stopping") from e
                failed.append(f"{code}: HTTP {e.code}")
            except (ValueError,URLError,TimeoutError) as e: failed.append(f"{code}: {e}")
    latest=max(series[m][-1]["date"] for m in MARKETS)
    for c in list(series):
        if c not in MARKETS and series[c][-1]["date"]!=latest:
            del series[c];failed.append(c+": stale")
    success=len(series)-2
    if not requested or success/requested<.8: raise RuntimeError("Insufficient valid data; retain previous deployment")
    save(dict(status="ok",as_of=latest,generated_at=now.isoformat(),source="Naver unofficial endpoint; independently verify",requested=requested,success=success,failed=failed,series=series))
if __name__=="__main__": main()
