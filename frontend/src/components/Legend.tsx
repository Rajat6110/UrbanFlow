import { LEVELS } from "../lib/format";
import { CongestionBadge } from "./CongestionBadge";

export function LevelLegend({ withNoData = true }: { withNoData?: boolean }) {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1">
      {LEVELS.map((l) => <CongestionBadge key={l} level={l} />)}
      {withNoData && <CongestionBadge level={null} />}
    </div>
  );
}
