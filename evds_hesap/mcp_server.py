"""evds-hesap MCP sunucusu. Çalıştırma: python -m evds_hesap.mcp_server  (stdio)

Ham veri için TCMB'nin resmi EVDS-MCP'si var; bu sunucu onun yerine değil yanına: veriyle yapılan
hesapları test edilmiş kodla yapar ve hangi veriyi kullandığını söyler.
"""
from mcp.server.mcpserver import MCPServer

from .servis import Servis, guvenli

INSTRUCTIONS = (
    "Türkiye enflasyonu ve TL/dolar karşılaştırmaları için hesap araçları (TCMB EVDS verisi). "
    "Hesabı kendin yapma, bu araçları çağır. Cevapta sonucu, kullanılan ayları ve 'kaynak' alanını belirt; "
    "'notlar' alanındaki uyarıları (eksik ay, bayat veri) mutlaka aktar. Tarihler YYYY-AA-GG, YYYY-AA ya da 'bugün'. "
    "Bu araçlar geçmişi hesaplar; yatırım tavsiyesi vermez, gelecek tahmini yapmaz."
)


def build_server(servis=None):
    svc = servis or Servis()
    mcp = MCPServer("evds-hesap", instructions=INSTRUCTIONS)

    @mcp.tool()
    def enflasyon_duzelt(tutar: float, baslangic: str, hedef: str = "bugün") -> dict:
        """Bir tarihteki TL tutarını başka bir tarihin fiyatlarına taşır (TÜFE ile).
        Örnek: 2020-01'deki 1000 TL bugünün parasıyla kaç TL?"""
        return guvenli(svc.enflasyon_duzelt, tutar, baslangic, hedef)

    @mcp.tool()
    def kumulatif_enflasyon(baslangic: str, bitis: str = "bugün") -> dict:
        """İki tarih arasında fiyatların toplam yüzde değişimi (TÜFE)."""
        return guvenli(svc.kumulatif_enflasyon, baslangic, bitis)

    @mcp.tool()
    def reel_getiri(baslangic_degeri: float, bitis_degeri: float, baslangic: str, bitis: str = "bugün") -> dict:
        """Bir yatırımın TL değeri başlangıç_degeri'nden bitis_degeri'ne çıktıysa, enflasyondan arındırılmış
        (reel) getirisi."""
        return guvenli(svc.reel_getiri, baslangic_degeri, bitis_degeri, baslangic, bitis)

    @mcp.tool()
    def dolar_mi_tl_mi(tutar: float, baslangic: str, bitis: str = "bugün") -> dict:
        """'baslangic'ta elde 'tutar' TL olsaydı: TL olarak tutmak ile dolara çevirip tutmak, enflasyondan sonra
        alım gücü olarak. TCMB döviz alış kuru; faiz, komisyon ve kur makası yok."""
        return guvenli(svc.dolar_mi_tl_mi, tutar, baslangic, bitis)

    @mcp.tool()
    def yillik_enflasyon(ay: str = "son") -> dict:
        """Bir ayın yıllık TÜFE değişimi (bir önceki yılın aynı ayına göre). 'son' = son yayımlanan ay."""
        return guvenli(svc.yillik_enflasyon, ay)

    return mcp


def main():
    build_server().run("stdio")


if __name__ == "__main__":
    main()
