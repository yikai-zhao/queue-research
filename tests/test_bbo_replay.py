import csv,json,subprocess,tempfile,unittest
from pathlib import Path
from scripts.market_holdout import marks,load
class Replay(unittest.TestCase):
    def test_asof_disorder_duplicates_and_expiration(self):
        with tempfile.TemporaryDirectory() as d:
            binary=Path(d)/'replay'; out=Path(d)/'snap.csv'
            subprocess.run(['g++','-std=c++17','-O2','cpp/bbo_replay.cpp','-o',str(binary)],check=True)
            header='update_id,best_bid_price,best_bid_qty,best_ask_price,best_ask_qty,transaction_time,event_time\n'
            rows=['2,100,2,101,1,2000,2000','1,99,2,100,1,1,1','2,100,2,101,1,2000,2000','3,105,1,100,1,3000,3000','4,100,1,101,1,86400001,86400001']
            p=subprocess.run([str(binary),'0','5',str(out)],input=header+'\n'.join(rows)+'\n',text=True,capture_output=True,check=True)
            r=json.loads(p.stdout)
            self.assertEqual((r['unique_valid_quotes'],r['duplicate_id_rows'],r['invalid_quotes'],r['out_of_day']),(2,1,1,1))
            with out.open() as f: quotes=list(csv.DictReader(f))
            self.assertEqual([(int(x['boundary_ms']),int(x['update_id'])) for x in quotes],[(1000,1),(2000,1),(3000,2),(4000,2),(5000,2),(6000,2),(7000,2)])
            self.assertEqual(len(load(out)),7)
    def test_markouts_do_not_bridge_missing_boundaries(self):
        rows={0:(100,.8),1000:(101,.8),2000:(102,.8),4000:(104,.8),5000:(105,.8)}
        self.assertEqual(marks(rows,5,.4),[])
        rows[3000]=(103,.8)
        self.assertEqual(marks(rows,5,.4),[500])
