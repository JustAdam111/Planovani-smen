import csv
import signal
from time import monotonic

from pravidla import lze_pridat


def rozdel(data, smeny, pocet, kontrola):
    zacatky = [[]]
    for moznosti in smeny[:-1]:
        if not zacatky or len(zacatky) >= pocet:
            break
        nove = []
        for plan in zacatky:
            for i, tym in enumerate(moznosti):
                if i % 256 == 0:
                    kontrola()
                if lze_pridat(data, plan, tym):
                    nove.append(plan + [tym])
        zacatky = nove
    return zacatky


def pracovnik(data, smeny, zacatky, cesta, stav, bezi, stop, zbyva, termin, ulozit):
    signal.signal(signal.SIGINT, signal.SIG_IGN)

    def zapis(plan):
        if monotonic() >= termin:
            raise InterruptedError
        if zbyva is not None:
            with zbyva.get_lock():
                if zbyva.value == 0:
                    raise InterruptedError
                zbyva.value -= 1
                if zbyva.value == 0:
                    stop.set()
        if ulozit == 0 or stav[0] < ulozit:
            radek = []
            for tym in plan:
                radek.append(", ".join(tym))
            vystup.writerow(radek)
        stav[0] += 1

    def hledej(plan):
        for tym in smeny[len(plan)]:
            if stav[1] % 128 == 0:
                while not bezi.wait(0.05):
                    if stop.is_set() or monotonic() >= termin:
                        raise InterruptedError
                if stop.is_set() or monotonic() >= termin:
                    raise InterruptedError
            stav[1] += 1
            if not lze_pridat(data, plan, tym):
                continue
            plan.append(tym)
            if len(plan) == len(smeny):
                zapis(plan)
            else:
                hledej(plan)
            plan.pop()

    with open(cesta, "w", encoding="utf-8-sig", newline="") as soubor:
        vystup = csv.writer(soubor, delimiter=";")
        hlavicka = []
        for den in range(1, data["dny"] + 1):
            hlavicka.append(f"{den}. denní")
            hlavicka.append(f"{den}. noční")
        vystup.writerow(hlavicka)
        try:
            for plan in zacatky:
                hledej(plan)
        except InterruptedError:
            pass


def platny_zaskok(data, plan, index, novy_tym):
    rozpis = plan[:index]
    if not lze_pridat(data, rozpis, novy_tym):
        return False
    rozpis.append(novy_tym)
    for tym in plan[index + 1:]:
        if not lze_pridat(data, rozpis, tym):
            return False
        rozpis.append(tym)
    return True


def zaskoky(data, smeny, plan):
    for i, puvodni in enumerate(plan):
        typ = "D"
        if i % 2 == 1:
            typ = "N"
        for jmeno in puvodni:
            nahrady = []
            ostatni = list(puvodni)
            ostatni.remove(jmeno)
            for tym in smeny[i]:
                if jmeno in tym:
                    continue
                novi = []
                for kandidat in tym:
                    if kandidat not in ostatni:
                        novi.append(kandidat)
                if len(novi) == 1 and platny_zaskok(data, plan, i, tym):
                    nahrady.append(novi[0])
            text = ", ".join(nahrady)
            if not nahrady:
                text = "bez záskoku"
            print(f"{i//2 + 1}. {typ}  {jmeno} -> {text}")
