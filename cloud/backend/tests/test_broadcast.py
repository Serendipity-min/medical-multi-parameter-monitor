"""用合成采集序列验证播报门禁、时钟和快照契约。"""

import sys
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.broadcast import DEVICE_TEXT_MAX, DEVICE_TOPIC, DISCLAIMER, GATEWAY, blood_pressure, device_frame, readout
from app.hub import Hub
from app.main import create_app
from app.mqtt_adapter import MqttAdapter
from app.models import CHANNELS, NODE_PROFILE, UNITS, Telemetry

EPOCH = 1_700_000_000
FORBIDDEN = ('缺氧', '诊断', '疾病', '高血压', '低血压', '治疗', '用药', '异常')


class Feed:
    def __init__(self, *, enabled=True, hr=False, gateway=GATEWAY):
        self.t, self.seq = 0, 0
        self.last_beat = None
        self.gateway = gateway
        self.session = 'capture-1'
        self.hub = Hub([gateway], lambda: EPOCH + self.t, lambda: self.t, broadcast=enabled, broadcast_hr=hr)
        self.hub.broker_connected = True

    def frame(self, node, stream, value, *, timestamp=None, source='LIVE', validity='VALID', synthetic=False):
        self.seq += 1
        return Telemetry(
            gateway_id=self.gateway, node_id=node, stream=stream, value=value, unit=UNITS[stream],
            timestamp=int((EPOCH + self.t) * 1000) if timestamp is None else timestamp,
            seq=self.seq, session_id=self.session, source=source, validity=validity, synthetic=synthetic,
        )

    def beat(self, value='ONLINE'):
        # 正式固件的状态帧是 MOCK；状态只用于连通性，播报的读数仍必须是 LIVE。
        self.hub.ingest(self.frame('GATEWAY', 'GATEWAY_STATUS', value, source='MOCK', synthetic=True))
        for node in CHANNELS:
            self.hub.ingest(self.frame(node, 'NODE_STATUS', value, source='MOCK', synthetic=True))
        self.last_beat = self.t if value == 'ONLINE' else None

    def send(self, stream, value, *, impossible_synthetic_live=False, **fields):
        if self.last_beat is None or self.t - self.last_beat >= 10:
            self.beat()
        node = next(node for node, streams in CHANNELS.items() if stream in streams)
        frame = self.frame(node, stream, value, **fields)
        if impossible_synthetic_live:
            frame = frame.model_copy(update={'synthetic': True})
        return self.hub.ingest(frame)

    def snapshot(self):
        return self.hub.snapshot(self.gateway)


@pytest.mark.parametrize('sys,dia,label,level', [
    (89, 70, '偏低', 'notice'), (110, 59, '偏低', 'notice'), (89, 91, '偏低', 'notice'),
    (90, 60, '在一般参考范围内', 'info'), (119, 79, '在一般参考范围内', 'info'),
    (120, 70, '正常高值', 'info'), (110, 80, '正常高值', 'info'), (139, 89, '正常高值', 'info'),
    (140, 89, '偏高', 'notice'), (139, 90, '偏高', 'notice'), (150, 95, '偏高', 'notice'),
])
def test_blood_pressure_thresholds(sys, dia, label, level):
    assert blood_pressure(sys, dia) == (label, level)


@pytest.mark.parametrize('stream,value,speech', [
    ('TEMP', 31.3, '体表温度约31.3摄氏度'),
    ('NIBP', [108, 71], '血压，收缩压108，舒张压71，毫米汞柱，在一般参考范围内，建议静坐5分钟后复测'),
    ('SPO2', 85.0, '请检查指夹佩戴后复测血氧'),
    ('PR', 45.0, '请静坐后复测脉率'),
    ('HR', 120.0, '请静坐后复测心率'),
])
def test_device_speech_table(stream, value, speech):
    feed = Feed(hr=True)
    for t in range({'NIBP': 1, 'TEMP': 61}.get(stream, 181)):
        feed.t = t
        feed.send(stream, value)
    item = feed.snapshot()['broadcast']
    assert item['speech'] == speech and len(speech.encode('utf-8')) <= 200
    assert DISCLAIMER not in speech and item['disclaimer'] == DISCLAIMER


