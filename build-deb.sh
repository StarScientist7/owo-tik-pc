#!/usr/bin/env bash
# Builds dist/owo-tik-pc_<ver>_all.deb: the app + a private copy of pywebview (pure Python), using the system's GTK WebKit.
set -euo pipefail
cd "$(dirname "$0")"
VER=$(python3 -c 'import sys; sys.path.insert(0,"owotik"); import core; print(core.VERSION)')
SP=${SP:-$HOME/.local/lib/python3.12/site-packages}
R=build/deb; rm -rf build; mkdir -p "$R/DEBIAN" "$R/usr/bin" "$R/usr/share/owo-tik-pc/vendor" "$R/usr/share/applications" "$R/usr/share/icons/hicolor/scalable/apps" "$R/usr/share/icons/hicolor/256x256/apps" "$R/usr/share/doc/owo-tik-pc" dist
rsync -a --exclude __pycache__ owotik/ "$R/usr/share/owo-tik-pc/owotik/"
rsync -a --exclude __pycache__ --exclude '/webview/lib/' --exclude 'platforms/android' --exclude 'platforms/cocoa.py' --exclude 'platforms/winforms.py' --exclude 'platforms/edgechromium.py' --exclude 'platforms/mshtml.py' --exclude 'platforms/win32.py' --exclude 'platforms/cef.py' "$SP/webview" "$R/usr/share/owo-tik-pc/vendor/"
cp -a "$SP/bottle.py" "$SP/typing_extensions.py" "$R/usr/share/owo-tik-pc/vendor/"; rsync -a --exclude __pycache__ "$SP/proxy_tools" "$R/usr/share/owo-tik-pc/vendor/"
{ echo "OWO TIK for PC bundles these libraries:"; for d in pywebview bottle proxy_tools typing_extensions; do m=$(ls -d "$SP"/$d-*.dist-info); echo; echo "== $d"; grep -E '^(Name|Version|License|Home-page|Project-URL)' "$m/METADATA" | head -6; done; echo; echo "== pywebview license"; cat "$SP"/pywebview-*.dist-info/licenses/* 2>/dev/null; echo; echo "== Space Grotesk + Caveat fonts"; cat owotik/ui/OFL.txt; } > "$R/usr/share/doc/owo-tik-pc/copyright"
cat > "$R/usr/bin/owo-tik-pc" <<'SH'
#!/bin/sh
PYTHONPATH=/usr/share/owo-tik-pc/vendor${PYTHONPATH:+:$PYTHONPATH} exec python3 /usr/share/owo-tik-pc/owotik/app.py "$@"
SH
chmod 755 "$R/usr/bin/owo-tik-pc"
cp owotik/ui/icon.svg "$R/usr/share/icons/hicolor/scalable/apps/owo-tik-pc.svg"; cp owotik/ui/icon.png "$R/usr/share/icons/hicolor/256x256/apps/owo-tik-pc.png"
cat > "$R/usr/share/applications/owo-tik-pc.desktop" <<'D'
[Desktop Entry]
Type=Application
Name=OWO TIK
GenericName=Video and music saver
Comment=Paste a link, save the video or the song. YouTube, TikTok, Instagram and more.
Exec=owo-tik-pc
Icon=owo-tik-pc
Terminal=false
Categories=AudioVideo;Network;Utility;
Keywords=download;video;music;mp3;mp4;youtube;tiktok;instagram;save;
StartupWMClass=owo-tik-pc
D
cat > "$R/DEBIAN/control" <<C
Package: owo-tik-pc
Version: $VER
Architecture: all
Maintainer: StarScientist7 <https://github.com/StarScientist7>
Section: video
Priority: optional
Depends: python3 (>= 3.8), python3-gi, python3-gi-cairo, gir1.2-gtk-3.0, gir1.2-webkit2-4.1 | gir1.2-webkit2-4.0, python3-pil, ffmpeg
Recommends: xdg-user-dirs
Homepage: https://starscientist7.github.io/owo/#tik
Description: OWO TIK for PC: save videos and songs from a link
 Paste a link from YouTube, TikTok, Instagram, Facebook, X and many more sites.
 Save the video as MP4 or the sound as MP3 with its cover. Saves land in
 Videos/OWO TIK and Music/OWO TIK. Free, no ads, no account.
C
cat > "$R/DEBIAN/postinst" <<'P'
#!/bin/sh
set -e
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -f /usr/share/icons/hicolor || true
exit 0
P
cat > "$R/DEBIAN/postrm" <<'P'
#!/bin/sh
exit 0
P
chmod 755 "$R/DEBIAN/postinst" "$R/DEBIAN/postrm"
find "$R/usr/share" -type d -exec chmod 755 {} +; find "$R/usr/share" -type f -exec chmod 644 {} +
dpkg-deb --root-owner-group -Zxz --build "$R" "dist/owo-tik-pc_${VER}_all.deb" >/dev/null
cp "dist/owo-tik-pc_${VER}_all.deb" dist/owo-tik-pc.deb
ls -la dist/
