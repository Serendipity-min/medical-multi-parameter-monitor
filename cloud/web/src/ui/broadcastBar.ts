// 监护总览的 AI 播报条与“朗读播报”软键。播报文本只写入 textContent。

import { ANNOUNCE_LABEL, BroadcastSpeaker, announceResult, broadcastKey, readBroadcast, type SpeechStatus } from '../model/broadcast';
import type { Broadcast, Snapshot } from '../types';

const time = (ts: number) => new Date(ts).toLocaleTimeString('zh-CN', { hour12: false });

const CONTROL_KEY = 'mmpm-control-token';
const ANNOUNCE_IDLE = '立即播报';

// 控制令牌只存本标签页的 sessionStorage；隐私模式或禁用存储时每次询问。
const storedToken = (): string => { try { return sessionStorage.getItem(CONTROL_KEY) ?? ''; } catch { return ''; } };
const storeToken = (token: string | null): void => {
  try { if (token) sessionStorage.setItem(CONTROL_KEY, token); else sessionStorage.removeItem(CONTROL_KEY); } catch { /* 不可用时忽略 */ }
};

const SPEECH_LABEL: Record<SpeechStatus, string> = {
  off: '朗读播报', on: '朗读：开', speaking: '朗读中…', 'no-voice': '无中文语音', failed: '朗读失败',
};

export class BroadcastBar {
  private key = document.querySelector<HTMLButtonElement>('#speak-toggle')!;
  private speaker = new BroadcastSpeaker(globalThis.speechSynthesis, (status) => { this.key.textContent = SPEECH_LABEL[status]; });
  private rendered = '';
  private announce = document.querySelector<HTMLButtonElement>('#announce-now')!;
  private announceTimer = 0;

  constructor(private send: (message: object) => boolean = () => false) {
    this.announce.onclick = () => {
      const token = storedToken() || (window.prompt('输入播报控制令牌') ?? '').trim();
      if (!token) return;
      storeToken(token);
      if (!this.send({ action: 'broadcast_now', token })) { this.showAnnounce('未连接'); return; }
      this.announce.disabled = true;
      this.showAnnounce('请求中…');
    };
    this.key.onclick = () => {
      this.speaker.setEnabled(!this.speaker.enabled);
      this.key.setAttribute('aria-pressed', String(this.speaker.enabled));
      if (this.speaker.enabled && this.key.textContent === SPEECH_LABEL.off) this.key.textContent = SPEECH_LABEL.on;
    };
  }

  public update(snapshot: Snapshot | null): void {
    this.announce.hidden = snapshot?.broadcast_control !== true;
    const result = announceResult(snapshot);
    if (result) {
      if (result === 'bad_token') storeToken(null);
      this.showAnnounce(ANNOUNCE_LABEL[result] ?? result);
    }
    const state = readBroadcast(snapshot);
    this.key.hidden = !state.supported || !this.speaker.available;
    this.speaker.offer(state.latest);

    const bar = document.getElementById('broadcast');
    if (!bar) return;
    bar.hidden = !state.supported || (!state.latest && !state.history.length);
    // 仅在内容变化时重绘，避免每 500 ms 刷新时收起已展开的历史。
    const signature = JSON.stringify([state.latest && broadcastKey(state.latest), state.history.map(broadcastKey)]);
    if (bar.hidden || signature === this.rendered) return;
    this.rendered = signature;

    bar.dataset.level = state.latest?.level ?? 'info';
    document.getElementById('broadcast-time')!.textContent = state.latest ? time(state.latest.ts) : '--';
    const text = document.getElementById('broadcast-text')!;
    if (state.latest) {
      const note = document.createElement('small');
      note.textContent = state.latest.disclaimer;
      text.replaceChildren(state.latest.text, note);
    } else {
      text.textContent = '暂无新播报';
    }
    document.getElementById('broadcast-history')!.replaceChildren(...state.history.map(historyItem));
  }

  // 回执显示 4 s 后恢复按钮；后端自身限 10 s 一次，页面不重复计时。
  private showAnnounce(label: string): void {
    this.announce.textContent = label;
    clearTimeout(this.announceTimer);
    this.announceTimer = window.setTimeout(() => {
      this.announce.textContent = ANNOUNCE_IDLE;
      this.announce.disabled = false;
    }, 4000);
  }

  // 路由切换会重建总览 DOM，下一次更新需要整体重绘。
  public reset(): void {
    this.rendered = '';
  }
}

function historyItem(item: Broadcast): HTMLLIElement {
  const row = document.createElement('li');
  const stamp = document.createElement('time');
  stamp.textContent = time(item.ts);
  const note = document.createElement('span');
  note.textContent = item.disclaimer;
  row.append(stamp, item.text, note);
  return row;
}
