import { CheckCircle2, Clock, Loader2, AlertTriangle } from "lucide-react";
import type { ProcessingStatus } from "@/types";

export function StatusBadge({ status }: { status: ProcessingStatus | string }) {
  if (status === "indexed") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-medium text-emerald-500 border border-emerald-500/25">
        <CheckCircle2 className="h-3.5 w-3.5" />
        Indexed
      </span>
    );
  }
  if (status === "processing") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-sky-500/15 px-2.5 py-0.5 text-xs font-medium text-sky-400 border border-sky-500/25">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        Processing
      </span>
    );
  }
  if (status === "failed") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-500/15 px-2.5 py-0.5 text-xs font-medium text-rose-400 border border-rose-500/25">
        <AlertTriangle className="h-3.5 w-3.5" />
        Failed
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-xs font-medium text-amber-400 border border-amber-500/25">
      <Clock className="h-3.5 w-3.5" />
      Uploaded
    </span>
  );
}
