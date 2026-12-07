"""Telefona 'uygulama olarak kur' desteği (PWA) ve oturumun telefonda hatırlanması.

Streamlit'in static/ klasörü sunuculanır (.streamlit/config.toml). Bu betik manifest ve simgeleri sayfaya ekler;
ayrıca oturum anahtarını çerezde saklar; uygulama yeniden açıldığında sunucu çerezi okuyup kullanıcıyı kendiliğinden içeri alır
(kurulu uygulama her seferinde başlangıç adresiyle açıldığı için bu olmadan her açılışta parola sorulurdu)."""
import json
import re

import streamlit as st

_BETIK = """<script>
(function(){
 var T=%s, TEMIZLE=%s, A='hr_oturum';
 function yaz(belge,konum){try{
   var sec=(konum.protocol==='https:')?'; Secure':'';
   if(TEMIZLE){ belge.cookie=A+'=; max-age=0; path=/; SameSite=Lax'+sec; }
   else if(T){ belge.cookie=A+'='+T+'; max-age=2592000; path=/; SameSite=Lax'+sec; }
 }catch(e){}}
 try{ yaz(document,location); }catch(e){}            // bu çerçevenin kendi belgesi (uygulamayla aynı alan adı)
 try{
   var p=window.parent,d=p.document,h=d.head;
   yaz(d,p.location);                                 // dış sayfa erişilebiliyorsa orada da
   function ekle(etiket,ozellik,anahtar){
     if(h.querySelector('['+anahtar+'="'+ozellik[anahtar]+'"]')) return;
     var e=d.createElement(etiket); for(var k in ozellik) e.setAttribute(k,ozellik[k]); h.appendChild(e);}
   ekle('link',{rel:'manifest',href:'/app/static/manifest.webmanifest'},'rel');
   ekle('link',{rel:'apple-touch-icon',href:'/app/static/apple-touch-icon.png'},'rel');
   ekle('meta',{name:'apple-mobile-web-app-capable',content:'yes'},'name');
   ekle('meta',{name:'mobile-web-app-capable',content:'yes'},'name');
   ekle('meta',{name:'apple-mobile-web-app-title',content:'Haber Radarı'},'name');
   ekle('meta',{name:'apple-mobile-web-app-status-bar-style',content:'black-translucent'},'name');
   ekle('meta',{name:'theme-color',content:'#0A2A3A'},'name');
 }catch(e){}
})();
</script>"""


def enjekte(token=None, temizle=False):
    """token: giriş yapılmışsa oturum anahtarı. temizle: saklanan anahtar geçersizse silinir."""
    kod = _BETIK % (json.dumps(token if isinstance(token, str) and re.fullmatch(r"[A-Za-z0-9_-]{20,80}", token) else None),
                    "true" if temizle else "false")
    if hasattr(st, "iframe"):
        st.iframe(kod, height=1)
    else:                                   # eski Streamlit sürümleri
        import streamlit.components.v1 as bilesen
        bilesen.html(kod, height=0)
