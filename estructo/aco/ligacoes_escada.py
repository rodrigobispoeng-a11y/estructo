"""AS.5b: as ligações do degrau nas longarinas e do montante do guarda-corpo no apoio (D-3636 e D-3637). Sem Qt.

A geometria sai das peças que as macros criaram: chapas, parafusos e soldas. Resistências pela NBR 8800:2024 (`ligacoes`) e, no parabolt, pela
EN 1992-4 (`ancoragem`). Cada função devolve `Conferencia`; quem chama junta às verificações da peça. Entradas em mm, forças em kN, salvo nota."""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacoes as lg
from estructo.aco.barras import Passo
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import GAMA_A1, Aco
from estructo.aco.secoes import secao
from estructo.modelo import conjuntos_metalicos as cj

PARABOLT = {'3/8"': None, '1/2"': 12.0, '5/8"': 16.0}        # o do catálogo que faz as vezes de cada bitola da macro; o de 3/8" não tem dado
JUNTO_DO_PILAR = 0.60                                        # m: a viga que acaba a isto do eixo de um pilar continua no concreto dele


def eletrodo(nome: str) -> float:
    return lg.fw_do_eletrodo(nome)


def placa_rigida(titulo: str, t: float, b: float, p: float, d: float, ft: float, fu: float) -> Conferencia:
    """6.3.5.3: a espessura que dispensa o efeito de alavanca, escrita como força por parafuso: Ft ≤ t²·p·fu/(4·(b − 0,5·db)·γa1). `d` nulo: força
    em linha, sem parafuso, numa solda (D-3637)."""
    braco = max(b - 0.5 * d, 1.0)
    return Conferencia(titulo, "6.3.5.3", ft, t * t * p * fu / (4 * braco * GAMA_A1) / 1e3, passos=(
        Passo("t", t, "mm"), Passo("b", b, "mm"), Passo("p", p, "mm"), Passo("db", d, "mm"), Passo("fu", fu, "MPa"), Passo("γa1", GAMA_A1)))


def cordao(titulo: str, f: float, perna: float, fw: float, *passos: Passo) -> Conferencia:
    """6.2.5, por mm de filete e sem o ganho da força inclinada; `f` em N/mm."""
    a = perna * math.sqrt(0.5)
    return Conferencia(titulo, "6.2.5", f, 0.6 * fw * a / lg.GAMA_W2, "N/mm", passos=(*passos, Passo("perna", perna, "mm"), Passo("fw", fw, "MPa"),
                                                                                     Passo("γw2", lg.GAMA_W2)))


# ------------------------------------------------------------------------------------------------ degrau
def do_degrau(v: dict, forca: float, resto: float, largura: float, piso: float, furos: list[float] | None, borda: float, web: tuple[float, float],
              aco: Aco, antes: float = 0.0) -> list[Conferencia]:
    """Uma ponta do degrau. `forca`: a concentrada de cálculo, junto da longarina e na borda da frente; `resto`: a reação das outras cargas, no meio.
    `furos`: distâncias da borda da frente aos dois parafusos, ou nada no degrau soldado; `borda`: do centro do furo à borda mais próxima da chapa
    lateral; `web`: (espessura, fu) da alma da longarina; `antes`: da borda da frente ao começo da ligação."""
    from estructo.aco.fabricacao import PARAFUSOS
    fw, saida = eletrodo("E70XX"), []
    outra = v["t_lateral"] if furos else web[0]
    perna = lg.perna_minima(min(piso if v["degrau"] != cj.DE_GRADE else v["espessura"], outra))
    if v["degrau"] != cj.DE_GRADE:                               # um filete ao longo do piso, com a força na ponta dele: V/L + 6·(V·L/2)/L²
        q, comp = 1000 * ((4 + 6 * antes / largura) * forca + resto) / largura, largura
    else:                                                    # na grade a chapa da frente leva a força pela altura dela, com um filete só
        from estructo.modelo.macros_escada import _frente
        comp = _frente(v)
        q = 1000 * (forca * (1 + antes / largura) + resto / 2) / comp
    saida.append(cordao("Solda do degrau", q, perna, fw, Passo("V", forca + resto, "kN"), Passo("lw", comp, "mm")))
    if furos:
        d, furo, _porca = PARAFUSOS[v["diametro"]]
        s, meio = abs(furos[1] - furos[0]), sum(furos) / 2
        fv = forca * (0.5 + meio / s) + resto / 2
        classe = lg.classe("ASTM A325")
        corte = lg.corte(fv, d, classe)
        saida.append(Conferencia("Parafuso do degrau", corte.item, fv, corte.rd, passos=(
            Passo("força na borda", forca, "kN"), Passo("entre parafusos", s, "mm"), Passo("da borda ao meio deles", meio, "mm"), *corte.passos)))
        for t, fu, lf in ((v["t_lateral"], aco.fu, borda - furo / 2), (web[0], web[1], 2 * d)):
            c = lg.contato(fv, lf, d, t, fu)
            saida.append(Conferencia("Pressão no furo do degrau", c.item, c.sd, c.rd, passos=c.passos))
    return saida


