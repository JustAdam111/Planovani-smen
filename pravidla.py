import json
from itertools import combinations


def nacti(cesta):
    with open(cesta, encoding="utf-8-sig") as soubor:
        data = json.load(soubor, object_pairs_hook=bez_duplicit)
    over_vstup(data)
    return data


def bez_duplicit(dvojice):
    vysledek = {}
    for klic, hodnota in dvojice:
        if klic in vysledek:
            raise ValueError(f"Dvakrát zadaný klíč nebo lékař: {klic}")
        vysledek[klic] = hodnota
    return vysledek


def over(plati, co):
    if not plati:
        raise ValueError(f"Zkontroluj údaj: {co}")


def cislo(x):
    return type(x) is int and x >= 0


def seznam_textu(hodnoty):
    if not isinstance(hodnoty, list):
        return False
    for text in hodnoty:
        if not isinstance(text, str) or not text.strip():
            return False
    return True


def platne_dny(dny, pocet_dni):
    if not isinstance(dny, list):
        return False
    for den in dny:
        if not cislo(den) or den < 1 or den > pocet_dni:
            return False
    return True


def over_vstup(data):
    over(isinstance(data, dict), "celý vstup musí být objekt JSON")
    klice = "dny denni nocni lekari zakaz_den_po_noci potreba potreba_D potreba_N nespolu"
    for klic in data:
        over(klic in klice.split(), klic)
    n = data.get("dny")
    over(cislo(n) and 1 <= n <= 365, "dny (1–365)")
    for typ in ("denni", "nocni"):
        x = data.get(typ)
        if isinstance(x, list):
            over(len(x) == n, typ)
            for pocet in x:
                over(cislo(pocet), typ)
        else:
            over(cislo(x), typ)
    over(type(data.get("zakaz_den_po_noci", False)) is bool, "zakaz_den_po_noci")
    for k in ("potreba", "potreba_D", "potreba_N"):
        x = data.get(k, {})
        over(isinstance(x, dict), k)
        for pocet in x.values():
            over(cislo(pocet), k)

    lekari = data.get("lekari")
    over(isinstance(lekari, dict) and lekari, "lekari")
    for jmeno, p in lekari.items():
        over(jmeno.strip() and "," not in jmeno and jmeno == jmeno.strip(), "jméno lékaře")
        over(isinstance(p, dict), jmeno)
        for k, x in p.items():
            if k in ("volno", "bez_D", "bez_N"):
                ok = platne_dny(x, n)
            elif k in ("min", "max", "min_tydne", "max_tydne", "min_D_tydne", "max_v_rade"):
                ok = cislo(x)
            elif k in ("pouze", "preferuje"):
                ok = x in ("D", "N")
            elif k == "umi":
                ok = seznam_textu(x)
            elif k == "s_jednim_z":
                over(seznam_textu(x) and len(x) > 0, k)
                ok = True
                for kolega in x:
                    if kolega not in lekari or kolega == jmeno:
                        ok = False
            elif k in ("bez_dvou_noci", "zakaz_den_po_noci"):
                ok = type(x) is bool
            else:
                ok = False
            over(ok, f"{jmeno} / {k}")
    over(isinstance(data.get("nespolu", []), list), "nespolu")
    for par in data.get("nespolu", []):
        over(isinstance(par, dict) and set(par) <= {"dvojice", "dny"}, "nespolu")
        x = par.get("dvojice")
        over(seznam_textu(x) and len(x) == 2, "dvojice")
        a, b = x
        over(a != b and a in lekari and b in lekari, "dvojice")
        over("dny" not in par or platne_dny(par["dny"], n), "dny u dvojice")


def platny_tym(tym, lekari, zakazy, potreba):
    for a, b in zakazy:
        if a in tym and b in tym:
            return False

    for jmeno in tym:
        if "s_jednim_z" in lekari[jmeno]:
            ma_kolegu = False
            for kolega in lekari[jmeno]["s_jednim_z"]:
                if kolega in tym:
                    ma_kolegu = True
                    break
            if not ma_kolegu:
                return False

    for obor, minimum in potreba.items():
        pocet = 0
        for jmeno in tym:
            if obor in lekari[jmeno].get("umi", []):
                pocet += 1
        if pocet < minimum:
            return False
    return True


