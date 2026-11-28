import unittest

from pouzivatelske_rozhranie.chyby import ChybaRozhrania
from pouzivatelske_rozhranie.model_sprav import (
    MediaMetadata,
    TypVstupu,
    ZiadostPouzivatela,
)
from vnimanie.text.adapter import TextovyAdapter
from vnimanie.audio.adapter import AudioAdapter
from vnimanie.obraz.adapter import ObrazovyAdapter
from adaptery.rozpoznavanie_reci.adapter import (
    AdapterRozpoznávaniaReči,
    BackendRozpoznávaniaReči,
    StavAdaptera,
)
from adaptery.synteza_reci.adapter import (
    AdapterSyntezyReči,
    BackendSyntezyReči,
    StavSyntezy,
)


class TestTextovyAdapter(unittest.TestCase):

    def setUp(self):
        self.adapter = TextovyAdapter()

    def test_spracuj_text(self):
        ziadost = self.adapter.spracuj("relacia-1", "Ahoj ELA")
        self.assertIsInstance(ziadost, ZiadostPouzivatela)
        self.assertEqual(ziadost.typ_vstupu, "text")
        self.assertEqual(ziadost.obsah, "Ahoj ELA")
        self.assertIsNone(ziadost.media)

    def test_spracuj_prazdny_text(self):
        with self.assertRaises(ChybaRozhrania):
            self.adapter.spracuj("relacia-1", "   ")

    def test_spracuj_dlhy_text(self):
        with self.assertRaises(ChybaRozhrania):
            self.adapter.spracuj("relacia-1", "A" * 20001)


class TestAudioAdapter(unittest.TestCase):

    def setUp(self):
        self.adapter = AudioAdapter()

    def test_spracuj_audio(self):
        media = MediaMetadata(
            identifikator_media="audio-1",
            mime_typ="audio/wav",
            velkost=1024,
            referencia="media://audio-1",
        )
        ziadost = self.adapter.spracuj("relacia-1", "Hlas", media)
        self.assertEqual(ziadost.typ_vstupu, TypVstupu.AUDIO.value)
        self.assertEqual(ziadost.obsah, "Hlas")
        self.assertIsNotNone(ziadost.media)
        self.assertEqual(ziadost.media.identifikator_media, "audio-1")

    def test_spracuj_audio_bez_popisu(self):
        media = MediaMetadata(
            identifikator_media="audio-2",
            mime_typ="audio/mpeg",
            velkost=2048,
            referencia="media://audio-2",
        )
        ziadost = self.adapter.spracuj("relacia-1", "", media)
        self.assertEqual(ziadost.obsah, "")

    def test_spracuj_audio_neplatny_mime(self):
        media = MediaMetadata(
            identifikator_media="audio-3",
            mime_typ="audio/flac",
            velkost=1024,
            referencia="media://audio-3",
        )
        with self.assertRaises(ChybaRozhrania):
            self.adapter.spracuj("relacia-1", "Hlas", media)

    def test_spracuj_audio_prilis_velke(self):
        media = MediaMetadata(
            identifikator_media="audio-4",
            mime_typ="audio/wav",
            velkost=30 * 1024 * 1024,
            referencia="media://audio-4",
        )
        with self.assertRaises(ChybaRozhrania):
            self.adapter.spracuj("relacia-1", "Hlas", media)


class TestObrazovyAdapter(unittest.TestCase):

    def setUp(self):
        self.adapter = ObrazovyAdapter()

    def test_spracuj_obraz(self):
        media = MediaMetadata(
            identifikator_media="img-1",
            mime_typ="image/png",
            velkost=512,
            referencia="media://img-1",
        )
        ziadost = self.adapter.spracuj("relacia-1", "Obraz", media)
        self.assertEqual(ziadost.typ_vstupu, TypVstupu.IMAGE.value)
        self.assertEqual(ziadost.obsah, "Obraz")
        self.assertIsNotNone(ziadost.media)
        self.assertEqual(ziadost.media.identifikator_media, "img-1")

    def test_spracuj_obraz_neplatny_mime(self):
        media = MediaMetadata(
            identifikator_media="img-2",
            mime_typ="image/tiff",
            velkost=512,
            referencia="media://img-2",
        )
        with self.assertRaises(ChybaRozhrania):
            self.adapter.spracuj("relacia-1", "Obraz", media)

    def test_spracuj_obraz_prilis_velky(self):
        media = MediaMetadata(
            identifikator_media="img-3",
            mime_typ="image/png",
            velkost=15 * 1024 * 1024,
            referencia="media://img-3",
        )
        with self.assertRaises(ChybaRozhrania):
            self.adapter.spracuj("relacia-1", "Obraz", media)