# ------------------------------------------------------------------------------------------------ montante
def solda_do_montante(m: float, vq: float, poste, perna: float, fw: float) -> Conferencia:
    """Filete no contorno do tubo, por mm: M/W e V/A da linha. `m` em kN·m, `vq` em kN."""
    b, h = 1000 * poste.b, 1000 * poste.h
    w, comp = (math.pi * h * h / 4, math.pi * h) if poste.forma == "TC" else (b * h + h * h / 3, 2 * h)
    fm, fv = 1e6 * m / w, 1000 * vq / (comp / 2 if poste.forma == "TC" else comp)
    return cordao("Solda do montante", math.hypot(fm, fv), perna, fw, Passo("M", m, "kN·m"), Passo("V", vq, "kN"), Passo("W da linha", w, "mm²"))


def mesa(m: float, puxa: tuple[float, float, float], aperta: tuple[float, float], db: float, apoio, centro: float, u_para_fora: bool | None,
         aco: Aco) -> Conferencia:
    """A mesa do apoio, aba em balanço da alma, com o binário do montante: a tração `puxa` = (y, largura em que se aplica, mais larga que isto não) e a
    compressão `aperta` = (y, largura), y para fora a partir do eixo do montante. Com as duas do mesmo lado da alma, o momento é constante da
    força de dentro até a raiz e a seção que governa é a da força de dentro, onde a de fora menos se espalhou.
    `centro`: do meio da mesa ao montante, para fora; `u_para_fora`: a ponta das mesas do U está do lado de fora (nada: a pior das duas). A resistência
    é a da 6.3.5.3 em momento, t²·p·fu/(4·γa1), com a força espalhada 1,75·b de cada lado."""
    if apoio.forma != "I" and u_para_fora is None:
        return max((mesa(m, puxa, aperta, db, apoio, centro, x, aco) for x in (True, False)), key=lambda c: c.aproveitamento)
    tw, tf = 1000 * apoio.tw, 1000 * apoio.tf
    y_t, y_c = centro + puxa[0], centro + aperta[0]
    f, pior = 1000 * m / (y_c - y_t), None
    if apoio.forma == "I":
        raizes = ((1.0, tw / 2), (-1.0, tw / 2))
    else:
        s = 1.0 if u_para_fora else -1.0
        raizes = ((s, tw - 500 * apoio.b),)
    for s, face in raizes:
        bt, bc = s * y_t - face, s * y_c - face                                  # distâncias à raiz; negativa: do outro lado ou sobre a alma
        juntas = bt > 0 and bc > 0
        # do mesmo lado, o binário inteiro; de lados opostos, cada aba leva a sua força (no parafuso, b − 0,5·db, como na norma)
        momento = f * abs(bc - bt) if juntas else f * max(bt - db / 2, bc, 0.0)
        if momento <= 0.0:
            continue
        ate_t, ate_c = (abs(bc - bt),) * 2 if juntas else (bt, bc)               # da força à seção que governa
        pt, pc = min(puxa[1] + 3.5 * ate_t, puxa[2] if len(puxa) > 2 else math.inf), aperta[1] + 3.5 * ate_c
        largura = (pt if bt > bc else pc) if juntas else pt if bt > 0 else pc
        c = Conferencia("Flexão da mesa do apoio", "6.3.5.3", momento / 1000, tf * tf * largura * aco.fu / (4 * GAMA_A1) / 1e6, "kN·m", passos=(
            Passo("F", f, "kN"), Passo("da alma à tração", max(bt, 0.0), "mm"), Passo("da alma à compressão", max(bc, 0.0), "mm"), Passo("p", largura, "mm"),
            Passo("tf", tf, "mm"), Passo("fu", aco.fu, "MPa"), Passo("γa1", GAMA_A1)))
        if pior is None or c.aproveitamento > pior.aproveitamento:
            pior = c
    return pior or Conferencia("Flexão da mesa do apoio", "6.3.5.3", 0.0, 1.0, "kN·m")


