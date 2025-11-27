"""
Scrape testi canzoni da lista Excel (colonne 'Titolo', 'Artista') con Selenium.
- Auto-ripartenza da checkpoint (--start-from)
- Parametri da terminale (file, output, velocità, headless)
- Salva CSV principale + CSV di debug
"""

import re
import os
import time
import random
import urllib.parse
from pathlib import Path
import argparse
import pandas as pd
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

# -------------------- CONFIG PROFILI VELOCITÀ --------------------
PROFILES = {
    "fast":     {"PAUSA_MIN": 3,  "PAUSA_MAX": 6,  "MAX_RETRY": 1, "TIMEOUT": 12, "SERP_RESULTS": 5},
    "balanced": {"PAUSA_MIN": 6,  "PAUSA_MAX": 11, "MAX_RETRY": 2, "TIMEOUT": 18, "SERP_RESULTS": 10},
    "safe":     {"PAUSA_MIN": 10, "PAUSA_MAX": 16, "MAX_RETRY": 3, "TIMEOUT": 25, "SERP_RESULTS": 10},
}

# -------------------- UTILITY --------------------
def now():
    return datetime.now().strftime("%H:%M:%S")

def log(msg):
    print(f"[{now()}] {msg}")

def perf():
    return time.perf_counter()

def purge_extra_tabs(driver):
    """Chiude tutte le schede tranne la principale."""
    handles = driver.window_handles
    if len(handles) > 1:
        main = handles[0]
        for h in handles[1:]:
            try:
                driver.switch_to.window(h)
                driver.close()
            except Exception:
                pass
        driver.switch_to.window(main)

# -------------------- DRIVER AUTO --------------------
def avvia_driver(browser="auto", headless=False):
    """Apre il primo browser disponibile."""
    from selenium.webdriver.chrome.service import Service as ChromeService
    from selenium.webdriver.firefox.service import Service as FirefoxService
    from selenium.webdriver.edge.service import Service as EdgeService
    from webdriver_manager.chrome import ChromeDriverManager
    from webdriver_manager.firefox import GeckoDriverManager
    from webdriver_manager.microsoft import EdgeChromiumDriverManager

    opts = None
    try:
        opts = webdriver.ChromeOptions()
        opts.add_argument("--disable-blink-features=AutomationControlled")
        if headless:
            opts.add_argument("--headless=new")
        driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=opts)
        log("✅ Browser: Chrome")
        return driver
    except Exception:
        try:
            opts = webdriver.EdgeOptions()
            if headless:
                opts.add_argument("--headless=new")
            driver = webdriver.Edge(service=EdgeService(EdgeChromiumDriverManager().install()), options=opts)
            log("✅ Browser: Edge")
            return driver
        except Exception:
            opts = webdriver.FirefoxOptions()
            if headless:
                opts.add_argument("--headless")
            driver = webdriver.Firefox(service=FirefoxService(GeckoDriverManager().install()), options=opts)
            log("✅ Browser: Firefox")
            return driver

# -------------------- FUNZIONI GOOGLE --------------------
def handle_google_consent(driver):
    """Chiude banner consenso se presente."""
    try:
        btns = driver.find_elements(By.XPATH, "//button[contains(.,'Accetta') or contains(.,'Accept')]")
        for b in btns:
            if b.is_displayed() and b.is_enabled():
                b.click()
                break
    except Exception:
        pass

def estrai_riquadro_lyrics_google(driver):
    """Estrae testo dal box 'Testo' in SERP."""
    try:
        blocchi = driver.find_elements(By.CSS_SELECTOR, "div[data-lyricid]")
        if blocchi:
            testo = "\n".join(b.text for b in blocchi if b.text.strip())
            if testo.strip():
                return testo.strip()
    except Exception:
        pass
    return None

def primo_risultato_non_annuncio(driver):
    """Ritorna il primo link organico della SERP."""
    try:
        link = driver.find_element(By.CSS_SELECTOR, "a[href^='http']")
        return link.get_attribute("href")
    except Exception:
        return None

def prova_scrape_pagina_lyrics(driver, url, timeout=12):
    """Apre la pagina e tenta di estrarre il testo."""
    if not url:
        return None
    current = driver.current_window_handle
    driver.execute_script("window.open(arguments[0], '_blank');", url)
    driver.switch_to.window(driver.window_handles[-1])
    try:
        WebDriverWait(driver, timeout).until(lambda d: d.execute_script("return document.readyState") == "complete")
        time.sleep(3)
        elems = driver.find_elements(By.CSS_SELECTOR, "div.lyrics, pre#lyrics, article, div#lyrics-root")
        testo = "\n".join(e.text for e in elems if e.text.strip())
        if len(testo) > 100:
            return testo.strip()
    except Exception:
        pass
    finally:
        driver.close()
        driver.switch_to.window(current)
    return None

