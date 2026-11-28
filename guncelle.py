#!/usr/bin/env python3
"""
guncelle.py - Hava durumu Instagram sayfalarının takipçi sayılarını arama sonuçlarından günceller.

  python guncelle.py          sırası gelen sayfaları günceller   -> data.json, durum.json
  python guncelle.py kesif    yeni sayfa adayı arar              -> adaylar.txt, adaylar.json

Gerekli: TAVILY_KEY (GitHub > Settings > Secrets and variables > Actions). Ek kütüphane yok.
"""
import json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

# ─── AYARLAR ────────────────────────────────────────────────────────────────
STANDART_DK = 2 * 24 * 60   # standart plan: 2 günde bir
PREMIUM_DK = 6 * 60         # premium plan : 6 saatte bir
PAY_DK = 20                 # GitHub zamanlayıcısı birkaç dakika kayabilir; bu kadar erken de olsa sıra sayılır
SESSIZ_GUN = 7              # 3 kez üst üste bulunamayan sayfa haftada bire düşer (bütçeyi yemesin)
BUTCE = int(os.environ.get("BUTCE", "950"))   # ayda en fazla arama sayısı (Tavily ücretsiz kota: 1000)

# ─── SAYFA LİSTESİ ──────────────────────────────────────────────────────────
# P("kullanıcıadı", "Görünen ad", takipçi, plan="standart" | "premium", elle=False, plus=False, year=2019, photo="https://...")
#   plan="premium" : 6 saatte bir yenilenir (ücretsiz kotada en fazla 2 sayfa önerilir)
#   elle=True      : sayıyı sen Instagram'dan doğruladın; otomatik güncelleme DOKUNMAZ, sorgu da harcamaz.
#                    Otomatiğe bırakmak için elle=True'yu sil.
#   plus=True      : "en az" demek (400 B+). Otomatik sayı bulunca + kalkar.
#   Takipçi 0 ise sayfa listede görünmez; sayıyı yaz ya da betik bulana kadar bekle.
def P(kadi, ad, takipci, plan="standart", elle=False, plus=False, **ek):
    d = {"handle": kadi, "name": ad, "followers": takipci, "plan": plan, "elle": elle, "plus": plus,
         "photo": "", "monthlyViews": None, "engagement": None, "year": None, "posts30": 0,
         "yearViews": None, "yearEng": None, "yearPosts": 0}
    d.update(ek)
    return d

SAYFALAR = [
    P("havaforum", "Hava Forum", 2600000, elle=True),
    P("havamedya", "Hava Medya", 452000, plus=True),
    P("havadartr", "Havadartr", 444000, plus=True),
    P("havalidurum", "Havalı Durum", 323000),
    P("bunyaminsurmeli", "Bünyamin Sürmeli", 258000),
    P("havaforumyurtdisi", "Hava Forum Yurt Dışı", 177000),
    P("keremoktenmeteo", "Kerem Ökten", 141000),
    P("hava_bilim", "Hava Bilim", 134000),
    P("hava_durumu_mehmet_yildiz", "Mehmet Yıldız", 133000),
    P("havacity", "HavaCity", 119000),
    P("meteoroloji_ins", "Meteoroloji Genel Müdürlüğü", 118000, elle=True),
    P("hava_nin_modu", "Hava Durumu", 111000),
    P("izmirhavadurmu", "İzmir Hava Durumu", 84000),
    P("turkeyweather", "Turkey Weather", 73000),
    P("_guneydogu_hava_ajansi_", "Güneydoğu Hava Ajansı", 57000),
    P("malatyahavadurumu", "Malatya Hava Durumu", 55000),
    P("atmosferturk", "AtmosferTürk", 45000),
    P("havamedyaa", "Hava Medya (Yedek)", 40400),
    P("edirnehavadurumu", "Edirne Hava Durumu", 38000),
    P("dilekin_havasi", "Dilek Çalışkan", 31300),
    P("muglaweathercom", "Mugla Weather", 29100),
    P("havasinyal", "HavaSinyal", 29000),
    P("hava_tahmin_guncel", "Hava Tahmin Güncel", 26200),
    P("erdemlidehava", "Erdemli'de Hava Durumu", 25000),
    P("havadelisi", "Hava Delisinin Not Defteri", 23765),
    P("havatahminmerkezi", "Hava Tahmin Merkezi", 23000),
    P("havaninhabercisi", "Şükrü Murat", 23000),
    P("hava_radr", "Hava RADARI", 21000),
    P("gakweather", "GaKWeather", 19000, plan="premium"),
    P("havadurumuveradar", "Hava Durumu & Radar", 18900),
    P("hava_durumu", "Hava Durumu (2006)", 17000),
    P("havadurumumtr", "Hava Durumu", 17000),
    P("havatrakya", "İstanbul-Trakya Hava Durumu", 17000),
    P("havadelisi_istanbul", "HavaDelisi İstanbul", 14000),
    P("havaninelcisii", "Havanın Elçisi", 14000),
    P("havaturkaakademi", "Havaturka - Hava & Akademi", 13000),
    P("kocaalidenizhavadurumu", "Kocaali Deniz Hava Durumu", 13000),
    P("hava_uyari", "Hava Uyarı", 11000),
    P("hava.durumu_tr", "Turkey Weather Forecast", 11000),
    P("hava_tahmin_merkezi", "HAVA DURUMU", 10000),
    P("bilim_hava_raporu", "Hava Tahmin Merkezi (Bilim)", 7942),
    P("aksaray.hava.durumu", "Aksaray Hava Durumu", 7255),
    P("havadurumu.istanbul", "İstanbul Hava Durumu", 6770),
    P("hava.turkiye", "Hava Türkiye", 6087),
    P("_havalarinsesi_", "Havaların Sesi", 4905),
    P("malatyahavadurum", "Malatya Hava Durum", 4400),
    P("hava_nin_modu2", "havanınmodu (Yedek)", 3800),
    P("k.maras_havadurumu", "Cahit Edikli", 3263),
    P("tr_havaofficial", "TR HAVA OFFİCİAL", 2893),
    P("mersinhavadurumuu", "Mersin Hava Durumu", 2268),
    P("hawa_istanbul_tr", "Hawa Istanbul", 2238),
    P("itumetar", "İTÜ METAR", 2026),
    P("havaturka", "HAVATURKA", 1800),
    P("eskisehirhavadurumu", "Eskişehir Hava Durumu", 1681),
    P("havadurumuizmir", "HAVA DURUMU İZMİR", 1430),
    P("trhavaofficial", "TR HAVA OFFİCİAL (Yeni)", 1118),
    P("havaceosu", "Havaceosu", 1100),
    P("atmosferik.tc", "Atmosferik Tc", 86400, elle=True),
]

