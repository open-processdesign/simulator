import type { Candidate } from "@/synthesis/comparison";

const DX = 66, DY = 62, W = 16, H = 34, MARGIN = 14;
/** Distance of the places in a generated document (engine/opd_engine/synthesis/sequences.py). */
const STEP_X = 200, STEP_Y = 210;
const LETTERS = "ABCDEF";

/** The columns and products of a sequence, placed as on its flowsheet; the letters are those of its name. */
export function SequenceDrawing({ candidate, components, title }: { candidate: Candidate; /** From light to heavy. */ components: string[]; title: string }) {
  const { units, streams, layout = {} } = candidate.document;
  const places = units.flatMap((u) => (layout[u.id] ? [{ ...u, x: MARGIN + (layout[u.id].x / STEP_X) * DX, y: MARGIN + H / 2 + (layout[u.id].y / STEP_Y) * DY }] : []));
  const at = new Map(places.map((p) => [p.id, p]));
  const width = Math.max(0, ...places.map((p) => p.x)) + MARGIN + 6, height = Math.max(0, ...places.map((p) => p.y)) + MARGIN + H / 2;
  const letter = (unit: string) => LETTERS[components.findIndex((c) => candidate.products[c] === streams.find((s) => s.to.unit === unit)?.id)] ?? "";
  return (
    <svg role="img" aria-label={title} viewBox={`0 0 ${width} ${height}`} className="w-full self-center" style={{ maxWidth: width * 1.5, maxHeight: 260 }}>
      {streams.map((s) => {
        const a = at.get(s.from.unit), b = at.get(s.to.unit);
        if (!a || !b) return null;
        const top = s.from.port === "distillate", feed = a.type === "feed";
        const end = b.x - (b.type === "product" ? 8 : W / 2);
        const path = feed ? `M${a.x} ${a.y}H${end}` : `M${a.x} ${a.y + (top ? -H / 2 : H / 2)}v${top ? -5 : 5}H${a.x + W / 2 + 12}V${b.y}H${end}`;
        return <path key={s.id} d={path} fill="none" stroke="var(--opd-text-muted)" strokeWidth={1.2} strokeLinejoin="round" />;
      })}
      {places.map((p) => p.type === "product"
        ? <text key={p.id} x={p.x} y={p.y + 4} textAnchor="middle" fontSize={12} fontWeight={600} fill="var(--opd-text)" className="num">{letter(p.id)}</text>
        : p.type === "feed" ? <circle key={p.id} cx={p.x} cy={p.y} r={3} fill="var(--opd-eq-feed-2)" />
        : <rect key={p.id} x={p.x - W / 2} y={p.y - H / 2} width={W} height={H} rx={W / 2} fill="var(--opd-eq-column-3)" stroke="var(--opd-eq-column-1)" strokeWidth={1.4} />)}
    </svg>
  );
}
