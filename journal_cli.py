import argparse
from datetime import datetime, timezone
from config import settings
from journal import Journal
def main():
    p=argparse.ArgumentParser(description="Record manually executed trades"); sub=p.add_subparsers(dest="command",required=True); opened=sub.add_parser("open")
    for name,kind in (("symbol",str),("entry",float),("stop",float),("target1",float),("target2",float),("shares",int)): opened.add_argument(name,type=kind)
    closed=sub.add_parser("close"); closed.add_argument("id",type=int); closed.add_argument("price",type=float); closed.add_argument("--reason",default="manual")
    sub.add_parser("list"); export=sub.add_parser("export"); export.add_argument("path",nargs="?",default="trade_journal.csv"); args=p.parse_args(); journal=Journal(settings.database_path)
    if args.command=="open":
        if not args.stop<args.entry<args.target1<=args.target2: raise SystemExit("For LONG trades require stop < entry < target1 <= target2")
        journal.connection.execute("INSERT INTO trades(symbol,entry_time,entry_price,stop_loss,target1,target2,shares,status) VALUES(?,?,?,?,?,?,?,'OPEN')",(args.symbol.upper(),datetime.now(timezone.utc).isoformat(),args.entry,args.stop,args.target1,args.target2,args.shares)); journal.connection.commit(); print("Open position recorded; no broker order was placed.")
    elif args.command=="close": print(f"Closed in journal at {journal.close_trade(args.id,args.price,args.reason):.2f}R.")
    elif args.command=="list":
        for trade in journal.open_trades(): print(dict(trade))
    else: journal.export_csv(settings.database_path.parent/args.path); print(f"Exported {args.path}")
if __name__=="__main__": main()
