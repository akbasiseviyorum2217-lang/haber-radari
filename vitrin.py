"""Öne çıkan haber ve videoları yatay kaydırmalı kartlar olarak gösteren vitrin."""
import html
from datetime import date, timedelta

import pandas as pd

KATEGORI_ADI = {"mevzuat": "Mevzuat", "piyasa": "Piyasa", "bilimsel": "Bilimsel", "diger": "Diğer",
                "guvenlik": "Güvenlik", "olay": "Kirlilik olayı", "denetim": "Denetim",
                "operasyon": "Operasyon / denetim", "haber": "Haber", "egitim": "Eğitim / belgesel"}


def _goreli(d):
    try:
        gun = (date.today() - date.fromisoformat(d)).days
    except Exception:
        return ""
    return "bugün" if gun <= 0 else "dün" if gun == 1 else f"{gun} gün önce" if gun < 30 else d


def _renk(puan):
    return "#B3341F" if puan >= 9 else "#D4821A" if puan >= 7 else "#1F7A8C"


def sec(df, vdf, gun=7, haber_adet=8, video_adet=4, etiket=None):
    """Vitrinde gösterilecek öğeleri seçer: yüksek puanlı yeni haberler, aralarda videolar."""
    sinir = (date.today() - timedelta(days=gun)).isoformat()
    h = df[df["score"].notna() & (df["status"] == "yeni") & (df["pub_date"] >= sinir)]
    secilen = h[h["score"] >= 8]
    if len(secilen) < 4:
        secilen = h[h["score"] >= 7]
    secilen = secilen.sort_values(["score", "pub_date"], ascending=False).head(haber_adet)
    haberler = [dict(tip="haber", baslik=r["baslik"], ozet=r["ozet"], kaynak=r["yayinci"] or r["source"],
                     tarih=r["pub_date"], puan=int(r["score"]), tur=(etiket or {}).get(r["kategori"], r["kategori"]),
                     url=r["url"], kapak="")
                for _, r in secilen.iterrows()]

    videolar = []
    if vdf is not None and not vdf.empty:
        v = vdf[vdf["score"].notna() & (vdf["score"] >= 8)]
        v = v.assign(_v=v["views"].fillna(0)).sort_values(["score", "_v"], ascending=False).head(video_adet)
        videolar = [dict(tip="video", baslik=r["title"], ozet=r["ozet"] or (r["description"] or "")[:140],
                         kaynak=r["channel"], tarih=r["published"], puan=int(r["score"]), tur=r["kategori"],
                         url=f"https://www.youtube.com/watch?v={r['video_id']}",
                         kapak=f"https://i.ytimg.com/vi/{r['video_id']}/mqdefault.jpg", sure=r["duration"] or "")
                    for _, r in v.iterrows()]

    sonuc, hi, vi = [], 0, 0
    while hi < len(haberler) or vi < len(videolar):
        for _ in range(2):
            if hi < len(haberler):
                sonuc.append(haberler[hi]); hi += 1
        if vi < len(videolar):
            sonuc.append(videolar[vi]); vi += 1
    return sonuc


def _kart(o):
    renk = _renk(o["puan"])
    tur = html.escape(KATEGORI_ADI.get(o["tur"], o["tur"] or ""))
    etiket = "Video" if o["tip"] == "video" else "Haber"
    if o["tip"] == "video":
        sure = f"<span class='sure'>{html.escape(o.get('sure', ''))}</span>" if o.get("sure") else ""
        ust = (f"<div class='thumb' style=\"background-image:url('{html.escape(o['kapak'], quote=True)}')\">"
               f"<span class='puan' style='background:{renk}'>{o['puan']}</span><span class='play'>▶</span>{sure}</div>")
    else:
        ust = (f"<div class='band' style='background:{renk}'><span class='num'>{o['puan']}"
               f"<small>/10</small></span><span class='etiket'>{etiket}</span></div>")
    return (f"<a class='card' href='{html.escape(o['url'], quote=True)}' target='_blank' rel='noopener noreferrer'>"
            f"{ust}<div class='body'><div class='chips'><span class='chip' style='background:{renk}1A;color:{renk}'>{tur}</span>"
            f"{'<span class=chip2>Video</span>' if o['tip'] == 'video' else ''}</div>"
            f"<div class='bas'>{html.escape(o['baslik'])}</div>"
            f"<div class='oz'>{html.escape(o['ozet'] or '')}</div>"
            f"<div class='alt'><span class='kay'>{html.escape(o['kaynak'] or '')}</span>"
            f"<span>{html.escape(_goreli(o['tarih']))}</span></div></div></a>")


