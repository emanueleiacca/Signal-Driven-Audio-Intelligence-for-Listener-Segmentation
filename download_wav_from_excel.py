import os
import sys
import argparse
import subprocess
import tempfile
import zipfile
import requests
import pandas as pd
import yt_dlp

# =========================
# Funzioni utili
# =========================

def check_ffmpeg() -> bool:
    """Verifica se FFmpeg e FFprobe sono disponibili in PATH."""
    try:
        subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
        subprocess.run(['ffprobe', '-version'], capture_output=True, check=True)
        print("✅ FFmpeg e FFprobe trovati")
        return True
    except Exception:
        print("❌ FFmpeg o FFprobe non trovati")
        return False


def install_ffmpeg_windows() -> str | None:
    """Installa FFmpeg su Windows (solo se richiesto)."""
    try:
        print("📦 Installazione FFmpeg (Windows) in corso...")
        url = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
        temp_dir = tempfile.gettempdir()
        zip_path = os.path.join(temp_dir, "ffmpeg.zip")
        extract_path = os.path.join(temp_dir, "ffmpeg")

        print("⬇️ Scaricando FFmpeg...")
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        with open(zip_path, "wb") as f:
            f.write(r.content)

        print("📁 Estraendo FFmpeg...")
        with zipfile.ZipFile(zip_path, "r") as z:
            z.extractall(extract_path)

        for root, _, files in os.walk(extract_path):
            if "ffmpeg.exe" in files and "ffprobe.exe" in files:
                os.environ["PATH"] = root + os.pathsep + os.environ["PATH"]
                print(f"✅ FFmpeg installato e aggiunto a PATH: {root}")
                return root
        print("❌ Non trovato ffmpeg.exe dopo l'estrazione.")
        return None
    except Exception as e:
        print(f"❌ Errore installazione FFmpeg: {e}")
        return None


def get_ffmpeg_path() -> str | None:
    """Ritorna un percorso FFmpeg valido se esiste."""
    paths = [
        '/usr/bin', '/usr/local/bin',
        'C:\\ffmpeg\\bin',
        'C:\\Program Files\\ffmpeg\\bin'
    ]
    for p in paths:
        if os.path.exists(os.path.join(p, 'ffmpeg.exe' if os.name == 'nt' else 'ffmpeg')):
            return p
    return None


def sanitize_filename(name: str) -> str:
    """Rimuove caratteri non validi nei nomi file."""
    for ch in '<>:"/\\|?*':
        name = name.replace(ch, "_")
    return name.strip()[:100]

# =========================
# Download WAV
# =========================

def search_and_download_wav(song_title: str, artist: str, output_dir: str, ffmpeg_path: str | None):
    """Cerca su YouTube e scarica la canzone in formato WAV."""
    query = f"{song_title} {artist}"
    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': os.path.join(output_dir, f"{sanitize_filename(song_title)} - {sanitize_filename(artist)}.%(ext)s"),
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'wav',
            'preferredquality': '192',
        }],
        'default_search': 'ytsearch1:',
        'quiet': False,
        'no_warnings': False,
    }
    if ffmpeg_path:
        ydl_opts['ffmpeg_location'] = ffmpeg_path

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"ytsearch1:{query}", download=False)
            if 'entries' in info and info['entries']:
                print(f"🎬 {info['entries'][0].get('title', 'N/A')}")
            ydl.download([f"ytsearch1:{query}"])
        print(f"✅ Scaricato: {song_title} - {artist}")
        return True
    except Exception as e:
        print(f"❌ Errore con {song_title} - {artist}: {e}")
        return False


def download_from_excel(file_path: str, sheet_name: str, output_dir: str, install_both: bool = False):
    """Scarica tutti i brani in WAV leggendo un Excel."""
    # FFmpeg check
    if not check_ffmpeg():
        if install_both and sys.platform == "win32":
            print("⚙️ Tentativo di installazione automatica di FFmpeg...")
            install_ffmpeg_windows()
        else:
            print("❌ FFmpeg non trovato. Installa FFmpeg e riprova.")
            sys.exit(1)

    ffmpeg_path = get_ffmpeg_path()
    os.makedirs(output_dir, exist_ok=True)

    # Carica Excel
    try:
        df = pd.read_excel(file_path, sheet_name=sheet_name)
    except Exception as e:
        print(f"❌ Errore apertura Excel: {e}")
        sys.exit(1)

    if not {"Titolo", "Artista"}.issubset(df.columns):
        print("❌ L'Excel deve avere colonne 'Titolo' e 'Artista'")
        sys.exit(1)

    print(f"🎵 Trovate {len(df)} canzoni in '{sheet_name}'")

    success = 0
    for i, row in df.iterrows():
        titolo, artista = str(row['Titolo']).strip(), str(row['Artista']).strip()
        if not titolo or not artista:
            continue
        print("\n" + "="*60)
        print(f"📥 {i+1}/{len(df)}: {titolo} - {artista}")
        print("="*60)
        if search_and_download_wav(titolo, artista, output_dir, ffmpeg_path):
            success += 1

    print("\n🎉 DOWNLOAD COMPLETATI 🎉")
    print(f"✅ Successi: {success}/{len(df)}")
    print(f"📂 File salvati in: {os.path.abspath(output_dir)}")

# =========================
# MAIN
# =========================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scarica brani da Excel in formato WAV (YouTube).")
    parser.add_argument("--file", default="Lista Brani ELIS.xlsx", help="Percorso del file Excel.")
    parser.add_argument("--sheet", default="LISTA BRANI", help="Nome del foglio Excel.")
    parser.add_argument("--output", default="downloads_wav", help="Cartella di output.")
    parser.add_argument("--install-both", type=bool, default=False, help="Installa FFmpeg e FFprobe (solo Windows).")
    args = parser.parse_args()

    download_from_excel(
        file_path=args.file,
        sheet_name=args.sheet,
        output_dir=args.output,
        install_both=args.install_both
    )
