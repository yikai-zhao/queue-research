from dataclasses import replace
import unittest
from queue_research.out_of_day import evaluate_days
from queue_research.synthetic import generate

class OutOfDayTests(unittest.TestCase):
    def test_holdout_cannot_change_frozen_training(self):
        a=generate(5000,seed=12,predictive=True)
        b=generate(5000,seed=13,predictive=True)
        x=evaluate_days({'2012-06-21':a,'2012-06-22':b})
        y=evaluate_days({'2012-06-21':a,'2012-06-22':[replace(r,bid_qty=r.ask_qty,ask_qty=r.bid_qty) for r in b]})
        for k in ('threshold','training_signals','training_mean_signed_ticks'):
            self.assertEqual(x[k],y[k])
        self.assertEqual(x['test_day'],'2012-06-22')
    def test_single_day_abstains(self):
        self.assertEqual(evaluate_days({'2012-06-21':[]})['status'],'insufficient_distinct_days')
    def test_no_label_crosses_halt(self):
        a=generate(5000,seed=12,predictive=True)
        b=[replace(r,segment=i//10) for i,r in enumerate(a)]
        self.assertEqual(evaluate_days({'2012-06-21':a,'2012-06-22':b})['test_signals'],0)