def lze_obsadit_den(denni_tymy, nocni_tymy, kontrola):
    for denni in denni_tymy:
        kontrola()
        for nocni in nocni_tymy:
            if set(denni).isdisjoint(nocni):
                return True
    return False


def sestav_tymy(data, kontrola):
    lekari = data["lekari"]
    smeny = []
    for den in range(1, data["dny"] + 1):
        for typ, klic in (("D", "denni"), ("N", "nocni")):
            pocet = data[klic]
            if isinstance(pocet, list):
                pocet = pocet[den - 1]
            dostupni = []
            for j, p in lekari.items():
                if den in p.get("volno", []) or den in p.get("bez_" + typ, []):
                    continue
                if p.get("pouze", typ) == typ:
                    dostupni.append(j)

            potreba = data.get("potreba_" + typ, data.get("potreba", {}))
            zakazy = []
            for pravidlo in data.get("nespolu", []):
                if "dny" not in pravidlo or den in pravidlo["dny"]:
                    zakazy.append(pravidlo["dvojice"])

            tymy = []
            if pocet <= len(dostupni):
                for i, tym in enumerate(combinations(dostupni, pocet)):
                    if i % 256 == 0:
                        kontrola()
                    if platny_tym(tym, lekari, zakazy, potreba):
                        tymy.append(tym)
            if not tymy:
                raise ValueError(f"Den {den} {typ}: nelze sestavit ani jeden tým.")

            def body(tym):
                celkem = 0
                for jmeno in tym:
                    if lekari[jmeno].get("preferuje") == typ:
                        celkem += 1
                return celkem

            tymy.sort(key=body, reverse=True)
            smeny.append(tymy)

        if not lze_obsadit_den(smeny[-2], smeny[-1], kontrola):
            raise ValueError(f"Den {den}: denní a noční nelze obsadit různými lidmi.")
    return smeny


def pocet_sluzeb(plan, jmeno):
    pocet = 0
    for tym in plan:
        if jmeno in tym:
            pocet += 1
    return pocet


def lze_pridat(data, plan, tym):
    index = len(plan)
    den = index // 2
    noc = index % 2 == 1

    for j in tym:
        if noc and j in plan[-1]:
            return False
        p = data["lekari"][j]
        if den > 0:
            vcera_noc = plan[2 * den - 1]
            if noc and p.get("bez_dvou_noci") and j in vcera_noc:
                return False
            if not noc and j in vcera_noc:
                if data.get("zakaz_den_po_noci") or p.get("zakaz_den_po_noci"):
                    return False
        if "max" in p and pocet_sluzeb(plan, j) >= p["max"]:
            return False
        if "max_v_rade" in p:
            rada = 1
            for d in range(den - 1, -1, -1):
                if j not in plan[2*d] and j not in plan[2*d+1]:
                    break
                rada += 1
            if rada > p["max_v_rade"]:
                return False

    konec = den + 1 == data["dny"]
    if noc and ((den + 1) % 7 == 0 or konec):
        prvni_den_tydne = den - den % 7
        tyden = plan[2 * prvni_den_tydne:] + [tym]
        for j, p in data["lekari"].items():
            if "min_tydne" in p or "max_tydne" in p:
                pocet = pocet_sluzeb(tyden, j)
                if not p.get("min_tydne", 0) <= pocet <= p.get("max_tydne", 7):
                    return False
            if "min_D_tydne" in p:
                denni = tyden[::2]
                if pocet_sluzeb(denni, j) < p["min_D_tydne"]:
                    return False
            if konec and "min" in p:
                if pocet_sluzeb(plan + [tym], j) < p["min"]:
                    return False
    return True
