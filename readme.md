# Audio Intelligence Pipeline

A complete pipeline for automatic audio analysis, profiling, and ranking.  
It performs:
- automatic download and conversion of songs  
- extraction of Spotify metadata and lyrics  
- acoustic analysis (RMS, ZCR, spectral, contrast features)  
- computation of RDS sound profile and burnout risk  

---

## Table of Contents

- [1. automatic download and conversion of songs](#1-download-wav-from-artist--song-title)  
- [2. extraction of Spotify metadata and lyrics](#2-extraction-of-further-info)  
- [3. acoustic analysis (RMS, ZCR, spectral, contrast features)  ](#4-audio-analysis)  
- [4. computation of RDS sound profile and burnout risk](#5-audio-ranking--profiling)  
- [Dependencies](#dependencies)  

---

## 1. Download WAV from Artist + Song Title

Downloads audio from YouTube using an Excel file with **Title** and **Artist** columns.  
Checks for **FFmpeg/FFprobe** installation and can install them automatically on Windows if needed.

``` py
python scrapers/download_wav.py --file "filename.xlsx" --sheet "sheet_name" --output "downloaded_wav"
``` 

For each row:
- builds a “Title + Artist” search query  
- downloads the best audio track using *yt-dlp*  
- converts the file to `.wav` using FFmpeg  
- saves it in the `downloads_wav/` folder  

At the end, it reports how many downloads succeeded and where the files are stored.

---

## 2. Extraction of further info

##### Spotify Features

Uses the **Spotify API** to retrieve full metadata for each track.

``` py
python scrapers/spotify_features.py --input "lista_brani.csv" --out "tracks.csv"
``` 

- Reads a Spotify ID, URL, or CSV file with `track` and `artist` columns  
- Retrieves an OAuth token from `.env` variables (`SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`)  
- If the ID is missing, searches for the song by title and artist  
- Collects album, duration, popularity, ISRC, and more  
- Exports all results to `tracks.csv`

---

##### Lyrics Scraper

Automatically extracts **song lyrics** from Google or external lyric websites.  
Supports:
- speed profiles (`safe`, `balanced`, `fast`)  
- headless browser modes (Chrome, Chromium, Edge, Firefox)  
- resume from checkpoint (`--start-from`, `--limit`)  

``` py
python scrapers/lyrics_scraper.py 
``` 

Input: Excel file with **Title** and **Artist** columns  
Output:
- `lyrics_output.csv` → lyrics and metadata (year, genre)  
- `lyrics_debug.csv` → technical log with source and duration per search  

---

## 3. Audio Analysis

Analyzes all `.wav` files in the `downloads_wav/` folder (stereo → mono) and splits them into short frames.

**Main parameters**
- `FRAME_LENGTH = 2048` samples  
- `HOP_LENGTH = 512` samples  
- `CENTER = True`

**Extracted features**
- **RMS & Dynamics** → energy and loudness stability  
- **Zero Crossing Rate (ZCR)** → tonal vs. noisy texture  
- **Spectral features** → brightness (`centroid`), spread (`bandwidth`), sharpness (`rolloff / centroid`)  
- **Spectral Contrast** → timbral richness and high/low balance (HLCR)

Output CSV files:
- `rms_summary_all.csv`  
- `zcr_summary_all.csv`  
- `spectral_summary_all.csv`  
- `spectral_contrast_summary_all.csv`

---

## 4. Audio Ranking & Profiling

Combines acoustic features and Spotify metadata to build an **RDS sound profile** and compute a **music ranking**.

**Main steps**
1. Clean and merge all CSVs on the `file` key  
2. Normalize and rename features to 0–1 scale (Energy, Brightness, Clarity, etc.)  
3. Join with Spotify data to add Popularity, Release Month, and Year  
4. Compute **RDS Fit Score** → similarity to the target RDS sound profile  
5. Compute a **balanced ranking** combining Fit Score and Popularity (`α = 0.7`)  
6. Compute **Burnout Index** → estimated listener fatigue  
7. Generate **Radar Charts** and **GIFs** comparing each song to the RDS target  

**Main outputs**
- `ranking_rds.csv` → ranking by sound compatibility  
- `ranking_rds_con_burnout.csv` → ranking with burnout risk  
- `top_rds_songs.xlsx` → top-ranked songs  
- `radar_rds_songs.gif`, `radar_rds_songs_burnout.gif` → animated visualizations  
---

## Dependencies

```bash
pandas numpy matplotlib scipy scikit-learn soundfile yt-dlp imageio openpyxl selenium python-dotenv
```
