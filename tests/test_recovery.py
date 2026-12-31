import scanner as s
import unittest
from unittest.mock import patch
class BarRecovery(unittest.IsolatedAsyncioTestCase):
    async def test_recover_only_actual_completed_candle(self):
        step=900000
        coin='para:UNITREE'
        last=step*120
        key=(coin,'15m',13)
        prior=[dict(o=1,h=2,l=1,c=2,v=100,t=i*step) for i in range(120)]
        bar=dict(prior[-1],s=coin,i='15m',t=last,T=last+step-1)
        for alt,ok in [([bar],True),([],False),([bar,bar],False),([dict(bar,t=0)],False),([dict(bar,s='UNITREE')],False),([dict(bar,T=last+step)],False),([dict(bar,v=0)],False),([dict(bar,c='nan')],False)]:
            with patch.dict(s._history_cache,{key:prior},clear=True),patch.object(s,'disk_history'),patch.object(s.time,'time',return_value=(last+step+1000)/1000),patch.object(s,'post',side_effect=[[],alt,[],[]]) as api:
                result=await s.candles(None,*key)
                self.assertEqual(result[-1]['t']==last,ok)
                self.assertEqual(api.await_args_list[1].args[1]['req'],dict(coin=coin,interval='15m',startTime=last,endTime=last+step-1))
                self.assertEqual(api.await_count, 4 if alt==[] else 2)
                if alt==[]:
                    self.assertEqual(api.await_args.args[1]['req'],dict(coin=coin,interval='1m',startTime=last,endTime=last+step-1))
