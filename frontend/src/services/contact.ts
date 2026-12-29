export function contactId(input: string): number | undefined {
  const value = input.trim();
  const id = Number(value);
  return /^[1-9][0-9]*$/.test(value) && Number.isSafeInteger(id) ? id : undefined;
}