class TestAdapterRozpoznávaniaReči(unittest.TestCase):

    def setUp(self):
        self.adapter = AdapterRozpoznávaniaReči()

    def test_pociatocny_stav(self):
        self.assertEqual(self.adapter.stav, StavAdaptera.PRIPRAVENY)
        self.assertFalse(self.adapter.je_pripojeny)

    def test_rozpoznaj_bez_backendu(self):
        media = MediaMetadata(
            identifikator_media="audio-1",
            mime_typ="audio/wav",
            velkost=1024,
            referencia="media://audio-1",
        )
        with self.assertRaises(RuntimeError):
            self.adapter.rozpoznaj(media)

    def test_pripojenie_neplatneho_backendu(self):
        with self.assertRaises(TypeError):
            self.adapter.pripoj_backend("nie-backend")

    def test_pripojenie_a_odpojenie_backendu(self):
        backend = MockBackendSTT()
        self.adapter.pripoj_backend(backend)
        self.assertEqual(self.adapter.stav, StavAdaptera.PRIPOJENY)
        self.assertTrue(self.adapter.je_pripojeny)

        self.adapter.odpoj_backend()
        self.assertEqual(self.adapter.stav, StavAdaptera.PRIPRAVENY)
        self.assertFalse(self.adapter.je_pripojeny)

    def test_rozpoznaj_s_backendom(self):
        backend = MockBackendSTT()
        self.adapter.pripoj_backend(backend)
        media = MediaMetadata(
            identifikator_media="audio-1",
            mime_typ="audio/wav",
            velkost=1024,
            referencia="media://audio-1",
        )
        text = self.adapter.rozpoznaj(media)
        self.assertEqual(text, "rozpoznaný text")

    def test_rozpoznaj_nedostupny_backend(self):
        backend = MockBackendSTT(dostupny=False)
        self.adapter.pripoj_backend(backend)
        media = MediaMetadata(
            identifikator_media="audio-1",
            mime_typ="audio/wav",
            velkost=1024,
            referencia="media://audio-1",
        )
        with self.assertRaises(RuntimeError):
            self.adapter.rozpoznaj(media)


class TestAdapterSyntezyReči(unittest.TestCase):

    def setUp(self):
        self.adapter = AdapterSyntezyReči()

    def test_pociatocny_stav(self):
        self.assertEqual(self.adapter.stav, StavSyntezy.PRIPRAVENY)
        self.assertFalse(self.adapter.je_pripojeny)

    def test_syntetizuj_bez_backendu(self):
        with self.assertRaises(RuntimeError):
            self.adapter.syntetizuj("text")

    def test_pripojenie_neplatneho_backendu(self):
        with self.assertRaises(TypeError):
            self.adapter.pripoj_backend("nie-backend")

    def test_pripojenie_a_odpojenie_backendu(self):
        backend = MockBackendTTS()
        self.adapter.pripoj_backend(backend)
        self.assertEqual(self.adapter.stav, StavSyntezy.PRIPOJENY)
        self.assertTrue(self.adapter.je_pripojeny)

        self.adapter.odpoj_backend()
        self.assertEqual(self.adapter.stav, StavSyntezy.PRIPRAVENY)
        self.assertFalse(self.adapter.je_pripojeny)

    def test_syntetizuj_s_backendom(self):
        backend = MockBackendTTS()
        self.adapter.pripoj_backend(backend)
        media = self.adapter.syntetizuj("Ahoj")
        self.assertIsInstance(media, MediaMetadata)
        self.assertEqual(media.identifikator_media, "tts-1")
        self.assertEqual(media.mime_typ, "audio/wav")

    def test_syntetizuj_nedostupny_backend(self):
        backend = MockBackendTTS(dostupny=False)
        self.adapter.pripoj_backend(backend)
        with self.assertRaises(RuntimeError):
            self.adapter.syntetizuj("Ahoj")


class MockBackendSTT(BackendRozpoznávaniaReči):
    def __init__(self, dostupny: bool = True):
        self._dostupny = dostupny

    def je_dostupny(self) -> bool:
        return self._dostupny

    def rozpoznaj(self, media: MediaMetadata) -> str:
        return "rozpoznaný text"


class MockBackendTTS(BackendSyntezyReči):
    def __init__(self, dostupny: bool = True):
        self._dostupny = dostupny

    def je_dostupny(self) -> bool:
        return self._dostupny

    def syntetizuj(self, text: str) -> MediaMetadata:
        return MediaMetadata(
            identifikator_media="tts-1",
            mime_typ="audio/wav",
            velkost=len(text) * 1000,
            referencia="media://tts-1",
        )


if __name__ == "__main__":
    unittest.main()