def _tributaria(furo, n, b: float, meia: tuple[float, float], outros) -> float:
    """6.3.5.2: a largura do parafuso, dos dois lados dele, perpendicular ao rumo `n` da parede: até a borda ou a meio caminho do vizinho, e no
    máximo 1,75·b de cada lado."""
    total = 0.0
    for lado in (1.0, -1.0):
        q = lado * np.array([-n[1], n[0]])
        ate = min((meia[k] - math.copysign(1.0, q[k]) * furo[k]) / abs(q[k]) for k in (0, 1) if abs(q[k]) > 1e-9)
        for o in outros:
            r = np.asarray(o) - furo
            if r @ q > 1.0 and abs(r @ n) < 1.0:
                ate = min(ate, float(r @ q) / 2)
        total += min(ate, 1.75 * b)
    return total


def _ate_o_poste(furo, poste) -> tuple[float, np.ndarray]:
    """(distância, rumo) do furo à parede do montante."""
    x, y = abs(furo[0]), abs(furo[1])
    if poste.forma == "TC":
        r = math.hypot(x, y)
        return r - 500 * poste.h, np.asarray(furo) / r
    v = np.array([max(x - 500 * poste.b, 0.0), max(y - 500 * poste.h, 0.0)])
    d = float(np.linalg.norm(v))
    return d, v * np.sign(furo) / d


def _da_placa(ft: float, furos, meia, t: float, d: float, poste, aco: Aco) -> Conferencia:
    puxado = np.asarray(max(furos, key=lambda q: (-q[1], q[0])), float)
    b, n = _ate_o_poste(puxado, poste)
    return placa_rigida("Flexão da placa do montante", t, b, _tributaria(puxado, n, b, meia, [q for q in furos if tuple(q) != tuple(puxado)]), d, ft, aco.fu)


