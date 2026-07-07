# 🧪 SciTalk Lab

**Practica inglés científico hablado con una IA que corre 100% en tu computadora.**

App de escritorio (macOS y Windows) para estudiantes y profesionales STEM
hispanohablantes: simula situaciones académicas reales en inglés, te escucha por el
micrófono, te responde en personaje y al final te evalúa con una rúbrica. Todo es
local y gratuito: sin cuentas, sin APIs de pago, y una vez instalada funciona
**sin internet**.

## ✨ Qué hace

| | |
|---|---|
| 🖼️ **Defend Your Poster** | Un profesor escéptico interroga tu póster: metodología, limitaciones, novedad |
| ☕ **Conference Coffee Break** | Networking académico casual: small talk, tu investigación en 30 segundos |
| 🎤 **Hostile Q&A** | Acabas de dar una charla y te toca la pregunta agresiva del público |
| 🎓 **Grad School Interview** | Entrevista formal para posgrado o beca |

- Eliges tu disciplina (física, ingeniería, biología, química, computación) y el
  personaje adapta sus preguntas y su dificultad a cómo respondes. Habla **solo en
  inglés**, aunque le hables en español.
- **Hablas por el micrófono** (botón push-to-talk): Whisper transcribe localmente y
  ves tu transcripción en el chat. Sin micrófono, funciona en modo texto.
- Al terminar recibes **feedback con rúbrica**: vocabulario técnico, claridad y
  registro académico (1–10), muletillas detectadas y términos que usaste mal o
  evitaste.
- Esos términos se convierten en **flashcards con repetición espaciada (SM-2)**, y
  los que tengas pendientes se inyectan en secreto en tu próxima conversación para
  que el personaje te los provoque.
- La pestaña **Progress** muestra tu historial, la evolución de tus puntajes y tu
  racha de días.

## 🧠 Cómo funciona (todo local)

| Componente | Tecnología |
|---|---|
| Conversación y feedback | [Ollama](https://ollama.com) + `llama3.2` (~2 GB) |
| Voz → texto | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) modelo `small` (~460 MB, se descarga solo al primer uso) |
| Interfaz | Python + PyQt6, tema oscuro |
| Tus datos | SQLite (`scitalk.db`, solo en tu equipo) |

## 📦 Instalación

> **Requisitos**: ~4 GB de disco y 8 GB de RAM recomendados.
> macOS (Apple Silicon o Intel) o Windows 10/11.

### 1. Descarga el proyecto

Con git:

```bash
git clone https://github.com/TU_USUARIO/scitalk-lab.git
cd scitalk-lab
```

…o sin git: botón verde **Code → Download ZIP** en esta página, descomprime y abre
la carpeta.

### 2. Ejecuta el instalador de tu sistema (una sola vez)

**macOS** — abre Terminal en la carpeta del proyecto:

```bash
bash scripts/setup-mac.sh
```

El script instala Ollama (vía [Homebrew](https://brew.sh)), descarga el modelo
`llama3.2`, y prepara el entorno de Python con todas las dependencias.

**Windows** — doble clic en:

```
scripts\setup-windows.bat
```

El script instala Ollama (vía `winget`), descarga `llama3.2` y prepara Python.
Si no tienes Python, instálalo antes desde
[python.org](https://www.python.org/downloads/) (versión 3.10–3.13) marcando la
casilla **"Add python.exe to PATH"**.

### 3. Abre la app

- **macOS**: `bash scripts/run-mac.sh`
- **Windows**: doble clic en `scripts\run-windows.bat`

La app intenta arrancar Ollama automáticamente si está instalado; si algo falta,
te lo dice con instrucciones exactas en pantalla.

### Instalación manual (si prefieres no usar los scripts)

```bash
# 1. Ollama:  https://ollama.com/download   (o: brew install ollama / winget install Ollama.Ollama)
ollama pull llama3.2

# 2. Python 3.10–3.13, desde la carpeta del proyecto:
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Ejecutar
python main.py
```

## 🎙 Primer uso

1. La **primera vez** que uses el micrófono, la app descarga el modelo de voz
   (~460 MB) — verás el estado en pantalla. Después, todo funciona offline.
2. Tu sistema pedirá **permiso de micrófono** la primera vez que mantengas pulsado
   *Hold to talk* (en macOS: Ajustes del Sistema → Privacidad y seguridad →
   Micrófono).
3. Mantén pulsado **🎙 Hold to talk** mientras hablas, suéltalo para enviar. También
   puedes escribir. Cuando quieras tu evaluación: **End Session ➜ Feedback**.

## ⚙️ Configuración

En **Settings** puedes cambiar el modelo LLM (cualquiera de `ollama list`), la URL
de Ollama y el tamaño del modelo Whisper (`tiny`/`base`/`small`/`medium`).

- **¿Máquina justa de recursos?** `ollama pull llama3.2:1b` + Whisper `base`.
- **¿Quieres feedback más fino?** `ollama pull llama3.1:8b` (necesita ~8 GB de RAM).

## 🛠 Solución de problemas

| Problema | Solución |
|---|---|
| "Ollama is not running" | macOS: `ollama serve` en una terminal · Windows: abre la app Ollama del menú Inicio |
| "Model not installed" | `ollama pull llama3.2` |
| El micrófono no funciona | Da permiso de micrófono al sistema; mientras tanto la app funciona en modo texto |
| Respuestas lentas | Usa un modelo más pequeño (`llama3.2:1b`) en Settings |
| Feedback sin puntajes | El LLM devolvió JSON inválido dos veces; la app muestra el texto crudo y guarda tu transcripción igualmente |
| `pip install` falla | Verifica tu versión: `python3 --version` debe ser 3.10–3.13 |

## 📁 Estructura del proyecto

```
main.py                     # punto de entrada
core/
  llm_client.py             # cliente Ollama + rúbrica con parseo defensivo de JSON
  scenarios.py              # disciplinas, escenarios y system prompts
  transcriber.py            # captura de micrófono + faster-whisper
  spaced_repetition.py      # algoritmo SM-2 simplificado
  ollama_boot.py            # auto-arranque del servidor de Ollama
db/database.py              # SQLite: sesiones, vocabulario, ajustes
ui/                         # PyQt6: ventana, práctica, flashcards, progreso, tema
scripts/                    # instaladores y lanzadores para macOS y Windows
```

## 🔒 Privacidad

Nada sale de tu computadora: el LLM, la transcripción de voz y la base de datos son
locales. No hay telemetría ni cuentas.

## 📄 Licencia

[MIT](LICENSE)
