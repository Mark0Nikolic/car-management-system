// European vehicle registration codes shown on the plate's blue band.
const COUNTRIES = [
  { name: "Austria", code: "A" },
  { name: "Albania", code: "AL" },
  { name: "Belgium", code: "B" },
  { name: "Bosnia and Herzegovina", code: "BIH" },
  { name: "Bulgaria", code: "BG" },
  { name: "Croatia", code: "HR" },
  { name: "Cyprus", code: "CY" },
  { name: "Czechia", code: "CZ" },
  { name: "Denmark", code: "DK" },
  { name: "Estonia", code: "EST" },
  { name: "Finland", code: "FIN" },
  { name: "France", code: "F" },
  { name: "Germany", code: "D" },
  { name: "Greece", code: "GR" },
  { name: "Hungary", code: "H" },
  { name: "Iceland", code: "IS" },
  { name: "Ireland", code: "IRL" },
  { name: "Italy", code: "I" },
  { name: "Latvia", code: "LV" },
  { name: "Lithuania", code: "LT" },
  { name: "Luxembourg", code: "L" },
  { name: "Malta", code: "M" },
  { name: "Montenegro", code: "MNE" },
  { name: "Netherlands", code: "NL" },
  { name: "North Macedonia", code: "NMK" },
  { name: "Norway", code: "N" },
  { name: "Poland", code: "PL" },
  { name: "Portugal", code: "P" },
  { name: "Romania", code: "RO" },
  { name: "Serbia", code: "SRB" },
  { name: "Slovakia", code: "SK" },
  { name: "Slovenia", code: "SLO" },
  { name: "Spain", code: "E" },
  { name: "Sweden", code: "S" },
  { name: "Switzerland", code: "CH" },
  { name: "Ukraine", code: "UA" },
  { name: "United Kingdom", code: "UK" },
];

const DEFAULT_COUNTRY_CODE = "MNE";

function countryName(code) {
  const match = COUNTRIES.find((c) => c.code === code);
  return match ? match.name : code;
}
