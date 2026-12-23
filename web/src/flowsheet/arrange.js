/** Breadth-first ranks from sources. Seed another rank for disconnected cycles. */
export function arrange(doc) {
    const outputs = new Map(doc.units.map(u => [u.id, new Set()]));
    const incoming = new Set();
    for (const s of doc.streams) {
        outputs.get(s.from.unit)?.add(s.to.unit);
        incoming.add(s.to.unit);
    }
    const remaining = new Set(outputs.keys());
    let layer = [...remaining].filter(id => !incoming.has(id));
    const positions = [];
    for (let x = 64; remaining.size; x += 240) {
        if (!layer.length)
            layer = [remaining.values().next().value];
        const next = new Set();
        layer.forEach((id, row) => {
            remaining.delete(id);
            positions.push({ id, x, y: 64 + row * 192 });
            outputs.get(id)?.forEach(target => next.add(target));
        });
        layer = [...next].filter(id => remaining.has(id));
    }
    return positions;
}
