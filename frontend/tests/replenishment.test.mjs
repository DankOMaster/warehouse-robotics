import test from 'node:test';
import assert from 'node:assert/strict';
import {
  isShelfFull,
  replenishmentLabel,
  replenishmentMessage,
} from '../src/replenishment.ts';

test('empty shelf allows a full replenishment', () => {
  const item = { quantity: 0, max_capacity: 100 };
  assert.equal(isShelfFull(item), false);
  assert.equal(replenishmentLabel(item), '+20');
  assert.equal(replenishmentMessage('TEST-411', { added: 20 }),
    'Replenished TEST-411 (+20 units)');
});

test('almost full shelf reports only the units added', () => {
  const item = { quantity: 62, max_capacity: 80 };
  assert.equal(isShelfFull(item), false);
  assert.equal(replenishmentLabel(item), '+18');
  assert.equal(replenishmentMessage('SKU-101', { added: 18 }),
    'Replenished SKU-101 (+18 units)');
});

test('full shelf disables replenishment and reports zero added', () => {
  const item = { quantity: 80, max_capacity: 80 };
  assert.equal(isShelfFull(item), true);
  assert.equal(replenishmentLabel(item), 'Full');
  assert.equal(replenishmentMessage('SKU-101', { added: 0 }),
    'Shelf is full for SKU-101');
});

test('one remaining unit uses the singular form', () => {
  const item = { quantity: 79, max_capacity: 80 };
  assert.equal(replenishmentLabel(item), '+1');
  assert.equal(replenishmentMessage('SKU-101', { added: 1 }),
    'Replenished SKU-101 (+1 unit)');
});

test('server response determines the reported quantity', () => {
  assert.equal(replenishmentMessage('SKU-101', { added: 7 }),
    'Replenished SKU-101 (+7 units)');
});
