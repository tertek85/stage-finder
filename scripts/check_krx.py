"""Manual KRX connectivity test. Never writes credentials or market data."""
import os
import datetime as dt
from urllib.error import HTTPError, URLError
from krx_private_csv import fetch, convert, MARKETS

def main():
    key=os.environ.get("KRX_API_KEY","").strip()
    if not key:
        raise SystemExit("KRX_API_KEY repository secret is missing.")
    now=dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    day=now.date()-dt.timedelta(days=1)
    for _ in range(10):
        if day.weekday()<5:
            try:
                probe=fetch(MARKETS["KOSPI"][0],day,key)
            except HTTPError as e:
                raise SystemExit(f"KRX index request failed: HTTP {e.code}") from None
            except (URLError,TimeoutError,ValueError,RuntimeError):
                raise SystemExit("KRX index request or response format failed.") from None
            if probe:
                break
        day-=dt.timedelta(days=1)
    else:
        raise SystemExit("No recent trading session returned.")
    failed=False
    for market,(idx,stock,index_name) in MARKETS.items():
        for endpoint,is_index in ((idx,True),(stock,False)):
            try:
                rows=probe if endpoint==MARKETS["KOSPI"][0] else fetch(endpoint,day,key)
                if is_index:
                    rows=[r for r in rows if str(r.get("IDX_NM","")).strip() in (index_name,market)]
                if not any(convert(r,market,day,is_index) for r in rows):
                    raise ValueError("No valid rows")
                print(f"{endpoint}: PASS")
            except HTTPError as e:
                print(f"{endpoint}: FAIL HTTP {e.code}")
                failed=True
            except (URLError,TimeoutError,ValueError,RuntimeError,TypeError,AttributeError):
                print(f"{endpoint}: FAIL response or schema")
                failed=True
    if failed:
        raise SystemExit("One or more API checks failed.")
    print("All four KRX API checks passed. No market records saved or published.")
if __name__=="__main__":
    main()