# Keşifte hiç gösterilmesin: müstehcen, havacılık ya da sahte hesaplar
YASAK = {"sisdon", "havasosyalmedya", "mgm.gov.tr", "turkhavakurumu"}

# ─── YARDIMCILAR ────────────────────────────────────────────────────────────
def simdi():
    return datetime.now(timezone.utc).replace(microsecond=0)

def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")

def zaman(s):
    try:
        return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None

def oku(yol, yoksa):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return yoksa

def yaz(yol, veri):
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
        f.write("\n")

# ─── ARAMA (Tavily) ─────────────────────────────────────────────────────────
class Kota(Exception):
    pass

def tavily(govde):
    anahtar = os.environ.get("TAVILY_KEY", "")
    if not anahtar:
        sys.exit("TAVILY_KEY tanımlı değil (GitHub > Settings > Secrets and variables > Actions).")
    istek = urllib.request.Request(
        "https://api.tavily.com/search", json.dumps(govde).encode("utf-8"),
        {"Content-Type": "application/json", "Authorization": "Bearer " + anahtar})
    for deneme in (1, 2):
        try:
            with urllib.request.urlopen(istek, timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 432, 433):
                raise Kota("Tavily kotası/limiti doldu (HTTP %d)" % e.code)
            if e.code in (401, 403):
                sys.exit("Tavily anahtarı geçersiz (HTTP %d)" % e.code)
            if e.code < 500 or deneme == 2:
                raise
        except (urllib.error.URLError, TimeoutError):
            if deneme == 2:
                raise
        time.sleep(3)

# "17K Followers" / "9,248 Followers" / "7,255 seguidores" / "186 B takipçi" / "113K 位粉丝"
TAKIPCI = re.compile(
    r"(?P<n>\d[\d.,]*)[\s*]*(?P<u>mn|bin|[kmb])?[\s*]*(?:followers?|seguidores|takipçi|abonnés|abonnenten|位粉丝)", re.I)
BIRIM = {"k": 1e3, "b": 1e3, "bin": 1e3, "m": 1e6, "mn": 1e6}   # Türkçede B = bin

def takipci_bul(metin):
    m = TAKIPCI.search(metin or "")
    if not m:
        return None
    n, u = m.group("n"), (m.group("u") or "").lower()
    try:
        if u:
            return int(round(float(n.replace(",", ".")) * BIRIM[u]))
        return int(re.sub(r"[.,]", "", n))
    except ValueError:
        return None

DIGER = {"p", "reel", "reels", "explore", "stories", "tv", "accounts", "directory"}

