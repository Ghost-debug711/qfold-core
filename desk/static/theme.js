// Run before the stylesheets so returning visitors see their palette on first paint.
;(() => {
 const key = 'qfold.appearance'
 const system = matchMedia('(prefers-color-scheme: dark)')
 const root = document.documentElement
 let preference
 function apply(value) {
  preference = ['light', 'dark'].includes(value) ? value : 'system'
  root.dataset.appearance = preference
  root.dataset.theme = preference === 'system' ? (system.matches ? 'dark' : 'light') : preference
  for (const select of document.querySelectorAll('.appearance select')) select.value = preference
 }
 function restore() {
  try { apply(localStorage.getItem(key)) }
  catch { apply(preference) }
 }
 restore()
 document.addEventListener('DOMContentLoaded', () => apply(preference))
 document.addEventListener('change', event => {
  if (!event.target.matches('.appearance select')) return
  apply(event.target.value)
  try { localStorage.setItem(key, preference) } catch { /* Storage may be disabled. */ }
 })
 system.addEventListener('change', () => apply(preference))
 window.addEventListener('storage', event => {
  if (event.key === key || event.key === null) restore()
 })
 window.addEventListener('pageshow', event => { if (event.persisted) restore() })
})()