def test_device_frame_golden_bytes():
    assert device_frame(0x0102030405060708, '测') == bytes.fromhex(
        '4d504231 01 0102030405060708 00003a98 0003 e6b58b'
    )
    with pytest.raises(ValueError):
        device_frame(1, '测' * 67)


def device_adapter(feed, tmp_path, monkeypatch, publish, **options):
    path = tmp_path / 'mqtt.json'
    path.write_text(json.dumps({'client_id': 'synthetic'}), encoding='utf-8')
    monkeypatch.setattr('app.mqtt_adapter.configured_client', lambda *_: SimpleNamespace(publish=publish))
    adapter = MqttAdapter(feed.hub, str(path), **options)
    adapter.connected = True
    return adapter


def test_device_default_off_and_same_millisecond_ordering(tmp_path, monkeypatch):
    sent = []

    def publish(topic, payload, **flags):
        sent.append((topic, payload, flags))
        return SimpleNamespace(rc=0)

    feed = Feed()
    device_adapter(feed, tmp_path, monkeypatch, publish)
    assert feed.send('NIBP', [108, 71]) and feed.snapshot()['broadcast']
    assert sent == []

    feed = Feed()
    adapter = device_adapter(feed, tmp_path, monkeypatch, publish, broadcast_device=True)
    for t in range(61):
        feed.t = t
        feed.send('TEMP', 31.3)
    feed.send('NIBP', [108, 71])
    feed.send('NIBP', [108, 71])  # 重复采集时刻不再生成播报。
    adapter.publish_broadcast((EPOCH + 59) * 1000, '测试')
    assert len(sent) == 3
    assert all(topic == DEVICE_TOPIC and flags == {'qos': 1, 'retain': False} for topic, _, flags in sent)
    assert [int.from_bytes(payload[5:13], 'big') for _, payload, _ in sent] == [
        (EPOCH + 60) * 1000 + i for i in range(3)
    ]


@pytest.mark.parametrize('raises', [False, True])
def test_device_publish_failure_does_not_break_ingest(tmp_path, monkeypatch, raises):
    def publish(*args, **kwargs):
        if raises:
            raise OSError('synthetic publish failure')
        return SimpleNamespace(rc=4)

    feed = Feed()
    adapter = device_adapter(feed, tmp_path, monkeypatch, publish, broadcast_device=True)
    logs = []
    monkeypatch.setattr(adapter.log, 'emit', lambda *event: logs.append(event))
    assert feed.send('NIBP', [108, 71])
    assert feed.snapshot()['broadcast']['param'] == 'NIBP'
    assert logs == [('mqtt_broadcast_failed', 'warning')]


@pytest.mark.parametrize('age_ms,emits', [(89_999, True), (90_000, False), (90_001, False)])
def test_nibp_freshness_and_once_per_result(age_ms, emits):
    feed = Feed()
    for t in range(0, 101, 10):
        feed.t = t
        feed.beat()
    timestamp = (EPOCH + 100) * 1000 - age_ms
    assert feed.send('NIBP', [145, 92], timestamp=timestamp)
    assert feed.send('NIBP', [145, 92], timestamp=timestamp)  # 同一测量被换了 seq。
    snap = feed.snapshot()
    assert len(snap['broadcast_history']) == int(emits)
    if emits:
        first = snap['broadcast']
        assert first['text'] == '本次血压约 145/92 mmHg，偏高。建议静坐 5 分钟后复测。'
        feed.t += 1
        assert feed.send('NIBP', [118, 76])
        assert len(feed.snapshot()['broadcast_history']) == 2
        assert feed.snapshot()['broadcast']['id'] != first['id']


