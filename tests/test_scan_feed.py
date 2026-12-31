from scan_feed import feed

CLOSE=1798634700000  # 07:45 ET, 30 December 2026
NOW=CLOSE+11*60000


def snapshot():
    signal=dict(market='VVV',candle=CLOSE-900000,side='LONG',status='Active',quality=9,
                confirmed_at=CLOSE,verified_ms=NOW-2000,expires_at=CLOSE+900000,
                entry=100,stop=98,tp1=104,tp2=106,tp3=108,chart_id='a'*32)
    return dict(at_ms=NOW-1000,markets={'VVV':dict(result='candidate',excluded=[])},
                duration_s=5,directory_errors=[],dry=False,signals=[signal])


def test_active_signal_needs_accepted_current_checks():
    assert feed(snapshot(),NOW)['confirmed']==1
    for changes in (dict(verified_ms=NOW-60000),dict(status='Missed'),dict(quality=7),
                    dict(tp3=107),dict(expires_at=CLOSE+300000),dict(candle=CLOSE),
                    dict(confirmed_at=NOW+1),dict(verified_ms=NOW+5)):
        data=snapshot()
        data['signals'][0].update(changes)
        assert not feed(data,NOW)['signals']
    for changes in (dict(dry=True),dict(at_ms=NOW-120000),dict(signals=[])):
        assert feed(dict(snapshot(),**changes),NOW)['confirmed']==0


def test_reconcile_without_counting_stale_or_deferred():
    data=snapshot()
    data['markets'].update({'xyz:A':dict(excluded=['daily_volume','open_interest']),
                            'B':dict(result='stale_15m',excluded=[]),
                            'C':dict(result='deferred',excluded=[])})
    data['signals'].append(data['signals'][0])
    r=feed(data,NOW)
    assert r['confirmed']==1
    assert r['discovered']==4 and r['eligible']==3 and r['evaluated']==1
    assert r['evaluated']+len(r['unavailable'])+r['deferred']==r['eligible']


def test_missing_targets_is_a_completed_wait_decision():
    data=snapshot()
    data['signals']=[]
    data['markets']['VVV']['result']='insufficient_target_zones'
    data['markets']['BTC']=dict(result='insufficient_15m_history',excluded=[])
    result=feed(data,NOW)
    assert result['evaluated']==1 and result['confirmed']==0
    assert result['unavailable']=={'BTC':'insufficient_15m_history'}
