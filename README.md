# OWO TIK for PC

**Save videos and songs from a link, and see what a download will cost *before* it uses your data.** *Grab it, keep it.*

The computer side of [OWO TIK for Android](https://github.com/StarScientist7/owo-tik). Part of the **OWO** family, alongside [OWO Planner](https://github.com/StarScientist7/owo-planner), [OWO Volt](https://github.com/StarScientist7/owo-volt), [OWO Buzz](https://github.com/StarScientist7/owo-buzz), [OWO Sentinel](https://github.com/StarScientist7/owo-sentinel), [OWO CONNECT](https://github.com/StarScientist7/owo-connect) and [OWO DROP for PC](https://github.com/StarScientist7/owo-drop-pc).

<p align="center"><img src="docs/screens/home.png" width="48%"> &nbsp; <img src="docs/screens/listen.png" width="48%"></p>

## What it does

- **Paste a link, pick what you want:** the video (MP4), the song (MP3 with its cover) or the picture.
- **Or just type a song.** Search by name, no link needed.
- **Listen or watch first.** Click ▶ on a result to preview it before you download. On a phone hotspot, TIK asks first.
- **Keep just the good part.** Click ✂ in the preview and save only the bit you want, as video or sound.
- **Video, sound or picture:** switch right in the preview.
- **OWO dances to the song** in the preview: somersaults for a lively one, a slow sway for a sad one.
- **See the size first.** Too big? Pick a lower quality and see the new size.
- **Wait for free Wi-Fi.** On a hotspot, queue it and TIK saves it later by itself.
- **Open in TIK.** Some sites only show a video to a browser. TIK opens the page in its own window, and you save it from there.
- **"Already on your shelf"** warning, so you never download the same thing twice.
- **Your shelf** keeps everything you've saved one click away, newest first or A to Z.
- **Share in one paste.** Click the little plane on any save, pick what to send, then press Ctrl + V in any chat.
- **Made for your Status.** Turn a save into a clip of up to 40 seconds: a song becomes a spinning record, a video keeps its own picture, and OWO dances along.
- **Easy to pass on:** a QR code to scan, or your invite link.
- **Cards worth showing off:** your year in TIK, and how much mobile data the Wi-Fi queue saved you.
- **A floating record** (off until you switch it on) that saves the link you just copied, from any window, in the quality you pick.
- **Meet OWO.** A little DJ who lives in the window. Pick him up and drop him anywhere.

Videos land in `Videos/OWO TIK`, songs in `Music/OWO TIK` and pictures in `Pictures/OWO TIK`. Saved videos up to 5 minutes carry OWO's little mark in the corner for the first and last 3 seconds; you can switch it off once 5 friends have joined with your invite code.

## Install

**Windows 10 / 11:** download **[owo-tik-pc-setup.exe](https://github.com/StarScientist7/owo-tik-pc/releases/latest/download/owo-tik-pc-setup.exe)** and open it. If Windows says it doesn't know the app yet, click **More info → Run anyway**.

**Linux** (Ubuntu, Mint, Debian and friends): download **[owo-tik-pc.deb](https://github.com/StarScientist7/owo-tik-pc/releases/latest/download/owo-tik-pc.deb)**, then double-click it, or run:

```
sudo apt install ./owo-tik-pc.deb
```

The first time you open it, TIK fetches its downloader, so give it a moment. Updates arrive inside the app.

## Use it responsibly

OWO TIK is for content you have the right to download: your own uploads, Creative Commons, public domain, or where the platform and creator allow it. Respect copyright and each site's terms of service.

## Privacy

Your downloads, history and settings stay on your computer. No account, no ads, no location tracking.

So the developer can see how many computers use OWO TIK for PC, the app sends a few **anonymous** numbers to the OWO stats server (Google Firebase):

- a random ID made on first launch (not linked to your name, email or computer)
- once a day: the app version, your country (guessed from the computer's settings), the system name (for example "Linux Mint 22"), how many times you opened the app, how many files you saved, how long the window was in front, and how it was installed
- while the window is in front: a tiny "I'm here" ping every 3 seconds, so the live count stays accurate (nothing when it's in the background or closed)
- if the app crashes: a short note about what broke in OWO's code, with links, emails, numbers and file paths blanked out first
- when you use **Add a site**: just the website's name (for example `example.com`), once per computer. Never the link or the video
- friend invites, if you use them: your invite code and a one-way scrambled computer tag, so each computer counts once
- messages you choose to write to STAR in the app

When you share a file, a card or the link, TIK copies it and offers a short text with the download page's address and your invite code. You paste it yourself, wherever you like: TIK never sends anything to anyone by itself, and never looks at your contacts.

Links, file names and searches are never sent to the OWO stats server. You can switch the counts off any time in the app's **i** menu. The app also checks GitHub for updates to itself and to its downloader.

## Build

Linux: `./build-deb.sh` (needs `pywebview` installed with pip). Windows: the steps are in [.github/workflows/windows.yml](.github/workflows/windows.yml).

## Credits

- Downloading: [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense), fetched on first use. Joining and converting: [FFmpeg](https://ffmpeg.org) (the Windows installer includes the [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) GPL build).
- Window: [pywebview](https://github.com/r0x0r/pywebview) (BSD), with [bottle](https://bottlepy.org) (MIT) and proxy_tools.
- Fonts: [Space Grotesk](https://github.com/floriankarsten/space-grotesk) and [Caveat](https://github.com/googlefonts/caveat) (SIL Open Font Licence 1.1).

## Licence

**GNU GPL v3.0**. See [LICENSE](LICENSE).