def profil_kadi(url):
    u = urllib.parse.urlparse(url or "")
    yol = [s for s in u.path.split("/") if s]
    if "instagram.com" not in u.netloc or len(yol) != 1 or yol[0].lower() in DIGER:
        return ""
    return urllib.parse.unquote(yol[0]).lower()

def ara(s):
    cevap = tavily({"query": "%s (@%s) Instagram photos and videos" % (s["name"], s["handle"]),
                    "include_domains": ["instagram.com"], "max_results": 8, "search_depth": "basic"})
    for x in cevap.get("results", []):
        if profil_kadi(x.get("url")) == s["handle"].lower():
            n = takipci_bul("%s %s" % (x.get("content") or "", x.get("title") or ""))
            if n is not None:
                return n
    return None

# ─── GÜNCELLEME ─────────────────────────────────────────────────────────────
def aralik(d):
    dk = PREMIUM_DK if d.get("plan") == "premium" else STANDART_DK
    if d.get("hata", 0) >= 3:
        dk = max(dk, SESSIZ_GUN * 24 * 60)
    return timedelta(minutes=dk - PAY_DK)

def sirasi_geldi(d, t):
    son = zaman(d.get("deneme"))
    return son is None or t - son >= aralik(d)

def makul(eski, yeni):
    # Eski bir sayfa kopyası ya da yanlış okuma tek seferde sayıyı uçurmasın
    return yeni >= 1 and (not eski or 0.5 <= yeni / eski <= 2.5)

def birlestir(eski):
    """Listedeki sayfaları, bir önceki data.json'daki otomatik değerlerle birleştirir."""
    liste = []
    for s in SAYFALAR:
        e = eski.get(s["handle"].lower(), {})
        d = dict(s)
        imza = "%s:%d" % (s["followers"], s["plus"])
        if e.get("imza") == imza and e.get("followers"):   # sayıyı elle değiştirmediysen otomatik değer kalır
            d["followers"] = e["followers"]
            d["plus"] = e.get("plus", s["plus"])
        d["imza"] = imza
        for a in ("guncellendi", "deneme", "hata"):
            if a in e:
                d[a] = e[a]
        liste.append(d)
    return liste

def ay_durumu(t):
    d = oku("durum.json", {})
    ay = t.strftime("%Y-%m")
    if d.get("ay") != ay:
        d = {"ay": ay, "sorgu": 0}
    d["butce"] = BUTCE
    return d

def guncelle():
    t = simdi()
    eski = {x["handle"].lower(): x for x in oku("data.json", []) if isinstance(x, dict) and x.get("handle")}
    liste = birlestir(eski)
    durum = ay_durumu(t)
    sira = [d for d in liste if not d["elle"] and sirasi_geldi(d, t)]
    sira.sort(key=lambda d: (d["plan"] != "premium", d.get("deneme") or ""))   # önce premium, sonra en eski
    print("Sırası gelen: %d sayfa • bu ay kullanılan: %d/%d" % (len(sira), durum["sorgu"], BUTCE))
    guncel = 0
    try:
        for d in sira:
            if durum["sorgu"] >= BUTCE:
                print("Aylık arama bütçesi doldu; kalan sayfalar sonraki çalıştırmaya/aya kaldı.")
                break
            try:
                n = ara(d)
            except Kota as e:
                print(e)
                break
            except (urllib.error.URLError, TimeoutError, ValueError) as e:
                print("✗ %-28s bağlantı hatası: %s" % (d["handle"], e))
                continue
            durum["sorgu"] += 1
            d["deneme"] = iso(t)
            if n is None:
                d["hata"] = d.get("hata", 0) + 1
                print("✗ %-28s sonuçta takipçi sayısı yok" % d["handle"])
            elif not makul(d["followers"], n):
                d["hata"] = 0
                print("! %-28s %s reddedildi (eski sayı %s)" % (d["handle"], n, d["followers"]))
            else:
                d["hata"] = 0
                d["followers"], d["plus"], d["guncellendi"] = n, False, iso(t)
                guncel += 1
                print("✓ %-28s %s" % (d["handle"], n))
            time.sleep(0.3)
    finally:
        liste.sort(key=lambda d: -(d["followers"] or 0))
        yaz("data.json", liste)
        yaz("durum.json", durum)
    print("Bitti: %d sayfa güncellendi • bu ay kullanılan: %d/%d" % (guncel, durum["sorgu"], BUTCE))

