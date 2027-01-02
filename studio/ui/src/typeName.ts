/** Studio and TouchDesigner use the same naming rules for creation and renaming. */
export function typeProblem(name: string, taken: string[], family: string) {
  if (!name) return 'The type is the name the operator has in the family, like noise or audio_filter.';
  if (!/^[a-z][a-z0-9_]*$/.test(name) || /\d$/.test(name)) {
    return 'Use lowercase letters, numbers and _. Start with a letter and do not end with a number.';
  }
  return taken.includes(name) ? `${family} already has an operator ${name}.` : '';
}
