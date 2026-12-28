"""Macro da escada de longarina central (AS.11d, D-4347): um tubo só, no eixo, com cada degrau em balanço para os dois lados dele. Sem Qt.

Cada degrau assenta num suporte: duas chapas em pé, soldadas por fora nas paredes laterais do tubo, e uma deitada em cima delas. O degrau de aço tem embaixo uma chapa de
assento, soldada nas frentes dele e parafusada no suporte; a prancha de madeira se parafusa direto. O traçado é o da escada reta (`macros_escada.tracado`). Contas em metros;
as chapas, em milímetros."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import degraus_da_escada as dg
from estructo.modelo import macros_escada as me
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras
from estructo.modelo.perfis_metalicos import perfil

FOLGA = 0.005                            # m, do tubo ao degrau que passa por cima dele e do último degrau à viga
REBAIXO = 0.008                          # m, da borda de baixo das frentes ao assento, para o filete dele
JUNTO_DA_FRENTE = 0.012                  # m, de cada lado, da frente do degrau à chapa do suporte: o filete do assento
BORDA = 0.035                            # m, do parafuso do suporte à borda, ao longo da escada
ENTRE_CHUMBADORES = 0.095                # m, no mínimo, ao longo da placa do pé: o do catálogo do de 3/4"
MAIS_LARGA = 0.030                       # m, de cada lado, na placa do pé: o braço dos chumbadores contra a torção do corrimão (D-4445)
LADO_NO_TOPO = 0.160                     # m, a mesma coisa na chapa chumbada na viga de concreto (D-4447)
DA_BORDA_DA_VIGA = 0.190                 # m, dos chumbadores dela ao alto e ao fundo da viga, que a torção do corrimão rompe
ABAIXO_DO_ALTO = 0.050                   # m, do alto da chapa a eles: a chave embaixo do último degrau, quando ele fica um espelho abaixo do piso
ENTRE_AS_FILAS = (0.170, 0.200)          # m, na altura: o menor e o maior
CANTO = 0.020                            # m, o arredondado do canto do tubo, em que a chapa em pé não encosta
DE_LADO = 0.030                          # m, a mesma, de través
ATRAS = 0.001                            # m, do degrau de baixo à chapa em pé
SOBREPOE = 0.060                         # m, na vertical: quanto a chapa em pé desce na parede do tubo
MADEIRA_PASSA = 0.030                    # m, da borda da prancha ao suporte
NO_TOPO = 0.035                          # m, do parafuso do topo à borda
LANCE_MAXIMO = 3.20                      # m, sem patamar
Z = np.array([0.0, 0.0, 1.0])


@dataclass
class Central:
    """A geometria do suporte e do tubo, em m; x a partir do pé."""
    s: me.Escada
    baixo: float                         # da face de cima do degrau ao alto do tubo na borda de trás dele
    h: float                             # do tubo
    b: float
    ts: float                            # chapas do suporte
    comp: float                          # do suporte, ao longo da escada
    larg: float                          # dele, de través
    fila: float                          # do eixo aos parafusos, de través
    furo: float                          # do meio do suporte aos parafusos, ao longo
    sob: float                           # da face de cima do degrau ao alto do suporte
    da_placa: float                      # do piso à face de cima da placa do pé

    @property
    def rampa(self) -> float:
        return self.s.rampa

    @property
    def inclina(self) -> float:
        return math.hypot(1.0, self.rampa)

    def alto(self, x: float) -> float:
        """z da face de cima do tubo."""
        return self.rampa * x - self.baixo

    def eixo(self, x: float) -> float:
        return self.alto(x) - self.h / 2 * self.inclina

    @property
    def pe(self) -> float:
        """x em que o eixo do tubo chega ao piso."""
        return (self.baixo + self.h / 2 * self.inclina) / self.rampa

    def encosta(self, g: me.Degrau) -> bool:
        """A chapa em pé alcança o tubo; a do primeiro degrau, curta, fica só na placa do pé."""
        return g is not self.s.degraus[0] or self.meio(g) + self.comp / 2 > (self.da_placa + self.baixo + CANTO * self.inclina) / self.rampa + 0.005

    def bordas(self, g: me.Degrau) -> tuple[float, float]:
        """x da frente e de trás do degrau; o último para antes da viga ou da chapa chumbada nela."""
        fim = g.x + g.comprimento
        return g.x - self.s.bocel, fim - (FOLGA + self.s.recuo if g is self.s.degraus[-1] else 0.0)

    def meio(self, g: me.Degrau) -> float:
        return sum(self.bordas(g)) / 2

    def chapa_em_pe(self, g: me.Degrau) -> list[tuple[float, float]]:
        """(x, z) do contorno da chapa em pé de um degrau: embaixo ela acompanha o tubo, até perto da placa do pé; a do primeiro assenta nela."""
        meio, alto = self.meio(g), g.z - self.sob - self.ts
        x0, x1 = meio - self.comp / 2, meio + self.comp / 2
        fundo = self.da_placa + (0.0 if g is self.s.degraus[0] else 0.010)
        quebra = (fundo + self.baixo + SOBREPOE) / self.rampa
        pontos = [(x1, max(fundo, self.alto(x1) - SOBREPOE)), (x1, alto), (x0, alto), (x0, max(fundo, self.alto(x0) - SOBREPOE))]
        return [*pontos, (quebra, fundo)] if x0 + 0.002 < quebra < x1 - 0.002 else pontos


def _piso(v: dict) -> float:
    """mm."""
    return v["prancha"] if v["degrau"] == cj.DE_MADEIRA else ps.altura_da_grade(v["grade"]) if v["degrau"] == cj.DE_GRADE else v["espessura"]


def frente(v: dict) -> float:
    """mm: a altura do degrau. A pedida ou a que deixa a cabeça do parafuso do assento dentro dele."""
    if v["degrau"] == cj.DE_MADEIRA:
        return v["prancha"]
    from estructo.aco.fabricacao import PARAFUSOS
    return max(v["frente"], 5.0 * math.ceil((_piso(v) + 1.5 * PARAFUSOS[v["diametro"]][0] + v["t_suporte"] + 1000 * REBAIXO) / 5.0 - 1e-9))


def resolver(c, v: dict, edificio=None) -> Central:
    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    q = perfil(v["longarina"])
    if q.forma != "TR":
        raise ConjuntoInvalido("Longarina: use um tubo quadrado ou retangular")
    madeira, alt, ts = v["degrau"] == cj.DE_MADEIRA, frente(v) / 1000, v["t_suporte"] / 1000
    s = me.tracado(c, {**v, "patamares": cj.SEM_PATAMAR, "patamar": 1.0, "lance_maximo": math.inf}, edificio, alt)
    if s.tan:
        raise ConjuntoInvalido("a escada de longarina central chega no esquadro da viga: marque o topo de frente para ela")
    if s.apoio is not None and not s.apoio.aco:
        s.recuo = v["t_topo"] / 1000
    livre = s.p + s.bocel - s.recuo - FOLGA - (2 * MADEIRA_PASSA if madeira else 2 * (v["espessura"] / 1000 + JUNTO_DA_FRENTE))
    # a chapa em pé fica atrás do degrau de baixo, que passa por dentro do bocel deste
    da_frente = MADEIRA_PASSA if madeira else v["espessura"] / 1000 + JUNTO_DA_FRENTE
    comp = 0.005 * math.floor((livre - 2 * max(0.0, s.bocel + ATRAS - da_frente)) / 0.005 + 1e-9)
    # além das chapas do topo, que passam por fora do suporte
    fila = q.b / 2000 + ts + v["t_topo"] / 1000 + (raio_da_chave(PARAFUSOS[v["diametro"]][0]) + 2.0) / 1000
    sob = alt if madeira else alt - REBAIXO
    r = Central(s, max(alt, sob + ts) + FOLGA, q.h / 1000, q.b / 1000, ts, comp, 2 * (fila + DE_LADO), fila, comp / 2 - BORDA, sob, (v["t_pe"] + v["graute"]) / 1000)
    if comp < 0.14:
        raise ConjuntoInvalido("o piso do degrau é curto para o suporte dele")
    if r.larg > v["largura"] - 0.10:
        raise ConjuntoInvalido("a escada é estreita para esta longarina: use um tubo mais estreito ou alargue os degraus")
    # embaixo do suporte: a arruela, a porca e a ponta do parafuso, que vem de 1/4" em 1/4"
    sobra = (1.5 * PARAFUSOS[v["diametro"]][0] + 12.0) / 1000
    embaixo, em_cima = s.degraus[0].z - sob - ts - r.da_placa, alt - REBAIXO - ts - _piso(v) / 1000
    # e o parafuso inteiro para entrar: por baixo do suporte ou por cima do assento, entre ele e o piso
    if s.degraus[0].z - alt < r.da_placa + 0.010 or embaixo < sobra or not madeira and max(embaixo, em_cima) < 2 * ts + (2.1 * PARAFUSOS[v["diametro"]][0] + 7.0) / 1000:
        raise ConjuntoInvalido("o primeiro degrau não cabe em cima da placa do pé: diminua o graute ou a placa, mude a altura do degrau ou use espelhos mais altos")
    x = r.pe
    s.nos = [(x, 0.0), (fim := s.apoio.eixo if s.apoio else s.L, r.eixo(fim))]
    s.trechos = [("lance", 0)]
    if fim - x < 0.30:
        raise ConjuntoInvalido("a escada é baixa demais para uma longarina central")
    return r


def escada_central(c, v: dict, edificio=None) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    r, saida = resolver(c, v, edificio), _Barras()
    s = r.s
    saida.feito, saida.resumo = Feito(), s.resumo
    saida.feito.de_fora = {s.apoio.id} if s.apoio is not None and s.apoio.aco else set()
    try:
        _montar(r, v, saida)
    except LigacaoInvalida as erro:
        raise ConjuntoInvalido(str(erro)) from None
    if s.H > LANCE_MAXIMO + 1e-6:
        saida.avisos.append("lance de mais de 3,20 m sem patamar, que a NBR 9050 pede: a longarina central não tem patamar.")
    return saida


def _montar(r: Central, v: dict, saida: _Barras) -> None:
    s, f = r.s, saida.feito
    for g in s.degraus:
        _degrau(r, v, f, g)
        _suporte(r, v, f, g)
    (x0, z0), (x1, z1) = s.nos
    a, b = s.ponto(x0, 0.0, z0), s.ponto(x1, 0.0, z1)
    comp, area = math.dist(a, b), sum(g.comprimento for g in s.degraus) * s.largura
    peso = me.peso(f.chapas.values())
    saida.por("LC1", a, b, v["longarina"], bm.LONGARINA_DE_ESCADA, (True, True), carga_permanente=round((peso + area * v["permanente"]) / comp, 6),
              carga_variavel=round(area * v["variavel"] / comp, 6))
    if "LC1" not in saida:
        raise ConjuntoInvalido("a longarina ficou curta demais")
    rumo = (b - a) / comp
    _pe(r, v, f, rumo)
    if s.apoio is None:
        saida.avisos.append("nenhuma viga no topo, no esquadro da escada: a longarina ficou solta ali.")
    elif s.apoio.aco:
        _no_aco(r, v, f, saida, rumo)
    else:
        _no_concreto(r, v, f, saida, rumo)


def _deitada(f, chave: str, s: me.Escada, x0: float, x1: float, meia: float, z: float, t: float, aco: str, grade: str = "") -> None:
    """Chapa deitada de face de cima em `z`, centrada no eixo da escada; as portantes da grade vão de frente a frente do degrau."""
    f.chapa(chave, s.ponto(x0, -meia, z - t / 2000), s.d, s.w, me._ret(x1 - x0, 2 * meia), t, aco)  # noqa: SLF001
    f.chapas[chave].grade = grade


def _degrau(r: Central, v: dict, f, g) -> None:
    s, k, meia, (x0, x1) = r.s, g.k, v["largura"] / 2, r.bordas(g)
    if v["degrau"] == cj.DE_MADEIRA:
        _deitada(f, f"DG{k}", s, x0, x1, meia, g.z, v["prancha"], dg.material(v))
        return
    grade, t, tf, baixo = v["degrau"] == cj.DE_GRADE, _piso(v), v["espessura"] / 1000, g.z - s.alt
    # na grade as chapas em volta sobem até o piso
    dentro = tf if grade else 0.0
    _deitada(f, f"DG{k}", s, x0 + dentro, x1 - dentro, meia - dentro, g.z, t, v["aco"], v["grade"] if grade else "")
    dg.com_relevo(f.chapas[f"DG{k}"], v)
    alto = s.alt if grade else s.alt - t / 1000
    for sufixo, x in (("F", x0 + tf / 2), ("T", x1 - tf / 2)):
        f.chapa(f"DG{k}{sufixo}", s.ponto(x, -meia, baixo), s.w, Z, me._ret(2 * meia, alto), v["espessura"], v["aco"])  # noqa: SLF001
    for sufixo, lado in (("E", 1), ("D", -1)):
        f.chapa(f"DG{k}{sufixo}", s.ponto(x0 + tf, lado * (meia - tf / 2), baixo), s.d, Z, me._ret(x1 - x0 - 2 * tf, alto), v["espessura"], v["aco"])  # noqa: SLF001
    volta = [f"DG{k}{x}" for x in "FTED"]
    f.soldar(f"SDG{k}", f"DG{k}", volta, {"perna": me._perna(v), "lados": ps.DOIS_LADOS}, ps.COMPOSTA)  # noqa: SLF001
    f.soldar(f"SF{k}", f"DG{k}F", volta[2:], {"perna": 0.0, "lados": ps.DOIS_LADOS}, ps.COMPOSTA)
    f.soldar(f"SR{k}", f"DG{k}T", volta[2:], {"perna": 0.0, "lados": ps.DOIS_LADOS}, ps.COMPOSTA)
    _deitada(f, f"AS{k}", s, x0 + tf, x1 - tf, r.larg / 2, g.z - r.sob + r.ts, 1000 * r.ts, v["aco"])
    f.soldar(f"SA{k}", f"AS{k}", volta[:2], {"perna": 0.0, "lados": ps.UM_LADO}, ps.COMPOSTA)


def perna_no_tubo(v: dict) -> float:
    """mm: a espessura da parede do tubo ou da chapa em pé, a menor; as do topo levam a escada inteira por este filete."""
    from estructo.aco.ligacoes import perna_minima
    t = min(perfil(v["longarina"]).tw, v["t_suporte"])
    return max(perna_minima(t), float(math.floor(t)))


def _suporte(r: Central, v: dict, f, g) -> None:
    s, k, meio = r.s, g.k, r.meio(g)
    alto, t = g.z - r.sob, 1000 * r.ts
    _deitada(f, f"SU{k}", s, meio - r.comp / 2, meio + r.comp / 2, r.larg / 2, alto, t, v["aco"])
    contorno = r.chapa_em_pe(g)
    for sufixo, lado in (("E", 1), ("D", -1)):
        O = s.ponto(meio, lado * (r.b + r.ts) / 2, 0.0)
        f.chapa(f"CL{k}{sufixo}", O, s.d, Z, [(1000 * (x - meio), 1000 * z) for x, z in contorno], t, v["aco"])
    em_pe = [f"CL{k}E", f"CL{k}D"]
    f.soldar(f"SS{k}", f"SU{k}", em_pe, {"perna": 0.0, "lados": ps.DOIS_LADOS})
    if r.encosta(g):
        f.soldar(f"SL{k}", "LC1", em_pe, {"perna": perna_no_tubo(v), "lados": ps.UM_LADO})
    # na madeira, da face de cima da prancha; no aço, da do assento
    z = g.z if v["degrau"] == cj.DE_MADEIRA else alto + r.ts
    f.parafusar(f"PI{k}", [s.ponto(meio + i * r.furo, j * r.fila, z) for i in (-1, 1) for j in (-1, 1)], -Z, {"diametro": v["diametro"], "classe": dg.classe_do_parafuso(v)})


def _pe(r: Central, v: dict, f, rumo) -> None:
    """A placa vai da frente do primeiro degrau, que assenta nela, até atrás do tubo, com os chumbadores ao lado dele."""
    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    s, z, t = r.s, r.da_placa, v["t_pe"]
    no_eixo = r.pe + z / r.rampa
    f.cortar("LC1", s.ponto(no_eixo, 0.0, z), s.ponto(no_eixo, 0.0, z) - me.ALEM * rumo, -Z)
    primeiro, meia, chave = s.degraus[0], r.h / 2 * r.inclina / r.rampa, (raio_da_chave(PARAFUSOS[v["chumbador"]][0]) + 2.0) / 1000
    borda = me.DA_BORDA_NO_PE / 1000
    x0, x1 = r.meio(primeiro) - r.comp / 2 - 0.010, no_eixo + meia + 2 * borda
    lado = r.b / 2 + r.ts + chave + MAIS_LARGA
    meia_larg = 0.005 * math.ceil((lado + borda) / 0.005 - 1e-9)
    furos = [max(r.bordas(primeiro)[1] + chave, no_eixo - meia), x1 - borda]
    if furos[1] - furos[0] < 2 * ENTRE_CHUMBADORES:
        raise ConjuntoInvalido("a placa do pé não tem lugar para os chumbadores: use um tubo mais alto")
    f.chapa("PB", s.ponto(x0, -meia_larg, z - t / 2000), s.d, s.w, me._ret(x1 - x0, 2 * meia_larg), t, v["aco"])  # noqa: SLF001
    f.soldar("SB", "LC1", ["PB"], {"perna": 0.0, "lados": ps.CONTORNO})
    f.soldar("SP", "PB", ["CL1E", "CL1D"], {"perna": 0.0, "lados": ps.UM_LADO})
    me._chumbar(f, "CB", [s.ponto(x, j * lado, z) for x in (furos[0], sum(furos) / 2, furos[1]) for j in (-1, 1)], -Z, v, v["graute"])  # noqa: SLF001


def _no_aco(r: Central, v: dict, f, saida: _Barras, rumo) -> None:
    """Duas chapas soldadas na alma da viga e parafusadas, por fora, nas chapas em pé do último degrau, que seguem até elas."""
    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    s, q, g = r.s, r.s.apoio, r.s.degraus[-1]
    z0, t = float(s.O[2]), v["t_topo"]
    furo = q.face - me.FOLGA_NO_TOPO - NO_TOPO
    ponta = furo - (raio_da_chave(PARAFUSOS[v["parafuso_topo"]][0]) + 2.0) / 1000 - r.ts          # do tubo; a tampa fica além dela
    f.cortar("LC1", s.ponto(ponta, 0.0, r.eixo(ponta)), s.ponto(ponta, 0.0, r.eixo(ponta)) + me.ALEM * rumo, s.d)
    alto = min(q.livre[1] - z0 - 0.005, g.z - s.alt - 0.005, g.z - r.sob - r.ts - 0.003)
    baixo = max(q.livre[0] - z0 + 0.005, r.eixo(furo) - r.h / 2 * r.inclina)
    if alto - baixo < 0.115:
        saida.avisos.append("a longarina passa por baixo da viga do topo: a ligação dali não foi criada. Ponha o último degrau no nível do piso ou use uma viga mais alta.")
        return
    n = 2 if alto - baixo < 0.20 else 3
    zs = [baixo + NO_TOPO + (alto - baixo - 2 * NO_TOPO) * j / (n - 1) for j in range(n)]
    # a chapa em pé do último degrau, com o que falta até os parafusos
    meio, fim, fundo = r.meio(g), furo + NO_TOPO, r.eixo(ponta) - r.h / 2 * r.inclina + 0.020
    de_pe = r.chapa_em_pe(g)
    (x1, _z), (_x, cima), _y, (x0, atras) = de_pe[:4]
    contorno = [(x0, cima), (x0, atras), (ponta, min(baixo, fundo)), (fim, baixo), (fim, alto), (x1, alto), (x1, cima)]
    contorno = [p for k, p in enumerate(contorno) if k == 0 or math.dist(p, contorno[k - 1]) > 0.002]
    for sufixo, lado in (("E", 1), ("D", -1)):
        f.chapas[f"CL{g.k}{sufixo}"].contorno = [(round(x - meio, 7), round(z, 7)) for x, z in contorno]
        y = lado * (r.b / 2 + r.ts + t / 2000)
        comp = 1000 * (q.alma - furo + NO_TOPO)
        f.chapa(f"CT{sufixo}", s.ponto(q.alma, y, baixo), s.d, Z, [(-comp, 0.0), (0.0, 0.0), (0.0, 1000 * (alto - baixo)), (-comp, 1000 * (alto - baixo))], t, v["aco"])
        f.soldar(f"SC{sufixo}", q.id, [f"CT{sufixo}"], {"perna": 0.0, "lados": ps.DOIS_LADOS})
        f.parafusar(f"PT{sufixo}", [s.ponto(furo, lado * (r.b / 2 + r.ts), z) for z in zs], -lado * s.w, {"diametro": v["parafuso_topo"], "classe": "ASTM A325"})
    tampa = r.h * r.inclina / 2 - 0.001
    f.chapa("TP", s.ponto(ponta + r.ts / 2, 0.0, r.eixo(ponta)), s.w, Z, [(1000 * i * (r.b / 2 - 0.001), 1000 * j * tampa) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
            1000 * r.ts, v["aco"])
    f.soldar("ST", "LC1", ["TP"], {"perna": 0.0, "lados": ps.CONTORNO})


def _no_concreto(r: Central, v: dict, f, saida: _Barras, rumo) -> None:
    """A chapa chumbada na face da viga. A torção do corrimão chega aos chumbadores pelo braço entre eles: a chapa é mais larga que o tubo e desce abaixo dele (D-4447)."""
    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    s, q, t = r.s, r.s.apoio, v["t_topo"]
    x, z0 = q.face - t / 1000, float(s.O[2])
    f.cortar("LC1", s.ponto(x, 0.0, r.eixo(x)), s.ponto(x, 0.0, r.eixo(x)) + me.ALEM * rumo, s.d)
    meia = r.h / 2 * r.inclina + 0.020
    alto, baixo = min(q.topo - z0, r.eixo(x) + meia), r.eixo(x) - meia
    lado = r.b / 2 + r.ts + (raio_da_chave(PARAFUSOS[v["chumbador"]][0]) + 2.0) / 1000
    if baixo < q.fundo - z0 + 0.02:
        saida.avisos.append("a longarina passa por baixo da viga do topo: a ligação dali não foi criada. Ponha o último degrau no nível do piso ou use uma viga mais alta.")
        return
    topo, fundo = q.topo - z0, q.fundo - z0
    if topo < r.eixo(x) + meia - 0.010:                      # sem lugar para o filete em cima do tubo
        saida.avisos.append("a longarina passa por cima da viga do topo: a ligação dali não foi criada. Suba a viga ou ponha o último degrau mais baixo.")
        return
    # ao lado do tubo a altura dos chumbadores é livre: no meio da viga ou, na viga alta, à distância que basta do alto dela
    entre = min(max(topo - fundo - 2 * DA_BORDA_DA_VIGA, ENTRE_AS_FILAS[0]), ENTRE_AS_FILAS[1])
    de_cima = min(topo - min((topo - fundo - entre) / 2, DA_BORDA_DA_VIGA), alto - ABAIXO_DO_ALTO)
    entre = max(min(entre, de_cima - fundo - DA_BORDA_DA_VIGA), ENTRE_AS_FILAS[0])            # com o tubo mais baixo, sobra menos até o fundo
    baixo = min(baixo, de_cima - entre - me.DA_BORDA_NO_PE / 1000)
    lado = max(lado, min(lado + LADO_NO_TOPO, v["largura"] / 2 - me.DA_BORDA_NO_PE / 1000))
    larg = me._acima(2000 * lado + 2 * me.DA_BORDA_NO_PE)  # noqa: SLF001
    f.chapa("CT", s.ponto(x + t / 2000, 0.0, baixo), s.w, Z, [(-larg / 2, 0.0), (larg / 2, 0.0), (larg / 2, 1000 * (alto - baixo)), (-larg / 2, 1000 * (alto - baixo))], t, v["aco"])
    f.soldar("SC", "LC1", ["CT"], {"perna": 0.0, "lados": ps.CONTORNO})
    me._chumbar(f, "CC", [s.ponto(x, j * lado, z) for z in (de_cima - entre, de_cima) for j in (-1, 1)], s.d, v)  # noqa: SLF001
