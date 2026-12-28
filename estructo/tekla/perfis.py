"""Nomes de perfis e materiais entre o Estructo e o Tekla Structures (TK.1). Sem Qt.

O catálogo do Tekla muda com o ambiente do usuário. Na ida, o perfil é procurado nele pelas medidas; sem correspondente, vai no
nome paramétrico, que todo ambiente tem. Na volta, a seção é reconhecida pelas medidas que o Tekla dá.
"""
from __future__ import annotations

import re

from estructo.modelo import perfis_metalicos as pm

FORMA_DO_TEKLA = {"I": "I", "L": "L", "U": "U", "C": "Ue", "M": "TR", "RO": "TC", "T": "T", "RU": "R"}       # PROFILE_TYPE (códigos da DSTV)
FORMA_DO_CATALOGO = {"I": "I", "L": "L", "U": "U", "C": "U", "CC": "Ue", "P": "TR", "PD": "TC", "T": "T", "D": "R"}   # ProfileItemTypeEnum
NORMA_DO_CABO = "ISO 2408"
TOL_MEDIDA, TOL_CHAPA = 1.0, 0.35          # mm: o mesmo perfil nas tabelas dos dois programas (arredondamento de catálogo)
MEDIDAS = ("height", "width", "web_thickness", "flange_thickness")


def _g(v: float) -> str:
    return f"{round(v, 2):g}"


def _altura_e_largura(p) -> tuple[float, float]:
    """No Tekla a altura da cantoneira vai ao longo da aba deitada daqui (`enviar.altura_no_tekla`)."""
    return (p.b, p.h) if p.forma == "L" else (p.h, p.b)


def _mesmo_nome(p, nome: str) -> bool:
    """O nome da cantoneira de abas desiguais não diz qual aba está em pé: ela só casa pelas medidas."""
    return _chave(p.nome) == _chave(nome) and (p.forma != "L" or p.h == p.b)


def parametrico(p) -> str:
    """O nome que o Tekla monta pelas medidas, em mm. No I de mesas diferentes, a de cima vem primeiro."""
    if p.mesas:
        return f"HI{_g(p.h)}-{_g(p.tw)}" + "".join(f"-{_g(t)}*{_g(b)}" for b, t in p.mesas)
    h, b, tw, tf = map(_g, (*_altura_e_largura(p), p.tw, p.tf))
    return {"I": f"HI{h}-{tw}-{tf}*{b}", "T": f"T{h}-{tw}-{tf}-{b}", "L": f"L{h}*{b}*{tw}", "U": f"U{h}*{b}*{tw}", "Ue": f"CC{h}-{tw}-{_g(p.enrijecedor)}-{b}",
            "TR": f"P{h}*{b}*{tw}", "TC": f"PD{h}*{tw}", "R": f"D{h}"}[p.forma]


def _chave(nome: str) -> str:
    s = re.sub(r"[^A-Z0-9./]", "", re.sub(r"[×*]", "X", nome.upper().replace(",", ".")))
    s = re.sub(r"^UE(?=\d)", "C", s)                         # o U enrijecido é «C» no catálogo do Brasil
    return re.sub(r"(\.\d*?)0+(?=X|$)", lambda m: "" if m.group(1) == "." else m.group(1), s)


def _numeros(nome: str) -> tuple:
    return tuple(float(n) for n in re.findall(r"\d+(?:\.\d+)?", nome.replace(",", ".")))


def _mesas_do_nome(nome: str) -> tuple:
    """As duas mesas do I paramétrico, na ordem de `Perfil.mesas`; vazio quando o nome não as traz."""
    n = _numeros(nome)
    return ((n[3], n[2]), (n[5], n[4])) if nome.upper().startswith("HI") and len(n) == 6 else ()


