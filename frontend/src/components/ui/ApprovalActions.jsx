import React from "react";
import { Check, X } from "lucide-react";
import { Button } from "./Button";

export function ApprovalActions({ onApprove, onReject, disabled = false }) {
  return (
    <div className="flex items-center gap-1.5">
      <Button size="sm" onClick={onApprove} disabled={disabled} title="Approve">
        <Check className="h-3.5 w-3.5" />
      </Button>
      <Button size="sm" variant="destructive" onClick={onReject} disabled={disabled} title="Reject">
        <X className="h-3.5 w-3.5" />
      </Button>
    </div>
  );
}