CSS = """
*{box-sizing:border-box} html,body{margin:0;background:transparent;font-family:'Segoe UI',system-ui,-apple-system,sans-serif;color:#0F2A3A}
.wrap{position:relative;padding:0 24px}
.track{display:flex;gap:16px;overflow-x:auto;scroll-snap-type:x mandatory;padding:4px 2px 12px;scrollbar-width:none;
  -webkit-overflow-scrolling:touch;cursor:grab}
.track::-webkit-scrollbar{display:none}
.track.surukle{cursor:grabbing;scroll-snap-type:none}
.card{flex:0 0 min(86%,372px);scroll-snap-align:start;background:#fff;border:1px solid #D5DEE4;border-radius:14px;
  overflow:hidden;display:flex;flex-direction:column;height:318px;text-decoration:none;color:inherit;
  transition:transform .15s ease,box-shadow .15s ease;user-select:none}
.card:hover{transform:translateY(-3px);box-shadow:0 8px 22px rgba(15,42,58,.12)}
.band{display:flex;align-items:center;justify-content:space-between;padding:12px 16px;color:#fff;height:62px}
.num{font-size:34px;font-weight:700;line-height:1}.num small{font-size:14px;font-weight:600;opacity:.85;margin-left:2px}
.etiket{font-size:12px;background:rgba(255,255,255,.22);padding:3px 11px;border-radius:999px}
.thumb{height:150px;background:#0F2A3A center/cover no-repeat;position:relative;flex:none}
.thumb .puan{position:absolute;left:12px;top:12px;color:#fff;font-weight:700;font-size:18px;padding:3px 11px;border-radius:9px}
.thumb .play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:46px;height:46px;border-radius:50%;
  background:rgba(0,0,0,.55);color:#fff;display:flex;align-items:center;justify-content:center;font-size:16px;padding-left:3px}
.thumb .sure{position:absolute;right:10px;bottom:10px;background:rgba(0,0,0,.78);color:#fff;font-size:12px;padding:1px 7px;border-radius:4px}
.body{padding:13px 16px 14px;display:flex;flex-direction:column;gap:7px;flex:1;min-height:0}
.chips{display:flex;gap:6px}.chip,.chip2{font-size:12px;font-weight:600;padding:2px 10px;border-radius:999px}
.chip2{background:#E3ECF0;color:#2F5266}
.bas{font-size:17px;font-weight:650;line-height:1.32;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.oz{font-size:14px;color:#2B4455;line-height:1.45;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.alt{margin-top:auto;font-size:12.5px;color:#5B7385;display:flex;justify-content:space-between;gap:10px}
.kay{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ok{position:absolute;top:44%;width:40px;height:40px;border-radius:50%;border:1px solid #D5DEE4;background:#fff;color:#0F2A3A;
  font-size:18px;cursor:pointer;box-shadow:0 2px 8px rgba(15,42,58,.15);z-index:2}
.ok:hover{background:#F2F5F7}.sol{left:-4px}.sag{right:-4px}
.dots{display:flex;justify-content:center;gap:7px;padding-top:2px}
.dot{width:8px;height:8px;border-radius:50%;border:0;padding:0;background:#C3D0D8;cursor:pointer}
.dot.on{background:#1F7A8C;width:22px;border-radius:5px}
@media (max-width:560px){.ok{display:none}.wrap{padding:0}}
"""

JS = """
const tr=document.getElementById('tr'),cards=[...tr.children],dots=document.getElementById('dots');
let idx=0,timer=null,hareket=false;
cards.forEach((c,i)=>{const d=document.createElement('button');d.className='dot';d.setAttribute('aria-label',(i+1)+'. kart');d.onclick=()=>{go(i);dur()};dots.appendChild(d)});
const baz=()=>cards[0].offsetLeft;
function go(i){idx=(i+cards.length)%cards.length;tr.scrollTo({left:cards[idx].offsetLeft-baz(),behavior:'smooth'})}
function guncelle(){let en=0,fark=1e9;cards.forEach((c,i)=>{const f=Math.abs(c.offsetLeft-baz()-tr.scrollLeft);if(f<fark){fark=f;en=i}});
  idx=en;[...dots.children].forEach((d,i)=>d.classList.toggle('on',i===en))}
tr.addEventListener('scroll',guncelle,{passive:true});guncelle();
document.getElementById('sol').onclick=()=>{go(idx-1);dur()};
document.getElementById('sag').onclick=()=>{go(idx+1);dur()};
function baslat(){if(window.matchMedia('(prefers-reduced-motion: reduce)').matches||cards.length<2)return;clearInterval(timer);timer=setInterval(()=>go(idx+1),6500)}
function dur(){clearInterval(timer);setTimeout(baslat,12000)}
tr.addEventListener('mouseenter',()=>clearInterval(timer));tr.addEventListener('mouseleave',baslat);
tr.addEventListener('touchstart',()=>clearInterval(timer),{passive:true});tr.addEventListener('touchend',()=>setTimeout(baslat,8000));
let basX=0,basSol=0,basili=false;
tr.addEventListener('pointerdown',e=>{if(e.pointerType!=='mouse')return;basili=true;hareket=false;basX=e.clientX;basSol=tr.scrollLeft});
window.addEventListener('pointermove',e=>{if(!basili)return;const dx=e.clientX-basX;if(Math.abs(dx)>6){hareket=true;tr.classList.add('surukle')}if(hareket)tr.scrollLeft=basSol-dx});
window.addEventListener('pointerup',()=>{if(!basili)return;basili=false;tr.classList.remove('surukle');if(hareket)setTimeout(()=>go(idx),0)});
tr.addEventListener('click',e=>{if(hareket){e.preventDefault();e.stopPropagation();hareket=false}},true);
baslat();
"""


def html_olustur(ogeler):
    kartlar = "".join(_kart(o) for o in ogeler)
    return (f"<style>{CSS}</style><div class='wrap'><button class='ok sol' id='sol' aria-label='Önceki'>‹</button>"
            f"<div class='track' id='tr'>{kartlar}</div><button class='ok sag' id='sag' aria-label='Sonraki'>›</button>"
            f"<div class='dots' id='dots'></div></div><script>{JS}</script>")
