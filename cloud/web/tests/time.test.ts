// R134 北京时间显示回归：与运行测试的电脑时区无关（run.mjs 另以 TZ=America/Chicago 复跑）。
import assert from 'node:assert/strict';
import test from 'node:test';
import { bjDateTime, bjDay, bjTime } from '../src/model/beijingTime';

test('UTC 08:21:09 显示为北京时间 16:21:09（R133 现场同一时刻）', () => {
  const ts = Date.UTC(2026, 10, 30, 8, 21, 9);
  assert.equal(bjTime(ts), '16:21:09');
  assert.equal(bjDateTime(ts), '2026/11/30 16:21:09');
  assert.equal(bjDay(ts), '11/30周一');
});

test('UTC 16:00 是北京次日零点，小时为 00 而不是 24', () => {
  const ts = Date.UTC(2026, 10, 30, 16, 0, 0);
  assert.equal(bjTime(ts), '00:00:00');
  assert.equal(bjDay(ts), '12/01周二');
  assert.equal(bjDateTime(Date.UTC(2026, 11, 31, 16, 0, 1)), '2027/01/01 00:00:01');
});