def placa_no_aco(m: float, vq: float, furos: list[tuple[float, float]], meia: tuple[float, float], t: float, diametro: str, poste, aco: Aco, apoio,
                 aco_do_apoio: Aco, centro: float = 0.0, u_para_fora: bool | None = None) -> list[Conferencia]:
    """`furos`: (ao longo da viga, para fora) do eixo do montante, os dois na mesma linha; `meia`: metade dos lados da placa. A tração faz binário com
    a compressão na face de fora do montante, que a placa espalha a 45° ao longo da viga. `centro` e `u_para_fora` como em `mesa`."""
    from estructo.aco.fabricacao import PARAFUSOS
    d, furo, _porca = PARAFUSOS[diametro]
    y = abs(furos[0][1])
    n, z = len(furos), y + 500 * poste.h
    ft, fv, classe = 1000 * m / z / n, vq / n, lg.classe("ASTM A325")
    a = lg.combinados(ft, fv, d, classe)
    saida = [Conferencia("Parafusos do montante", a.item, a.sd, a.rd, "", passos=(Passo("M", m, "kN·m"), Passo("z", z, "mm"), *a.passos)),
             _da_placa(ft, furos, meia, t, d, poste, aco)]
    tf, tw, e = 1000 * apoio.tf, 1000 * apoio.tw, abs(furos[1][0] - furos[0][0]) if n > 1 else math.inf
    # os dois parafusos: até 3,5·b cada um, e as duas larguras não se somam uma sobre a outra
    b = max(abs(centro - y) - tw / 2 if apoio.forma == "I" else 500 * apoio.b - tw + abs(centro), 1.0)
    puxa = (-y, e if e < 3.5 * b else 0.0, n * 3.5 * b)
    saida.append(mesa(m, puxa, (500 * poste.h, min(1000 * poste.b + 2 * t, 2 * meia[0])), d, apoio, centro, u_para_fora, aco_do_apoio))
    for esp, fu, lf in ((t, aco.fu, meia[1] - y - furo / 2), (tf, aco_do_apoio.fu, 500 * apoio.b - abs(centro - y) - furo / 2)):
        c = lg.contato(fv, lf, d, esp, fu)
        saida.append(Conferencia("Pressão no furo do montante", c.item, c.sd, c.rd, passos=c.passos))
    return saida


def montante_na_alma(m: float, h: float, col: float, fila: float, meia: float, t: float, diametro: str, poste, perna: float, fw: float, aco: Aco, apoio,
                     aco_do_apoio: Aco) -> list[Conferencia]:
    """D-3728: o montante soldado numa placa em pé, com quatro parafusos nas costas do U a ±`col` e ±`fila` do centro; `meia` altura da placa. `m` em kN·m e `h` em
    kN, no centro dela: o momento é um binário entre as duas filas, e `h` puxa os quatro por igual."""
    from estructo.aco.fabricacao import PARAFUSOS
    d, _furo, _porca = PARAFUSOS[diametro]
    ft = h / 4 + 1000 * m / (2 * fila) / 2
    w = (2 * meia) ** 2 / 3                                                      # dois filetes em pé, um de cada lado do tubo
    b = col - 500 * poste.b
    saida = [cordao("Solda do montante", 1e6 * m / w + 1000 * h / (4 * meia), perna, fw, Passo("M", m, "kN·m"), Passo("H", h, "kN"), Passo("W da linha", w, "mm²"))]
    c = lg.tracao(ft, d, lg.classe("ASTM A325"))
    saida.append(Conferencia("Parafusos do montante", c.item, ft, c.rd, passos=(Passo("M", m, "kN·m"), Passo("H", h, "kN"), Passo("entre filas", 2 * fila, "mm"), *c.passos)))
    saida.append(placa_rigida("Flexão da placa do montante", t, b, min(1.75 * b, meia - fila) + min(1.75 * b, fila), d, ft, aco.fu))
    # a alma, de mesa a mesa: o binário e a força de lado nas duas filas, numa faixa espalhada a 45° dos parafusos até a mesa
    tw, vao, fy = 1000 * apoio.tw, 1000 * (apoio.h - apoio.tf), aco_do_apoio.fy
    da_mesa = max(vao / 2 - fila, 0.0)
    larg = 2 * col + 2 * da_mesa
    msd = (1000 * m / vao + h / 2) * da_mesa / 1e3
    saida.append(Conferencia("Flexão da alma do apoio", "5.4.2", msd, larg * tw * tw / 4 * fy / GAMA_A1 / 1e6, "kN·m", passos=(
        Passo("da fila à mesa", da_mesa, "mm"), Passo("largura", larg, "mm"), Passo("tw", tw, "mm"), Passo("fy", fy, "MPa"))))
    # a porca contra a alma fina: 0,6·π·dm·t·fu/γa2, EN 1993-1-8, Tabela 3.4, com dm = 1,5·db, menor que o da porca
    saida.append(Conferencia("Alma do apoio atravessada pela porca", "EN 1993-1-8, Tabela 3.4", ft, 0.6 * math.pi * 1.5 * d * tw * aco_do_apoio.fu / lg.GAMA_A2 / 1e3, passos=(
        Passo("dm", 1.5 * d, "mm"), Passo("tw", tw, "mm"), Passo("fu", aco_do_apoio.fu, "MPa"))))
    return saida


