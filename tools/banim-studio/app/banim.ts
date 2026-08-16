const CLASS_NAMES: Record<string, string> = {
  lorm: "Lord (male)",
  lorf: "Lord (female)",
  lomm: "Great Lord (male)",
  lomf: "Great Lord (female)",
  merm: "Mercenary",
  bram: "Hero / Brigand",
  myrm: "Myrmidon",
  myrf: "Myrmidon (female)",
  swmm: "Swordmaster",
  swmf: "Swordmaster (female)",
  figm: "Fighter",
  warm: "Warrior",
  banm: "Berserker",
  brsm: "Brigand / Berserker",
  arcm: "Archer",
  arcf: "Archer (female)",
  snim: "Sniper",
  snif: "Sniper (female)",
  form: "Ranger",
  forf: "Ranger (female)",
  sokm: "Cavalier",
  sokf: "Cavalier (female)",
  pakm: "Paladin",
  paif: "Paladin (female)",
  armm: "Armor Knight",
  genm: "General",
  grkm: "Great Knight",
  drkm: "Wyvern Rider",
  drmm: "Wyvern Lord",
  wykm: "Wyvern Knight",
  pekf: "Pegasus Knight",
  fakf: "Falcon Knight",
  magm: "Mage",
  magf: "Mage (female)",
  sagm: "Sage",
  sagf: "Sage (female)",
  mgkm: "Mage Knight",
  mgkf: "Mage Knight (female)",
  sham: "Shaman",
  shaf: "Shaman (female)",
  drum: "Druid",
  druf: "Druid (female)",
  smnm: "Summoner",
  monm: "Monk",
  prim: "Priest",
  prif: "Cleric",
  bism: "Bishop",
  bisf: "Bishop (female)",
  trof: "Troubadour",
  valf: "Valkyrie",
  thim: "Thief",
  asnm: "Assassin",
  rogm: "Rogue",
  danf: "Dancer",
  pbfm: "Journeyman",
  pbmm: "Pupil",
  pbrf: "Recruit",
  solm: "Soldier",
  pirm: "Pirate",
  necm: "Necromancer",
  stam: "Ballista",
  zom: "Revenant",
  sks: "Bonewalker",
  ska: "Bonewalker (bow)",
  bae: "Bael",
  cyc: "Cyclops",
  mdg: "Mauthe Doog",
  cer: "Cerberus",
  mcd: "Maelduin",
  bgl: "Mogall",
  gog: "Gorgon",
  gar: "Gargoyle",
  drz: "Draco Zombie",
  bos: "Demon King",
  fifd: "Fomortiis",
  mf: "Manakete",
  ashen: "Ashen Knight",
  earth: "Earth Bender",
  air: "Air Bender",
};

const WEAPON_NAMES: Record<string, string> = {
  sw1: "Sword",
  sp1: "Lance",
  ax1: "Axe",
  ar1: "Bow",
  al1: "Axe / Lance",
  mg1: "Magic",
  ro1: "Staff",
  da1: "Dance",
  at1: "Natural attack",
  he1: "Breath",
  hk1: "Hook",
  mi1: "Dragonstone",
};

export function friendlyAnimationName(prefix: string) {
  if (prefix === "banim_earth_at1") return "Earth Bender · Stomp & Spin Rock Kick";
  if (prefix === "banim_air_at1") return "Air Bender · Air Spiral";
  const clean = prefix.replace(/^banim_/, "");
  const tokens = clean.split("_");
  const classIndex = tokens.findIndex((token) => token in CLASS_NAMES);
  const classCode = classIndex >= 0 ? tokens[classIndex] : tokens[0];
  const weaponCode = tokens.find((token) => token in WEAPON_NAMES);
  const owner = classIndex > 0 ? tokens.slice(0, classIndex).join(" ") : "";
  const variantTokens = tokens.filter(
    (token, index) =>
      index !== classIndex && token !== weaponCode && (classIndex <= 0 || index >= classIndex),
  );
  const variant = variantTokens.find((token) => /^\d+$/.test(token));

  return [
    owner ? `${titleCase(owner)} —` : "",
    CLASS_NAMES[classCode] ?? classCode.toUpperCase(),
    weaponCode ? `· ${WEAPON_NAMES[weaponCode]}` : "",
    variant ? `· variant ${variant}` : "",
  ]
    .filter(Boolean)
    .join(" ");
}

function titleCase(value: string) {
  return value.replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function sheetSort(a: string, b: string) {
  const number = (name: string) => {
    if (name.includes("_blank")) return Number.MAX_SAFE_INTEGER;
    return Number(name.match(/_sheet_(\d+)/)?.[1] ?? 0);
  };
  return number(a) - number(b) || a.localeCompare(b);
}

export function safeVariantName(value: string) {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}
