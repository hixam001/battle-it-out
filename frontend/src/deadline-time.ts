function localTime(date: Date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString();
}

export function localDeadlineInput(value: string | null) {
  return value ? localTime(new Date(value)).slice(0, 16) : "";
}

export function deadlineToIso(value: string, label: string) {
  const date = new Date(value);
  // Date can move a skipped local time forward across a timezone transition.
  if (Number.isNaN(date.getTime()) || !localTime(date).startsWith(value)) {
    throw new Error(`${label} must be a valid time in your browser's timezone.`);
  }
  return date.toISOString();
}
