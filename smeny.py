import csv
import json
import multiprocessing as mp
import os
import sys
import threading
from datetime import datetime
from pathlib import Path
from time import monotonic, sleep

from hledani import pracovnik, rozdel, zaskoky
from pravidla import nacti, sestav_tymy

DOMOV = Path(__file__).resolve().parent
VSTUPY = DOMOV / "vstupy"


class Vypocet:
    def __init__(self, cesta, pocet, rezim, hodnota, vse):
        self.data = nacti(cesta)
        self.pocet = pocet
        self.limit = None
        self.sekundy = float("inf")
        self.ulozit = 5
        if rezim == "limit":
            self.limit = hodnota
        if rezim == "cas":
            self.sekundy = hodnota
        if vse or rezim == "limit":
            self.ulozit = 0

        self.bezi = mp.Event()
        self.bezi.set()
        self.stop = mp.Event()
        self.procesy = []
        self.stavy = []
        self.faze = "příprava"
        cas = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.slozka = DOMOV / "vysledky" / f"{cas}-{os.getpid()}"
        self.slozka.mkdir(parents=True)
        self.log = self.slozka / "prubeh.log"
        self.zapis(f"PID {os.getpid()}, {cesta.name}, procesy {pocet}, {rezim} {hodnota}, "
                   f"uložit na proces {self.ulozit or 'vše'}")
        with open(self.slozka / "zadani.json", "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        self.vlakno = threading.Thread(target=self.rid, name="dohled")
        self.vlakno.start()

    def zapis(self, zprava):
        with open(self.log, "a", encoding="utf-8") as f:
            print(datetime.now().isoformat(timespec="milliseconds"),
                  threading.current_thread().name, zprava, file=f)

    def stav(self):
        celkem = 0
        for stav in self.stavy:
            celkem += stav[0]
        faze = self.faze
        if not self.bezi.is_set():
            faze = "pauza"
        radky = [f"{faze} | nalezeno {celkem}"]
        for i, proces in enumerate(self.procesy):
            reseni, pokusy = self.stavy[i]
            cinnost = "pracuje"
            if not self.bezi.is_set():
                cinnost = "pauza"
            if proces.exitcode is not None:
                cinnost = f"ukončen (kód {proces.exitcode})"
            radky.append(f"P{i+1} PID {proces.pid} {cinnost} | pokusy {pokusy} | řešení {reseni}")
        return "\n".join(radky)

    def kontrola(self):
        while not self.stop.is_set() and monotonic() < self.termin:
            if self.bezi.wait(0.05):
                return
        raise InterruptedError

    def rid(self):
        zacatek = monotonic()
        self.termin = zacatek + self.sekundy
        zbyva = None
        vysledek = "prohledáno vše"
        try:
            if self.limit:
                zbyva = mp.Value("q", self.limit)
            self.smeny = sestav_tymy(self.data, self.kontrola)
            zacatky = rozdel(self.data, self.smeny, self.pocet, self.kontrola)
            self.faze = "spouštění procesů"
            self.zapis("Příprava dokončena, počet začátků: " + str(len(zacatky)))
            for i in range(min(self.pocet, len(zacatky))):
                self.kontrola()
                stav = mp.Array("q", 2, lock=False)
                self.stavy.append(stav)
                cesta = self.slozka / f"rozpisy_{i+1}.csv"
                cast = []
                for index in range(i, len(zacatky), self.pocet):
                    cast.append(zacatky[index])
                proces = mp.Process(target=pracovnik, args=(
                    self.data, self.smeny, cast, cesta, stav, self.bezi, self.stop,
                    zbyva, self.termin, self.ulozit))
                self.zapis(f"Spouštím P{i+1}")
                proces.start()
                self.procesy.append(proces)
                self.zapis(f"P{i+1} PID {proces.pid}, přiděleno začátků: {len(cast)}")

            self.faze = "hledání"
            dalsi_log = zacatek
            while any(p.is_alive() for p in self.procesy):
                if any(p.exitcode not in (0, None) for p in self.procesy):
                    raise RuntimeError("Některý pracovník selhal, výsledek je neúplný.")
                if self.stop.is_set() or monotonic() >= self.termin:
                    break
                if monotonic() >= dalsi_log:
                    self.zapis(self.stav())
                    dalsi_log = monotonic() + 1
                sleep(0.05)
        except InterruptedError:
            pass
        except ValueError as chyba:
            vysledek = f"bez řešení – {chyba}"
        except Exception as chyba:
            vysledek = f"chyba – {chyba}"
        finally:
            zruseno = self.stop.is_set()
            self.stop.set()
            self.bezi.set()
            for p in self.procesy:
                p.join()
            if any(p.exitcode != 0 for p in self.procesy):
                vysledek = "chyba pracovníka, výsledek je neúplný"
            elif vysledek == "prohledáno vše":
                if zbyva is not None and zbyva.value == 0:
                    vysledek = "dosažen limit"
                elif zruseno:
                    vysledek = "zastaveno"
                elif monotonic() >= self.termin:
                    vysledek = "čas vypršel"
            self.faze = vysledek
            cas = monotonic() - zacatek
            self.zapis(self.stav())
            print(f"\n{self.stav()}\nČas {cas:.2f} s | {self.slozka}", flush=True)
            print("Pro zobrazení výsledků napiš ukaz.", flush=True)

    def ukaz(self, zas):
        cislo = 0
        for cesta in sorted(self.slozka.glob("rozpisy_*.csv")):
            with open(cesta, encoding="utf-8-sig", newline="") as f:
                radky = csv.reader(f, delimiter=";")
                next(radky, None)
                for radek in radky:
                    cislo += 1
                    plan = []
                    for bunka in radek:
                        if bunka:
                            plan.append(tuple(bunka.split(", ")))
                        else:
                            plan.append(())
                    print(f"\nRozpis {cislo} | den – denní / noční")
                    for i in range(0, len(plan), 2):
                        print(f"{i//2+1:2}. {radek[i] or '-'} / {radek[i+1] or '-'}")
                    if zas:
                        zaskoky(self.data, self.smeny, plan)
                        return
                    if cislo == 10:
                        return
        if not cislo:
            print("Žádný uložený rozpis.")


NAPOVEDA = """
seznam | nacti 1 | nastaveni | procesy 2
rezim vse | rezim limit 10 | rezim cas 15     (čas v sekundách)
uloz ukazky | uloz vse                        (limit ukládá vše)
start | stav | pauza | resume | restart | stop
ukaz     (až 10 rozpisů) | zaskok     (první uložený rozpis)
pomoc | konec
Změny nastavení i souboru se projeví při příštím startu nebo restartu.
"""


def hlavni():
    cesta = VSTUPY / "1_jednoduche.json"
    pocet, rezim, hodnota, vse = 2, "vse", 0, False
    beh = None
    print("PLÁNOVÁNÍ SMĚN | zadání 1 | 2 procesy | všechna řešení | ukládat ukázky", NAPOVEDA)
    try:
        while True:
            try:
                print("> ", end="", flush=True)
                radek = sys.stdin.readline()
                if radek == "":
                    break
                prikaz = radek.strip().lower()
                bezi = beh and beh.vlakno.is_alive()
                volby = prikaz.split()
                if not volby:
                    continue
                akce = volby[0]
                if prikaz == "konec":
                    break
                elif prikaz == "seznam":
                    for i, soubor in enumerate(sorted(VSTUPY.glob("*.json")), 1):
                        print(i, soubor.name)
                elif akce == "nacti" and len(volby) == 2:
                    soubory = sorted(VSTUPY.glob("*.json"))
                    i = int(volby[1])
                    if not 1 <= i <= len(soubory):
                        raise ValueError("Číslo zjistíš příkazem seznam.")
                    nacti(soubory[i-1])
                    cesta = soubory[i-1]
                    print("Vybráno:", cesta.name)
                elif akce == "procesy" and len(volby) == 2:
                    n = int(volby[1])
                    if not 1 <= n <= 64:
                        raise ValueError("Zadej 1 až 64 procesů.")
                    pocet = n
                elif prikaz == "rezim vse":
                    rezim, hodnota = "vse", 0
                elif akce == "rezim" and len(volby) == 3 and volby[1] in ("limit", "cas"):
                    n = int(volby[2])
                    if not 1 <= n < 2**63:
                        raise ValueError("Zadej kladné celé číslo v rozsahu 64 bitů.")
                    rezim, hodnota = volby[1], n
                elif prikaz in ("uloz ukazky", "uloz vse"):
                    vse = volby[1] == "vse"
                elif prikaz == "nastaveni":
                    ukladani = "5 na proces"
                    if vse or rezim == "limit":
                        ukladani = "vše"
                    print(cesta.name, "| procesy", pocet, "|", rezim, hodnota or "",
                          "| ukládat", ukladani)
                elif prikaz in ("start", "restart"):
                    if bezi and prikaz == "start":
                        print("Výpočet už běží.")
                        continue
                    if bezi:
                        nacti(cesta)
                        beh.zapis("restart")
                        beh.stop.set()
                        beh.vlakno.join()
                    print("Spouštím výpočet. Průběh zjistíš příkazem stav.", flush=True)
                    beh = Vypocet(cesta, pocet, rezim, hodnota, vse)
                    beh.vlakno.join(timeout=0.5)
                elif prikaz == "stav" and beh:
                    print(beh.stav())
                elif prikaz in ("pauza", "resume", "stop") and bezi:
                    if prikaz == "pauza":
                        beh.bezi.clear()
                    elif prikaz == "resume":
                        beh.bezi.set()
                    else:
                        beh.stop.set()
                        beh.vlakno.join()
                    beh.zapis(prikaz)
                    print(prikaz)
                elif prikaz in ("ukaz", "zaskok"):
                    if beh is None:
                        print("Nejdřív spusť výpočet příkazem start.")
                    elif bezi:
                        print(beh.stav())
                        print("Po dokončení výpočtu zadej příkaz znovu.")
                    else:
                        beh.ukaz(prikaz == "zaskok")
                elif prikaz == "pomoc":
                    print(NAPOVEDA)
                else:
                    print("Neznámý nebo nyní nedostupný příkaz. Napiš pomoc.")
            except (ValueError, OSError) as chyba:
                print("Chyba:", chyba)
    except (EOFError, KeyboardInterrupt):
        print()
    finally:
        if beh and beh.vlakno.is_alive():
            beh.zapis("konec")
            beh.stop.set()
            beh.vlakno.join()


if __name__ == "__main__":
    mp.set_start_method("spawn")
    hlavni()
