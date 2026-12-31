PLÁNOVÁNÍ SMĚN V MALÉ NEMOCNICI

SPUŠTĚNÍ

Aplikace vyžaduje Python 3 (testováno ve verzi 3.12).
Všechny potřebné moduly jsou součástí standardní knihovny Pythonu.

Windows: rozbalte archiv a spusťte spustit.bat.
Případně otevřete terminál ve složce programu a zadejte py -3 smeny.py.
Linux / macOS: python3 smeny.py.

OVLÁDÁNÍ

seznam            Seznam zadání ze složky vstupy.
nacti 2           Výběr zadání podle čísla.
nastaveni         Aktuální konfigurace.
procesy 4         Požadovaný počet pracovníků (1 až 64).
rezim vse         Hledání všech přípustných rozpisů.
rezim limit 10    Hledání nejvýše 10 rozpisů.
rezim cas 30      Hledání do vypršení 30 sekund.
uloz ukazky       Ukládání prvních 5 rozpisů od každého procesu.
uloz vse          Ukládání všech nalezených rozpisů (pozor na velikost).
start             Spuštění výpočtu.
stav              Zobrazení průběhu a počtů jednotlivých procesů.
pauza             Pozastavení práce.
resume            Pokračování.
restart           Ukončení původního běhu a spuštění nového.
stop              Ukončení výpočtu a návrat do konzole.
ukaz              Zobrazení nejvýše 10 uložených rozpisů.
zaskok            Možní náhradníci ve směnách prvního rozpisu.
pomoc             Nápověda.
konec             Ukončení aplikace včetně pracovníků.

Aplikace sama výpočet nespouští. Změny JSON, počtu procesů a režimu se
uplatní při dalším startu nebo restartu. Do časového limitu se počítá
příprava i čas v pauze. Výsledky lze zobrazovat po ukončení výpočtu.

VSTUPY

Soubory JSON jsou uloženy ve složce vstupy. Vytvořte nový soubor s příponou
.json nebo změňte existující. Zvolte jej příkazy seznam a nacti. Uložený
soubor se načte znovu vždy při startu.

Příklad formátu:

{
  "dny": 2,
  "denni": 1,
  "nocni": 1,
  "lekari": {
    "Adam": {},
    "Barbora": {}
  }
}

Povinné klíče:
dny                  Počet dní (1–365).
denni, nocni          Počet lékařů na směně, případně seznam počtů pro každý den.
lekari               Slovník jmen lékařů a jejich individuálních pravidel.

Čísla dní začínají jedničkou. Týden tvoří dny 1–7, 8–14 atd. Víkendy
lze nastavit pomocí konkrétních čísel dní. Jeden lékař smí mít maximálně
jednu směnu za den.

Volitelné klíče pro všechny lékaře:
"zakaz_den_po_noci": true
"potreba": {"chirurgie": 1}
"potreba_D": {"chirurgie": 2}
"potreba_N": {"chirurgie": 1}
"nespolu": [{"dvojice": ["Adam", "Barbora"], "dny": [1,3]}]

potreba určuje minimální počty lékařů s danou kvalifikací na každé směně.
potreba_D a potreba_N nahrazují potřebu pro příslušný typ směny.
U zakázané dvojice lze uvést dny, jinak platí zákaz pro celé období.

Volitelné klíče u jednotlivých lékařů:
"volno": [1,3]               Dny volna.
"bez_D": [1,2]               Dny bez denní směny.
"bez_N": [1,2]               Dny bez noční směny.
"pouze": "N"                 Povolený typ směny (D nebo N).
"preferuje": "D"             Upřednostněný typ směny (D nebo N).
"umi": ["chirurgie", "ARO"]  Kvalifikace.
"s_jednim_z": ["Adam"]       Alespoň jeden z těchto kolegů musí být na směně.
"min": 2                     Minimum směn za celé období.
"max": 8                     Maximum směn za celé období.
"min_tydne": 1               Minimum směn za týden.
"max_tydne": 3               Maximum směn za týden.
"min_D_tydne": 1             Minimum denních směn za týden.
"max_v_rade": 3              Maximum pracovních dní za sebou.
"bez_dvou_noci": true        Zákaz nočních v sousedních dnech.
"zakaz_den_po_noci": true    Zákaz denní po předchozí vlastní noční.

Týdenní podmínky platí i pro poslední neúplný týden. Preference určují
pořadí zkoušených možností a jejich splnění není povinné.

VZOROVÉ SITUACE

1_jednoduche.json    rezim vse        4 řešení
2_dostupnost.json    rezim vse        4 066 278 řešení
3_chirurgie.json     rezim limit 10   10 požadovaných řešení
4_mesic.json         rezim limit 1    1 požadovaný rozpis na 28 dní
5_nedostatek.json    rezim vse        žádné přípustné řešení

VÝSTUPY

Každý výpočet dostane vlastní podsložku ve složce vysledky.
Obsahuje kopii vstupního JSON, soubor prubeh.log a CSV jednotlivých procesů.
Jeden řádek CSV představuje jeden rozpis. Oddělovačem je středník.
Standardně se ukládají ukázky, celkový počet nalezených rozpisů je však
započítán celý. V režimu limit se ukládají všechny nalezené rozpisy.
Dosažení limitu nebo timeout nepředstavuje důkaz prohledání všech řešení.

Záskok kontroluje pravidla celého rozpisu pro každou samostatnou výměnu.
Při více současných výměnách je nutné znovu ověřit celý rozpis.

OMEZENÍ

Program pracuje s modelovými pravidly zadanými v JSON. Nezaručuje
rovnoměrné rozdělení práce nebo dodržení dalších nezadaných podmínek.
Pevné rozdělení částí úlohy může způsobit rozdílné vytížení pracovníků.
Počet možných týmů může rychle narůstat. U velkých úloh je vhodný limit
nebo timeout a ukládání ukázek.
