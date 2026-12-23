import React, { useEffect, useState } from "react";

function formatElapsed(startIso) {
  const startMs = new Date(startIso).getTime();
  if (Number.isNaN(startMs)) return "00:00:00";
  const diffSec = Math.max(0, Math.floor((Date.now() - startMs) / 1000));
  const hrs = String(Math.floor(diffSec / 3600)).padStart(2, "0");
  const mins = String(Math.floor((diffSec % 3600) / 60)).padStart(2, "0");
  const secs = String(diffSec % 60).padStart(2, "0");
  return `${hrs}:${mins}:${secs}`;
}

export function LiveWorkTimer({ checkIn, className = "" }) {
  const [elapsed, setElapsed] = useState(() => formatElapsed(checkIn));

  useEffect(() => {
    if (!checkIn) return undefined;
    setElapsed(formatElapsed(checkIn));
    const timer = setInterval(() => {
      setElapsed(formatElapsed(checkIn));
    }, 1000);
    return () => clearInterval(timer);
  }, [checkIn]);

  if (!checkIn) return null;
  return <span className={`tabular-nums ${className}`}>{elapsed}</span>;
}
