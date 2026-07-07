"""Platform-aware help messages shown when Ollama or the model is missing."""

import sys

if sys.platform == "darwin":
    _INSTALL = (
        "1. Install it (once):    brew install ollama\n"
        "   (or download it from https://ollama.com/download)\n"
        "2. Start it:             ollama serve\n"
        "   (or `brew services start ollama` to keep it always on)\n"
    )
elif sys.platform == "win32":
    _INSTALL = (
        "1. Install it (once) from https://ollama.com/download\n"
        "   (or in PowerShell:  winget install Ollama.Ollama)\n"
        "2. Start it: open the Ollama app from the Start menu\n"
        "   (after installing, it usually starts automatically)\n"
    )
else:
    _INSTALL = (
        "1. Install it (once):  curl -fsSL https://ollama.com/install.sh | sh\n"
        "2. Start it:           ollama serve\n"
    )

OLLAMA_HELP = (
    "Could not reach Ollama, the local AI engine.\n\n"
    + _INSTALL
    + "\nThen try again."
)

STARTUP_HELP = (
    "SciTalk Lab needs a local Ollama server for the conversation partner.\n\n"
    + _INSTALL
    + "3. Get the model (once):  ollama pull llama3.2\n\n"
    "You can use the app anyway: Vocabulary and Progress work offline, and "
    "Practice will retry the connection when you start a session."
)


def model_help(model: str) -> str:
    return (
        f'The model "{model}" is not installed in Ollama.\n\n'
        "Open a terminal"
        + (" (PowerShell)" if sys.platform == "win32" else "")
        + f" and run:\n\n    ollama pull {model}\n\n"
        "then try again. You can pick another installed model in Settings."
    )