def _diferenca(p, medidas: dict, mesas: tuple = ()) -> float | None:
    """0 = igual; None = outro perfil. A medida que o catálogo do Tekla não informa não decide. O I de mesas diferentes só casa com outro igual:
    o Tekla dá uma largura só, e as duas vêm do nome (`mesas`)."""
    if p.mesas or mesas:
        if len(p.mesas) != len(mesas) or abs(p.h - medidas["height"]) > TOL_MEDIDA or abs(p.tw - medidas["web_thickness"]) > TOL_CHAPA:
            return None
        fora = [abs(x - y) / tol for a, b in zip(p.mesas, mesas) for x, y, tol in zip(a, b, (TOL_MEDIDA, TOL_CHAPA))]
        return sum(fora) if max(fora) <= 1.0 else None
    total, vistas = 0.0, 0
    for alvo, chave, tol in zip((*_altura_e_largura(p), p.tw, p.tf), MEDIDAS, (TOL_MEDIDA, TOL_MEDIDA, TOL_CHAPA, TOL_CHAPA)):
        v = float(medidas.get(chave) or 0.0)
        if v <= 0.0:
            continue
        if abs(v - alvo) > tol:
            return None
        total += abs(v - alvo) / tol
        vistas += 1
    return total if vistas >= 3 else None


def nome_no_tekla(nome: str, catalogo: dict | None) -> str:
    """O perfil do Estructo no catálogo do Tekla (`PonteTekla catalogo`); sem ele, o paramétrico."""
    p = pm.perfil(nome)
    melhor = None
    for q in (catalogo or {}).get("perfis", ()):
        if _mesmo_nome(p, q["nome"]):
            return q["nome"]
        if p.forma not in ("I", "U", "T") or p.mesas:
            continue                                      # cantoneira, tubos e I de mesas diferentes: o paramétrico é a própria seção
        if _forma_do_item(q.get("tipo", "")) != p.forma:
            continue
        d = _diferenca(p, {k.lower(): v for k, v in q.get("medidas", {}).items()})
        if d is not None and (melhor is None or (d, len(q["nome"])) < melhor[0]):
            melhor = ((d, len(q["nome"])), q["nome"])
    return melhor[1] if melhor else parametrico(p)


def _forma_do_item(tipo: str) -> str:
    return FORMA_DO_CATALOGO.get(tipo.upper().removeprefix("PROFILE_"), "")


def forma_da_peca(peca: dict, item: dict | None = None) -> str:
    """A forma do Estructo (I, T, U, Ue, L, TR, TC, R) ou "" quando não é perfil que ele tenha. `item`: o perfil no catálogo do Tekla."""
    achada = _forma_do_item((item or {}).get("tipo", "")) or FORMA_DO_TEKLA.get((peca.get("tipo_perfil") or "").upper(), "")
    if achada:
        return achada
    prefixo = re.match(r"[A-Za-z]*", peca.get("perfil") or "").group(0).upper()
    return {"HI": "I", "WI": "I", "W": "I", "HP": "I", "CS": "I", "CVS": "I", "VS": "I", "L": "L", "T": "T", "WT": "T", "U": "U", "CC": "Ue", "P": "TR",
            "SHS": "TR", "RHS": "TR", "PD": "TC", "CHS": "TC", "TUBE": "TC", "O": "TC", "D": "R", "ROD": "R"}.get(prefixo, "")


