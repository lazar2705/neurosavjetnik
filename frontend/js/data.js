/** Konstante polja forme; ključevi odgovaraju backend validaciji (BOOL/NUM/ENUM u app.py). */
export const RED_FLAGS = [
  ['thunderclap', 'Iznenadna, najjača glavobolja u životu (vrhunac za par minuta)'], ['face_droop', 'Klonulo lice'],
  ['limb_weakness', 'Slabost ruke ili noge'], ['numbness_one_side', 'Utrnulost jedne strane tijela'], ['speech_difficulty', 'Otežan govor'],
  ['double_vision', 'Dvoslike'], ['sudden_vision_loss', 'Naglo gubljenje vida'], ['neck_stiff', 'Ukočen vrat'],
  ['fever', 'Povišena temperatura ili smetenost'], ['head_injury', 'Povreda glave'], ['seizure', 'Epileptični napad'],
  ['confusion_faint', 'Smetenost ili nesvjestica'], ['cant_walk', 'Ne mogu da hodam ili stojim'], ['hearing_sudden', 'Naglo pogoršanje sluha'],
  ['eye_pain_vision', 'Bolno crveno oko sa promjenom vida'], ['first_ever_or_new_type', 'Nova vrsta glavobolje (prvi put ili drugačija nego ranije)'],
  ['progressive_weeks', 'Glavobolja se sedmicama pogoršava'], ['worse_cough_posture', 'Pogoršanje kašljem, naprezanjem ili ležanjem'],
  ['pattern_change', 'Nagla promjena uobičajenog obrasca'],
];
export const SYMPTOMS = [
  ['worse_activity', 'Pogoršava se kretanjem'], ['nausea', 'Mučnina'], ['vomiting', 'Povraćanje'], ['photophobia', 'Osjetljivost na svjetlost'],
  ['phonophobia', 'Osjetljivost na zvuk'], ['autonomic', 'Suzenje oka, crvenilo ili začepljen nos na istoj strani'], ['restless', 'Nemir, ne mogu mirno da ležim'],
  ['hearing_change', 'Promjena sluha'], ['tinnitus_fullness', 'Zujanje ili osjećaj pritiska u uhu'],
];
export const TRIGGERS = [['alcohol', 'Alkohol'], ['skipped_meal', 'Preskočen obrok'], ['menstruation', 'Menstruacija'], ['weather', 'Promjena vremena']];
export const NUMBERS = {
  intensity: { label: 'Jačina bola', min: 0, max: 10, step: 1, int: true },
  duration_min: { label: 'Trajanje (minuta)', min: 0, max: 43200, int: true },
  aura_minutes: { label: 'Trajanje aure (min)', min: 0, max: 1440, int: true },
  vertigo_minutes: { label: 'Trajanje vrtoglavice (min)', min: 0, max: 43200, int: true },
  sleep_h: { label: 'San (sati)', min: 0, max: 24, step: 0.5 },
  stress: { label: 'Stres (1–5)', min: 1, max: 5, int: true },
  caffeine_cups: { label: 'Kafa / energetska pića', min: 0, max: 30, int: true },
  water_l: { label: 'Tečnost (litara)', min: 0, max: 10, step: 0.5 },
  screen_h: { label: 'Ekran (sati)', min: 0, max: 24, step: 0.5 },
};
export const ENUMS = {
  side: { label: 'Strana', options: [['jedna', 'jedna strana'], ['obje', 'obje strane'], ['promjenljivo', 'promjenljivo']] },
  quality: { label: 'Karakter bola', options: [['pulsirajuca', 'pulsirajući'], ['pritiskajuca', 'pritiskajući'], ['probadajuca', 'probadajući'], ['drugo', 'drugo']] },
  aura: { label: 'Aura', options: [['nema', 'nema'], ['vizuelna', 'vizuelna'], ['osjetna', 'osjetna'], ['govorna', 'govorna'], ['motorna', 'motorna']] },
  vertigo_type: { label: 'Vrtoglavica', options: [['nema', 'nema'], ['kratki_polozaj', 'kratka, pri promjeni položaja'], ['napadi', 'u napadima'], ['stalna', 'stalna']] },
};
export const LABELS = Object.fromEntries([...RED_FLAGS, ...SYMPTOMS, ...TRIGGERS]);
export const enumLabel = (k, v) => (ENUMS[k]?.options.find((o) => o[0] === v) || [, v])[1];
export const BOOL_KEYS = [...RED_FLAGS, ...SYMPTOMS, ...TRIGGERS].map((x) => x[0]);
