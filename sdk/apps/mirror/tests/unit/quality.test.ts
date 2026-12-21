import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ClubBudget, FrameBudget, type Quality } from '../../src/quality.ts';

test('sustained pressure steps down twice and sustained fast drawing steps back up', () => {
  const budget = new FrameBudget();
  let now = 1000, level: Quality = budget.sample(now, 3, 'high');
  function frames(count: number, elapsed: number, draw: number) {
    for (let i = 0; i < count; i++) level = budget.sample(now += elapsed, draw, level);
    return level;
  }
  assert.equal(frames(79,25,25),'high');
  assert.equal(frames(1,25,25),'medium');
  assert.equal(frames(80,25,25),'low');
  assert.equal(frames(249,20,8),'low');
  assert.equal(frames(1,20,8),'medium');
  assert.equal(frames(250,20,8),'high');
  assert.equal(frames(79,25,25),'high');
  assert.equal(frames(1,60_000,3),'high');
  assert.equal(frames(1,25,25),'high');
});

test('intentional idle skips preserve detail, but genuine stalls and expensive draws still lower it', () => {
  const budget = new FrameBudget();
  let now = 0, level: Quality = 'high';
  const run = (elapsed:number, cost:number, skipped:number, count:number) => {
    for (let n = 0; n < count; n++) level = budget.sample(now += elapsed, cost, level, skipped);
    return level;
  };
  assert.equal(run(33,4,1,200),'high');
  assert.equal(run(33,4,0,65),'medium');
  assert.equal(run(33,29,1,65),'low');
  assert.equal(run(33,4,1,160),'medium');
  assert.equal(run(33,4,1,160),'high');
  assert.equal(run(55,4,1,40),'medium');
});

test('uneven club frames step down, preserve a stable 35 fps and recover cautiously', () => {
  const budget = new ClubBudget();
  let now = 0, level: Quality = 'high';
  budget.skip(now);
  const frames = (n: number, a: number, b = a) => {
    for (let i = 0; i < n; i++) level = budget.sample(now += i % 2 ? a : b, 5, level);
    return level;
  };
  assert.equal(frames(36, 16, 74), 'medium');
  assert.equal(frames(36, 16, 74), 'low');
  assert.equal(frames(500, 28), 'low');
  assert.equal(frames(600, 16), 'low');
  assert.equal(frames(240, 16), 'medium');
  assert.equal(frames(850, 16), 'high');
});

test('one compile, idle skips or background time cannot thin a fast club', () => {
  const budget = new ClubBudget();
  let now = 0;
  for (let i = 0; i < 500; i++) {
    if (i === 100) budget.skip(now += 60000);
    now += i === 300 ? 3300 : 34;
    assert.equal(budget.sample(now, 5, 'high', 1), 'high');
  }
});

test('persistent pressure at low detail can reduce fill rate and recovers one step at a time', () => {
  const budget = new ClubBudget();
  budget.skip(0);
  let time = 0;
  for (let i = 0; i < 45; i++) assert.equal(budget.sample(time += 34, 3, 'low'), 'low');
  assert.equal(budget.constrained, true);
  for (let i = 0; i < 800; i++) assert.equal(budget.sample(time += 16, 3, 'low'), 'low');
  assert.equal(budget.constrained, false);
});
