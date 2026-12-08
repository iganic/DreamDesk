<p align="center">
  <img src="docs/icon.png" width="72" alt="DreamDesk icon">
</p>

<h1 align="center">DreamDesk</h1>

<p align="center">
  <b>The wallpaper of your dreams, from one sentence.</b><br>
  Describe it by text or voice. DreamDesk draws it for your screen and sets it on your Windows desktop.
</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇ Download for Windows</b></a> ·
  <a href="README.ru.md">Русский</a> ·
  <a href="README.uk.md">Українська</a>
</p>

<p align="center">
  <img src="docs/screenshots/en_create.png" width="820" alt="DreamDesk main screen">
</p>

## What it does

- **Wallpaper from a description.** Type or dictate what you want and pick a style (3D, Space, Nature, Esoteric, Fantasy, Minimalism). The picture is sized for your screen and set on the desktop automatically.
- **Many AI models to choose from.** FLUX, Google Nano Banana, xAI Grok Imagine, Imagen, plus the whole [Runware](https://runware.ai) catalog, which you can browse page by page inside the app.
- **Draw on your own computer, for free and offline.** Connect [ComfyUI](https://github.com/Comfy-Org/ComfyUI) and your graphics card does the drawing. No internet and no cost per picture.
- **Your own photos.** Add photos as references, make a **vision board** with yourself in the center, or edit any wallpaper with words.
- **Zoom out.** Shrink a picture into the center and let a dedicated AI paint the missing edges. The center stays pixel-for-pixel the same.
- **Carousel.** Wallpapers change by themselves every N hours, days or weeks, from your gallery or newly created on a theme. Without internet it takes them from the gallery.
- **Frame behind desktop icons.** A translucent frosted band along the screen edges makes icon labels easy to read. DreamDesk reads where your icons actually are and can fit the frame to them automatically.
- **Compare models.** One prompt, several AI models side by side, with the real price and time under each picture.
- **Voice input** that works offline (Whisper on your computer) or through ElevenLabs.
- **Russian, Ukrainian and English** interface, chosen automatically from your Windows language.

| Gallery | Frame behind icons | Compare models |
|---|---|---|
| ![Gallery](docs/screenshots/en_gallery.png) | ![Frame](docs/screenshots/en_frame.png) | ![Compare](docs/screenshots/en_compare.png) |

## Install

1. Open **[Releases](../../releases/latest)** and download `DreamDesk_Setup_X.X.exe`.
2. Run it. DreamDesk installs like a normal program, with a Start menu entry and a desktop shortcut, and can be uninstalled from Windows Settings.
3. If Windows SmartScreen says "Windows protected your PC", click **More info**, then **Run anyway**. This appears because the app is free and has no paid code-signing certificate.

On first launch, a short welcome screen helps you add a Runware key.

## What you need

You need one of these two options, or both:

**☁ Cloud: a [Runware](https://runware.ai) key.** Sign up, top up your balance ($5 lasts a long time), create a key under **API Keys** and paste it into DreamDesk. A picture usually costs 0.4–5 cents, depending on the model.

**🖥 Local: [ComfyUI](https://github.com/Comfy-Org/ComfyUI)** on your computer. It's free and works offline.
1. Download the Windows portable build from the [ComfyUI releases](https://github.com/Comfy-Org/ComfyUI/releases/latest). For older NVIDIA cards (GTX 10xx), take the `…nvidia_cu126.7z` build.
2. Put a model (`.safetensors`) into `ComfyUI\models\checkpoints`. A light one to start with is [DreamShaper 8 LCM](https://huggingface.co/Lykon/DreamShaper/resolve/main/DreamShaper8_LCM.safetensors) (2 GB, draws in 6 steps).
3. Start ComfyUI (`run_nvidia_gpu.bat`), then in DreamDesk go to **Settings → Connect ComfyUI**. Its models appear in the AI model list marked 🖥.

Optional:
- A **Claude** key: DreamDesk translates and expands short prompts before sending them to FLUX.
- An **ElevenLabs** key: an alternative to offline voice recognition.

## Money and privacy

- **Spending limit.** The default is $3 per month, and you can change it. The button shows the expected price before you create anything, and expensive models ask for confirmation first. The carousel never spends money without asking: if a model is expensive or the limit is reached, it uses the gallery instead.
- **Keys are stored in Windows Credential Manager**, not in a plain file. They stay on your computer.
- Your wallpapers and settings live in `%LOCALAPPDATA%\DreamDesk`. Photos you attach as references are uploaded to Runware so the AI can see them.
- The troubleshooting log is **off by default**.

## Build from source

```
pip install -r requirements.txt
python dreamdesk.py
```

`build.bat` builds `dist\DreamDesk\DreamDesk.exe`. `installer.iss` builds the installer with [Inno Setup](https://jrsoftware.org/isinfo.php). Pushing a `v*` tag makes GitHub Actions build the installer and publish it to Releases automatically.

Python 3.12 · PySide6 · Runware API · ComfyUI API · faster-whisper

## License

[MIT](LICENSE). Free to use, change and share.

Made by **Iganic** (Kryvyi Rih, Ukraine) with the help of Claude.
