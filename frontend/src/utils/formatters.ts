/** Dates and money for the screens. */
export function formatDate(isoString: string, lang: 'hi' | 'en' = 'hi'): string {
  if (!isoString) return '';
  // The server sends UTC without saying so, which browsers would read as local time
  const date = new Date(/T[\d:.]+$/.test(isoString) ? `${isoString}Z` : isoString);
  if (isNaN(date.getTime())) return isoString;
  return new Intl.DateTimeFormat(lang === 'hi' ? 'hi-IN' : 'en-IN', {
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
  }).format(date);
}

export function rupees(amount: number): string {
  const text = `₹${Math.abs(Math.round(amount)).toLocaleString('en-IN')}`;
  return amount < 0 ? `−${text}` : text;
}
