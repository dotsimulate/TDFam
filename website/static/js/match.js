/** Every typed word must start a word in the text: "ndi" finds NDI, not "blending". */
export function matcher(query) {
  const words = query.trim().split(/\s+/).filter(Boolean)
    .map((w) => new RegExp(`(^|[^\\p{L}\\p{N}])${w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`, 'iu'));
  return (text) => words.every((re) => re.test(text));
}
