#!/usr/bin/env bash
# Uji klik, uji ponsel 390 px, dan tangkapan layar untuk web/site dengan Chrome tanpa tampilan.
# Pemakaian (dari folder pm25_dashboard):
#   bash web/tests/run_tests.sh [folder_situs] [folder_hasil]
# macOS: CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" bash web/tests/run_tests.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$(cd "${1:-$HERE/../site}" && pwd)"
OUT="${2:-/tmp/pm25_web_test}"
CHROME="${CHROME:-$(command -v google-chrome || command -v chromium || command -v chromium-browser || true)}"
[ -x "$CHROME" ] || { echo "Chrome tidak ditemukan. Atur variabel CHROME ke path Chrome."; exit 1; }
CH=("$CHROME" --headless=new --no-sandbox --disable-gpu --allow-file-access-from-files)

# Uji berjalan pada SALINAN situs, jadi web/site tidak pernah berisi skrip uji.
rm -rf "$OUT/site"; mkdir -p "$OUT"; cp -R "$SRC" "$OUT/site"
python3 - "$OUT/site" "$HERE/clickthrough.js" <<'EOF'
import sys
site, js = sys.argv[1:]
html = open(site + "/index.html", encoding="utf-8").read()
open(site + "/test.html", "w", encoding="utf-8").write(html.replace("</body>", '<script src="clickthrough.js"></script></body>'))
open(site + "/clickthrough.js", "w", encoding="utf-8").write(open(js, encoding="utf-8").read())
chk = """<script>setTimeout(()=>{const o=[];const de=document.documentElement;
o.push((de.scrollWidth<=innerWidth?'PASS':'FAIL')+' tanpa luapan horizontal di '+innerWidth+' px (lebar isi '+de.scrollWidth+')');
const wide=[...document.querySelectorAll('main *')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.right>innerWidth+1&&!e.closest('.tscroll')});
o.push((wide.length?'FAIL':'PASS')+' tidak ada elemen yang keluar layar'+(wide.length?' :: '+wide.slice(0,5).map(e=>e.tagName+'#'+e.id+'.'+e.className).join(', '):''));
const small=[...document.querySelectorAll('button,select,input:not(.seg input),a[href],summary,.seg label')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&(r.height<44)&&!e.closest('.cal')&&!e.classList.contains('skip')});
o.push((small.length?'FAIL':'PASS')+' target sentuh minimal 44 px'+(small.length?' :: '+small.slice(0,5).map(e=>e.tagName+' '+(e.textContent||e.id).trim().slice(0,20)+' '+Math.round(e.getBoundingClientRect().height)).join(', '):''));
const p=document.createElement('pre');p.id='mob';p.textContent=o.join('\\n');document.body.appendChild(p)},2500)</script></body>"""
open(site + "/mobile_inner.html", "w", encoding="utf-8").write(html.replace("</body>", chk))
open(site + "/mobile.html", "w", encoding="utf-8").write("""<!DOCTYPE html><html><body style="margin:0">
<iframe id="f" src="mobile_inner.html" style="width:390px;height:15000px;border:0"></iframe>
<script>setTimeout(()=>{const d=document.getElementById('f').contentDocument;const p=document.createElement('pre');p.id='res';
p.textContent=d&&d.getElementById('mob')?d.getElementById('mob').textContent:'FAIL iframe tidak terbaca';document.body.appendChild(p)},5000)</script></body></html>""")
EOF

hasil() { python3 -c "
import sys,html
d=sys.stdin.read();tag='<pre id=\"$1\">';k=d.rfind(tag)
print(html.unescape(d[k+len(tag):].split('</pre>')[0]) if k>=0 else 'FAIL hasil uji $1 tidak ditemukan')"; }

"${CH[@]}" --window-size=1440,1000 --virtual-time-budget=15000 --dump-dom "file://$OUT/site/test.html" 2>/dev/null | hasil selftest
# Chrome tanpa tampilan tidak bisa lebih sempit dari 500 px, jadi ponsel diuji di iframe 390 px.
"${CH[@]}" --window-size=500,1000 --virtual-time-budget=9000 --dump-dom "file://$OUT/site/mobile.html" 2>/dev/null | hasil res

for size in 1440,9800 1024,10800; do
  "${CH[@]}" --hide-scrollbars --window-size=$size --virtual-time-budget=6000 --screenshot="$OUT/shot_${size%,*}.png" "file://$OUT/site/index.html" 2>/dev/null
done
"${CH[@]}" --hide-scrollbars --window-size=500,15000 --virtual-time-budget=9000 --screenshot="$OUT/shot_mobile.png" "file://$OUT/site/mobile.html" 2>/dev/null
echo "Tangkapan layar: $OUT/shot_1440.png, shot_1024.png, shot_mobile.png (390 px pertama)"
