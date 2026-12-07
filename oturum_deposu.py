"""Giriş anahtarını tarayıcının localStorage alanında saklayan görünmez bileşen.
Çerezin sunucuya ulaşmadığı ortamlarda (Streamlit Community Cloud) 'beni hatırla' için kullanılır."""
import os
import streamlit.components.v1 as components

_BILESEN = components.declare_component(
    "oturum_deposu", path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "bilesen", "oturum"))


def oku():
    """{'token': '...'} döner (kayıt yoksa token boş); bileşen yüklenene kadar None."""
    return _BILESEN(islem="oku", key="dep_oku", default=None)


def yaz(token):
    if token:
        _BILESEN(islem="yaz", token=token, key="dep_yaz", default=None)


def sil():
    _BILESEN(islem="sil", key="dep_sil", default=None)