@pytest.mark.parametrize('param,value,hr,emits', [
    ('SPO2', 89.99, False, True), ('SPO2', 90.0, False, False), ('SPO2', 90.01, False, False),
    ('PR', 59.99, False, True), ('PR', 60.0, False, False), ('PR', 100.0, False, False),
    ('PR', 100.01, False, True),
    ('HR', 59.99, True, True), ('HR', 60.0, True, False), ('HR', 100.0, True, False),
    ('HR', 100.01, True, True), ('HR', 55.0, False, False),
])
def test_rolling_rules_require_full_window_and_120_seconds(param, value, hr, emits):
    feed = Feed(hr=hr)
    for t in range(181):
        feed.t = t
        feed.send(param, value)
        if t < 180:
            assert feed.snapshot()['broadcast'] is None
    snap = feed.snapshot()
    assert bool(snap['broadcast']) is emits
    if emits:
        assert (snap['broadcast']['param'], snap['broadcast']['ts'], snap['broadcast']['level']) == (
            param, (EPOCH+180)*1000, 'notice')
        assert snap['broadcast']['ts'] == snap['server_time']
        assert not any(word in snap['broadcast']['text'] for word in FORBIDDEN)


@pytest.mark.parametrize('param,normal,outlier', [('SPO2', 95.0, 85.0), ('PR', 75.0, 140.0)])
def test_rolling_median_ignores_isolated_outliers(param, normal, outlier):
    feed = Feed()
    for t in range(241):
        feed.t = t
        feed.send(param, outlier if t % 25 == 0 else normal)
    assert feed.snapshot()['broadcast_history'] == []


@pytest.mark.parametrize('param,abnormal,normal', [('SPO2', 89.0, 90.0), ('PR', 105.0, 100.0)])
def test_recovering_median_restarts_sustained_interval(param, abnormal, normal):
    feed = Feed()
    for t in range(329):
        feed.t = t
        feed.send(param, normal if 120 <= t < 180 else abnormal)
        assert feed.snapshot()['broadcast'] is None
    feed.t = 329
    feed.send(param, abnormal)
    # 60 秒窗各半时中位数仍越界，t=209 开始第二次计时。
    assert feed.snapshot()['broadcast']['ts'] == (EPOCH+329)*1000


def test_temperature_ready_and_repeat_intervals_are_per_parameter():
    feed = Feed()
    for t in range(361):
        feed.t = t
        feed.send('TEMP', 30.24)
        feed.send('PR', 105.0)
        if t == 59:
            assert feed.snapshot()['broadcast'] is None
        if t == 60:
            assert feed.snapshot()['broadcast']['text'] == '当前体表温度约 30.2 °C（体表温度低于体温，不作判断）。'
        if t == 359:
            assert [e['param'] for e in feed.snapshot()['broadcast_history']] == ['PR', 'TEMP']
    assert [e['param'] for e in feed.snapshot()['broadcast_history']] == ['TEMP', 'PR', 'TEMP']


@pytest.mark.parametrize('param,value', [('SPO2', 85.0), ('PR', 105.0)])
def test_sustained_notices_repeat_no_sooner_than_five_minutes(param, value):
    feed = Feed()
    for t in range(481):
        feed.t = t
        feed.send(param, value)
        if t == 479:
            assert len(feed.snapshot()['broadcast_history']) == 1
    history = feed.snapshot()['broadcast_history']
    assert len(history) == 2 and history[0]['ts'] - history[1]['ts'] == 300_000


@pytest.mark.parametrize('fields', [
    {'source': 'MOCK', 'synthetic': True}, {'source': 'REPLAY'}, {'impossible_synthetic_live': True},
    {'validity': 'INVALID'}, {'validity': 'STALE'}, {'validity': 'OFFLINE'},
])
def test_filtered_data_cannot_drive_nibp_or_rolling_broadcasts(fields):
    feed = Feed()
    feed.send('NIBP', [151, 91], **fields)
    for t in range(181):
        feed.t = t
        feed.send('SPO2', 85.0, **fields)
        feed.send('TEMP', 30.0, **fields)
    assert feed.snapshot()['broadcast_history'] == []