def perfil_do_estructo(peca: dict, item: dict | None = None) -> tuple[str, bool]:
    """(nome no catálogo do Estructo, é o mesmo perfil). Sem igual, o mais parecido da mesma forma; ("", False) sem forma."""
    forma = forma_da_peca(peca, item)
    # MET.39c: o cabo e a barra redonda vão ao Tekla como o mesmo «D13»; quem os separa na volta é o material
    cabo = NORMA_DO_CABO in (peca.get("material") or "")
    candidatos = [p for p in pm.catalogo().values() if p.forma == forma and p.familia in pm.FAMILIAS_DE_ACO and (forma != "R" or (p.familia == pm.CABO) == cabo)]
    if not candidatos:
        return "", False
    nome = peca.get("perfil") or ""
    for p in candidatos:
        if _mesmo_nome(p, nome) or parametrico(p) == nome:
            return p.nome, True
    do_catalogo = {k.lower(): v for k, v in (item or {}).get("medidas", {}).items()}
    h, b, tw, tf = (float(do_catalogo.get(k) or peca.get(k) or 0.0) for k in MEDIDAS)
    if forma == "R":                                       # MET.39: só o diâmetro
        d = float(do_catalogo.get("diameter") or peca.get("diameter") or do_catalogo.get("height") or peca.get("height") or next(iter(_numeros(nome)), 0.0))
        perto = min(candidatos, key=lambda p: (abs(p.h - d), p.nome))
        return (perto.nome, abs(perto.h - d) <= TOL_CHAPA) if d else ("", False)
    t = float(peca.get("plate_thickness") or 0.0)
    if forma == "TC":
        h = b = float(do_catalogo.get("diameter") or peca.get("diameter") or 0.0) or h or b
    if not (h and b) or not (tw or t):                     # peça sem as medidas: as do próprio nome paramétrico
        n = _numeros(nome)
        if forma in ("I", "T") and len(n) == 4:
            h, tw, tf, b = n
        elif len(n) == 3 and forma in ("L", "U", "TR"):
            h, b, tw = n
        elif len(n) == 2:
            h, tw, b = n[0], n[1], n[0]
    mesas = _mesas_do_nome(nome) if forma == "I" else ()
    if mesas:
        h, tw = _numeros(nome)[:2]
        b, tf = (max(v) for v in zip(*mesas))
    tw = tw or t
    tf = tf or tw
    if not (h and b and tw):
        return "", False
    medidas = dict(zip(MEDIDAS, (h, b, tw, tf)))
    iguais = [(d, p.nome) for p in candidatos if (d := _diferenca(p, medidas, mesas)) is not None]
    if iguais:
        return min(iguais)[1], True
    def fora(p) -> float:
        """Quanto a altura e a largura se afastam; na cantoneira, com as abas trocadas também serve."""
        x, y = _altura_e_largura(p)
        return min(abs(c - h) / h + abs(d - b) / b for c, d in ((x, y), (y, x))[:2 if forma == "L" else 1])
    # simétrico com simétrico e de mesas diferentes com de mesas diferentes, se houver
    perto = min([p for p in candidatos if bool(p.mesas) == bool(mesas)] or candidatos, key=lambda p: (fora(p) + 0.5 * abs(p.tw - tw) / tw + 0.5 * abs(p.tf - tf) / tf, p.nome))
    return perto.nome, False


# --- materiais ------------------------------------------------------------------------------------------------------
def _materiais(catalogo: dict | None) -> list[str]:
    return [m["nome"] for m in (catalogo or {}).get("materiais", ())]


def concreto_no_tekla(fck: float, catalogo: dict | None) -> str:
    """«FCK 30» no ambiente do Brasil, «C30» ou «C30/37» nos outros; sem catálogo, «C30»."""
    nomes = _materiais(catalogo)
    por_chave = {_chave(n): n for n in nomes}
    for alvo in (f"FCK{fck:g}", f"C{fck:g}"):
        if alvo in por_chave:
            return por_chave[alvo]
    return next((n for n in nomes if n.upper().startswith(f"C{fck:g}/")), f"C{fck:g}")


def aco_no_tekla(aco: str, catalogo: dict | None) -> str:
    """«ASTM A572 Gr. 50» → «A572-GR.50» ou como o ambiente o chama."""
    m = re.match(r"(?:ASTM\s+)?(A\d+)(?:\s+GR\.?\s*(\w+))?", aco.upper())
    if m is None:                                          # «NBR 6649/6650 CF-26» → «NBR 6649»
        m = re.match(r"(NBR\s+\d+)()", aco.upper())
    if m is None:
        return aco
    norma, grau = m.group(1), m.group(2)
    alvos = [norma] if not grau else [f"{norma}-GR.{grau}", f"{norma}-{grau}", f"{norma}GR{grau}", norma]
    por_chave = {_chave(n): n for n in _materiais(catalogo)}
    return next((por_chave[_chave(a)] for a in alvos if _chave(a) in por_chave), alvos[0])


def eh_concreto(peca: dict) -> bool:
    tipo = (peca.get("tipo_material") or "").upper()
    if tipo:
        return "CONC" in tipo
    return bool(re.match(r"FCK|CONC|[CB]\d|K\d", (peca.get("material") or "").upper()))


def fck_do_material(material: str) -> float | None:
    """MPa. «FCK 30», «C30», «C30/37», «B35»."""
    m = re.match(r"(?:FCK|C|B)\s*(\d+(?:[.,]\d+)?)", (material or "").strip().upper())
    v = float(m.group(1).replace(",", ".")) if m else 0.0
    return v if 10.0 <= v <= 120.0 else None
