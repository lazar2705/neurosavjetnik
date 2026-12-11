import { h } from '../util.js';

const STEPS = [
  ['Registrujte se', 'Unesite korisničko ime, lozinku, godinu rođenja i pol. Podaci se čuvaju u profilu i možete ih mijenjati.'],
  ['Unesite epizodu', 'U tri koraka opišite simptome, okidače i lijekove. Opis možete napisati i slobodnim tekstom.'],
  ['Pročitajte procjenu', 'Sistem prikazuje hitnost (hitno, ubrzano ili rutinski), aktivirana pravila i provjeru lijekova.'],
  ['Pratite dnevnik', 'Na početnoj strani su statistika po mjesecima i broj dana sa lijekom. Dnevnik možete filtrirati i preuzeti kao CSV.'],
  ['Pripremite se za pregled', 'Izvještaj za ljekara sažima obrasce, okidače i lijekove i može se odštampati ili sačuvati kao PDF.'],
];

export default function mount(root) {
  root.append(
    h('div', { class: 'page-head' }, h('div', null, h('h1', null, 'O aplikaciji'), h('p', null, 'NeuroSavjetnik je studentski projekat iz predmeta Savremene tehnologije (UDG, FIST).'))),
    h('section', { class: 'card' }, h('h2', null, 'Čemu služi'),
      h('p', null, 'Aplikacija pomaže osobama sa glavoboljama i vrtoglavicom da prate epizode, okidače i terapiju. Pravila procjenjuju hitnost, prepoznaju obrasce po ICHD-3 kriterijumima i upozoravaju na prečestu upotrebu lijekova protiv bola. Lijekovi se provjeravaju u javnim bazama RxNorm i openFDA.'),
      h('p', { class: 'muted' }, 'Svaki zaključak je objašnjiv: prikazano je koje je pravilo aktivirano, na osnovu čega i iz kojeg izvora.')),
    h('section', { class: 'card' }, h('h2', null, 'Kako se koristi'),
      h('ol', { class: 'steps' }, STEPS.map(([t, d]) => h('li', null, h('strong', null, t), h('span', { class: 'muted' }, d))))),
    h('section', { class: 'card notice-card' }, h('h2', null, 'Važna napomena'),
      h('p', null, 'Aplikacija ne postavlja dijagnozu i ne zamjenjuje ljekara. Pravila su probna i nijesu klinički provjerena. U hitnim slučajevima pozovite 112.'),
      h('p', { class: 'small muted' }, 'Ne unosite lične dokumente. Podatke možete izvesti ili trajno obrisati u dijelu Nalog.')),
    h('p', { class: 'small' }, h('a', { href: '#/pravila' }, 'Pravila, izvori i status podataka')));
}
