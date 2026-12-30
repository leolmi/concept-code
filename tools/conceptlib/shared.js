/* Ciò che Atlas (map.html) e la home (home.html) hanno in comune: tema, sezioni che si comprimono, impostazioni.
   Trova già `D`, i dati della pagina, e `$`; le scritte sono in `S`, da `messages.settings`. */
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))
const icon = n => `<svg class="i" aria-hidden="true"><use href="#i-${n}"/></svg>`
let prefs = D.settings
const S = prefs.words, THEMES = {light: S.light, dark: S.dark, system: S.system}
/* tema: quello delle impostazioni. Una pagina salvata su file non le può cambiare: lì la scelta resta in questo browser */
function theme(t) { document.documentElement.dataset.theme = Object.hasOwn(THEMES, t) ? t : 'light' }
let own; try { own = prefs.live ? null : localStorage.getItem('concept-map-theme') } catch {}
theme(own ?? prefs.theme)
/* una sezione lunga si comprime alle prime voci: il titolo e «+N» la aprono e la chiudono. La scelta, per titolo, resta finché la pagina è aperta */
const LONG = 8, FIRST = 5, wide = new Set(), foldKey = t => t.replace(/[^\p{L}\p{N}]/gu, '')
const foldable = (t, items, title) => {
  if (items.length <= LONG) return `<h3>${title ?? t}</h3><ul>${items.join('')}</ul>`
  const k = foldKey(t), on = wide.has(k)
  return `<h3 class="long">${title ?? ''}<button class="fold" data-fold="${k}" aria-expanded="${on}"${title ? ` aria-label="${t}"` : ''}>${title ? '' : `${t} <b>${items.length}</b>`}</button></h3><ul${on ? '' : ' class="cut"'}>${items.join('')}</ul><button class="rest" data-fold="${k}" aria-label="${t} +${items.length - FIRST}"${on ? ' hidden' : ''}>+${items.length - FIRST}</button>`
}
function fold(b) {
  const k = b.dataset.fold, on = !wide.has(k); on ? wide.add(k) : wide.delete(k)
  $('panel').querySelectorAll(`h3.long:has([data-fold="${k}"])`).forEach(h => { const ul = h.nextElementSibling; h.querySelector('.fold').setAttribute('aria-expanded', on); ul.classList.toggle('cut', !on); ul.nextElementSibling.hidden = on })
  if (b.matches('.rest')) b.previousElementSibling.children[FIRST].querySelector('button,input')?.focus({preventScroll: true})
}
/* ---------- impostazioni: nel pannello, al posto di ciò che c'era, che torna quando si chiudono */
let under = null
const pickOne = (id, label, all, now) => `<h3><label for="${id}">${label}</label></h3><select id="${id}">${all.map(([v, t]) => `<option value="${esc(v)}"${v === now ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select>`
const setupOpen = () => !!$('setup')
function setup() {
  if (!setupOpen()) under = [...$('panel').childNodes]
  $('panel').innerHTML = `<div id="setup"><button class="shut" data-unset title="${S.close}" aria-label="${S.close}">${icon('close')}</button><h2>${S.title}</h2>${prefs.live ? `<p class="kind">${S.both}</p>` : ''}<p class="no" role="alert"></p>`
    + (prefs.live ? `<h3>${S.folders}</h3><ul>${prefs.folders.map(f => `<li class="path"><span>${esc(f.path)}${f.there ? '' : `<small class="no">${S.gone}</small>`}</span><button data-drop="${esc(f.path)}" title="${S.drop}" aria-label="${S.drop}: ${esc(f.path)}">${icon('close')}</button></li>`).join('') || `<li class="kind">${S.noFolders}</li>`}</ul>
<form id="path"><input placeholder="${S.path}" aria-label="${S.path}" spellcheck="false"><button>${S.add}</button></form>`
      + pickOne('tongue', S.language, [['', S.auto], ...prefs.languages], prefs.language) + `<p class="kind">${S.autoHelp}</p>` : '')
    + pickOne('look', S.theme, Object.entries(THEMES), document.documentElement.dataset.theme)
    + (prefs.live && prefs.editors.length > 1 ? pickOne('editor', S.editor, prefs.editors, prefs.editor) : '') + '</div>'
  $('panel').scrollTop = 0
}
function unset() { if (setupOpen()) $('panel').replaceChildren(...under ?? []); under = null }
async function choose(asked) {
  try {
    const a = await fetch('settings', {method: 'POST', body: JSON.stringify(asked)})
    if (!a.ok) throw new Error(await a.text())
    prefs = await a.json(); if ('language' in asked) return location.reload()
    if (setupOpen()) setup()
    return true
  } catch (e) { const p = document.querySelector('#setup [role=alert]'); if (p) p.textContent = e.message; return false }
}
$('gear').onclick = () => setupOpen() ? unset() : setup()
$('panel').addEventListener('click', e => { const b = e.target.closest('button'); if (!b || !setupOpen()) return; if ('unset' in b.dataset) { unset(); $('gear').focus() } else if (b.dataset.drop) choose({dropFolder: b.dataset.drop}) })
$('panel').addEventListener('submit', async e => { if (e.target.id !== 'path') return; e.preventDefault(); const v = e.target.querySelector('input').value.trim(); if (v && await choose({addFolder: v})) document.querySelector('#path input')?.focus() })
$('panel').addEventListener('change', e => {
  const {id, value} = e.target
  if (id === 'look') { theme(value); if (prefs.live) choose({theme: value}); else try { localStorage.setItem('concept-map-theme', value) } catch {} }
  else if (id === 'tongue') choose({language: value}); else if (id === 'editor') choose({editor: value})
})
