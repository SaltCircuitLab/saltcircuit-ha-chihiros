DOMAIN = "chihiros"
DEFAULT_NAME = "Aquarium_Chihiros_Dosierpumpe"
CONF_CHANNELS = "channels"
CONF_MODEL = "model"

# Anfang des Bluetooth-Namens -> (Kanäle, Modellname)
MODELS: dict[str, tuple[int, str]] = {
    "DYDOSE": (4, "Dosierpumpe (DYDOSE)"),
    "DYTDOS": (2, "Dosierpumpe Mate (DYTDOS)"),
}
DEFAULT_CHANNELS = 4


def model_for(name: str | None) -> tuple[int, str] | None:
    """Kanäle und Modellname zu einem Bluetooth-Namen, None wenn das keine unterstützte Pumpe ist."""
    for prefix, model in MODELS.items():
        if (name or "").startswith(prefix):
            return model
    return None
