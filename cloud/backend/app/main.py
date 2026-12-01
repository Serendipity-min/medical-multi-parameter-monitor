"""FastAPI 入口：MQTT 订阅接入设备，鉴权后向浏览器推送；外层由 Nginx 终止 HTTPS。"""

import asyncio
import contextlib
import json
import logging
import os
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from .mqtt_adapter import MqttAdapter
from .diagnostics import EventLog
from .hub import Hub

logger = logging.getLogger('medical-monitor')


async def receive_text_frame(ws: WebSocket) -> str:
    # 浏览器只接受文本鉴权帧，二进制帧按无效输入拒绝。
    message = await ws.receive()
    if message['type'] == 'websocket.disconnect':
        raise WebSocketDisconnect(message.get('code', 1000))
    text = message.get('text')
    if not isinstance(text, str):
        raise ValueError('text frame required')
    return text


def create_app() -> FastAPI:
    # 应用生命周期统一拥有 MQTT 与快照任务；启动失败显式退出，关闭时取消并等待回收。
    @asynccontextmanager
    async def lifespan(app):
        view_token = os.environ.get('MONITOR_VIEW_TOKEN', '')
        if len(view_token) < 32:
            raise RuntimeError('Configure a view token of at least 32 characters')
        control_token = os.environ.get('MONITOR_CONTROL_TOKEN', '')
        if control_token and len(control_token) < 32:
            raise RuntimeError('Configure a control token of at least 32 characters')
        app.state.tokens = {'view': view_token, 'control': control_token}
        app.state.bad_token_log = {'last': float('-inf'), 'pending': 0}
        app.state.public_view = os.environ.get('MONITOR_PUBLIC_VIEW') == '1'
        app.state.origins = set(
            os.environ.get('MONITOR_ALLOWED_ORIGINS', 'http://127.0.0.1:5173').split(',')
        )
        gateways = os.environ.get('MONITOR_GATEWAY_IDS', 'GW-DEV-001,GW-C-001').split(',')
        app.state.hub = Hub(
            gateways,
            wave_batches=os.environ.get('MONITOR_WAVE_BATCH_DELIVERY') == '1',
            broadcast=os.environ.get('MONITOR_BROADCAST') == '1',
            broadcast_hr=os.environ.get('MONITOR_BROADCAST_HR') == '1',
        )
        app.state.hub.broadcast_control = bool(control_token) and app.state.hub.broadcast is not None
        config = os.environ.get('MONITOR_MQTT_CONFIG')
        # 单元测试可显式关闭网络；正式启动缺少配置立即失败，避免假健康。
        if not config and os.environ.get('MONITOR_TESTING') != '1':
            raise RuntimeError('MONITOR_MQTT_CONFIG is required')
        adapter = MqttAdapter(app.state.hub, config,
                              broadcast_device=os.environ.get('MONITOR_BROADCAST_DEVICE') == '1') if config else None
        app.state.adapter = adapter
        # 指令审计与 MQTT 事件共用同一个轮转日志；测试环境没有适配器时只写 stdout。
        app.state.events = adapter.log if adapter else EventLog('backend', os.environ.get('MONITOR_LOG_DIR'))
        mqtt_task = asyncio.create_task(adapter.run()) if adapter else None

        async def tick():
            while True:
                await asyncio.sleep(0.1)
                app.state.hub.publish()

        task = asyncio.create_task(tick())
        try:
            yield
        finally:
            if mqtt_task:
                mqtt_task.cancel()
                await asyncio.gather(mqtt_task, return_exceptions=True)
            else:
                app.state.events.close()
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    app = FastAPI(
        title='Medical monitor', lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
    )

    @app.get('/health')
    @app.get('/api/health')
    async def health():
        return {
            'status': 'ok' if app.state.hub.broker_connected else 'degraded',
            'transport': 'MQTT 3.1.1/loopback' if app.state.adapter and app.state.adapter.config.get('tls', True) is False else 'MQTT 3.1.1/TLS',
            'mqtt_connected': app.state.hub.broker_connected,
            'accepted': app.state.hub.accepted,
            'rejected': app.state.hub.rejected,
            'dropped': app.state.adapter.dropped if app.state.adapter else 0,
        }

    async def authenticate(ws: WebSocket, role: str) -> bool:
        origin = ws.headers.get('origin')
        if (role == 'view' and origin not in app.state.origins) or (
            origin and origin not in app.state.origins
        ):
            await ws.close(code=1008)
            return False
        await ws.accept()
        try:
            # 公开查看仍要求受限的 JSON 首帧，令牌仅在私有查看时比对。
            raw = await asyncio.wait_for(receive_text_frame(ws), 5)
            if len(raw) > 4096:
                raise ValueError('authentication rejected')
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError('authentication rejected')
            token = data.get('token', '')
            public_view = role == 'view' and app.state.public_view
            if (not isinstance(token, str) or not token.isascii()
                    or (not public_view and not secrets.compare_digest(token, app.state.tokens[role]))):
                raise ValueError('authentication rejected')
            gateway = data.get('gateway_id', app.state.hub.gateways[0])
            if gateway not in app.state.hub.gateways:
                raise ValueError('gateway rejected')
            ws.state.gateway_id = gateway
        except (ValueError, asyncio.TimeoutError, WebSocketDisconnect):
            with contextlib.suppress(RuntimeError, WebSocketDisconnect):
                await ws.close(code=1008)
            logger.info('authentication rejected role=%s', role)
            return False
        return True

    def command(raw: str, gateway: str) -> str | None:
        """R131：查看连接上的控制指令，目前只有“立即播报”。未配置控制令牌时忽略一切指令，与旧行为相同。"""
        if not app.state.tokens['control'] or len(raw) > 4096:
            return None
        try:
            data = json.loads(raw)
        except ValueError:
            return None
        if not isinstance(data, dict) or data.get('action') != 'broadcast_now':
            return None
        token = data.get('token', '')
        if (not isinstance(token, str) or not token.isascii()
                or not secrets.compare_digest(token, app.state.tokens['control'])):
            result = 'bad_token'
        else:
            result = app.state.hub.announce(gateway)
        # R132 审计：只记结果；成功时附 issued_ms，可与 voice/broadcast 帧对账。令牌、地址、文本都不记。
        if result == 'bad_token':
            # 公开查看时任何人都能发错令牌：全局 10 s 最多记一条，rejected 为累计次数，防止刷掉 MQTT 事件。
            throttle = app.state.bad_token_log
            throttle['pending'] += 1
            if time.monotonic() - throttle['last'] >= 10:
                app.state.events.emit('broadcast_now_bad_token', 'warning', rejected=throttle['pending'])
                throttle.update(last=time.monotonic(), pending=0)
            return result
        fields = {'issued_ms': app.state.hub.broadcast.history[0]['ts']} if result == 'ok' else {}
        app.state.events.emit('broadcast_now_' + result, 'notice', **fields)
        return result

    # 每个浏览器只占一个最新快照槽；发送超时和接收断开都必须释放订阅与协程。
    @app.websocket('/ws/v1/monitor')
    async def monitor(ws: WebSocket):
        if not await authenticate(ws, 'view'):
            return
        hub = app.state.hub
        if len(hub.subscribers) >= 32:
            await ws.close(code=1013)
            return
        queue = asyncio.Queue(maxsize=8 if hub.wave_batches else 1)
        hub.subscribers[queue] = ws.state.gateway_id
        queue.put_nowait(hub.snapshot(ws.state.gateway_id))

        async def sender():
            while True:
                snapshot = await queue.get()
                if snapshot is None:
                    await ws.close(code=1013)
                    return
                await asyncio.wait_for(ws.send_json(snapshot), timeout=5)

        async def receiver():
            bad_tokens = 0
            while True:
                result = command(await receive_text_frame(ws), ws.state.gateway_id)
                if result == 'bad_token':
                    bad_tokens += 1
                    if bad_tokens > 3:
                        raise ValueError('too many bad control tokens')   # 结束本连接，finally 回收
                if result is not None:
                    # 结果只回给发指令的连接，附在一份最新快照上。单槽队列已满时用它替换排队的旧快照；
                    # 波形批次模式不丢批次，队列满时放弃回执（播报历史照常可见）。
                    if queue.full() and not hub.wave_batches:
                        queue.get_nowait()
                    with contextlib.suppress(asyncio.QueueFull):
                        queue.put_nowait(dict(hub.snapshot(ws.state.gateway_id),
                                              command_result={'action': 'broadcast_now', 'result': result}))

        tasks = {asyncio.create_task(sender()), asyncio.create_task(receiver())}
        try:
            # 接收与发送任一结束都回收队列和协程，浏览器断开不会残留订阅。
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except (WebSocketDisconnect, RuntimeError, ValueError, asyncio.TimeoutError):
            pass
        finally:
            hub.subscribers.pop(queue, None)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            with contextlib.suppress(RuntimeError, WebSocketDisconnect):
                await ws.close()

    static = os.environ.get('MONITOR_WEB_DIR')
    if static:
        app.mount('/', StaticFiles(directory=Path(static), html=True), name='web')
    return app


app = create_app()