def placa_no_concreto(m: float, vq: float, furos: list[tuple[float, float]], meia: tuple[float, float], t: float, diametro: str, poste, aco: Aco,
                      bloco: tuple[float, float, float], fck: float, embutimento: float) -> list[Conferencia]:
    """Quatro parabolts; os dois do lado de quem usa puxam. `bloco`: mm, da viga: largura e comprimento centrados na placa e altura."""
    d = PARABOLT[diametro]
    cat = anc.PARABOLTS[d]
    a = anc.Ancoragem(anc.PARABOLT, d, anc.ACOS[anc.PARABOLT][0], min(cat.hef, embutimento), nrk_p=cat.nrk_p[1], fendilhamento=False)
    y = max(abs(q[1]) for q in furos)
    dentro = [q for q in furos if q[1] < 0.0]
    z = y + 500 * poste.h
    ft = 1000 * m / z / len(dentro)
    nomes = {f"C{k}": q for k, q in enumerate(furos, 1)}
    base = bp.Base("PL", 2 * meia[1], 2 * meia[0], t, bloco[0], bloco[1], bloco[2], fck, 0.0, bp.ARRUELAS,
                   [bp.Chumbador(k, np.array([q[1], q[0], 0.0]) / 1000, ("PL",), d, a.hef, a) for k, q in nomes.items()], ancoragem=a)
    e = bp.EsforcoBase(1000 * m / z, (0.0, 0.0), 0.0, 0.0, np.zeros(0), {k: (ft if q in dentro else 0.0, vq / len(furos)) for k, q in nomes.items()}, vq,
                       {k: (vq / len(furos), 0.0) for k in nomes})
    saida = [Conferencia("Chumbadores: " + c.titulo[0].lower() + c.titulo[1:], c.item, c.sd, c.rd, c.unidade, c.maximo, c.passos)
             for _g, _n, c in anc.verificar(base, e)]
    saida += [Conferencia("Chumbadores: " + c.titulo[0].lower() + c.titulo[1:], c.item, c.sd, c.rd, c.unidade, c.maximo, c.passos)
              for _n, c in anc.disposicoes(base) if not c.ok]
    return [*saida, _da_placa(ft, furos, meia, t, d, poste, aco)]


def suporte_do_corrimao(f: float, braco: float, larg: float, t: float, aco: Aco, perna: float, fw: float) -> list[Conferencia]:
    """O L que segura o corrimão mais baixo, com a força horizontal no eixo do tubo, a `braco` mm do eixo do trecho deitado, e a solda dele no
    montante, no contorno; `f` em kN."""
    w = t * larg + larg ** 2 / 3
    return [cordao("Solda do suporte do corrimão", 1000 * f * braco / w + 1000 * f / (2 * (t + larg)), perna, fw, Passo("F", f, "kN"), Passo("W da linha", w, "mm²")),
            Conferencia("Suporte do corrimão", "5.4.2", f * braco / 1000, t * larg ** 2 / 4 * aco.fy / GAMA_A1 / 1e6, "kN·m", passos=(
        Passo("F", f, "kN"), Passo("braço", braco, "mm"), Passo("largura", larg, "mm"), Passo("t", t, "mm")))]


# ------------------------------------------------------------------------------------------------ das peças do modelo
def _lugares_na_placa(grupo, chapa) -> tuple[list[tuple[float, float]], tuple[float, float]]:
    """Os parafusos em (ao longo da viga, de través), mm do eixo do montante, que passa na origem da placa, com o
    lado de quem usa em y negativo; e metade dos lados da placa."""
    eixo = np.asarray(chapa.origem, float)
    u, w = np.asarray(chapa.u, float), np.asarray(chapa.v, float)
    furos = [(1000 * float((np.asarray(p) - eixo) @ u), 1000 * float((np.asarray(p) - eixo) @ w)) for p in grupo.lugares]
    if sum(q[1] for q in furos) > 1.0:
        furos = [(x, -y) for x, y in furos]
    xs, ys = zip(*chapa.contorno)
    return [(round(x, 3), round(y, 3)) for x, y in furos], (500 * (max(xs) - min(xs)), 500 * (max(ys) - min(ys)))


