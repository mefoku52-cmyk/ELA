import json
import unittest

from pouzivatelske_rozhranie.chyby import ChybaRozhrania
from pouzivatelske_rozhranie.model_sprav import (
    MediaMetadata,
    OdpovedEla,
    StavRozhrania,
    TypVstupu,
    ZiadostPouzivatela,
    VERZIA_PROTOKOLU,
)
from pouzivatelske_rozhranie.overenie_vstupov import (
    MAXIMALNA_VELKOST_AUDIA,
    MAXIMALNA_VELKOST_OBRAZKA,
    POVOLENE_AUDIO_MIME,
    POVOLENE_OBRAZ_MIME,
    over_media_metadata,
    over_typ_vstupu,
)
from pouzivatelske_rozhranie.rozhranie import (
    RozhraniePouzivatela,
    MediaMetadata as PublicMediaMetadata,
)
from pouzivatelske_rozhranie.spracovanie_odpovedi import (
    SpracovatelOdpovedi,
)
from pouzivatelske_rozhranie.tvorba_ziadosti import TvorcaZiadosti


class TestMultimodalneSpravy(unittest.TestCase):

    def setUp(self):
        self.tvorca = TvorcaZiadosti()

    # --- TypVstupu ---

    def test_typ_vstupu_text(self):
        self.assertEqual(TypVstupu.TEXT.value, "text")

    def test_typ_vstupu_audio(self):
        self.assertEqual(TypVstupu.AUDIO.value, "audio")

    def test_typ_vstupu_image(self):
        self.assertEqual(TypVstupu.IMAGE.value, "image")

    # --- Vytvorenie textovej spravy (regresny) ---

    def test_vytvorenie_textovej_spravy(self):
        ziadost = self.tvorca.vytvor_textovu_ziadost(
            "relacia-1", "Ahoj ELA"
        )
        self.assertIsInstance(ziadost, ZiadostPouzivatela)
        self.assertEqual(ziadost.typ_vstupu, "text")
        self.assertEqual(ziadost.obsah, "Ahoj ELA")
        self.assertIsNone(ziadost.media)
        self.assertEqual(ziadost.verzia_protokolu, "1.0")

    # --- Vytvorenie zvukovej spravy ---

    def test_vytvorenie_zvukovej_spravy(self):
        media = MediaMetadata(
            identifikator_media="audio-001",
            mime_typ="audio/wav",
            velkost=1024,
            referencia="file:///tmp/audio.wav",
        )
        ziadost = self.tvorca.vytvor_audio_ziadost(
            "relacia-1", "Hlasova sprava", media
        )
        self.assertEqual(ziadost.typ_vstupu, "audio")
        self.assertEqual(ziadost.obsah, "Hlasova sprava")
        self.assertIsNotNone(ziadost.media)
        self.assertEqual(ziadost.media.identifikator_media, "audio-001")
        self.assertEqual(ziadost.media.mime_typ, "audio/wav")
        self.assertEqual(ziadost.media.velkost, 1024)
        self.assertEqual(ziadost.media.referencia, "file:///tmp/audio.wav")
        self.assertEqual(ziadost.verzia_protokolu, "1.0")

    def test_zvukova_sprava_bez_popisu(self):
        media = MediaMetadata(
            identifikator_media="audio-002",
            mime_typ="audio/mpeg",
            velkost=2048,
            referencia="media://audio-002",
        )
        ziadost = self.tvorca.vytvor_audio_ziadost(
            "relacia-1", "", media
        )
        self.assertEqual(ziadost.typ_vstupu, "audio")
        self.assertEqual(ziadost.obsah, "")

    # --- Vytvorenie obrazovej spravy ---

    def test_vytvorenie_obrazovej_spravy(self):
        media = MediaMetadata(
            identifikator_media="img-001",
            mime_typ="image/png",
            velkost=512,
            referencia="file:///tmp/obrazok.png",
        )
        ziadost = self.tvorca.vytvor_obrazovu_ziadost(
            "relacia-1", "Pozri sa na tento obrazok", media
        )
        self.assertEqual(ziadost.typ_vstupu, "image")
        self.assertEqual(ziadost.obsah, "Pozri sa na tento obrazok")
        self.assertIsNotNone(ziadost.media)
        self.assertEqual(ziadost.media.identifikator_media, "img-001")
        self.assertEqual(ziadost.media.mime_typ, "image/png")

    # --- Serializacia ---

    def test_serializacia_textovej_spravy(self):
        ziadost = self.tvorca.vytvor_textovu_ziadost(
            "relacia-1", "Test serializacie"
        )
        data = json.loads(ziadost.ako_json())
        self.assertEqual(data["typ_vstupu"], "text")
        self.assertEqual(data["obsah"], "Test serializacie")
        self.assertEqual(data["verzia_protokolu"], "1.0")
        self.assertIsNone(data["media"])

    def test_serializacia_zvukovej_spravy(self):
        media = MediaMetadata(
            identifikator_media="audio-ser",
            mime_typ="audio/wav",
            velkost=4096,
            referencia="media://audio-ser",
        )
        ziadost = self.tvorca.vytvor_audio_ziadost(
            "relacia-1", "Audio test", media
        )
        data = json.loads(ziadost.ako_json())
        self.assertEqual(data["typ_vstupu"], "audio")
        self.assertIsNotNone(data["media"])
        self.assertEqual(data["media"]["identifikator_media"], "audio-ser")
        self.assertEqual(data["media"]["mime_typ"], "audio/wav")
        self.assertEqual(data["media"]["velkost"], 4096)

    def test_serializacia_obrazovej_spravy(self):
        media = MediaMetadata(
            identifikator_media="img-ser",
            mime_typ="image/jpeg",
            velkost=8192,
            referencia="media://img-ser",
        )
        ziadost = self.tvorca.vytvor_obrazovu_ziadost(
            "relacia-1", "Obraz test", media
        )
        data = json.loads(ziadost.ako_json())
        self.assertEqual(data["typ_vstupu"], "image")
        self.assertEqual(data["media"]["mime_typ"], "image/jpeg")

    def test_serializacia_media_metadata(self):
        media = MediaMetadata(
            identifikator_media="m-1",
            mime_typ="audio/wav",
            velkost=100,
            referencia="ref-1",
        )
        data = json.loads(media.ako_json())
        self.assertEqual(data["identifikator_media"], "m-1")
        self.assertEqual(data["mime_typ"], "audio/wav")
        self.assertEqual(data["velkost"], 100)
        self.assertEqual(data["referencia"], "ref-1")

    # --- Deserializacia / spracovanie odpovedi s media ---

    def test_deserializacia_odpovede_bez_media(self):
        spracovatel = SpracovatelOdpovedi()
        ziadost = self.tvorca.vytvor_textovu_ziadost(
            "relacia-1", "Test"
        )
        odpoved = spracovatel.spracuj({
            "identifikator_ziadosti": ziadost.identifikator,
            "verzia_protokolu": "1.0",
            "obsah": "Odpoved bez media",
            "uspesna": True,
            "kod_chyby": None,
        }, ziadost.identifikator)
        self.assertIsInstance(odpoved, OdpovedEla)
        self.assertIsNone(odpoved.media)

    def test_deserializacia_odpovede_s_media(self):
        spracovatel = SpracovatelOdpovedi()
        ziadost = self.tvorca.vytvor_textovu_ziadost(
            "relacia-1", "Test"
        )
        odpoved = spracovatel.spracuj({
            "identifikator_ziadosti": ziadost.identifikator,
            "verzia_protokolu": "1.0",
            "obsah": "Odpoved s obrazkom",
            "uspesna": True,
            "kod_chyby": None,
            "media": {
                "identifikator_media": "out-img-1",
                "mime_typ": "image/png",
                "velkost": 2048,
                "referencia": "media://out-img-1",
            },
        }, ziadost.identifikator)
        self.assertIsNotNone(odpoved.media)
        self.assertEqual(odpoved.media.identifikator_media, "out-img-1")
        self.assertEqual(odpoved.media.mime_typ, "image/png")
        self.assertEqual(odpoved.media.velkost, 2048)

    def test_deserializacia_odpovede_s_neplatnym_media(self):
        spracovatel = SpracovatelOdpovedi()
        ziadost = self.tvorca.vytvor_textovu_ziadost(
            "relacia-1", "Test"
        )
        with self.assertRaises(ChybaRozhrania):
            spracovatel.spracuj({
                "identifikator_ziadosti": ziadost.identifikator,
                "verzia_protokolu": "1.0",
                "obsah": "Odpoved",
                "uspesna": True,
                "media": "nie-objekt",
            }, ziadost.identifikator)

    def test_deserializacia_odpovede_s_media_bez_identifikatora(self):
        spracovatel = SpracovatelOdpovedi()
        ziadost = self.tvorca.vytvor_textovu_ziadost(
            "relacia-1", "Test"
        )
        with self.assertRaises(ChybaRozhrania):
            spracovatel.spracuj({
                "identifikator_ziadosti": ziadost.identifikator,
                "verzia_protokolu": "1.0",
                "obsah": "Odpoved",
                "uspesna": True,
                "media": {
                    "mime_typ": "image/png",
                    "velkost": 100,
                    "referencia": "ref",
                },
            }, ziadost.identifikator)

    # --- Nepodporovany typ ---

    def test_nepodporovany_typ_vstupu(self):
        with self.assertRaises(ChybaRozhrania):
            over_typ_vstupu("video")

    def test_nepodporovany_typ_prazdny(self):
        with self.assertRaises(ChybaRozhrania):
            over_typ_vstupu("")

    # --- Chybny protokol ---

    def test_chybna_verzia_protokolu(self):
        spracovatel = SpracovatelOdpovedi()
        ziadost = self.tvorca.vytvor_textovu_ziadost(
            "relacia-1", "Test"
        )
        with self.assertRaises(ChybaRozhrania):
            spracovatel.spracuj({
                "identifikator_ziadosti": ziadost.identifikator,
                "verzia_protokolu": "2.0",
                "obsah": "Test",
                "uspesna": True,
            }, ziadost.identifikator)

    # --- Validacia media metadata ---

    def test_validacia_audio_bez_identifikatora(self):
        media = MediaMetadata(
            identifikator_media="",
            mime_typ="audio/wav",
            velkost=100,
            referencia="ref",
        )
        with self.assertRaises(ChybaRozhrania):
            over_media_metadata(media, TypVstupu.AUDIO.value)

    def test_validacia_audio_nepovoleny_mime(self):
        media = MediaMetadata(
            identifikator_media="m-1",
            mime_typ="audio/flac",
            velkost=100,
            referencia="ref",
        )
        with self.assertRaises(ChybaRozhrania):
            over_media_metadata(media, TypVstupu.AUDIO.value)

    def test_validacia_audio_prilis_velke(self):
        media = MediaMetadata(
            identifikator_media="m-1",
            mime_typ="audio/wav",
            velkost=MAXIMALNA_VELKOST_AUDIA + 1,
            referencia="ref",
        )
        with self.assertRaises(ChybaRozhrania):
            over_media_metadata(media, TypVstupu.AUDIO.value)

    def test_validacia_obraz_nepovoleny_mime(self):
        media = MediaMetadata(
            identifikator_media="m-1",
            mime_typ="image/tiff",
            velkost=100,
            referencia="ref",
        )
        with self.assertRaises(ChybaRozhrania):
            over_media_metadata(media, TypVstupu.IMAGE.value)

    def test_validacia_obraz_prilis_velky(self):
        media = MediaMetadata(
            identifikator_media="m-1",
            mime_typ="image/png",
            velkost=MAXIMALNA_VELKOST_OBRAZKA + 1,
            referencia="ref",
        )
        with self.assertRaises(ChybaRozhrania):
            over_media_metadata(media, TypVstupu.IMAGE.value)

    def test_validacia_text_s_media_odmietnuty(self):
        media = MediaMetadata(
            identifikator_media="m-1",
            mime_typ="audio/wav",
            velkost=100,
            referencia="ref",
        )
        with self.assertRaises(ChybaRozhrania):
            over_media_metadata(media, TypVstupu.TEXT.value)

    def test_validacia_zaporne_velkost(self):
        media = MediaMetadata(
            identifikator_media="m-1",
            mime_typ="audio/wav",
            velkost=-1,
            referencia="ref",
        )
        with self.assertRaises(ChybaRozhrania):
            over_media_metadata(media, TypVstupu.AUDIO.value)

    def test_validacia_media_bez_referencie(self):
        media = MediaMetadata(
            identifikator_media="m-1",
            mime_typ="audio/wav",
            velkost=100,
            referencia="",
        )
        with self.assertRaises(ChybaRozhrania):
            over_media_metadata(media, TypVstupu.AUDIO.value)

    def test_povolene_audio_mime_zoznam(self):
        self.assertIn("audio/wav", POVOLENE_AUDIO_MIME)
        self.assertIn("audio/mpeg", POVOLENE_AUDIO_MIME)
        self.assertIn("audio/ogg", POVOLENE_AUDIO_MIME)

    def test_povolene_obraz_mime_zoznam(self):
        self.assertIn("image/png", POVOLENE_OBRAZ_MIME)
        self.assertIn("image/jpeg", POVOLENE_OBRAZ_MIME)
        self.assertIn("image/webp", POVOLENE_OBRAZ_MIME)

    # --- Formatovanie vystupu s media ---

    def test_formatovanie_vystupu_bez_media(self):
        odpoved = OdpovedEla(
            identifikator_ziadosti="z-1",
            cas_vytvorenia="2026-11-01T00:00:00+00:00",
            obsah="Bez media",
            uspesna=True,
        )
        from pouzivatelske_rozhranie.formatovanie_vystupu import (
            FormatovacVystupu,
        )
        slovnik = FormatovacVystupu.ako_slovnik(odpoved)
        self.assertNotIn("media", slovnik)

    def test_formatovanie_vystupu_s_media(self):
        media = MediaMetadata(
            identifikator_media="out-1",
            mime_typ="image/png",
            velkost=2048,
            referencia="media://out-1",
        )
        odpoved = OdpovedEla(
            identifikator_ziadosti="z-1",
            cas_vytvorenia="2026-11-01T00:00:00+00:00",
            obsah="S media",
            uspesna=True,
            media=media,
        )
        from pouzivatelske_rozhranie.formatovanie_vystupu import (
            FormatovacVystupu,
        )
        slovnik = FormatovacVystupu.ako_slovnik(odpoved)
        self.assertIn("media", slovnik)
        self.assertEqual(slovnik["media"]["identifikator_media"], "out-1")

    # --- Rozhranie multimodalne ---

    def test_rozhranie_prijmi_audio(self):
        rozhranie = RozhraniePouzivatela()
        media = PublicMediaMetadata(
            identifikator_media="a-1",
            mime_typ="audio/wav",
            velkost=1024,
            referencia="media://a-1",
        )
        ziadost = rozhranie.prijmi_audio("Hlas", media)
        self.assertEqual(ziadost.typ_vstupu, "audio")
        self.assertEqual(ziadost.media.identifikator_media, "a-1")
        self.assertEqual(
            rozhranie.stav, StavRozhrania.CAKA_NA_ODPOVED
        )

    def test_rozhranie_prijmi_obraz(self):
        rozhranie = RozhraniePouzivatela()
        media = PublicMediaMetadata(
            identifikator_media="img-1",
            mime_typ="image/png",
            velkost=512,
            referencia="media://img-1",
        )
        ziadost = rozhranie.prijmi_obraz("Obraz", media)
        self.assertEqual(ziadost.typ_vstupu, "image")
        self.assertEqual(ziadost.media.identifikator_media, "img-1")
        self.assertEqual(
            rozhranie.stav, StavRozhrania.CAKA_NA_ODPOVED
        )

    def test_rozhranie_audio_neplatny_mime(self):
        rozhranie = RozhraniePouzivatela()
        media = PublicMediaMetadata(
            identifikator_media="a-1",
            mime_typ="audio/flac",
            velkost=1024,
            referencia="media://a-1",
        )
        with self.assertRaises(ChybaRozhrania):
            rozhranie.prijmi_audio("Hlas", media)

    def test_rozhranie_obraz_neplatny_mime(self):
        rozhranie = RozhraniePouzivatela()
        media = PublicMediaMetadata(
            identifikator_media="img-1",
            mime_typ="image/tiff",
            velkost=512,
            referencia="media://img-1",
        )
        with self.assertRaises(ChybaRozhrania):
            rozhranie.prijmi_obraz("Obraz", media)

    def test_rozhranie_audio_po_ukonceni(self):
        rozhranie = RozhraniePouzivatela()
        rozhranie.ukonci_relaciu()
        media = PublicMediaMetadata(
            identifikator_media="a-1",
            mime_typ="audio/wav",
            velkost=1024,
            referencia="media://a-1",
        )
        with self.assertRaises(ChybaRozhrania):
            rozhranie.prijmi_audio("Hlas", media)


if __name__ == "__main__":
    unittest.main()