# ─── KEŞİF (yeni sayfa adayları) ────────────────────────────────────────────
ILLER = ["Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara", "Antalya", "Ardahan",
         "Artvin", "Aydın", "Balıkesir", "Bartın", "Batman", "Bayburt", "Bilecik", "Bingöl", "Bitlis", "Bolu",
         "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum", "Denizli", "Diyarbakır", "Düzce", "Edirne", "Elazığ",
         "Erzincan", "Erzurum", "Eskişehir", "Gaziantep", "Giresun", "Gümüşhane", "Hakkari", "Hatay", "Iğdır",
         "Isparta", "İstanbul", "İzmir", "Kahramanmaraş", "Karabük", "Karaman", "Kars", "Kastamonu", "Kayseri",
         "Kilis", "Kırıkkale", "Kırklareli", "Kırşehir", "Kocaeli", "Konya", "Kütahya", "Malatya", "Manisa",
         "Mardin", "Mersin", "Muğla", "Muş", "Nevşehir", "Niğde", "Ordu", "Osmaniye", "Rize", "Sakarya", "Samsun",
         "Siirt", "Sinop", "Sivas", "Şanlıurfa", "Şırnak", "Tekirdağ", "Tokat", "Trabzon", "Tunceli", "Uşak",
         "Van", "Yalova", "Yozgat", "Zonguldak"]
GENEL = ["Türkiye hava durumu sayfası Instagram", "amatör meteoroloji hava tahmin Instagram Türkiye",
         "hava olayları fırtına kar yağışı Instagram Türkiye", "Türkiye weather forecast Instagram",
         "meteorolog hava tahmin sayfası Instagram"]
HAVA = re.compile(r"hava durumu|hava tahmin|hava olay|meteoroloji|meteorolog|atmosfer|fırtına|weather|forecast", re.I)
YER = re.compile(r"hava|türk|turk|istanbul|izmir|ankara|karadeniz|akdeniz", re.I)
ISIM = re.compile(r"hava|weather|meteo|atmosfer|storm|f[ıi]rt[ıi]na", re.I)

def aday_mi(x, bilinen):
    k = profil_kadi(x.get("url"))
    if not k or k in bilinen:
        return None
    metin = "%s %s" % (x.get("title") or "", x.get("content") or "")
    n = takipci_bul(metin)
    ad = (x.get("title") or "").split(" (@")[0].strip() or k
    if n is None or n < 1000:
        return None
    if not (HAVA.search(metin) and YER.search(metin) and (ISIM.search(k) or ISIM.search(ad))):
        return None
    return {"handle": k, "name": ad, "followers": n, "ozet": " ".join((x.get("content") or "").split())[:160]}

def kesif():
    t = simdi()
    durum = ay_durumu(t)
    bilinen = {s["handle"].lower() for s in SAYFALAR} | YASAK
    adaylar = {}
    sorgular = GENEL + ["%s Hava Durumu Instagram photos and videos" % il for il in ILLER]
    try:
        for q in sorgular:
            if durum["sorgu"] >= BUTCE:
                print("Aylık arama bütçesi doldu.")
                break
            try:
                cevap = tavily({"query": q, "include_domains": ["instagram.com"], "max_results": 10,
                                "search_depth": "basic"})
            except Kota as e:
                print(e)
                break
            except (urllib.error.URLError, TimeoutError, ValueError) as e:
                print("✗ %s: %s" % (q, e))
                continue
            durum["sorgu"] += 1
            for x in cevap.get("results", []):
                a = aday_mi(x, bilinen)
                if a and (a["handle"] not in adaylar or a["followers"] > adaylar[a["handle"]]["followers"]):
                    adaylar[a["handle"]] = a
            time.sleep(0.3)
    finally:
        sirali = sorted(adaylar.values(), key=lambda a: -a["followers"])
        yaz("adaylar.json", sirali)
        yaz("durum.json", durum)
        satirlar = ["# Beğendiklerini guncelle.py içindeki SAYFALAR listesine yapıştır.",
                    "# Beğenmediklerini YASAK kümesine ekle; bir daha çıkmazlar.", ""]
        satirlar += ["    P(%s, %s, %d),   # %s" % (json.dumps(a["handle"]), json.dumps(a["name"], ensure_ascii=False),
                                                   a["followers"], a["ozet"][:90]) for a in sirali]
        if not sirali:
            satirlar.append("# Yeni aday bulunamadı.")
        with open("adaylar.txt", "w", encoding="utf-8") as f:
            f.write("\n".join(satirlar) + "\n")
    print("Keşif bitti: %d aday • bu ay kullanılan: %d/%d" % (len(sirali), durum["sorgu"], BUTCE))

if __name__ == "__main__":
    mod = (sys.argv[1] if len(sys.argv) > 1 else "guncelle").strip().lower()
    if mod == "kesif":
        kesif()
    elif mod == "guncelle":
        guncelle()
    else:
        sys.exit("Bilinmeyen mod: %s (guncelle | kesif)" % mod)