def para_fora(apoio, furos) -> np.ndarray | None:
    """O rumo, em planta, do lado oposto ao de quem usa. Nas longarinas de escada a macro sabe; na mesa do I, é o oposto aos parafusos."""
    w = np.array([-apoio.rumo[1], apoio.rumo[0], 0.0])
    if apoio.lado:
        return -apoio.lado * w
    if furos is not None and float(np.linalg.norm(furos[:2])) > 0.001:
        return -math.copysign(1.0, float(furos @ w)) * w
    return None


def do_montante(edificio, c, v: dict, chave: str, montante, apoio, m: float, vq: float, leva: float, pecas: dict, aco_do_perfil,
                gama: float, no_suporte: float = 0.0) -> tuple[list[Conferencia], list[str]]:
    """As conferências da base de um montante e o que ficou sem conferir. `pecas`: as chapas, parafusos e soldas por id. `no_suporte`: m de corrimão no
    suporte da ponta, onde o mais baixo passa em balanço."""
    from estructo.aco.materiais import aco as buscar_aco
    antes, _m, k = chave.rpartition("M")
    poste, aco = secao(montante.perfil), buscar_aco(v["aco"])
    placa, grupo = (pecas.get(c.criadas.get(f"{antes}{x}{k}")) for x in ("PL", "PM"))
    saida, falta = [], []
    solda = next((s for i in c.criadas.values() if (s := pecas.get(i)) is not None and hasattr(s, "perna") and (
        s.principal == montante.id if placa is not None else montante.id in s.secundarias) and (placa is None or placa.id in s.secundarias)
        and (placa is not None or s.principal == apoio.id)), None)
    if solda is None:
        falta.append("a solda do montante não está no modelo")
    elif poste.forma not in ("TR", "TC", "I", "U", "Ue"):
        falta.append(f"solda do montante em {montante.perfil}")
    else:
        from estructo.aco.conjuntos_soldados import perna_minima
        perna = solda.perna or perna_minima(edificio, solda.principal, solda.secundarias)
        saida.append(solda_do_montante(m, vq, poste, perna, eletrodo(solda.eletrodo)))
    do_aco = secao(apoio.perfil) if apoio.perfil else None
    if apoio.costas:
        if placa is None or grupo is None or solda is None or len(grupo.lugares) != 4:
            return [], ["a placa, os quatro parafusos ou a solda do montante não estão no modelo"]
        furos = [(abs(x), abs(y)) for x, y in _lugares_na_placa(grupo, placa)[0]]
        meia = _lugares_na_placa(grupo, placa)[1][1]
        return montante_na_alma(m, vq, min(x for x, _y in furos), min(y for _x, y in furos), meia, placa.espessura, grupo.diametro, poste, perna, eletrodo(solda.eletrodo), aco,
                                do_aco, aco_do_perfil(apoio.perfil)), []
    pe = np.asarray(montante.inicio, float)
    fora = para_fora(apoio, np.mean(grupo.lugares, axis=0) * (1.0, 1.0, 0.0) - pe * (1.0, 1.0, 0.0) if grupo is not None else None)
    # do meio da mesa ao montante, para fora; sem saber o lado, valem os dois
    lados = [fora] if fora is not None else [s * np.array([-apoio.rumo[1], apoio.rumo[0], 0.0]) for s in (1.0, -1.0)]
    centros = [1000 * float((pe - apoio.a) @ w) for w in lados]
    ponta = True if apoio.lado else None                     # a longarina U da escada tem as costas para os degraus
    if do_aco is not None and (do_aco.mesas or do_aco.forma == "T"):
        falta.append(f"mesa do {apoio.perfil} em que o montante se prende")
    elif placa is not None and grupo is not None:
        t = placa.espessura
        furos, meia = _lugares_na_placa(grupo, placa)
        if do_aco is not None:
            for centro in centros:
                saida += placa_no_aco(m, vq, furos, meia, t, grupo.diametro, poste, aco, do_aco, aco_do_perfil(apoio.perfil), centro, ponta)
        elif PARABOLT.get(grupo.diametro) is None:
            falta.append(f"chumbadores de {grupo.diametro}: não há dado de catálogo para eles")
        else:
            saida += placa_no_concreto(m, vq, furos, meia, t, grupo.diametro, poste, aco, *_viga(edificio, apoio, placa), grupo.embutimento)
    elif do_aco is None or placa is not None or v["fixacao"] == cj.COM_PLACA:
        falta.append("a placa ou os parafusos do montante não estão no modelo")
    elif do_aco.forma in ("I", "U", "Ue"):
        h, b = 500 * poste.h, 1000 * poste.b
        saida += [mesa(m, (-h, b), (h, b), 0.0, do_aco, centro, ponta, aco_do_perfil(apoio.perfil)) for centro in centros]
    else:
        falta.append(f"parede do {apoio.perfil} sob o montante")
    saida += do_suporte_do_corrimao(c, v, chave, montante, apoio, leva, pecas, gama, no_suporte, falta)
    return saida, falta