def test_expired_scalar_clears_only_its_own_window_and_invalid_temp_breaks_continuity():
    # R130：SpO₂ 停发只清它自己的窗口，不再拖累 TEMP（R54 原规则为清空全部）。
    feed = Feed()
    for t in range(61):
        feed.t = t
        if t < 50:
            feed.send('SPO2', 89.0)
        feed.send('TEMP', 30.0)
        if t < 60:
            assert feed.snapshot()['broadcast'] is None
    assert feed.snapshot()['broadcast']['ts'] == (EPOCH+60)*1000

    feed = Feed()
    for t in range(121):
        feed.t = t
        feed.send('TEMP', 30.0, validity='INVALID' if t == 59 else 'VALID')
        if t < 120:
            assert feed.snapshot()['broadcast'] is None
    assert feed.snapshot()['broadcast']['param'] == 'TEMP'


def r129_temp_feed(deltas, *, until):
    """按 R129 实录 D 的 TEMP 节律喂数：时间戳为整秒锚，相邻差 0–5 s，约 2 s 后到达；A 的 PR 每秒一条 INVALID。"""
    feed, stamp, arrivals = Feed(), 0, {}
    for d in deltas:
        stamp += d
        arrivals.setdefault(stamp + 2, []).append(stamp)
    for t in range(until):
        feed.t = t
        feed.send('PR', 0.0, validity='INVALID')
        for ts in arrivals.get(t, []):
            feed.send('TEMP', 24.0, timestamp=(EPOCH + ts) * 1000)
    return feed


def test_temp_survives_r129_timestamp_gaps_and_unrelated_invalid_scalars():
    deltas = [0] + [1, 2, 0, 1, 3, 1, 4, 1, 1, 5, 2, 1, 0, 3, 1] * 8
    feed = r129_temp_feed(deltas, until=70)
    history = feed.snapshot()['broadcast_history']
    assert [e['param'] for e in history] == ['TEMP'] and history[0]['ts'] == (EPOCH+62)*1000


def test_temp_gap_of_ten_seconds_restarts_the_minute():
    deltas = [0] + [1] * 40 + [10] + [1] * 70
    feed = r129_temp_feed(deltas, until=100)
    assert feed.snapshot()['broadcast'] is None
    feed = r129_temp_feed(deltas, until=113)
    assert feed.snapshot()['broadcast']['ts'] == (EPOCH+112)*1000


def test_offline_node_clears_only_its_own_windows():
    feed = Feed()
    for t in range(181):
        feed.t = t
        feed.send('SPO2', 85.0)
        if t < 100:
            feed.send('TEMP', 30.0)
        if t == 100:
            temp_node = next(node for node, streams in CHANNELS.items() if 'TEMP' in streams)
            feed.hub.ingest(feed.frame(temp_node, 'NODE_STATUS', 'OFFLINE', source='MOCK', synthetic=True))
    assert [e['param'] for e in feed.snapshot()['broadcast_history']] == ['SPO2', 'TEMP']


@pytest.mark.parametrize('stop', ['will', 'stale', 'broker', 'new-session'])
def test_gateway_loss_clears_latest_history_and_windows_without_replaying(stop):
    feed = Feed()
    for t in range(60):
        feed.t = t
        feed.send('TEMP', 30.0)
    feed.send('NIBP', [145, 90])
    previous = feed.snapshot()['broadcast']
    if stop == 'will':
        feed.beat('OFFLINE')
    elif stop == 'stale':
        feed.t += 16
    elif stop == 'broker':
        feed.hub.broker_connected = False
    else:
        feed.t += 1
        feed.session = 'capture-2'
        feed.beat()
    assert feed.snapshot()['broadcast'] is None
    assert feed.snapshot()['broadcast_history'] == []
    feed.t += 1
    feed.hub.broker_connected = True
    feed.beat()
    assert feed.send('NIBP', [145, 90], timestamp=previous['ts'] + 1)
    assert feed.send('TEMP', 30.0)
    assert feed.snapshot()['broadcast_history'] == []


