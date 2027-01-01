type Shelf = {
  quantity: number;
  max_capacity: number;
};

export function isShelfFull(item: Shelf): boolean {
  return item.quantity >= item.max_capacity;
}

export function replenishmentLabel(item: Shelf): string {
  return isShelfFull(item)
    ? 'Full'
    : `+${Math.min(20, item.max_capacity - item.quantity)}`;
}

export function replenishmentMessage(sku: string, result: { added: number }): string {
  const { added } = result;
  return added === 0
    ? `Shelf is full for ${sku}`
    : `Replenished ${sku} (+${added} ${added === 1 ? 'unit' : 'units'})`;
}