# -------------------- CERCA CANZONE --------------------
def cerca_canzone(driver, artista, titolo, params):
    """Cerca testo canzone su Google con fallback a sito."""
    query = f"{artista} {titolo} lyrics"
    t0 = perf()
    meta = {"source": "none", "site_url": None, "serp_url": None, "length": 0, "elapsed_s": 0.0}
    for attempt in range(1, params["MAX_RETRY"] + 1):
        driver.get(f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}&hl=it&num={params['SERP_RESULTS']}")
        handle_google_consent(driver)
        time.sleep(2)

        lyrics = estrai_riquadro_lyrics_google(driver)
        if lyrics:
            meta["source"] = "google_box"
            meta["length"] = len(lyrics)
            meta["elapsed_s"] = round(perf() - t0, 2)
            return lyrics, None, None, meta

        url = primo_risultato_non_annuncio(driver)
        lyrics = prova_scrape_pagina_lyrics(driver, url)
        if lyrics:
            meta["source"] = "site"
            meta["site_url"] = url
            meta["length"] = len(lyrics)
            meta["elapsed_s"] = round(perf() - t0, 2)
            return lyrics, None, None, meta

        time.sleep(random.uniform(5, 10))
    return None, None, None, meta

# -------------------- MAIN --------------------
def main():
    ap = argparse.ArgumentParser(description="Scraper testi da Excel con checkpoint e opzioni CLI")
    ap.add_argument("--file", default="Lista Brani ELIS.xlsx", help="Percorso Excel input")
    ap.add_argument("--sheet", default=0, help="Nome/indice foglio")
    ap.add_argument("--out", default="lyrics_output.csv", help="File CSV output")
    ap.add_argument("--debug", default="lyrics_debug.csv", help="File CSV debug")
    ap.add_argument("--speed", choices=["fast","balanced","safe"], default="safe", help="Profilo velocità")
    ap.add_argument("--headless", action="store_true", help="Esegui senza GUI")
    ap.add_argument("--start-from", type=int, default=1, help="Riga (1-based) da cui ripartire")
    ap.add_argument("--limit", type=int, default=None, help="Numero di righe da processare")
    args = ap.parse_args()

    params = PROFILES[args.speed]
    start_idx0 = max(0, args.start_from - 1)
    end_idx0 = None if args.limit is None else start_idx0 + args.limit

    df = pd.read_excel(args.file, sheet_name=args.sheet)
    assert {"Titolo","Artista"}.issubset(df.columns), "Colonne richieste: Titolo, Artista"
    df = df.iloc[start_idx0:end_idx0].reset_index(drop=True)

    driver = avvia_driver(headless=args.headless)
    risultati, debug_rows = [], []

    try:
        for i, row in df.iterrows():
            titolo, artista = str(row["Titolo"]).strip(), str(row["Artista"]).strip()
            if not titolo or not artista:
                continue
            log(f"[{start_idx0 + i + 1}] 🎵 {artista} — {titolo}")
            try:
                lyrics, year, genre, meta = cerca_canzone(driver, artista, titolo, params)
                status = bool(lyrics)
            except Exception as e:
                log(f"  Errore: {e}")
                lyrics, year, genre, meta, status = None, None, None, {}, False

            risultati.append({
                "Titolo": titolo,
                "Artista": artista,
                "LyricsStatus": status,
                "Lyrics": lyrics,
                "ReleaseYear": year,
                "Genre": genre
            })
            debug_rows.append({
                "idx": start_idx0 + i + 1,
                "Titolo": titolo,
                "Artista": artista,
                "status": status,
                "source": meta.get("source"),
                "length": meta.get("length"),
                "elapsed_s": meta.get("elapsed_s"),
                "site_url": meta.get("site_url")
            })

            time.sleep(random.uniform(params["PAUSA_MIN"], params["PAUSA_MAX"]))
            purge_extra_tabs(driver)

    finally:
        driver.quit()

    pd.DataFrame(risultati).to_csv(args.out, index=False, encoding="utf-8")
    pd.DataFrame(debug_rows).to_csv(args.debug, index=False, encoding="utf-8")
    print(f"\n✅ Completato — output: {args.out} | log: {args.debug}")

# -------------------- RUN --------------------
if __name__ == "__main__":
    main()
