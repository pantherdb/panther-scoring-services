// Six IDs from the mapping data's own test list for Endocarpon pusillum (ENDPU), one per line. In
// PANTHER 19, `U1G4Q5`, `U1GCA1` and `U1HRR6` map to subfamilies, `U1GLV9` and `U1GJ40` to
// families, and `U1HQ27` to no PANTHER ID. In 20, `U1GJ40` maps to a subfamily too, so the
// example shows every kind of answer in either release. Which they map to is the engine's
// answer, checked against the legacy service's; nothing here is a mapping. The release is the
// form's own, so the example keeps it.
export const example = {
  ids: ['U1G4Q5', 'U1GCA1', 'U1HRR6', 'U1GLV9', 'U1GJ40', 'U1HQ27'].join('\n'),
  organism: 'ENDPU',
}