def do_suporte_do_corrimao(c, v: dict, chave: str, montante, apoio, leva: float, pecas: dict, gama: float, no_suporte: float, falta: list[str]) -> list[Conferencia]:
    """O L que segura o corrimão mais baixo no montante."""
    from estructo.aco.materiais import aco as buscar_aco
    antes, _m, k = chave.rpartition("M")
    poste, aco, saida = secao(montante.perfil), buscar_aco(v["aco"]), []
    suporte = pecas.get(c.criadas.get(f"{antes}CS{k}"))
    if suporte is not None:
        from estructo.modelo.macros_guarda_corpo import ALTURA_DO_SUPORTE, HASTE_DO_SUPORTE
        d = apoio.b - apoio.a
        inclina = float(np.linalg.norm(d) / np.linalg.norm(d[:2]))               # o L fica abaixo do tubo, na vertical
        saida += suporte_do_corrimao(gama * v["horizontal"] * max(leva, no_suporte), 500 * secao(v["corrimao"]).h * inclina + ALTURA_DO_SUPORTE - HASTE_DO_SUPORTE / 2, HASTE_DO_SUPORTE,
                                     suporte.espessura, aco, lg.perna_minima(min(suporte.espessura, 1000 * poste.tw)), eletrodo("E70XX"))
    elif v["corrimao_baixo"] == cj.NA_ESCADA and apoio.lado:
        falta.append("o suporte do corrimão mais baixo não está no modelo")
    return saida


def _viga(edificio, apoio, placa) -> tuple[tuple[float, float, float], float]:
    """((largura, comprimento, altura) do concreto centrado na placa, mm; fck) da viga de apoio. A ponta da viga que chega a um pilar não é borda."""
    pav, viga = next((p, x) for p in edificio.pavimentos for x in p.vigas if x.id == apoio.id)
    centro = np.asarray(placa.origem, float)
    d = apoio.rumo
    w = np.array([-d[1], d[0], 0.0])
    fora = abs(float((centro - apoio.a) @ w))
    pontas = [abs(float((centro - p) @ d)) if min((math.dist(p[:2], (q.x, q.y)) for q in edificio.pilares), default=math.inf) > JUNTO_DO_PILAR else 10.0
              for p in (apoio.a, apoio.b)]
    fck = edificio.fck_protendido(pav) if viga.protensao != "Não" else edificio.fck_do_pavimento(pav)
    return (1000 * (apoio.largura - 2 * fora), 2000 * min(pontas), 2000 * apoio.alto), fck
