import { fmtTime } from "@/lib/format";

export const Timeline = ({ items }) => (
  <section className="panel space-y-3" data-testid="incident-timeline">
    <span className="label-caps">Timeline</span>
    <ol className="space-y-3">
      {[...items].reverse().map((t, i) => (
        <li key={`${t.at}-${i}`} className="flex gap-3 text-sm">
          <span className="tnum w-24 shrink-0 text-muted-foreground">{fmtTime(t.at)}</span>
          <span>
            {t.status && <span className="mr-2 font-semibold">{t.status}</span>}
            <span className="text-muted-foreground">{t.note}</span>
          </span>
        </li>
      ))}
    </ol>
  </section>
);
