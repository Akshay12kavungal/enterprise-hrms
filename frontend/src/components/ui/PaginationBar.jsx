import React from "react";
import { Button } from "./Button";

export function PaginationBar({ page, hasPrevious, hasNext, onPageChange, totalCount }) {
  if (!hasPrevious && !hasNext) return null;
  return (
    <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-xs text-slate-500 dark:border-slate-800">
      <span>
        Page {page}
        {typeof totalCount === "number" ? ` · ${totalCount} total` : ""}
      </span>
      <div className="flex gap-2">
        <Button size="sm" variant="outline" disabled={!hasPrevious} onClick={() => onPageChange(page - 1)}>
          Previous
        </Button>
        <Button size="sm" variant="outline" disabled={!hasNext} onClick={() => onPageChange(page + 1)}>
          Next
        </Button>
      </div>
    </div>
  );
}