def test_history_bound_latest_expiry_ids_and_disclaimer():
    feed = Feed()
    for t in range(12):
        feed.t = t
        feed.send('NIBP', [145, 92])
    snap = feed.snapshot()
    history = snap['broadcast_history']
    assert len(history) == len({item['id'] for item in history}) == 10
    assert snap['broadcast'] == history[0]
    assert all(item['disclaimer'] == DISCLAIMER and DISCLAIMER not in item['text'] for item in history)
    assert all(word not in item['text'] for item in history for word in FORBIDDEN)
    for t in range(21, 612, 10):
        feed.t = t
        feed.beat()
    assert feed.snapshot()['broadcast'] == history[0]
    feed.t = 611.001
    assert feed.snapshot()['broadcast'] is None
    assert feed.snapshot()['broadcast_history'] == history
    other = Feed()
    other.send('NIBP', [110, 70])
    assert other.snapshot()['broadcast']['id'] not in {item['id'] for item in history}


def test_formal_gateway_scope_rr_and_disabled_snapshot():
    other = Feed(gateway='GW-DEV-001')
    other.send('NIBP', [150, 92])
    assert other.snapshot()['broadcast'] is None and other.snapshot()['broadcast_history'] == []
    enabled, disabled = Feed(), Feed(enabled=False, hr=True)
    for feed in (enabled, disabled):
        feed.send('RR', 40.0)
    expected = enabled.snapshot()
    assert expected.pop('broadcast') is None and expected.pop('broadcast_history') == []
    assert disabled.snapshot() == expected
    assert set(expected) == {'type', 'schema_version', 'node_profile', 'gateway_id', 'gateways', 'gateway_state',
                             'broker_connected', 'nodes', 'server_time', 'streams', 'replay', 'event'}
    assert expected['node_profile'] == NODE_PROFILE


