"""AS.11f: a força no corrimão da escada de longarina central, do montante à ponta do degrau, ao suporte, ao tubo, ao pé e ao topo (D-4444 e D-4445). Sem Qt.

Entradas em mm, forças em kN e momentos em kN·m, salvo nota."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.aco import degraus_da_escada as dc
from estructo.aco import ligacoes as lg
from estructo.aco import ligacoes_escada as le
from estructo.aco.barras import Passo
from estructo.aco.corrimao_na_escada import PSI0
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import GAMA_A1, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import degraus_da_escada as dg
from estructo.modelo import guarda_corpo_na_central as gn
from estructo.modelo import macros_escada_central as mc

FORCA = "Força no corrimão"


# ------------------------------------------------------------------------------------------------ o montante na ponta do degrau de aço
def braco_do_contato(area: float, largura: float, d: float) -> float:
    """mm, dos parafusos ao centro da compressão, com as placas encostadas numa faixa de `largura` a partir da borda apertada: linha neutra elástica, x²·b/2 = A·(d − x), e a compressão
    a x/3 da borda. `d`: da borda aos parafusos; `area`: a deles."""
    k = area / largura
    return d - (math.sqrt(k * k + 2 * k * d) - k) / 3


def na_ponta(m: float, h: float, a: gn.Placa, t: float, diametro: str, poste, perna: float, fw: float, aco: Aco) -> list[Conferencia]:
    """`m`: na borda de baixo do degrau; `h`: a força. Empurrado para fora, o montante aperta embaixo e puxa a fila de cima; para dentro, o contrário. Conta só a fila mais longe do contato."""
    from estructo.aco.fabricacao import PARAFUSOS
    d, _furo, _porca = PARAFUSOS[diametro]
    area, contato = 2 * math.pi * d * d / 4, gn.T_NERVURA + 2 * t
    z = min(braco_do_contato(area, contato, x) for x in (max(a.filas), a.de_dentro - min(a.filas)))
    ft = 1000 * m / z / 2
    c = lg.combinados(ft, 0.0, d, lg.classe("ASTM A325"))
    comuns = (Passo("M", m, "kN·m"), Passo("z", z, "mm"))
    saida = [Conferencia("Parafusos do montante", c.item, ft, ft / math.sqrt(c.sd) if c.sd else 1.0, passos=(*comuns, Passo("força num parafuso", ft, "kN")))]
    # largura que cada parafuso leva, na vertical: até a borda e até meio caminho da outra fila
    for titulo, esp, b, alto in (("Flexão da placa do montante", t, a.coluna - 500 * poste.b, a.alto), ("Flexão da placa de dentro do degrau", a.t_dentro, a.coluna - gn.T_NERVURA / 2, a.de_dentro)):
        def leva(x, alto=alto, b=b):
            outra = [abs(x - y) / 2 for y in a.filas if y != x]
            return min(1.75 * b, outra[0] if outra and x > min(a.filas) else x) + min(1.75 * b, outra[0] if outra and x < max(a.filas) else alto - x)
        saida.append(le.placa_rigida(titulo, esp, b, min(map(leva, a.filas)), d, ft, aco.fu))
    q = 1e6 * m / (a.alto ** 2 / 3) + 1000 * h / (2 * a.alto)                    # dois filetes em pé, um de cada lado do tubo
    saida.append(le.cordao("Solda do montante", q, perna, fw, *comuns, Passo("H", h, "kN"), Passo("comprimento", a.alto, "mm")))
    return saida


def da_nervura(m: float, h: float, a: gn.Placa, r: mc.Central, livre: float, d: float, perna: float, perna_no_assento: float, fw: float, aco: Aco) -> list[Conferencia]:
    """A nervura que leva `m` da placa de dentro ao assento, em balanço de `livre` mm, sem a ajuda do piso; em cima do assento ela é mais baixa. `d`: do parafuso do suporte."""
    from estructo.aco.escada_central import chapa_em_pe
    t, alto, larg = gn.T_NERVURA, a.de_dentro, 1000 * r.larg
    _i, rd, passos = chapa_em_pe(alto, t, livre, aco)
    fd = aco.fy / GAMA_A1
    normal = 1000 * h / (t * alto * fd)
    baixa = alto - 1000 * (mc.REBAIXO + r.ts)
    no_assento = t * baixa ** 2 / 4 * fd / 1e6
    comuns = (Passo("M", m, "kN·m"), Passo("H", h, "kN"))
    saida = [Conferencia("Nervura do degrau", "5.5.1.2", m / rd + normal, 1.0, "", passos=(*comuns, Passo("altura", alto, "mm"), Passo("t", t, "mm"), Passo("balanço", livre, "mm"), Passo("MRd", rd, "kN·m"), *passos)),
             Conferencia("Nervura do degrau no assento", "5.5.1.2", m / no_assento + 1000 * h / (t * baixa * fd), 1.0, "", passos=(*comuns, Passo("altura", baixa, "mm"), Passo("MRd", no_assento, "kN·m")))]
    saida.append(le.cordao("Solda da nervura na placa de dentro", 1e6 * m / (alto ** 2 / 3) + 1000 * h / (2 * alto), perna, fw, *comuns, Passo("comprimento", alto, "mm")))
    saida.append(le.cordao("Solda da nervura no assento", 1e6 * m / (larg ** 2 / 3) + 1000 * h / (2 * larg), perna_no_assento, fw, *comuns, Passo("comprimento", larg, "mm")))
    # a nervura corre no meio do assento, entre os parafusos do suporte, que levam o momento em binário
    fila, b = 1000 * r.fila, 1000 * r.furo - t / 2
    ft = 1000 * m / (2 * fila) / 2
    saida.append(le.placa_rigida("Flexão do assento na nervura", 1000 * r.ts, b, min(1.75 * b, 1000 * mc.DE_LADO) + min(1.75 * b, fila), d, ft, aco.fu))
    return saida


# ------------------------------------------------------------------------------------------------ na prancha de madeira
def na_prancha(m: float, h: float, a: dict, diametro: str, classe: str, poste, perna: float, fw: float, aco: Aco, madeira: dc.Madeira, prancha: float) -> list[Conferencia]:
    """A placa deitada embaixo da prancha: duas filas de parafusos, uma puxa e a outra aperta a madeira. O montante fica fora da prancha e a placa trabalha em balanço dele até ela."""
    from estructo.aco.fabricacao import PARAFUSOS
    d, furo, _porca = PARAFUSOS[diametro]
    z, t = a["filas"][1] - a["filas"][0], a["t"]
    ft, fv = 1000 * m / z / 2, h / 4
    comuns = (Passo("M", m, "kN·m"), Passo("H", h, "kN"), Passo("entre as filas", z, "mm"))
    c = lg.combinados(ft, fv, d, lg.classe(classe))
    arruela, pino = dc.no_piso_de_madeira(madeira, d, furo), dc.pino(madeira.classe, madeira.umidade, prancha, d, lg.classe(classe).fub, a["filas"][0])
    larg = min(1000 * poste.b + 2 * t, 2 * a["meia"])
    faixa = 2 * (a["dentro"] - a["filas"][1])
    return [Conferencia("Parafusos do montante", c.item, c.sd, c.rd, "", passos=(*comuns, *c.passos)),
            Conferencia("Parafuso do montante na prancha", "EN 1995-1-1, 8.5", ft / arruela + fv / pino, 1.0, "", passos=(*comuns, Passo("arruela", arruela, "kN"), Passo("pino", pino, "kN"))),
            Conferencia("Apoio da prancha na placa do montante", "NBR 7190-1, 6.2", 1e6 * m / z / (faixa * 2 * a["meia"]), madeira.fc90d, "MPa", passos=(*comuns, Passo("faixa", faixa, "mm"), Passo("largura", 2 * a["meia"], "mm"))),
            Conferencia("Flexão da placa do montante", "5.4.2", m, larg * t * t / 4 * aco.fy / GAMA_A1 / 1e6, "kN·m", passos=(*comuns, Passo("largura", larg, "mm"), Passo("t", t, "mm"))),
            le.solda_do_montante(m, h, poste, perna, fw)]


# ------------------------------------------------------------------------------------------------ das peças do modelo
def do_montante(edificio, c, v: dict, chave: str, apoio, m: float, h: float, pecas: dict, montante) -> tuple[list[Conferencia], list[str]]:
    """As conferências da ponta do degrau com o montante `chave` e o que ficou sem conferir."""
    from estructo.aco.escadas import _solda
    from estructo.aco.fabricacao import PARAFUSOS
    antes, _m, k = chave.rpartition("M")
    p, poste, aco = apoio.na_ponta, secao(montante.perfil), buscar_aco(v["aco"])
    n = min(p.r.s.degraus, key=lambda g: abs(p.r.meio(g) - float((np.asarray(montante.inicio) - p.r.s.O) @ p.r.s.d))).k
    nomes = [f"{antes}{x}{k}" for x in ("PL", "PM", "SM", *(() if p.madeira else ("PD", "SP")))] + ([] if p.madeira else [f"{x}{n}" for x in ("NV", "SN", "SV")])
    if any(c.criadas.get(x) not in pecas for x in nomes):
        return [], ["uma placa, a nervura do degrau, os parafusos ou a solda do montante não estão no modelo: aplique a macro de novo"]
    perna, fw = _solda(edificio, pecas, c.criadas[f"{antes}SM{k}"])
    if p.madeira:
        return na_prancha(m, h, gn.na_prancha(v), v["diametro"], dg.classe_do_parafuso(p.v), poste, perna, fw, aco, dc.Madeira(p.v["madeira"], p.v["umidade"]), p.v["prancha"]), []
    a, s = gn.placa(v, p.v), p.r.s
    livre = 1000 * (s.largura / 2 - p.r.b / 2 - p.r.ts)
    feitas = na_ponta(m, h, a, v["t_placa"], v["diametro"], poste, perna, fw, aco)
    return feitas + da_nervura(m, h, a, p.r, livre, PARAFUSOS[p.v["diametro"]][0], _solda(edificio, pecas, c.criadas[f"SN{n}"])[0], _solda(edificio, pecas, c.criadas[f"SV{n}"])[0], fw, aco), []


# ------------------------------------------------------------------------------------------------ na escada
@dataclass
class NaEscada:
    """A força de cálculo num lado do guarda-corpo, vista da escada; m, a partir do pé dela."""
    postes: list[tuple[float, float, float]]                 # (x, kN, cota do corrimão)
    cotas: list[float]                                       # da face de cima do degrau de cada um
    peso: float = 0.0                                        # kN·m que o peso do guarda-corpo, na ponta do degrau, acrescenta em cada montante
    peso_no_tubo: float = 0.0                                # o mesmo, menos o do lado oposto

    def momento(self, z: float) -> tuple[float, float]:
        """(kN·m, kN) do montante que mais tomba o degrau dele, `z` m abaixo da face de cima do degrau."""
        return max((h * (alto - c + z) + self.peso, h) for (_x, h, alto), c in zip(self.postes, self.cotas))

    def no_tubo(self, r: mc.Central) -> NoTubo:
        """Por estática, com a força e o momento de cada montante levados ao eixo do tubo, em nível."""
        x0, x1 = r.pe, r.s.nos[-1][0]
        x = np.array([q[0] for q in self.postes])
        h = np.array([q[1] for q in self.postes])
        antes = x <= x0                                      # o montante antes do pé do tubo descarrega na placa do pé
        t = h * (np.array([q[2] for q in self.postes]) - np.where(antes, r.da_placa, r.eixo(x))) + self.peso_no_tubo
        parte = np.clip((x - x0) / (x1 - x0), 0.0, 1.0)
        no_topo, do_topo, comp = float(t @ parte), float(h @ parte), (x1 - x0) * r.inclina
        # simplesmente apoiado, em cada montante
        momentos = [r.inclina * (do_topo * (x1 - a) - float(h @ np.maximum(np.minimum(x, x1) - a, 0.0))) for a in np.clip(x, x0, x1)]
        return NoTubo(float(t[antes].sum()), float(t[~antes].sum()) - no_topo, no_topo, float(h.sum()) - do_topo, do_topo, max(momentos),
                      comp * float(h @ (parte * (1 - parte) ** 2)), comp * float(h @ (parte ** 2 * (1 - parte))))


@dataclass(frozen=True)
class NoTubo:
    """kN·m em torno do eixo da escada em planta e kN de través, nas pontas do tubo; `momento`: o maior que o dobra para o lado."""
    na_placa: float                                          # dos montantes que descarregam direto na placa do pé
    torcao_no_pe: float
    torcao_no_topo: float
    traves_no_pe: float
    traves_no_topo: float
    momento: float
    engaste_no_pe: float                                     # da força de través, na barra biengastada: P·a·b²/L² e P·a²·b/L²
    engaste_no_topo: float


def juntas(do_corrimao: float, da_carga: float) -> float:
    """NBR 8681: a ação variável que não é a principal entra com ψ0."""
    return max(do_corrimao + PSI0 * da_carga, PSI0 * do_corrimao + da_carga)


def nas_pontas(q: NoTubo, um_lado: tuple[float, float], seno: float, comprimento: float, gj_ei: float) -> list[tuple[tuple[float, float, float], tuple[float, float, float]]]:
    """[(pé, topo)], cada um (kN·m em torno do eixo em planta, kN·m em torno da vertical, kN de través): o que as pontas do tubo inclinado entregam com as duas livres para girar em torno da vertical,
    as duas presas, só o pé preso e só o topo preso (D-4445). `um_lado`: a torção da sobrecarga de um lado no pé e no topo; `gj_ei`: a rigidez do tubo à torção sobre a de flexão de lado.

    A biengastada tem em cada ponta a torção ao longo do tubo e, no outro eixo, o engaste da força de través; o momento repartido em torno do eixo em planta não a dobra, só dá forças de través.
    Soltar uma ponta em torno da vertical, sem deixá-la girar em torno do eixo em planta, é girá-la até o momento dela ali zerar, pela rigidez da barra."""
    c = math.sqrt(1 - seno ** 2)
    torcoes = (juntas(q.torcao_no_pe, um_lado[0]), juntas(q.torcao_no_topo, um_lado[1]))
    simples, toda = (q.traves_no_pe, q.traves_no_topo), juntas(q.torcao_no_pe + q.torcao_no_topo, sum(um_lado))
    presas = np.array([torcoes[0] * c, -q.engaste_no_pe, torcoes[1] * c, q.engaste_no_topo])                # do pé e do topo: ao longo do tubo e no outro eixo
    # EI/L em evidência: a torção gira as pontas uma contra a outra; a flexão, 4 na ponta girada e 2 na outra
    rigidez = np.array([[gj_ei, 0, -gj_ei, 0], [0, 4, 0, 2], [-gj_ei, 0, gj_ei, 0], [0, 2, 0, 4]])
    vertical = np.array([[seno, c, 0, 0], [0, 0, seno, c]])                       # o eixo vertical de cada ponta
    saida = []
    for soltas in ((0, 1), (), (1,), (0,)):
        r, z = presas, vertical[list(soltas)]
        if soltas:
            r = r - rigidez @ z.T @ np.linalg.solve(z @ rigidez @ z.T, z @ r)
        binario = (toda * seno + r[1] + r[3]) / comprimento
        saida.append(tuple((abs(float(c * a - seno * n)), abs(float(seno * a + c * n)), abs(float(v + sinal * binario))) for a, n, v, sinal in ((*r[:2], simples[0], -1), (*r[2:], simples[1], 1))))
    return saida


def ao_longo_do_tubo(estados, seno: float) -> float:
    """A torção em torno do eixo em planta que dá no tubo a maior das pontas, somadas as partes dos dois eixos no eixo dele."""
    return max(no_plano + de_pe * seno / math.sqrt(1 - seno ** 2) for estado in estados for no_plano, de_pe, _v in estado)


def na_escada(edificio, escada, r: mc.Central, barras: dict, gama: float, gama_g: float = 0.0) -> list[NaEscada]:
    """Um por lado do guarda-corpo da escada: um lado de cada vez, porque os dois empurrados para fora se anulam no tubo. `gama_g`: do peso dele, que com um lado só também torce o tubo."""
    from estructo.cargas import forca_no_corrimao as fc
    from estructo.cargas.guarda_corpos import peso_da_macro
    from estructo.modelo.ligacoes_modelo import dos_perfis
    minhas, saida, s = set(escada.barras.values()), [], r.s
    macros = [c for c in edificio.conjuntos_metalicos if c.tipo == cj.GUARDA_CORPO and minhas.intersection(c.base)]
    cortes = dos_perfis(edificio) if macros else {}
    for c in macros:
        q = gama * cj.conferir(cj.GUARDA_CORPO, c.parametros)["horizontal"]
        por_lado: dict[int, NaEscada] = {}
        for m in fc.montantes(edificio, c, barras, cortes).lista:
            if m.apoio is None:
                continue
            p = np.asarray(m.barra.inicio, float) - s.O
            x = float(p @ s.d)
            lado = por_lado.setdefault(m.apoio.lado, NaEscada([], [], abs(float(p @ s.w))))
            lado.postes.append((x, q * m.leva, float(m.barra.fim[2] - s.O[2])))
            lado.cotas.append(min(s.degraus, key=lambda g: abs(r.meio(g) - x)).z)
        peso = gama_g * peso_da_macro(c, barras, {x.id: x for x in edificio.chapas_metalicas})
        for lado in por_lado.values():
            lado.peso *= peso / len(por_lado) / len(lado.postes)
            lado.peso_no_tubo = lado.peso if len(por_lado) == 1 else 0.0
        saida += por_lado.values()
    return saida
