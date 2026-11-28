class ChybaRozhrania(ValueError):
    """Zakladna chyba pouzivatelskeho rozhrania."""


class NeplatnyVstup(ChybaRozhrania):
    """Vstup nesplna pravidla rozhrania."""


class NeplatnaOdpoved(ChybaRozhrania):
    """Prijata odpoved nema platny format."""


class NesuladIdentifikatorov(NeplatnaOdpoved):
    """Odpoved nepatri k aktualnej poziadavke."""


class NepodporovanaVerziaProtokolu(NeplatnaOdpoved):
    """Komunikacne strany pouzivaju rozdielnu verziu protokolu."""


class RelaciaUkoncena(ChybaRozhrania):
    """Pouzivatelska relacia uz bola ukoncena."""


class KomunikaciaNedostupna(ChybaRozhrania):
    """Komunikacny adapter este nie je pripojeny."""
