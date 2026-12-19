export function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

export function text(value: unknown) {
  return typeof value === "string" && value.trim() ? value : undefined;
}

const countFields = new Set(["records", "total_length", "ambiguous", "duplicates"]);

export function readQC(value: unknown) {
  const qc = isObject(value) ? value : {};
  const summary: Record<string, string | number> = Object.create(null);
  for (const [key, item] of Object.entries(isObject(qc.summary) ? qc.summary : {})) {
    if (countFields.has(key)) {
      if (typeof item === "number" && Number.isSafeInteger(item) && item >= 0) summary[key] = item;
    } else if (typeof item === "string" && item.trim()) {
      summary[key] = item;
    } else if (key !== "molecule" && typeof item === "number" && Number.isFinite(item)) {
      summary[key] = item;
    }
  }
  const status = text(qc.status);
  const messages = (items: unknown): string[] =>
    Array.isArray(items) ? items.filter((x): x is string => typeof x === "string") : [];
  const warnings = messages(qc.warnings);
  const errors = messages(qc.errors);
  const hasEvidence = Object.keys(summary).length > 0 || warnings.length > 0 || errors.length > 0;
  let message: string | undefined;
  if (["pending", "queued", "running", "processing"].includes(status ?? "")) {
    message = "QC validation is pending.";
  } else if (status === "invalid") {
    message = "Dataset failed QC validation.";
  } else if (status === "failed" || status === "cancelled") {
    message = "QC validation " + status + ".";
  } else if (!hasEvidence) {
    message = "QC report not available";
  }
  return {
    status, summary, warnings, errors, message, hasEvidence, readiness: text(qc.readiness),
    checked_at: text(qc.checked_at), job_id: text(qc.job_id),
    reference_completeness: text(qc.reference_completeness),
  };
}
