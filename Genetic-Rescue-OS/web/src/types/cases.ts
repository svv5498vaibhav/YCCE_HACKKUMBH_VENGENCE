export const labels = {
  name: 'Case name',
  speciesA: 'Species A',
  livingRelativeB: 'Living relative B',
  focalSpecies: 'Focal species',
  studyArea: 'Study area',
}

export type Field = keyof typeof labels
export type CaseFields = Record<Field, string>
export type ResearchCase = CaseFields & { caseId: string; updatedAt: string; createdAt: string }
export type Guest = { expiresAt: string; csrfToken: string }

export const fields = Object.keys(labels) as Field[]
export const blank: CaseFields = { name: '', speciesA: '', livingRelativeB: '', focalSpecies: '', studyArea: '' }
export function caseTitle(item: ResearchCase) {
  return item.name || 'Untitled case · ' + item.caseId.slice(0, 6)
}
