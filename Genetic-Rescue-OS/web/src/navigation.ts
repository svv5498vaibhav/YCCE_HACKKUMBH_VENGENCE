import { ChartNoAxesCombined, Dna, FileText, Map, ShieldCheck, Users } from 'lucide-react'

export const modules = [
  { path: '/genome', title: 'Genome', icon: Dna, empty: 'No DNA records', detail: 'Use Genome to register files A and B.' },
  { path: '/safety', title: 'Safety', icon: ShieldCheck, empty: 'No safety evidence', detail: 'A review needs a supplied audit report. Missing evidence does not establish safety.' },
  { path: '/population', title: 'Population', icon: Users, empty: 'No population simulation', detail: 'A simulation models how a population changes across generations. No scenario has been run.' },
  { path: '/habitat', title: 'Habitat', icon: Map, empty: 'No habitat layers', detail: 'Habitat layers map environmental conditions in the study area. No geographic data has been attached.' },
  { path: '/reports', title: 'Reports', icon: FileText, empty: 'No reports yet', detail: 'Report export is not available yet. Check Results for execution status.' },
]

export const results = { path: '/results', title: 'Results', icon: ChartNoAxesCombined,
  empty: 'No results yet', detail: 'A run is one execution of an analysis. Saving the case only stores the setup fields.' }