@pytest.mark.parametrize('broadcast,hr', [(None, None), ('0', '1'), ('1', None), ('1', '1')])
def test_feature_flags_and_optional_wss_fields(monkeypatch, monitor_snapshot, broadcast, hr):
    monkeypatch.setenv('MONITOR_TESTING', '1')
    monkeypatch.delenv('MONITOR_MQTT_CONFIG', raising=False)
    monkeypatch.setenv('MONITOR_VIEW_TOKEN', 'synthetic-broadcast-view-token-00000')
    monkeypatch.setenv('MONITOR_PUBLIC_VIEW', '1')
    monkeypatch.setenv('MONITOR_ALLOWED_ORIGINS', 'http://testserver')
    for name, value in (('MONITOR_BROADCAST', broadcast), ('MONITOR_BROADCAST_HR', hr)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    app = create_app()
    with TestClient(app) as client:
        snap = monitor_snapshot(client, {'gateway_id': GATEWAY})
        if broadcast != '1':
            assert 'broadcast' not in snap and 'broadcast_history' not in snap
            assert app.state.hub.broadcast is None
        else:
            assert snap['broadcast'] is None and snap['broadcast_history'] == []
            assert ('HR' in app.state.hub.broadcast.params) == (hr == '1')


def stream(name, value, validity='VALID', source='LIVE', synthetic=False):
    return {'stream': name, 'value': value, 'validity': validity, 'source': source, 'synthetic': synthetic}


def test_readout_reads_only_valid_live_values_and_fits_device_limit():
    streams = [stream('HR', 71.0), stream('PR', 72.0), stream('SPO2', 98.0), stream('TEMP', 30.24),
               stream('NIBP', [129.0, 76.0]), stream('RR', 16.0), stream('SPO2', 50.0, validity='STALE'),
               stream('PR', 60.0, source='MOCK', synthetic=True)]
    text, speech = readout(streams, hr=False)
    assert text == '当前读数：脉率 72 次/分，血氧 98%，体表温度约 30.2 °C，血压 129/76 mmHg。'
    assert speech == '当前读数，脉率72，血氧百分之98，体表温度约30.2摄氏度，血压收缩压129舒张压76'
    assert readout(streams, hr=True)[1].startswith('当前读数，心率71，脉率72')
    assert readout([stream('TEMP', None, validity='INVALID')], hr=False) == ('当前没有有效读数。', '当前没有有效读数')
    huge = [stream('PR', 1e40), stream('SPO2', 1e40), stream('TEMP', 1e40), stream('NIBP', [1e40, 1e40])]
    assert len(readout(huge, hr=False)[1].encode('utf-8')) <= DEVICE_TEXT_MAX


def test_announce_now_is_rate_limited_and_leaves_rule_suppression_alone():
    feed = Feed()
    feed.hub.broadcast_control = True
    spoken = []
    feed.hub.broadcast.on_emit = lambda ms, speech: spoken.append(speech)
    assert feed.hub.announce(GATEWAY) == 'offline'
    for t in range(61):
        feed.t = t
        feed.send('TEMP', 30.0)
    assert feed.hub.announce(GATEWAY) == 'ok'
    feed.t = 65
    assert feed.hub.announce(GATEWAY) == 'rate_limited'
    feed.t = 71
    feed.send('TEMP', 30.0)
    assert feed.hub.announce(GATEWAY) == 'ok'
    assert [e['param'] for e in feed.snapshot()['broadcast_history']] == ['NOW', 'NOW', 'TEMP']
    assert spoken == ['体表温度约30.0摄氏度'] + ['当前读数，体表温度约30.0摄氏度'] * 2
    feed.hub.broadcast_control = False
    assert feed.hub.announce(GATEWAY) == 'disabled'
    assert Feed(gateway='GW-DEV-001').hub.announce('GW-DEV-001') == 'disabled'


def command_results(client, batches):
    """每批指令连发，然后等一条回执。"""
    with client.websocket_connect('/ws/v1/monitor', headers={'origin': 'http://testserver'}) as ws:
        ws.send_json({'gateway_id': GATEWAY})
        first, results = ws.receive_json(), []
        for batch in batches:
            for frame in batch:
                ws.send_text(frame)
            for _ in range(50):
                data = ws.receive_json()
                if 'command_result' in data:
                    results.append(data['command_result']['result'])
                    break
        ws.close()
        while ws.receive()['type'] == 'websocket.send':
            pass
    return first, results


@pytest.mark.parametrize('control', [None, 'synthetic-broadcast-control-token-0000'])
def test_broadcast_now_command_over_monitor_socket(monkeypatch, tmp_path, control):
    monkeypatch.setenv('MONITOR_TESTING', '1')
    monkeypatch.setenv('MONITOR_LOG_DIR', str(tmp_path))
    monkeypatch.delenv('MONITOR_MQTT_CONFIG', raising=False)
    monkeypatch.setenv('MONITOR_VIEW_TOKEN', 'synthetic-broadcast-view-token-00000')
    monkeypatch.setenv('MONITOR_PUBLIC_VIEW', '1')
    monkeypatch.setenv('MONITOR_ALLOWED_ORIGINS', 'http://testserver')
    monkeypatch.setenv('MONITOR_BROADCAST', '1')
    if control is None:
        monkeypatch.delenv('MONITOR_CONTROL_TOKEN', raising=False)
    else:
        monkeypatch.setenv('MONITOR_CONTROL_TOKEN', control)
    with TestClient(create_app()) as client:
        if control is None:
            # 未配置控制令牌：不出现按钮字段，指令被忽略，连接保持
            first, _ = command_results(client, [])
            assert 'broadcast_control' not in first
            return
        wrong = json.dumps({'action': 'broadcast_now', 'token': 'x' * 40})
        right = json.dumps({'action': 'broadcast_now', 'token': control})
        first, results = command_results(client, [[wrong], ['not json', right]])
        assert first['broadcast_control'] is True
        # 测试环境没有网关心跳，正确令牌得到 offline；“not json” 被忽略，不回执
        assert results == ['bad_token', 'offline']
        # 网关上线后成功播报，审计带 issued_ms
        now = int(time.time() * 1000)
        client.app.state.hub.broker_connected = True
        for node, stream in [('GATEWAY', 'GATEWAY_STATUS')] + [(n, 'NODE_STATUS') for n in CHANNELS]:
            client.app.state.hub.ingest(Telemetry(
                gateway_id=GATEWAY, node_id=node, stream=stream, value='ONLINE', unit=UNITS[stream], timestamp=now,
                seq=1, session_id='capture-1', source='MOCK', validity='VALID', synthetic=True))
        assert command_results(client, [[right]])[1] == ['ok']
        issued = client.app.state.hub.broadcast.history[0]['ts']
    audit = [json.loads(line) for line in (tmp_path / 'backend.jsonl').read_text(encoding='utf-8').splitlines()]
    assert [(r['event'], r['severity']) for r in audit] == [
        ('broadcast_now_bad_token', 'warning'), ('broadcast_now_offline', 'notice'), ('broadcast_now_ok', 'notice')]
    assert audit[-1]['issued_ms'] == issued and control not in json.dumps(audit)
    assert audit[0]['rejected'] == 1


def test_bad_tokens_are_throttled_in_the_audit_and_close_the_connection(monkeypatch, tmp_path):
    monkeypatch.setenv('MONITOR_TESTING', '1')
    monkeypatch.setenv('MONITOR_LOG_DIR', str(tmp_path))
    monkeypatch.delenv('MONITOR_MQTT_CONFIG', raising=False)
    monkeypatch.setenv('MONITOR_VIEW_TOKEN', 'synthetic-broadcast-view-token-00000')
    monkeypatch.setenv('MONITOR_PUBLIC_VIEW', '1')
    monkeypatch.setenv('MONITOR_ALLOWED_ORIGINS', 'http://testserver')
    monkeypatch.setenv('MONITOR_BROADCAST', '1')
    monkeypatch.setenv('MONITOR_CONTROL_TOKEN', 'synthetic-broadcast-control-token-0000')
    wrong = json.dumps({'action': 'broadcast_now', 'token': 'x' * 40})
    with TestClient(create_app()) as client:
        # 每条连接前 3 次有回执，第 4 次断开；两条连接共 6 次错令牌，10 s 内审计只有 1 行
        for _ in range(2):
            assert command_results(client, [[wrong]] * 3)[1] == ['bad_token'] * 3
        with client.websocket_connect('/ws/v1/monitor', headers={'origin': 'http://testserver'}) as ws:
            ws.send_json({'gateway_id': GATEWAY})
            ws.receive_json()
            for _ in range(4):
                ws.send_text(wrong)
            with pytest.raises(WebSocketDisconnect):
                while True:
                    ws.receive_json()
    audit = [json.loads(line) for line in (tmp_path / 'backend.jsonl').read_text(encoding='utf-8').splitlines()]
    assert [(r['event'], r['rejected']) for r in audit] == [('broadcast_now_bad_token', 1)]


def test_short_control_token_refuses_to_start(monkeypatch):
    monkeypatch.setenv('MONITOR_TESTING', '1')
    monkeypatch.delenv('MONITOR_MQTT_CONFIG', raising=False)
    monkeypatch.setenv('MONITOR_VIEW_TOKEN', 'synthetic-broadcast-view-token-00000')
    monkeypatch.setenv('MONITOR_CONTROL_TOKEN', 'short')
    with pytest.raises(RuntimeError, match='control token'):
        with TestClient(create_app()):
            pass
