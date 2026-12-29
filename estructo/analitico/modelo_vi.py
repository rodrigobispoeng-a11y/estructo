"""VI.2a (ADR-0016): lajes dentro do pórtico, como o Modelo VI do TQS. Sem Qt.

No Modelo VI do TQS («vigas, pilares e lajes discretizados») as barras de laje da grelha de TODAS as plantas entram no
pórtico espacial; as vigas ficam divididas nos nós em que a laje chega (OBRA-10: 681 barras na cobertura, 106 no ático),
com as reduções de rigidez da análise global (NBR 6118, 15.7.3: lajes `inercia_lajes`, vigas como no pórtico). Aqui:

- barras de laje (`grelha_laje`) da grelha de cada planta da transferência, com os nós internos de 6 GL; a seção e a
  torção (divisor G1) da grelha; flexão (Iy) multiplicada por `inercia_lajes` nos conjuntos ELU (ELS integral,
  como as vigas do pórtico, P9); no plano da laje (Iz), a inércia inteira (D-3516);
- nó da grelha sobre uma viga (até 0,50 m do eixo dela no pórtico, que pode ter excentricidade): a barra da viga no
  pórtico é dividida ali (mesma seção, liberações nas pontas originais);
  o nó novo fica na cota da laje e liga ao eixo da viga por offset rígido, como as pontas da viga no pilar (o TQS liga a
  laje à viga nos nós comuns); nó dentro do trecho rígido da viga no pilar: elo rígido ao nó do pilar;
- apoios da grelha nas vigas (`apoio_viga_grelha`) saem: a viga é do pórtico. Apoio de laje em pilar sem viga (G11):
  elo rígido ao nó do pilar na cota (como as barras RIGID do .GRE do TQS);
- apoio da laje no muro integrado: barra curta articulada ao topo do fuste (`ligacao_no_muro`); no não integrado, o
  vínculo fica, com a reação para o cálculo isolado do muro (S.7e2);
- pilar que nasce em laje: sai a aproximação da IP.2 (vínculo/mola da base e faixas no plano) e a base liga por elos
  rígidos aos nós de laje dentro da seção (nó mestre do pilar, como o FOR0007M.GRE; D-1376); sem nó dentro, as
  barras de laje que passam pela seção ganham nó no ponto mais perto do centro (VI.3b, D-1412); sem barra pela seção,
  aos nós à distância do mais próximo (+5 cm) (hipótese, D-1411).

As cargas das lajes direto nas barras de laje são a VI.3; a condensação (`solver.superelemento`, VI.1) é otimização
da solução e não muda resultado.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo import criterios as cr
from estructo.analitico import contrato as ct
from estructo.analitico import escadas_no_portico as ep
from estructo.analitico.apoio_da_peca import MOTIVO_APOIO_DA_PECA
from estructo.analitico.mola_laje import redutores_proprios
from estructo.analitico import grelha as gr
from estructo.analitico import pilar_em_faixas as pf
from estructo.analitico import pilares_nascendo as pn
from estructo.analitico import rampas
from estructo.analitico.articulacao import ponta_interna
from estructo.fundacoes import radier_estacas as res
from estructo.geometria import poligonos as pg
from estructo.modelo import pavimento_tipo as pt
from estructo.vigas import entrada as ve
from estructo.modelo.requadros_na_planta import MOTIVO_APOIO as MOTIVO_NO_REQUADRO

TOL = 1e-3            # m: nós coincidentes
TOL_EIXO = 0.50       # m: distância em planta do nó da grelha ao eixo da mesma viga no pórtico (excentricidade)
COMPRIMENTO_NO_MURO = 0.10     # m: barra que liga a laje ao topo do muro integrado
JUNTO_DO_APOIO = 0.01     # m: do ponto de apoio da peça pré-moldada ao corte que recebe a laje da ponta (PRE.6b)
OUTRO_VAO_MINIMO = 0.50   # m: a viga de transição só tem outro vão com mais que isto fora dos vãos em que os pilares nascem (D-4087)
TODOS = (True,) * 6
CONJUNTOS = ("ELS", "ELU_horizontal", "ELU_vertical")


def _criterio(projeto, edificio, chave: str) -> float:
    return float(cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor)


def coeficientes_g11(tx: float, ty: float, b: float, d: float, altura: float, g_rot: float, g_z: float) -> tuple:
    """Os coeficientes da mola G11 (D-186) a partir das medidas do pilar fictício (`MolaLigacao.medidas_g11`), × E: giros 4·I / (altura · divisor),
    translação b·d / (altura · divisor em Z), com o braço d/2 da face ao meio."""
    k_t, k_n = (4.0 * i / (altura * g_rot) for i in (d * b ** 3 / 12.0, b * d ** 3 / 12.0))
    kz, rx, ry = b * d / altura / g_z, d / 2 * tx, d / 2 * ty
    return (("UZ", "UZ", kz), ("RX", "RX", k_t * tx * tx + k_n * ty * ty + kz * ry * ry), ("RY", "RY", k_t * ty * ty + k_n * tx * tx + kz * rx * rx),
            ("RX", "RY", (k_t - k_n) * tx * ty - kz * rx * ry), ("UZ", "RX", kz * ry), ("UZ", "RY", -kz * rx))


class _Montagem:
    def __init__(self, snap: ct.AnalysisSnapshot, f_laje: float) -> None:
        self.snap = snap
        self.f_laje = f_laje
        self.nos = {n.id: n for n in snap.nos}
        self.barras = list(snap.barras)
        self.offsets = {o.id: o for o in snap.offsets}
        self.secoes = {s.id: s for s in snap.secoes}
        self.materiais = {m.id: m for m in snap.materiais}
        self.vinculos = list(snap.vinculos)
        self.diagnosticos = list(snap.diagnosticos)
        self.cortes: dict[str, list[tuple[float, str]]] = {}     # barra do pórtico → [(t, nó novo)]
        self.nos_comuns: set[str] = set()                        # D-2981: nós de duas vigas quase no mesmo eixo
        self.pedacos: dict[str, tuple[float, list[tuple[float, float, str]]]] = {}   # barra → (L, [(ta, tb, nova)])
        self.pedacos_laje: dict = {}    # VI.3b: barras de laje divididas na seção do pilar (mesmo formato)
        self.p1_pela_face = False       # D-2561: P1 do nó central perpendicular ao RIGID da face da laje
        self.laje_na_viga_junto_da_p1 = False   # D-3012
        self.ponta_face = 0.0           # VI.3c: comprimento da ponta plastificada na face do pilar (0 = sem)
        self.divisor_face = 1.0
        self.novas: list[ct.BarraAnalitica] = []
        self._por_viga = None       # barras do pórtico por elemento (viga)
        self._grade = None          # nós do pórtico original por célula de TOL (busca dos coincidentes)
        self._pilares = None        # D-1972: pilares do edifício por id e os nós deles (`no_do_pilar`)
        self._por_pilar = None
        self._fck_pilar = None      # D-2628: nó do pórtico → menor fck dos lances de pilar que chegam nele
        self.nos_de_faixa: set[str] = set()     # D-2930: nós das faixas dos pilares-parede (a laje liga por RIGID)
        self.nos_do_pilar_em_faixas: dict[str, set] = {}        # D-2930: pilar → os nós dos níveis (a barra única saiu)
        self.centros_de_faixa: set[str] = set() # D-2930: nós do centro desses pilares, fora da ligação da laje
        self.centrais: dict[tuple, str] = {}   # D-2406: (x, y, z) do centro do pilar → nó central da viga
        # D-3018: (nó da face, nó do pilar, ponto do apoio na grelha, origem, vigas com esse apoio)
        self.faces_no_pilar: list[tuple] = []
        self.pilar_da_grelha = False            # D-3990: critério `portico_vi_face_no_pilar_da_grelha`
        self.laje_lisa_nos_lados = False        # D-3991: critério `portico_vi_laje_lisa_lados_do_pilar`
        self.central_so_no_centro = False       # D-3911: critério `portico_vi_central_so_no_centro_do_pilar`
        self.laje_lisa_viga_ao_lado = False     # D-4084: critério `portico_vi_laje_lisa_viga_ao_lado`
        self.apoio_junto_do_centro = False      # D-4232: critério `portico_vi_laje_no_apoio_junto_do_centro`
        self.apoio_fora_do_centro = False       # D-3893: critério `portico_vi_no_do_apoio_fora_do_centro`
        self.no_do_apoio: dict[tuple, str] = {}      # D-3893: (nó do pilar, ponto do apoio) → nó da viga nele
        self.p1_do_super: dict[str, str] = {}   # D-3018: nó central → a barra da P1 do superelemento
        self.tramos_de_transicao: dict[tuple, tuple] = {}       # D-4087: (viga, ocorrência) → (eixo, vãos só do pórtico)
        self.eixos_das_vigas: dict[str, tuple] = {}     # D-4089: viga → (planta, eixo); vazio = critério desligado
        self.nos_centrais: set[str] = set()    # todos (D-2946: um por eixo de viga, pode haver mais de um no pilar)

    def xyz(self, no: str) -> tuple[float, float, float]:
        n = self.nos[no]
        return (n.x, n.y, n.z)

    def ponta(self, no: str, off: str | None) -> tuple[float, float, float]:
        x = self.xyz(no)
        if off is None:
            return x
        v = self.offsets[off].vetor
        return (x[0] + v[0], x[1] + v[1], x[2] + v[2])

    def aviso(self, codigo: str, mensagem: str, elemento: str = "") -> None:
        self.diagnosticos.append(ct.Diagnostico("aviso", codigo, mensagem, elemento))

    def elo(self, a: str, b: str, origem: ct.OrigemAnalitica, motivo: str) -> None:
        if a == b:
            return
        xa, xb = self.xyz(a), self.xyz(b)
        vertical = math.hypot(xb[0] - xa[0], xb[1] - xa[1]) <= 1e-6
        if math.dist(xa, xb) <= 1e-9:
            # nós no mesmo ponto: um elo sem comprimento não tem eixo; a ligação fica pelo offset nulo de uma barra
            # rígida curta não serve, então o nó de laje passa a ser o próprio nó do pórtico (quem chama trata)
            raise ValueError("elo sem comprimento")
        ni, nj = (a, b) if xa < xb else (b, a)
        o = replace(origem, papel="trecho_rigido", motivo=motivo, intervalo=None)
        ident = ct.id_curto("B", "elo_rigido", "vi", ni, nj, motivo)
        self.novas.append(ct.BarraAnalitica(ident, "elo_rigido", ni, nj,
                                            (0.0, 1.0, 0.0) if vertical else (0.0, 0.0, 1.0), "", "",
                                            self.barras[0].formulacao if self.barras else "", (False,) * 6,
                                            (False,) * 6, None, None, None, None, (), "", (o,)))

    def no_do_pilar(self, pilar_id: str, n: ct.NoAnalitico, alcance_z: float = 1.0):
        """(nó, pilar) do pilar `pilar_id` mais perto de `n` (até `alcance_z` m na vertical), ou None."""
        if self._pilares is None:
            return None
        # D-2561: o nó central da viga (D-2406) fica no mesmo ponto e com a mesma origem; não é o nó do pilar (a P1 da laje
        # vai ao 3280, não ao 1503), e o empate saía pela ordem dos ids
        cand = [(k, p) for k, p in self._nos_pilar_por_id().get(pilar_id, ())
                if k not in self.nos_centrais and abs(self.nos[k].z - n.z) <= alcance_z]
        return min(cand, key=lambda q: (abs(self.nos[q[0]].z - n.z), math.hypot(self.nos[q[0]].x - n.x,
                                                                                 self.nos[q[0]].y - n.y), q[0]),
                   default=None)

    def base_do_pilar(self, pilar_id: str):
        """D-4281: (nó, pilar) da base do pilar, onde fica a fundação dele, ou None. O nó central da viga não conta (D-2561)."""
        return min((q for q in (self._nos_pilar_por_id().get(pilar_id, ()) if self._pilares else ()) if q[0] not in self.nos_centrais),
                   key=lambda q: (self.nos[q[0]].z, q[0]), default=None)

    def _nos_pilar_por_id(self) -> dict:
        if self._por_pilar is None:
            self._por_pilar = {}
            for k in sorted(self.nos):
                if k in self.centros_de_faixa:
                    continue
                for o in self.nos[k].origem:
                    if o.motivo == "pilar" and o.elemento_id in self._pilares:
                        # D-3990: o topo de um pilar e o pé do que nasce no mesmo ponto são um nó só, dos dois
                        por = self._por_pilar.setdefault(o.elemento_id, [])
                        if not por or por[-1][0] != k:
                            por.append((k, self._pilares[o.elemento_id]))
        return self._por_pilar

    def fck_do_pilar(self, no: str) -> float:
        """Menor fck (MPa) dos lances de pilar que chegam ao nó `no` do pórtico (0 sem lance)."""
        if self._fck_pilar is None:
            self._fck_pilar = {}
            for b in self.snap.barras:
                if b.origem and b.origem[0].motivo == "lance_pilar" and b.material_id in self.materiais:
                    fck = self.materiais[b.material_id].fck
                    for k in (b.no_i, b.no_j):
                        self._fck_pilar[k] = min(fck, self._fck_pilar.get(k, fck))
        return self._fck_pilar.get(no, 0.0)

    def ligacao_g11(self, pilar_no: str, face: str, v: ct.Vinculo, chave, fator: float = 1.0,
                    corda_unica: bool = False, rampa: float = 0.0) -> bool:
        """D-1972 (OBRA-9, Superior; superelemento FOR0004MSE.GRE e FOR0004MSEE3p01.RSX do TQS V22 em Modelo VI): o
        apoio G11 da barra de laje no pilar não vira elo rígido. O TQS leva a face por RIGID a d/2 dentro do pilar (o nó
        do meio da mola G11) e dali ao nó do pilar por uma barra P1 de 0,10 m PERPENDICULAR à barra de laje,
        rígida no plano e, medidas nas 25 ligações do Superior (caso 6, VTN):
        - torção da ligação (o giro da laje em torno da perpendicular) = k_n da mola G11, 4·E·(b·d³/12)·Σ/div_rot
          (P101: 479 kN·m/rad medido × 477 da fórmula);
        - flexão vertical da ligação com E·I = k_n·0,10/140 (campo I/100 do .GRE com G·I/E), que dá em Z
          12·E·I/0,10³ = 8,57·k_n (P101: 5,1 kN com 1,24 mm, 4076 kN/m × 4101).
        `fator` (D-2628, `_fator_g11`): Eci do pilar / módulo da laje no pórtico, que multiplica o k_n da mola.
        `corda_unica` (D-2628, P1 5744 do FOR0008MSE.GRE do EST-OP-TRANS-16): as duas faces de uma corda curta dividem uma
        P1 só, e a perpendicular é a da barra que chega pela face de coordenada MAIOR (a última que o TQS monta), qualquer
        que seja a face que ficou com a mola. O lado muda o braço até o nó do pilar. Medido numa corda em x; em y, por
        analogia (hipótese).
        `rampa` (D-3943): dz por metro da barra inclinada (o lance da escada) para dentro do pilar; o trecho rígido segue a inclinação dela.
        No canto reentrante, com duas linhas rentes às faces (D-2232), a mola é a soma de duas, e cada uma tem a sua ligação (D-3875).
        Devolve False quando a mola do vínculo não tem a forma da G11 (fica o elo rígido)."""
        regra = v.mola_regra
        if regra is not None and len(regra.medidas_g11) > 1:
            partes = [replace(v, mola_regra=replace(regra, coeficientes=coeficientes_g11(*x), medidas_g11=(x,))) for x in regra.medidas_g11]
            return all([self.ligacao_g11(pilar_no, face, parte, (*chave, "canto", i), fator) for i, parte in enumerate(partes)])
        k = {(a, b): c for a, b, c in (regra.coeficientes if regra else ())}
        kz = k.get(("UZ", "UZ"), 0.0)
        if kz <= 0.0 or not regra.material_id:
            return False
        rx, ry = -k.get(("UZ", "RY"), 0.0) / kz, k.get(("UZ", "RX"), 0.0) / kz
        r = math.hypot(rx, ry)
        if r <= 1e-6:
            return False
        t = (rx / r, ry / r)
        kxx = k.get(("RX", "RX"), 0.0) - kz * ry * ry
        kyy = k.get(("RY", "RY"), 0.0) - kz * rx * rx
        kxy = k.get(("RX", "RY"), 0.0) + kz * rx * ry
        n = (-t[1], t[0])
        k_n = kxx * n[0] ** 2 + 2.0 * kxy * n[0] * n[1] + kyy * n[1] ** 2       # × E do material da grelha
        if k_n <= 0.0:
            return False
        k_n *= fator
        xf = self.xyz(face)
        meio = ct.id_curto("N", "vi_g11_meio", chave, face)
        if meio not in self.nos:
            f = self.nos[face]
            self.nos[meio] = replace(f, id=meio, x=xf[0] + rx, y=xf[1] + ry, z=ct.arred(xf[2] + rampa * r))
        self.elo(face, meio, v.origem[0], "vi_laje_pilar")
        comprimento = 0.10
        s = t[0] + t[1]                                 # malha a −45° (s ≈ 0): desempata pelo x
        if corda_unica and (s > 1e-6 or (abs(s) <= 1e-6 and t[0] > 0.0)):
            t = (-t[0], -t[1])
        w = (t[1], -t[0], 0.0)                          # a perpendicular do .GRE (P101: barra em +x, ligação em −y)
        xm, xp = self.xyz(meio), self.xyz(pilar_no)
        ponta = tuple(xm[i] + comprimento * w[i] for i in range(3))
        vet = tuple(ct.arred(ponta[i] - xp[i]) for i in range(3))
        off = ct.id_curto("O", pilar_no, vet, "vi_laje_pilar_p1")
        self.offsets[off] = ct.Offset(off, pilar_no, vet, "eixo_pilar", tuple(ct.arred(c) for c in ponta),
                                      "vi_laje_pilar_p1")
        j = comprimento * k_n * 2.4                     # G·J/L = E·k_n, G = E/2,4 (NBR 6118:2023 8.2.9, ν = 0,2)
        iy = comprimento * k_n / 140.0
        sec = ct.id_curto("S", "vi_g11_p1", ct.arred(k_n))
        if sec not in self.secoes:
            self.secoes[sec] = ct.SecaoAnalitica(sec, "Ligação P1 da laje no pilar (Modelo VI)", 1.0, iy, 1.0e-3, 0.0,
                                                 0.0, j, False, (("k_n", ct.arred(k_n)),), "tqs_vi_g11")
        o = replace(v.origem[0], papel="barra", motivo="vi_laje_pilar_p1", intervalo=None)
        mods = tuple((c, (1.0, 1.0, 1.0, 1.0)) for c in CONJUNTOS)
        self.novas.append(ct.BarraAnalitica(ct.id_curto("B", "vi_g11_p1", chave, face), "portico", meio, pilar_no,
                                            (0.0, 0.0, 1.0), sec, regra.material_id,
                                            self.barras[0].formulacao if self.barras else "", (False,) * 6,
                                            (False,) * 6, None, None, None, off, mods, "", (o,)))
        return True

    def ligacao_laje_lisa(self, pilar_no: str, faces: list, medidas: tuple, chave) -> None:
        """D-2593 (VI.11b2c5; FOR0003MSE.GRE do EST-OP-PROTENDIDAS-5VI, TQS V26, Modelo VI, P6 e P7 40 × 65): no pilar
        sem viga, com a laje presa no centroide (G11 desligado), o RIGID de cada face vai a um nó da LAJE no centro do
        pilar (1255 e 2357), e esse nó vai ao nó do pilar (3583 e 3584) por UMA ligação (6751 e 6752, seção 8, tipo 7,
        0,10 m), perpendicular ao RIGID da última linha y. O arquivo traz:
        - I = 1,494·10⁻³ m⁴: a P1 das vigas (D-183, `portico.mola_p1`) com Capo = o lado x do pilar e Lapo = o lado y; o
          giro em torno da ligação passa pela torção dela, G·J com J = fator·I (D-188);
        - 78 950 tf·m/rad (1 tf = 10 kN) nos dois giros transversais: 4·E·I·Σ(1/Lᵢ), a rotação de barra biengastada, com
          I = x·y³/12 e o E da laje no pórtico, SEM o divisor de rotação da G11.
        A mola transversal está nas DUAS pontas da ligação (VI.11e6c, medido em 24/12/2026 no FOR000xM.RSX e no FOR0001.RSX
        do EST-OP-LAJES-PUN: o giro relativo entre o nó da laje e o do pilar é (M_i + M_j)/k, e M_j = M_i + V·0,10, porque
        a ligação sai do centro e só a ponta do pilar volta a ele). Uma barra uniforme de 0,10 m com E·I = k·0,10/2 dá o
        mesmo giro relativo.
        `faces`: [(nó da face, origem do elo)]; `medidas`: (J, I transversal, material, direção (x, y) da ligação)."""
        j_01, i_01, material, w = medidas
        comp = 0.10
        c_id = ct.id_curto("N", "vi_laje_lisa", chave, pilar_no)
        p = self.nos[pilar_no]
        # origem própria: o nó da laje não é «pilar» (o nó do pilar da planta de cima ou da P1 da G11 é o do lance)
        self.nos[c_id] = replace(p, id=c_id, origem=tuple(replace(o, motivo="vi_no_laje_lisa") for o in p.origem))
        for face, origem in faces:
            self.elo(c_id, face, origem, "vi_laje_pilar")
        j, i = j_01, i_01 / 2.0                             # E·i_01/0,10 = k de cada ponta
        sec = ct.id_curto("S", "vi_laje_lisa", ct.arred(j_01), ct.arred(i_01))
        self.secoes.setdefault(sec, ct.SecaoAnalitica(
            sec, "Ligação da laje lisa no pilar (Modelo VI)", 100.0, i, i, 0.0, 0.0, j, False,
            (("J_010", ct.arred(j_01)), ("I_010", ct.arred(i_01))), "tqs_vi_laje_lisa"))
        vet = (ct.arred(comp * w[0]), ct.arred(comp * w[1]), 0.0)
        off = ct.id_curto("O", pilar_no, vet, "vi_laje_lisa_p1")
        self.offsets[off] = ct.Offset(off, pilar_no, vet, "eixo_pilar",
                                      (ct.arred(p.x + vet[0]), ct.arred(p.y + vet[1]), p.z), "vi_laje_lisa_p1")
        o = replace(faces[0][1], papel="barra", motivo="vi_laje_lisa_p1", intervalo=None)
        self.novas.append(ct.BarraAnalitica(
            ct.id_curto("B", "vi_laje_lisa", chave, pilar_no), "portico", c_id, pilar_no, (0.0, 0.0, 1.0), sec, material,
            self.barras[0].formulacao if self.barras else "", (False,) * 6, (False,) * 6, None, None, None, off,
            tuple((c, (1.0, 1.0, 1.0, 1.0)) for c in CONJUNTOS), "", (o,)))

    def ligacao_no_muro(self, no_laje: str, topo, muro_id: str, v: ct.Vinculo, material: str, chave) -> bool:
        """S.7d no Modelo VI (AUD, 24/12/2026): a laje apoiada no muro integrado liga ao nó do topo do fuste mais perto, em
        vez do apoio externo da grelha (que tirava a carga do muro e da fundação). Barra curta e rígida articulada na
        laje, como o apoio da grelha (D-193 item 2: sem restrição à rotação): passa a força, a laje segue contínua sobre
        o muro e não o engasta. False sem nó do muro."""
        x = self.xyz(no_laje)
        no = min(topo, key=lambda n: (math.dist(self.xyz(n), x), n), default=None)
        if no is None:
            return False
        xm = self.xyz(no)
        ponta = (ct.arred(x[0] - COMPRIMENTO_NO_MURO), x[1], x[2])
        vet = tuple(ct.arred(ponta[i] - xm[i]) for i in range(3))
        off = ct.id_curto("O", no, vet, "vi_laje_muro")
        self.offsets[off] = ct.Offset(off, no, vet, "topo_muro", ponta, "vi_laje_muro")
        sec = ct.id_curto("S", "vi_laje_muro")
        self.secoes.setdefault(sec, ct.SecaoAnalitica(sec, "Apoio da laje no topo do muro (Modelo VI)", 1.0, 1e-2, 1e-2, 0.0,
                                                      0.0, 1e-2, False, (), "vi_laje_muro"))
        o = replace(v.origem[0], elemento_id=muro_id, papel="barra", motivo="vi_laje_muro", intervalo=None)
        self.novas.append(ct.BarraAnalitica(
            ct.id_curto("B", "vi_laje_muro", chave, no_laje), "portico", no, no_laje, (0.0, 0.0, 1.0), sec, material,
            "euler_bernoulli", (False,) * 6, (False, False, False, True, True, False), None, None, off, None,
            tuple((c, (1.0, 1.0, 1.0, 1.0)) for c in CONJUNTOS), "", (o,)))
        return True

    def sem_elos_da_face(self, face: str) -> None:
        """Tira os elos de laje a pilar já criados na `face` (D-2561: ela vai ao nó central da viga)."""
        self.novas = [b for b in self.novas if not (b.tipo == "elo_rigido" and face in (b.no_i, b.no_j)
                                                    and b.origem and b.origem[0].motivo == "vi_laje_pilar")]

    def _afastamento(self, b, p: ct.NoAnalitico) -> float:
        """D-3911 (OBRA-9, FOR0005MSE.GRE do TQS V25, P26): a distância em planta do ponto `p` ao eixo da barra `b`. A viga que
        passa ao lado do centro do pilar tem o nó do superelemento no eixo dela (49 da V207 e 73 da V211, a 22 e 23 cm), e as
        faces da laje que vão ao centro (nó 88) têm a ligação própria ao pilar, não a da viga."""
        a, c = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
        comp = math.hypot(c[0] - a[0], c[1] - a[1])
        return abs((c[0] - a[0]) * (p.y - a[1]) - (c[1] - a[1]) * (p.x - a[0])) / comp if comp > TOL else 0.0

    def elo_alem_da_p1(self, face: str, viga_id: str, centro: ct.NoAnalitico, origem, perto=None) -> bool:
        """D-1976 (OBRA-9, Superior, P13; FOR0004MSE.GRE do TQS V22 em Modelo VI): as faces da vigota que atravessa o
        pilar vão por RIGID ao nó 575 da grelha, que é o nó da V213 no pilar, e ele ao nó do pilar 2434 pela ligação P1
        da viga (barra 3661, RIGID tipo 7 de 0,10 m com I = 5,918e-5, a mesma P1 da V213 no Estructo, 5,917e-5). Aqui a
        P1 fica dentro da barra da viga (mola na ponta): a face liga por elo ao nó da viga 1 cm além do trecho P1, com o
        corte da barra nesse ponto. False quando a viga não tem P1 na ponta do pilar (fica o elo ao nó do pilar).
        `perto` (D-2405): o ponto (x, y, z) que escolhe a barra da viga (o lado do pilar de onde vem a linha da laje);
        a ponta é a do centro do pilar."""
        achado = self.barra_da_viga(viga_id, *(perto or (centro.x, centro.y, centro.z)))
        if achado is None:
            return False
        b, t = achado
        if self.central_so_no_centro and self._afastamento(b, centro) > gr.APOIOS_JUNTOS:
            return False                          # D-3911
        pi_, pj = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
        comp = math.dist(pi_, pj)
        if comp <= 1e-9:
            return False
        if perto is not None:
            ponta_i = math.dist(self.xyz(b.no_i)[:2], (centro.x, centro.y)) <= math.dist(self.xyz(b.no_j)[:2],
                                                                                         (centro.x, centro.y))
        else:
            ponta_i = t <= 0.5
        mola = b.mola_i if ponta_i else b.mola_j
        # o corte fica 1 cm além do trecho P1 (o pedaço da ponta precisa de trecho deformável maior que a P1)
        no = self._corte_alem_da_p1(b, ponta_i, mola, self.nos[face])
        if no is None:
            return False
        self.elo(no, face, origem, "vi_laje_pilar")
        return True

    def _corte_alem_da_p1(self, b, ponta_i: bool, mola, modelo: ct.NoAnalitico) -> str | None:
        """O nó da barra `b` 1 cm além do trecho P1 (`mola`) da ponta i ou j, criado como o `modelo`. None sem a P1 ou quando a
        barra não tem trecho deformável maior que ela (e que a da outra ponta)."""
        pi_, pj = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
        comp = math.dist(pi_, pj)
        alem = mola.comprimento + 0.01 if mola is not None and mola.comprimento else 0.0
        outra = b.mola_j if ponta_i else b.mola_i                    # pilares quase encostados: sobra lugar para a P1 da outra ponta
        if not alem or alem + (outra.comprimento if outra is not None else 0.0) >= comp - 1e-3:
            return None
        tc = alem / comp if ponta_i else 1.0 - alem / comp
        lista = self.cortes.setdefault(b.id, [])
        no = next((n_ for tt, n_ in lista if abs(tt - tc) <= 1e-6), None)
        if no is None:
            p = tuple(pi_[k] + tc * (pj[k] - pi_[k]) for k in range(3))
            no = ct.id_curto("N", "vi_alem_p1", b.id, ct.arred(tc))
            self.nos[no] = replace(modelo, id=no, x=p[0], y=p[1], z=p[2], gl_ativos=TODOS)
            lista.append((tc, no))
        return no

    def elo_no_central_da_viga(self, face: str, viga_id: str, centro: ct.NoAnalitico, origem, perto, atravessa: bool = False) -> bool:
        """D-2406 (VI.11d2d; FOR0006MSE.GRE + FOR0006MSEE2p01.RSX da Cobertura do EST-OP-TRANS-5, TQS V26, Modelo VI):
        no superelemento do TQS a V5 tem um nó próprio no centro do P8 girado (1503), com RIGID até as faces dela (33 e
        34), e esse nó vai ao nó do pilar (3280, no mesmo ponto) pela ligação de seção 14 (5728, tipo 7, comprimento
        fictício 0,10 m, I = 6,376·10⁻⁴: a P1 da viga, uma só para os dois lados). A face da laje que segue do eixo da
        V5 até o pilar (D-2405) liga por RIGID a esse nó (2991): a cadeia da laje fica em paralelo com o trecho flexível
        INTEIRO da viga, da face dela (12,062) até a linha (12,25), e leva 6,6 tf do nó da viga direto ao centro, fora
        do salto do cortante da viga (V5 no P8: 58 kN no TQS). Aqui o mesmo arranjo fica explícito no snapshot: nó C da
        viga no centro do pilar, as barras da viga que chegam ao pilar saem de C (offset até a face, sem a mola P1), e a
        P1 vira uma barra de C ao pilar, perpendicular à viga e com a giro vertical da viga pela torção (como a ligação
        perpendicular do solver, D-1935: G·J = E·I_ef, flexão e axial rígidas; offset de volta ao centro, como a G11).
        False quando a viga não tem a P1 na ponta do pilar (fica a D-2405 de antes)."""
        achado = self.barra_da_viga(viga_id, *perto)
        if achado is None:
            return False
        b, _t = achado
        pilar = min((b.no_i, b.no_j), key=lambda n: math.dist(self.xyz(n)[:2], (centro.x, centro.y)))
        if math.dist(self.xyz(pilar)[:2], (centro.x, centro.y)) > 0.05:
            return False
        if self.central_so_no_centro and self._afastamento(b, centro) > gr.APOIOS_JUNTOS:
            return False                          # D-3911: o nó da viga é o do eixo dela, ao lado do apoio da face
        chave = ("vi_no_central", viga_id, pilar)
        c_id = ct.id_curto("N", *chave)
        if c_id not in self.nos:
            lados = [x for x in self.barras if x.tipo == "portico" and any(o.elemento_id == viga_id for o in x.origem)
                     and ((x.no_i == pilar and x.mola_i is not None and x.mola_i.comprimento > 0.0)
                          or (x.no_j == pilar and x.mola_j is not None and x.mola_j.comprimento > 0.0))]
            if not lados:
                return False
            lados = [x for x in lados if not self.so_do_portico(x) or self.no_cruzamento(x, pilar)] or lados       # D-4087
            p = self.nos[pilar]
            self.nos[c_id] = replace(p, id=c_id)
            mola, t = self._ao_no_central(c_id, pilar, lados)
            if self.p1_pela_face and not atravessa:
                # D-2561: a P1 do TQS sai perpendicular ao RIGID da face (5728: vetor (0,015; 0,099), perpendicular ao
                # RIGID 2991, de (12,00; 6,00) a (12,25; 5,962)), não à viga; o nó central gira em torno dela
                t = tuple(self.xyz(face)[q] - self.xyz(c_id)[q] for q in range(3))
            self._ligacao_p1_central(c_id, pilar, mola, t, lados[0], chave)
        self.elo(c_id, face, origem, "vi_laje_pilar")
        return True

    def so_do_portico(self, b) -> bool | None:
        """D-4087: a barra da viga fica no vão em que o pilar nasce (True) ou em outro vão da mesma viga (False)? None quando
        a viga não tem os vãos separados (`tramos_de_transicao`)."""
        o = b.origem[0] if b.origem else None
        tramos = self.tramos_de_transicao.get((o.elemento_id, o.ocorrencia)) if o is not None else None
        if tramos is None:
            return None
        eixo, vaos = tramos
        a, c = self.ponta(b.no_i, b.offset_i)[:2], self.ponta(b.no_j, b.offset_j)[:2]
        ponto = tuple((p + q) / 2 for p, q in zip(a, c))
        if (b.mola_i is None) != (b.mola_j is None):       # no cruzamento, a ponta no pilar pode passar do centro dele
            ponto = c if b.mola_j is None else a
        s = ve.posicao_no_eixo(eixo, ponto)[0]
        return any(s0 <= s <= s1 for s0, s1 in vaos)

    def no_cruzamento(self, b, no: str) -> bool:
        """D-4089 (FOR0001SE.POR do TQS: V907 no P23 da OBRA-15; V211 no P1 e no P12 da OBRA-9): a viga chega ao pilar no
        ponto em que o eixo dela cruza o de outra viga, e não na projeção do centro dele (D-2042)? Ali o pórtico do TQS não
        põe a P1: a barra do vão da transição vai ao nó da viga no superelemento, e a viga segue contínua. A rigidez medida
        é a da P1 em dobro (P12: giro do pilar 0,22 mrad no TQS, 0,23 em dobro e −0,25 com uma só)."""
        o = b.origem[0] if b.origem else None
        off = b.offset_i if b.no_i == no else b.offset_j
        if o is None or off is None or not self.eixos_das_vigas:
            return False
        a, c = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
        u, v = (c[0] - a[0], c[1] - a[1]), self.offsets[off].vetor
        if abs(u[0] * v[0] + u[1] * v[1]) <= TOL * math.hypot(*u):
            return False                          # na projeção do centro
        p = (a if b.no_i == no else c)[:2]
        planta = self.eixos_das_vigas.get(o.elemento_id, (None, ()))[0]
        return any(vid != o.elemento_id and pav == planta and any(
            pg.distancia_ponto_segmento(p, q0, q1) <= gr.APOIOS_JUNTOS for q0, q1 in zip(eixo, eixo[1:]))
            for vid, (pav, eixo) in self.eixos_das_vigas.items())

    def _ao_no_central(self, c_id: str, pilar: str, lados) -> tuple:
        """As barras `lados` (do pórtico, com a mola P1 no `pilar`) passam a sair do nó central `c_id` sem a mola, com o
        offset até a face levado a ele (D-2406). Devolve a mola e a direção (para fora do pilar) da primeira."""
        mola, t = None, None
        for k, x in enumerate(self.barras):
            if x not in lados:
                continue
            em_i = x.no_i == pilar
            off_id = x.offset_i if em_i else x.offset_j
            novo_off = None
            if off_id is not None:
                o = self.offsets[off_id]
                novo_off = ct.id_curto("O", c_id, o.vetor, "vi_no_central")
                self.offsets[novo_off] = replace(o, id=novo_off, no_analitico=c_id)
            if mola is None:
                mola = x.mola_i if em_i else x.mola_j
                a, c = self.ponta(x.no_i, x.offset_i), self.ponta(x.no_j, x.offset_j)
                s = 1.0 if em_i else -1.0
                L = math.dist(a, c)
                t = tuple(s * (c[q] - a[q]) / L for q in range(3))
            if em_i:
                self.barras[k] = replace(x, no_i=c_id, mola_i=None, offset_i=novo_off)
            else:
                self.barras[k] = replace(x, no_j=c_id, mola_j=None, offset_j=novo_off)
        self._por_viga = None
        return mola, t

    def _ligacao_p1_central(self, c_id: str, pilar: str, mola, t, modelo, chave, do_super: bool = True) -> None:
        """A P1 `mola` como barra do pilar ao nó central `c_id`, perpendicular à direção `t` da viga, com o giro
        vertical da viga pela torção (D-2406; a ligação P1 do solver, D-997/D-1935: E·I_ef com I_ef = fator·I·G/E, pela
        torção da barra perpendicular, G·J = E·I_ef → J = fator·I; sem fator, J = I·E/G, E/G = 2,4 da NBR 6118:2023
        8.2.9 com ν = 0,2); flexão e axial rígidas. `modelo` é a barra da viga (material, formulação e origem). `do_super`:
        é a ligação que o TQS põe no superelemento (False: a do pórtico da viga de transição, D-2440)."""
        j = mola.fator_torcao * mola.inercia if mola.fator_torcao > 0.0 else mola.inercia * 2.4
        sec_viga = self.secoes[modelo.secao_id]
        rigida = 100.0 * max(sec_viga.iy, sec_viga.iz, j)        # RIGIDEZ_P1_PERPENDICULAR do solver
        sec = ct.id_curto("S", "vi_no_central_p1", ct.arred(j), ct.arred(rigida))
        if sec not in self.secoes:
            self.secoes[sec] = ct.SecaoAnalitica(sec, "Ligação P1 da viga no nó central (Modelo VI)",
                                                 100.0 * max(sec_viga.area, 1e-3), rigida, rigida, 0.0, 0.0, j,
                                                 False, (("I_p1", ct.arred(mola.inercia)),), "tqs_vi_p1_central")
        comp = mola.comprimento
        off = self._offset_p1_central(c_id, t, comp)
        o = replace(modelo.origem[0], papel="barra", motivo="vi_viga_p1_central", intervalo=None)
        mods = tuple((cj, (1.0, 1.0, 1.0, 1.0)) for cj in CONJUNTOS)
        self.novas.append(ct.BarraAnalitica(ct.id_curto("B", *chave), "portico", pilar, c_id, (0.0, 0.0, 1.0), sec,
                                            modelo.material_id, modelo.formulacao, (False,) * 6,
                                            (False,) * 6, None, None, None, off, mods, "", (o,)))
        if do_super:
            self.p1_do_super[c_id] = self.novas[-1].id
        q = self.nos[c_id]
        onde = (round(q.x, 3), round(q.y, 3), round(q.z, 3))
        if chave[0] != "vi_trans_no_super" or onde not in self.centrais:
            self.centrais[onde] = c_id
        self.nos_centrais.add(c_id)

    def _offset_p1_central(self, c_id: str, t, comp: float) -> str:
        """O offset da P1 do nó central, perpendicular à direção `t`: a barra vai do pilar à ponta a `comp` do centro, e a
        ponta volta a C pelo offset rígido."""
        n_h = math.hypot(t[0], t[1])
        w = (t[1] / n_h, -t[0] / n_h, 0.0) if n_h > 1e-9 else (1.0, 0.0, 0.0)
        vet = tuple(ct.arred(comp * w[q]) for q in range(3))
        ponta = tuple(ct.arred(self.xyz(c_id)[q] + vet[q]) for q in range(3))
        off = ct.id_curto("O", c_id, vet, "vi_no_central_p1")
        self.offsets[off] = ct.Offset(off, c_id, vet, "eixo_pilar", ponta, "vi_no_central_p1")
        return off

    def _vigas_de_transicao(self, edificio) -> tuple | None:
        """As vigas (id, ocorrência) A e B da D-2440, as barras por nó e a função barra → viga; None sem pilar que nasce em viga."""
        nasce_viga = {p.id for p in edificio.pilares if getattr(p, "nasce_em", "") == "Viga"}
        vigas = {v.id for pav in edificio.pavimentos for v in pav.vigas}
        if not nasce_viga:
            return None
        incid: dict[str, list] = {}
        for b in self.barras:
            if b.tipo == "portico":
                incid.setdefault(b.no_i, []).append(b)
                incid.setdefault(b.no_j, []).append(b)

        def da_viga(b):
            o = b.origem[0] if b.origem else None
            return (o.elemento_id, o.ocorrencia) if o is not None and o.elemento_id in vigas else None

        # 1) as vigas A e B: as que passam (2 barras) ou terminam (1 barra) no nó da base do pilar que nasce em viga
        a_set, b_set = set(), set()
        for pid in sorted(nasce_viga):
            nos_p = [n for b in self.barras if b.tipo == "portico" and any(o.elemento_id == pid for o in b.origem)
                     for n in (b.no_i, b.no_j) if n not in self.nos_de_faixa]
            nos_p += self.nos_do_pilar_em_faixas.get(pid, ())       # D-2930: a viga chega ao nó do centro
            if not nos_p:
                continue
            base = min(nos_p, key=lambda n: (self.nos[n].z, n))
            conta: dict = {}
            for b in incid.get(base, ()):
                k = da_viga(b)
                if k is not None:
                    conta[k] = conta.get(k, 0) + 1
            for k, c in conta.items():
                (a_set if c >= 2 else b_set).add(k)
        return a_set, b_set - a_set, incid, da_viga

    def vigas_na_base_da_fundacao(self, edificio, de_transicao: set) -> int:
        """D-4282 (OBRA-15, 02-FUND2, FOR0004MSE.GRE e FOR0001.POR do TQS V25): a viga do superelemento que chega à sapata liga à BASE
        do pilar dela, e não ao nó do pilar na cota da planta: a V2 (54) vai ao 268 e a V4 (85) ao 269, 1,50 m abaixo da planta, rígidas,
        como a laje (D-4281). Só as vigas de transição, que ficam no pórtico, ligam ao nó da planta (a V1, 203 e 204). A viga assenta na
        sapata, e o lance do pilar até a base não leva a carga dela. `de_transicao`: as (viga, ocorrência) A e B da D-2440 (delas, os
        vãos comuns ficam no superelemento, D-4087). Devolve o número de barras mudadas."""
        vigas = {v.id for pav in edificio.pavimentos for v in pav.vigas}
        cotas = {i.pavimento_id: i.cota for i in edificio.instancias() if i.indice == 1}      # a sapata é da ocorrência em que o pilar nasce
        bases = {}                                         # nó do pilar na cota da planta → base dele
        for pav in edificio.pavimentos:
            for f in getattr(pav, "sapatas", ()) or ():
                for pid in f.pilares if isinstance(f.pilares, list) and pav.id in cotas else ():
                    base = self.base_do_pilar(pid) if pid in self._pilares and self._pilares[pid].nasce_pavimento_id == pav.id else None
                    for no, _p in self._nos_pilar_por_id().get(pid, ()) if base else ():
                        if abs(self.nos[no].z - cotas[pav.id]) <= TOL and no != base[0]:
                            bases[no] = base[0]
        mudadas = 0
        for i, b in enumerate(self.barras) if bases else ():
            o = b.origem[0] if b.origem else None
            if b.tipo != "portico" or o is None or o.elemento_id not in vigas or (
                    (o.elemento_id, o.ocorrencia) in de_transicao and self.so_do_portico(b) is not False):
                continue
            troca = {}
            for ponta in "ij":
                no, off = getattr(b, f"no_{ponta}"), getattr(b, f"offset_{ponta}")
                if no not in bases:
                    continue
                alvo, x = self.ponta(no, off), self.xyz(bases[no])
                vet = tuple(ct.arred(alvo[k] - x[k]) for k in range(3))
                ident = ct.id_curto("O", bases[no], vet, "vi_viga_na_base")
                self.offsets[ident] = ct.Offset(ident, bases[no], vet, "eixo_pilar", tuple(ct.arred(c) for c in alvo), "vi_viga_na_base")
                troca |= {f"no_{ponta}": bases[no], f"offset_{ponta}": ident}
            if troca:
                self.barras[i] = replace(b, **troca)
                mudadas += 1
        return mudadas

    def transicao_no_do_superelemento(self, edificio) -> int:
        """D-2440 (VI.11d2f; FOR0001.POR/.RSX e FOR0003MSE.GRE + FOR0003MSEE5p01.RSX da Transição do EST-OP-TRANS-5,
        TQS V25, Modelo VI): as vigas de transição (A: com pilar nascendo no vão, V1 e V5; B: com a ponta no nó onde o
        pilar nasce, V6 e V8) ficam só no pórtico, e a ligação própria delas no superelemento não trabalha (5200, 5217,
        5219, 5223 com esforço nulo). No pilar, a barra do pórtico entra no nó central de outra viga do superelemento,
        e é a P1 DESSA viga que trabalha (5211 da V4, 5203 da V2, 5220 da V7): perpendicular a ela, em flexão para a
        viga de transição, quase rígida (V5 no P10 40,3 kN·m no TQS × 41,3 sem flexibilizar). Sem outra viga, ou só no
        canto em L (as duas terminam no pilar; o TQS afasta o nó da outra 2 cm), o nó é o da própria viga A, com a P1
        dela no superelemento em paralelo com a do pórtico (P1: 2,99 + 3,11 tf·m; P1 e P5 batem com REDMOL 0,5).
        D-2564 (VI.11d2s; FOR0003MSE.GRE + FOR0003MSEE7p01.RSX do EST-OP-TRANS-16): a viga que TERMINA no pilar tem o
        nó dela no apoio efetivo (NBR 6118:2023, 14.6.2.4: a face menos mín(t/2; 0,3·h)); se ele cai fora do centro
        (pilar de 40, h = 60: 2 cm; é o que afasta a V3 no canto P1), os nós não coincidem: ela não hospeda nem entra
        no nó de outra, e trabalha com a P1 própria (V6 no P12, 5072 com 7,05 tf·m; V7 no P3, 5073; na TRANS-5, com o
        pilar de 25, os nós coincidem e a própria leva zero).
        D-2946 (VI.11f4b; FOR0001.POR/.RSX + FOR0006MSE.GRE da OBRA-10 limpa, Modelo VI): o mesmo vale de lado. O nó
        da viga no superelemento é a projeção do centro do pilar no eixo DELA; com eixos fora do centro (V208 a 5,5 cm e
        V213 a 8 cm no P31) os nós não coincidem e cada viga trabalha com a P1 própria: a da V208 em dobro (725 do
        pórtico, 1,50 tf·m, com a 1846 do superelemento, 1,56), sem a P1 perpendicular da V213 a prendê-la.
        D-4087 (VI.11j7; FOR0001.POR/.RSX + FOR0007MSE.GRE da OBRA-15 limpa, V302 e V305 no P11 e no P10): só o vão em que
        o pilar nasce fica no pórtico; os outros vãos da mesma viga ficam no superelemento. No pilar entre os dois cada
        lado chega pela sua P1 (1727 do pórtico, 56 kN·m, todo o momento do vão da transição), sem continuidade direta.
        Aqui: nó central (D-2406) da viga hospedeira; as barras A/B que chegam ao pilar saem dele sem a mola; cada viga
        A soma a P1 própria em paralelo. Devolve o número de pilares mudados."""
        achadas = self._vigas_de_transicao(edificio)
        if achadas is None or not achadas[0]:
            return 0
        a_set, b_set, incid, da_viga = achadas

        def chave_de(b):
            """A viga da barra; D-4087: os vãos comuns da viga de transição contam como outra viga."""
            k = da_viga(b)
            return (*k, "comum") if k in a_set and self.so_do_portico(b) is False else k

        def com_mola(b, no):
            m_ = b.mola_i if b.no_i == no else b.mola_j if b.no_j == no else None
            return m_ is not None and m_.comprimento > 0.0

        def fora_do_centro(barras_k, no):
            """D-2564: a viga termina no pilar com o apoio efetivo (offset da ponta) fora do centro dele."""
            if len(barras_k) != 1:
                return False
            b = barras_k[0]
            em_i = b.no_i == no
            off = b.offset_i if em_i else b.offset_j
            if off is None:
                return False
            a, c = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
            u = [(c[q] - a[q]) * (1.0 if em_i else -1.0) for q in range(2)]    # só a parte ao longo da viga
            v, comp = self.offsets[off].vetor, math.hypot(*u)
            return comp > TOL and (v[0] * u[0] + v[1] * u[1]) / comp > TOL

        def de_lado(barras_k, no):
            """D-2946: a parte do offset da ponta no pilar perpendicular à viga (o nó dela é o do eixo dela)."""
            for b in barras_k:
                off = b.offset_i if b.no_i == no else b.offset_j
                if off is None:
                    continue
                a, c = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
                u, v = (c[0] - a[0], c[1] - a[1]), self.offsets[off].vetor
                l2 = u[0] * u[0] + u[1] * u[1]
                if l2 > 1e-12:
                    t = (v[0] * u[0] + v[1] * u[1]) / l2
                    return (v[0] - t * u[0], v[1] - t * u[1])
            return (0.0, 0.0)

        # 2) os pilares onde barras A/B chegam com a mola P1
        alvos = sorted({n for b in self.barras if b.tipo == "portico" and chave_de(b) in a_set | b_set
                        for n in (b.no_i, b.no_j) if com_mola(b, n)})
        feitos = 0
        for pilar in alvos:
            por: dict = {}
            cruzam = {da_viga(b) for b in self.barras if b.tipo == "portico" and pilar in (b.no_i, b.no_j)
                      and da_viga(b) in a_set and self.no_cruzamento(b, pilar)}

            def viga_no_pilar(b, cruzam=cruzam):
                k = da_viga(b)
                return k if k in cruzam else chave_de(b)      # D-4089: os dois lados no mesmo nó

            aqui = {pilar, *(c for c in self.nos_centrais if math.dist(self.xyz(c), self.xyz(pilar)) <= TOL)}
            separadas = {da_viga(b) for b in self.barras if b.tipo == "portico" and aqui & {b.no_i, b.no_j}
                         and self.so_do_portico(b) is False} - cruzam
            for b in self.barras:                 # as barras de agora (as de um pilar já feito mudaram de nó)
                if b.tipo != "portico" or pilar not in (b.no_i, b.no_j):
                    continue
                k = viga_no_pilar(b)
                if k is not None:
                    por.setdefault(k, []).append(b)
            fora = {k for k, bs in por.items() if fora_do_centro(bs, pilar)}
            q = self.nos[pilar]
            c_existente = self.centrais.get((round(q.x, 3), round(q.y, 3), round(q.z, 3)))
            lado_c = None if c_existente is None else de_lado(
                [b for b in self.barras if b.tipo == "portico" and c_existente in (b.no_i, b.no_j)
                 and da_viga(b) is not None and not any(o.motivo == "vi_viga_p1_central" for o in b.origem)], c_existente)
            grupos: list = []                     # D-2946: as vigas com o nó no mesmo ponto, por afastamento lateral
            for k in sorted(por):
                lado = de_lado(por[k], pilar)
                g = next((g for g in grupos if math.dist(g[0], lado) <= TOL), None)
                if g is None:
                    grupos.append((lado, [k]))
                else:
                    g[1].append(k)
            mudou = False
            for lado, ks in grupos:
                existente = c_existente if lado_c is not None and math.dist(lado_c, lado) <= TOL else None
                chave = ("vi_trans_no_super", pilar) if math.hypot(*lado) <= TOL else \
                    ("vi_trans_no_super", pilar, ct.arred(lado[0]), ct.arred(lado[1]))
                mudou = self._transicao_num_no(pilar, {k: por[k] for k in ks}, a_set, b_set, fora, existente, chave,
                                               viga_no_pilar, com_mola, separadas) or mudou
            feitos += mudou
        return feitos

    def _transicao_num_no(self, pilar: str, por: dict, a_set: set, b_set: set, fora: set, c_existente, chave,
                          da_viga, com_mola, separadas: set) -> bool:
        """As vigas `por` (com o nó no mesmo ponto do `pilar`, D-2946) no nó central da hospedeira, ou no da própria
        viga de transição (D-2440 e D-2564). `separadas`: as que têm outro vão, comum, do outro lado deste pilar
        (D-4087); a que só tem o vão da transição ali segue com a P1 em dobro (V907 no P44 da OBRA-15: metade do momento
        em cada uma). Devolve se mudou o pilar."""
        trans = [k for k in sorted(por) if k in a_set or (k in b_set and k not in fora)]
        if not trans:
            return False                          # só B com o nó fora do centro: a P1 própria, como está
        propria = any(k in fora for k in trans)          # A com o nó fora do centro: não entra no de outra viga
        termina_todas = all(len(por[k]) == 1 for k in trans)
        # D-4087: os outros vãos da própria viga de transição não a hospedam: cada lado chega pela sua P1
        comuns = sorted((k for k in por if k not in a_set and k not in b_set and k not in fora and k[:2] not in trans),
                        key=lambda k: (-len(por[k]), k))
        hospede = None
        for k in comuns:
            if propria or (len(por[k]) == 1 and termina_todas):
                continue                          # canto em L: o TQS afasta o nó da outra viga (2 cm)
            lados = [b for b in por[k] if com_mola(b, pilar)]
            if lados or c_existente:
                hospede = (k, lados)
                break
        if hospede is None and not any(k in a_set for k in trans):
            return False                          # B sozinha: fica como está
        if hospede is None and any(k in separadas for k in trans):
            c_existente = None                    # D-4087: o nó central que existe é o dos outros vãos da viga
        c_id = c_existente or ct.id_curto("N", *chave)
        if c_id not in self.nos:
            self.nos[c_id] = replace(self.nos[pilar], id=c_id)
        if hospede is not None and hospede[1]:
            mola, t = self._ao_no_central(c_id, pilar, hospede[1])
            self._ligacao_p1_central(c_id, pilar, mola, t, hospede[1][0], chave + (hospede[0][0],))
        for k in trans:
            lados = [b for b in self.barras if b.tipo == "portico" and da_viga(b) == k and com_mola(b, pilar)]
            if not lados:
                continue
            mola, t = self._ao_no_central(c_id, pilar, lados)
            if k in a_set:
                self._ligacao_p1_central(c_id, pilar, mola, t, lados[0], chave + (k[0],), do_super=False)
                if hospede is None and k in separadas:
                    hospede = (k, lados)          # D-4087: no superelemento não há barra deste vão, nem a P1 dela
                elif hospede is None:             # a viga A é a hospedeira: a P1 do superelemento em paralelo
                    self._ligacao_p1_central(c_id, pilar, mola, t, lados[0], chave + (k[0], "super"))
                    hospede = (k, lados)
        return True

    def faces_no_apoio_da_viga(self) -> None:
        """D-3018 (OBRA-7, FOR0011MSE.GRE, P1): a face da laje no lado comprido do pilar vai por RIGID ao apoio mais perto dela,
        o mesmo da grelha. Quando ele é o apoio de uma viga (nó 30, da V901), a face gira e desce com esse nó, que vai ao
        pilar pela P1 da viga, e não com o centro do pilar. Aqui: a viga que já tem nó central (D-2406, D-2440).
        A P1 do superelemento sai perpendicular à ÚLTIMA barra que chega ao nó (994 das 995 ligações das 14 plantas): a da
        viga, quando ela termina no pilar (o pedaço da ponta é numerado no fim, ao cortá-la); o RIGID da última face da laje,
        quando ela só começa ali (P1: o RIGID de (0; 0) a (0,10; −0,33) dá a ligação (0,096; 0,029), como a D-2561)."""
        if self.apoio_fora_do_centro:
            self._nos_centrais_dos_apoios()
        apoios: dict[str, list] = {}                         # nó central → pontos do pilar de onde a viga sai
        termina: set[str] = set()
        for b in self.barras:
            for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
                if no in self.nos_centrais and b.tipo == "portico" and not any(o.motivo == "vi_viga_p1_central" for o in b.origem):
                    apoios.setdefault(no, []).append(self.ponta(no, off))
                    if no == b.no_j:
                        termina.add(no)
        no_apoio: dict[str, list] = {}
        for face, pilar, ponto, origem, _vigas in self.faces_no_pilar:
            no_centro = math.dist(self.xyz(pilar), ponto) <= TOL
            c_id = self.no_do_apoio.get((pilar, ponto)) or next((c for c in sorted(apoios) if any(
                math.dist(x, ponto) <= gr.APOIOS_JUNTOS for x in apoios[c])), None)
            if c_id is None or math.dist(self.xyz(c_id), self.xyz(pilar)) > TOL or no_centro and (pilar, ponto) not in self.no_do_apoio:
                continue
            ficam = [b for b in self.novas if not (b.tipo == "elo_rigido" and {b.no_i, b.no_j} == {face, pilar})]
            if len(ficam) == len(self.novas):
                continue                          # a face não está presa ao centro por RIGID (a ligação da laje lisa)
            self.novas = ficam
            self.elo(c_id, face, origem, "vi_laje_pilar")
            x, y, _z = self.xyz(face)
            # a ordem do TQS: as linhas x, de baixo para cima, e depois as linhas y, da esquerda para a direita
            ordem = (1, round(x, 4), round(y, 4)) if origem.motivo.startswith("malha_y") else (0, round(y, 4), round(x, 4))
            no_apoio.setdefault(c_id, []).append((ordem, (x - ponto[0], y - ponto[1])))
        for c_id, faces in no_apoio.items():
            if c_id not in termina and c_id in self.p1_do_super:
                self._p1_perpendicular_a(c_id, max(faces)[1])

    def nos_centrais_no_apoio(self) -> int:
        """D-3918 (OBRA-6, FOR0006MSE.GRE e FOR0001.POR do TQS V25, P202): o nó da viga que TERMINA no pilar fica no apoio
        dela (380 da V301, a 3,5 cm do centro), e a P1 (1564) vai desse ponto ao nó do pilar com o braço rígido do lado do
        PILAR, como a D-1550 no pórtico; com o nó no centro o braço girava com a viga, e na V301, que corre junto da V302 até o
        P202, o giro da P1 subia a ponta e punha as duas vigas a se empurrar (95 e 118 kN opostos, contra 5 e 57 no TQS). A
        viga contínua fica com o nó no centro (D-1938). Aqui, depois de prontas as ligações: o nó central com uma só barra de
        viga passa ao ponto do apoio e o vetor dela vai para o offset da P1 no pilar. Devolve o número de nós mudados."""
        de_viga: dict[str, list] = {c: [] for c in self.nos_centrais}
        p1: dict[str, list] = {c: [] for c in self.nos_centrais}
        for lista in (self.barras, self.novas):
            for k, b in enumerate(lista):
                for no in {b.no_i, b.no_j} & self.nos_centrais if b.tipo == "portico" else ():
                    ligacao = any(o.motivo == "vi_viga_p1_central" for o in b.origem)
                    (p1 if ligacao else de_viga)[no].append((lista, k))
        mudados = 0
        for c_id in sorted(self.nos_centrais):
            if len(de_viga[c_id]) != 1 or not p1[c_id]:
                continue
            lista, k = de_viga[c_id][0]
            b = lista[k]
            em_i = b.no_i == c_id
            off_id = b.offset_i if em_i else b.offset_j
            if off_id is None or math.hypot(*self.offsets[off_id].vetor[:2]) <= TOL:
                continue
            vx, vy, vz = self.offsets[off_id].vetor
            braco = (ct.arred(vx), ct.arred(vy), 0.0)
            q = self.nos[c_id]
            self.nos[c_id] = replace(q, x=ct.arred(q.x + vx), y=ct.arred(q.y + vy))
            novo = None
            if abs(vz) > TOL:                       # o desnível continua na viga
                novo = ct.id_curto("O", c_id, (0.0, 0.0, vz), "vi_no_no_apoio")
                self.offsets[novo] = replace(self.offsets[off_id], id=novo, vetor=(0.0, 0.0, vz))
            lista[k] = replace(b, offset_i=novo) if em_i else replace(b, offset_j=novo)
            for lista, k in p1[c_id]:
                b = lista[k]                         # do pilar (i) ao nó da viga (j), `_ligacao_p1_central`
                xp = self.xyz(b.no_i)
                fim = tuple(ct.arred(xp[n] + braco[n]) for n in range(3))
                off = ct.id_curto("O", b.no_i, braco, "vi_no_no_apoio")
                self.offsets[off] = ct.Offset(off, b.no_i, braco, "eixo_pilar", fim, "vi_no_no_apoio")
                fora = self.offsets[b.offset_j]
                self.offsets[b.offset_j] = replace(fora, ponto_fisico=tuple(ct.arred(self.xyz(c_id)[n] + fora.vetor[n]) for n in range(3)))
                lista[k] = replace(b, offset_i=off)
            mudados += 1
        self._por_viga = self._grade = None
        return mudados

    def _nos_centrais_dos_apoios(self) -> None:
        """D-3893 (OBRA-6, FOR0004MSE.GRE, P7 e P10 girados, TQS V25): o apoio da viga FORA do centro do pilar a que chegam
        faces da laje também é nó do superelemento, com a P1 da própria viga: o 461 (ponta da V105 no P7), com os RIGID
        1469 e 1470 da linha y = 1,121 e a P1 3553; o 553 (V106 no P10), com os RIGID 1299 e 1300 e a P1 3555. Cria o nó
        central (D-2406) dessas vigas; as faces vão a ele em `faces_no_apoio_da_viga`."""
        for _face, pilar, ponto, _o, vigas in self.faces_no_pilar:
            no_centro = math.dist(self.xyz(pilar), ponto) <= TOL
            if not vigas and no_centro and self.apoio_junto_do_centro:
                vigas = self._viga_que_acaba_no_centro(pilar)
            if (pilar, ponto) in self.no_do_apoio or not vigas:
                continue
            lados = [b for b in self.barras if b.tipo == "portico" and b.origem and b.origem[0].elemento_id in vigas and any(
                no == pilar and mola is not None and mola.comprimento > 0.0
                and (no_centro or math.dist(self.ponta(no, off), ponto) <= gr.APOIOS_JUNTOS)
                for no, off, mola in ((b.no_i, b.offset_i, b.mola_i), (b.no_j, b.offset_j, b.mola_j)))]
            if not lados:
                continue
            chave = ("vi_no_do_apoio", pilar, *(ct.arred(x) for x in ponto))
            c_id = self.no_do_apoio[pilar, ponto] = ct.id_curto("N", *chave)
            self.nos[c_id] = replace(self.nos[pilar], id=c_id)
            mola, t = self._ao_no_central(c_id, pilar, lados)
            self._ligacao_p1_central(c_id, pilar, mola, t, lados[0], chave)

    def _viga_que_acaba_no_centro(self, pilar: str) -> tuple[str, ...]:
        """D-4232 (OBRA-15, FOR0006MSE.GRE do TQS V25, P28 do Superior): a viga que acaba no pilar com o apoio ao lado do centro, a
        até `APOIOS_JUNTOS` (a V903, a 5 mm). Os RIGID da laje (3190 e 3191) vão ao nó dela (1729), que gira com a P1, e não ao do
        pilar. A que tem o apoio no próprio centro fica com a ligação de sempre."""
        chegam: dict[str, list] = {}
        for b in self.barras:
            if b.tipo == "portico" and b.origem and b.origem[0].motivo == "trecho_viga":
                for no, off, mola in ((b.no_i, b.offset_i, b.mola_i), (b.no_j, b.offset_j, b.mola_j)):
                    if no == pilar:
                        chegam.setdefault(b.origem[0].elemento_id, []).append((off, mola))
        candidatas = []
        for viga_id, pontas in chegam.items():
            off, mola = pontas[0]
            if len(pontas) == 1 and off is not None and mola is not None:
                x, y = self.offsets[off].vetor[:2]
                if TOL < math.hypot(x, y) <= gr.APOIOS_JUNTOS + 1e-6:
                    candidatas.append((round(math.hypot(x, y), 5), round(x, 5), round(y, 5), viga_id))
        return (min(candidatas)[3],) if candidatas else ()       # duas vigas: a mais perto do centro e, no empate, a da esquerda

    def _p1_perpendicular_a(self, c_id: str, t: tuple[float, float]) -> None:
        """Gira a P1 do superelemento do nó central `c_id`: perpendicular à direção `t` em planta (D-3018)."""
        k = next(k for k, b in enumerate(self.novas) if b.id == self.p1_do_super[c_id])
        b = self.novas[k]
        velho = self.offsets[b.offset_j]
        off = self._offset_p1_central(c_id, t, math.hypot(*velho.vetor))
        self.novas[k] = replace(b, offset_j=off)

    # --- nós ------------------------------------------------------------------------------------------------------
    def no_coincidente(self, x, y, z) -> str | None:
        if self._grade is None:
            self._grade = {}
            for n in sorted(self.nos.values(), key=lambda n: n.id):
                self._grade.setdefault(_celula(n.x, n.y, n.z), []).append(n.id)
        cx, cy, cz = _celula(x, y, z)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for ident in self._grade.get((cx + dx, cy + dy, cz + dz), ()):
                        n = self.nos[ident]
                        if abs(n.x - x) <= TOL and abs(n.y - y) <= TOL and abs(n.z - z) <= TOL:
                            return ident
        return None

    def no_novo(self, g: ct.NoAnalitico, chave) -> str:
        ident = ct.id_curto("N", "vi", chave, g.id)
        if ident not in self.nos:
            self.nos[ident] = ct.NoAnalitico(ident, g.x, g.y, g.z, TODOS, "1", g.planta_id, g.ocorrencia, g.origem)
        return ident

    def barra_da_viga(self, viga_id: str, x: float, y: float, z: float):
        """(barra, t no trecho deformável, dentro) da barra da viga no pórtico mais perto do ponto em planta."""
        if self._por_viga is None:
            self._por_viga = {}
            for b in self.barras:
                if b.tipo == "portico":
                    for e in {o.elemento_id for o in b.origem}:
                        self._por_viga.setdefault(e, []).append(b)
        melhor = None
        for b in self._por_viga.get(viga_id, ()):
            pi_, pj = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
            dx, dy = pj[0] - pi_[0], pj[1] - pi_[1]
            l2 = dx * dx + dy * dy
            if l2 <= 1e-12:
                continue
            t = ((x - pi_[0]) * dx + (y - pi_[1]) * dy) / l2
            tc = min(1.0, max(0.0, t))
            d = math.hypot(pi_[0] + tc * dx - x, pi_[1] + tc * dy - y)
            # nas pontas, o trecho rígido: a distância vai até o nó analítico da ponta
            xi, xj = self.xyz(b.no_i), self.xyz(b.no_j)
            if t < 0.0:
                d = min(d, _dist_segmento((x, y), xi, pi_))
            if t > 1.0:
                d = min(d, _dist_segmento((x, y), pj, xj))
            if d > TOL_EIXO:
                continue
            # a mesma viga em várias ocorrências da planta: a da cota mais perto (viga com desnível fica abaixo)
            # D-1971 (OBRA-9, P102 do Superior): a cota do EIXO da viga (ponta com o offset), não a do nó analítico; a
            # viga que chega ao topo de um pilar mais baixo tem o nó 0,25 m abaixo do eixo e perdia para a barra vizinha
            dz = min(abs(pi_[2] - z), abs(pj[2] - z))
            if melhor is None or (dz, d) < melhor[0]:
                melhor = ((dz, d), b, t)
        if melhor is None:
            return None
        return melhor[1], melhor[2]

    def no_na_viga(self, g: ct.NoAnalitico, viga_id: str, chave) -> str | None:
        achado = self.barra_da_viga(viga_id, g.x, g.y, g.z)
        if achado is None:
            return None
        b, t = achado
        # trecho flexível P1 da ligação viga–pilar (S.3f) fica inteiro na ponta: nó da laje dentro dele vai à ponta
        pi_, pj = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
        comp = math.dist(pi_, pj)
        ci = b.mola_i.comprimento if b.mola_i is not None else 0.0
        cj = b.mola_j.comprimento if b.mola_j is not None else 0.0
        folga = 1e-3 / max(comp, 1e-9)
        no_trecho_i, no_trecho_j = 0.0 < t <= ci / max(comp, 1e-9) + folga, 1.0 > t >= 1.0 - cj / max(comp, 1e-9) - folga
        if self.laje_na_viga_junto_da_p1 and folga < min(t, 1.0 - t) and (no_trecho_i or no_trecho_j):
            # D-3012: a linha da laje que cruza a viga a menos de 0,10 m do nó do pilar é da viga, que segue contínua sobre ele
            corte = self._corte_alem_da_p1(b, no_trecho_i, b.mola_i if no_trecho_i else b.mola_j, g)
            if corte is not None:
                novo = self.no_novo(g, chave)
                self.elo(corte, novo, b.origem[0], "vi_laje_junto_da_p1")
                return novo
        if no_trecho_i:
            t = 0.0
        elif no_trecho_j:
            t = 1.0
        junto = JUNTO_DO_APOIO / max(comp, 1e-9)
        # a viga que depois da solidarização vai até o pilar (PRE.6j) está solta dele no peso próprio: o nó da laje também é dela
        for off, solta, na_ponta, tc in ((b.offset_i, b.liberacoes_caso_i, t <= junto, junto),
                                         (b.offset_j, b.liberacoes_caso_j, t >= 1.0 - junto, 1.0 - junto)):
            if na_ponta and junto < 0.5 and (solta or off and self.offsets[off].motivo == MOTIVO_APOIO_DA_PECA):
                return self._na_ponta_da_peca(g, b, tc, chave)
        if t <= 1e-6 or t >= 1.0 - 1e-6:
            # no trecho rígido (ou na ponta do deformável): o nó de laje liga ao nó do pórtico da ponta por elo
            fim = b.no_i if t <= 1e-6 else b.no_j
            if math.dist(self.xyz(fim), (g.x, g.y, g.z)) <= TOL:
                return fim
            novo = self.no_novo(g, chave)
            self.elo(fim, novo, b.origem[0], "vi_laje_trecho_rigido")
            return novo
        lista = self.cortes.setdefault(b.id, [])
        for tt, no in lista:
            if abs(tt - t) <= 1e-6:
                return no
        novo = self.no_novo(g, chave)
        lista.append((t, novo))
        return novo

    def no_comum_na_viga(self, no: str, viga_id: str) -> None:
        """D-2981: a viga também passa pelo nó `no`, que já está no eixo de outra (a menos de 5 mm do dela)."""
        x = self.xyz(no)
        achado = self.barra_da_viga(viga_id, *x)
        if achado is None or not 1e-6 < achado[1] < 1.0 - 1e-6:
            return
        b, t = achado
        a, c = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
        if math.dist(x, [p + t * (q - p) for p, q in zip(a, c)]) > gr.APOIOS_JUNTOS + 1e-6:
            return
        self.nos_comuns.add(no)
        lista = self.cortes.setdefault(b.id, [])
        if all(abs(tt - t) > 1e-6 for tt, _no in lista):
            lista.append((t, no))

    def _na_ponta_da_peca(self, g: ct.NoAnalitico, b, t: float, chave) -> str:
        """PRE.6b: o nó da laje no ponto de apoio da peça pré-moldada, ou entre ele e o eixo do pilar, é da peça, que gira ali. O
        elo ao nó do pilar poria a carga direto nele; vai a um corte da barra 1 cm para dentro do vão."""
        lista = self.cortes.setdefault(b.id, [])
        corte = next((no for tt, no in lista if abs(tt - t) <= 1e-9), None)
        if corte is None:
            pi_, pj = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
            x, y, z = (pi_[k] + t * (pj[k] - pi_[k]) for k in range(3))
            corte = ct.id_curto("N", "vi_ponta_da_peca", b.id, ct.arred(t))
            self.nos[corte] = ct.NoAnalitico(corte, x, y, z, TODOS, "1", g.planta_id, g.ocorrencia, b.origem)
            lista.append((t, corte))
        novo = self.no_novo(g, chave)
        self.elo(corte, novo, b.origem[0], "vi_laje_trecho_rigido")
        return novo

    # --- nós de laje na seção do pilar que nasce na laje (VI.3b/VI.3c, D-1412) -------------------------------------
    def dividir_lajes_na_secao(self, poli, z: float, chave, pilar_id: str) -> list[str]:
        """As barras de laje da cota `z` que cruzam o contorno `poli` da seção ganham nó em cada cruzamento (como os
        nós da laje nas faces do pilar no FOR0007M.GRE do TQS, ligados ao nó do pilar por barras RIGID). Devolve os
        nós novos."""
        novos, saida = [], []
        lados = list(zip(poli, poli[1:] + poli[:1]))
        for b in self.novas:
            if b.tipo != "grelha_laje":
                saida.append(b)
                continue
            pa, pb = self.xyz(b.no_i), self.xyz(b.no_j)
            if abs(pa[2] - z) > TOL or abs(pb[2] - z) > TOL:
                saida.append(b)
                continue
            ts = sorted({round(t, 9) for a, c in lados
                         for t in [_cruzamento(pa, pb, a, c)] if t is not None and 1e-6 < t < 1.0 - 1e-6})
            if not ts:
                saida.append(b)
                continue
            comp = math.dist(pa, pb)
            ref = self.nos[b.no_i]
            # ponta plastificada da laje na face do pilar, como o .GRE do TQS (barra de 1 cm com I/40 por fora da
            # face, NERVURA.DAT): `grelha_comprimento_plastificado_trelicada` e `grelha_divisor_plastificacao`
            pontas = []
            if self.ponta_face > 0.0 and comp > 0.0:
                dt = self.ponta_face / comp
                for t in ts:
                    meio = (pa[0] + (t + dt / 2) * (pb[0] - pa[0]), pa[1] + (t + dt / 2) * (pb[1] - pa[1]))
                    fora = t + dt if not _dentro(poli, *meio) else t - dt
                    if 1e-6 < fora < 1.0 - 1e-6 and all(abs(fora - u) > 1e-6 for u in ts):
                        pontas.append((min(t, fora), max(t, fora)))
            marcas = sorted({*ts, *(u for par in pontas for u in par)})
            pontos = [(0.0, b.no_i)]
            for t in marcas:
                ident = ct.id_curto("N", "vi", chave, b.id, "secao", pilar_id, t)
                self.nos[ident] = ct.NoAnalitico(ident, ct.arred(pa[0] + t * (pb[0] - pa[0])),
                                                 ct.arred(pa[1] + t * (pb[1] - pa[1])), pa[2], TODOS, "1",
                                                 ref.planta_id, ref.ocorrencia, ref.origem)
                pontos.append((t, ident))
                if t in ts:
                    novos.append(ident)
            pontos.append((1.0, b.no_j))
            lista = []
            for k in range(len(pontos) - 1):
                (ta, na), (tb, nb) = pontos[k], pontos[k + 1]
                ident = ct.id_curto("B", b.id, "secao", pilar_id, k)
                primeiro, ultimo = k == 0, k == len(pontos) - 2
                mods = b.modificadores
                if any(abs(ta - a) <= 1e-9 and abs(tb - c) <= 1e-9 for a, c in pontas):
                    mods = tuple((cj, (fa, fy / self.divisor_face, fz / self.divisor_face, fj))
                                 for cj, (fa, fy, fz, fj) in mods)
                saida.append(replace(b, id=ident, no_i=na, no_j=nb, modificadores=mods,
                                     **({} if primeiro else ponta_interna("i")), **({} if ultimo else ponta_interna("j"))))
                lista.append((ta, tb, ident))
            self.pedacos_laje[b.id] = (comp, lista)
        self.novas = saida
        return novos

    # --- divisão das vigas ----------------------------------------------------------------------------------------
    def dividir_vigas(self) -> None:
        saida = []
        pontas_comuns: dict[str, list] = {}
        for b in self.barras:
            cortes = sorted(self.cortes.get(b.id, ()))
            if not cortes:
                saida.append(b)
                continue
            pi_, pj = self.ponta(b.no_i, b.offset_i), self.ponta(b.no_j, b.offset_j)
            o0 = b.origem[0]
            a0, a1 = o0.intervalo if o0.intervalo else (0.0, 1.0)
            pontos = [(0.0, b.no_i, b.offset_i)]
            for t, no in cortes:
                p = tuple(pi_[k] + t * (pj[k] - pi_[k]) for k in range(3))
                x = self.xyz(no)
                v = tuple(ct.arred(p[k] - x[k]) for k in range(3))
                off = None
                # D-2981: no nó comum às duas vigas a barra vai de nó a nó, como no TQS. O trecho rígido de milímetros, diferente em
                # cada viga, punha nos pedaços de 10 cm cortantes opostos de centenas de kN (rigidez 12EI/L³)
                if no not in self.nos_comuns and any(abs(c) > 1e-9 for c in v):
                    off = ct.id_curto("O", no, v, "vi_laje_viga")
                    self.offsets[off] = ct.Offset(off, no, v, "altura_viga", tuple(ct.arred(c) for c in p),
                                                  "vi_laje_viga")
                pontos.append((t, no, off))
            pontos.append((1.0, b.no_j, b.offset_j))
            for k, vizinho in ((0, 1), (-1, -2)):          # D-2981: as duas também saem do mesmo ponto do pilar
                t, no, off = pontos[k]
                if pontos[vizinho][1] in self.nos_comuns:
                    x = self.ponta(no, off)
                    juntas = pontas_comuns.setdefault(no, [])
                    igual = [o for o in juntas if math.dist(self.ponta(no, o), x) <= gr.APOIOS_JUNTOS + 1e-6]
                    if igual:
                        pontos[k] = (t, no, igual[0])
                    else:
                        juntas.append(off)
            self.pedacos[b.id] = (math.dist(pi_, pj), [])
            for k in range(len(pontos) - 1):
                (ta, na, oa), (tb, nb, ob) = pontos[k], pontos[k + 1]
                intervalo = (ct.arred(a0 + ta * (a1 - a0)), ct.arred(a0 + tb * (a1 - a0))) if o0.intervalo else None
                origem = tuple(replace(o, intervalo=intervalo) for o in b.origem)
                ident = ct.id_curto("B", b.id, "vi", k)
                self.pedacos[b.id][1].append((ta, tb, ident))
                saida.append(replace(b, id=ident, no_i=na, no_j=nb, offset_i=oa, offset_j=ob, origem=origem,
                                     **({} if k == 0 else ponta_interna("i")),
                                     **({} if k == len(pontos) - 2 else ponta_interna("j"))))
        self.barras = saida


def _solo_no_no(laje, molas: list, no: str, ident: str, ponto, estacas: dict) -> ct.Vinculo:
    """SE.4a2 (D-2811): o solo no nó da laje sobre base elástica. No plano, como o TQS (FOR0002M.GRE do EST-RADIER e do EST-RADIER-2):
    X e Y presos sem kx e ky; com eles digitados, molas (kN/m por nó). `molas`: [(x, y, vínculo da grelha)], mais de um na base do pilar
    que nasce na laje, em `ponto` (os cruzamentos da malha dentro da seção dele).
    SE.5 (D-2819): `estacas` = {id: `radier_estacas.EstacaMola`} da laje, com as seis molas acopladas de cada uma no nó. Como o TQS (FOR0002M.GRE do
    EST-RADIER-EST-H), o solo sem kx e ky prende X e Y mesmo com mola horizontal nas estacas; o nó da estaca com mola horizontal fica só com ela."""
    kx, ky = (float(v) for v in [*(getattr(laje, "base_elastica_horizontal", None) or ()), 0.0, 0.0][:2])
    no_solo = [any(o.motivo == gr.MOTIVO_BASE_ELASTICA for o in v.origem) for _x, _y, v in molas]
    verticais, k_estacas = [], np.zeros((6, 6))
    for x, y, v in molas:
        uz = dict(v.molas)["UZ"]
        for e in (estacas[i] for i in res.ids_no_vinculo(v, laje.id)) if laje is not None else ():
            uz -= e.rigidez((x, y, ponto[2]))[2, 2]
            k_estacas += e.rigidez(ponto)
        verticais.append((x, y, uz))
    uz, acopladas = gr.solo_no_mestre(verticais, ponto)
    preso = max(kx, ky) <= 0.0 and (any(no_solo) or float(k_estacas[0, 0]) <= 0.0)
    if preso:                                     # X e Y não andam: a mola neles não trabalha, e o solver a recusa
        k_estacas[:2, :] = k_estacas[:, :2] = 0.0
    if k_estacas.any():
        uz, acopladas = gr.molas_da_matriz(gr.matriz_das_molas(uz, acopladas) + k_estacas)
    plano = tuple((g, k * sum(no_solo)) for g, k in (("UX", kx), ("UY", ky)) if k > 0.0 and any(no_solo))
    if plano and k_estacas.any():
        uz, acopladas = gr.molas_da_matriz(gr.matriz_das_molas((*uz, *plano), acopladas))
        plano = ()
    origem = tuple(dict.fromkeys(o for _x, _y, v in molas for o in v.origem))
    return replace(molas[0][2], id=ident, no=no, restricoes=(preso, preso, False, False, False, False), molas=(*uz, *plano), acopladas=acopladas,
                   origem=origem)


def _cargas_nos_pedacos(snap: ct.AnalysisSnapshot, pedacos: dict) -> dict:
    """As cargas do pórtico nas barras divididas passam aos pedaços, na mesma posição ao longo do trecho deformável
    (cada pedaço é um pedaço do mesmo trecho: [ta·L, tb·L])."""
    cargas, concentradas, engastes = [], [], []
    for cb in snap.cargas:
        if cb.barra_id not in pedacos:
            cargas.append(cb)
            continue
        comp, lista = pedacos[cb.barra_id]
        a, b = cb.trecho if cb.trecho is not None else (0.0, comp)
        for ta, tb, nova in lista:
            la, lb = ta * comp, tb * comp
            lo, hi = max(a, la), min(b, lb)
            if hi - lo <= 1e-9:
                continue
            trecho = None if (cb.trecho is None) else (ct.arred(lo - la), ct.arred(hi - la))
            cargas.append(replace(cb, id=ct.id_curto("Q", cb.id, nova), barra_id=nova, trecho=trecho))
    for cc in snap.cargas_concentradas:
        if cc.barra_id not in pedacos:
            concentradas.append(cc)
            continue
        comp, lista = pedacos[cc.barra_id]
        ta, tb, nova = next(((ta, tb, n) for ta, tb, n in lista if cc.posicao <= tb * comp + 1e-9), lista[-1])
        concentradas.append(replace(cc, id=ct.id_curto("C", cc.id, nova), barra_id=nova,
                                    posicao=ct.arred(min(max(cc.posicao - ta * comp, 0.0), (tb - ta) * comp))))
    for e in snap.engastamentos:
        if e.barra_id not in pedacos:
            engastes.append(e)
            continue
        _comp, lista = pedacos[e.barra_id]
        mj = e.momento_j if e.momento_j is not None else e.momento
        for ta, tb, nova in lista:
            ma = tuple(ct.arred(e.momento[k] + ta * (mj[k] - e.momento[k])) for k in range(3))
            mb = tuple(ct.arred(e.momento[k] + tb * (mj[k] - e.momento[k])) for k in range(3))
            engastes.append(replace(e, id=ct.id_curto("E", e.id, nova), barra_id=nova, momento=ma,
                                    momento_j=None if e.momento_j is None else mb))
    impostas = []                                       # TR.1: a mesma deformação livre em cada pedaço
    for d in snap.deformacoes_impostas:
        if d.barra_id not in pedacos:
            impostas.append(d)
            continue
        impostas += [replace(d, id=ct.id_curto("DI", d.id, nova), barra_id=nova)
                     for _ta, _tb, nova in pedacos[d.barra_id][1]]
    return {"cargas": tuple(cargas), "cargas_concentradas": tuple(concentradas), "engastamentos": tuple(engastes),
            "deformacoes_impostas": tuple(impostas)}


def _tramos_de_transicao(projeto, edificio) -> dict[tuple, tuple]:
    """D-4087: {(viga, ocorrência): (eixo, vãos)} das vigas de transição achadas pela geometria em que só os vãos onde o
    pilar nasce são de transição (`portico_transicao_extensao`); as marcadas «Sempre» e as de um vão só vão inteiras."""
    if cr.valor_efetivo("portico_transicao_extensao", projeto.criterios, edificio.norma, edificio=edificio.id).valor \
            == pn.VIGA_INTEIRA:
        return {}
    vigas = {v.id: (pav.id, v) for pav in edificio.pavimentos for v in pav.vigas}
    achados = pn.trechos_de_transicao(edificio)
    saida = {}
    for (vid, oc), vaos in achados.items():
        if vaos is None or (vid, None) in achados:
            continue
        pav, v = vigas[vid]
        eixo = [tuple(map(float, q)) for q in pt.ler(v, pav, oc).pontos]
        if sum(s1 - s0 for s0, s1 in vaos) < pg.comprimento(eixo) - OUTRO_VAO_MINIMO:
            saida[vid, oc] = (eixo, vaos)
    return saida


def _viga_da_linha(g: ct.AnalysisSnapshot, no: str, viga_do_no: dict) -> tuple | None:
    """D-2405: (viga, ponto) do nó da viga em cujo eixo começa a linha da laje que termina em `no` (face do pilar): anda
    pelas barras de laje a partir de `no` (a linha tem até 3 barras do eixo à face) até um nó de viga."""
    vistos, fila = {no}, [no]
    for _ in range(4):
        prox = []
        for n in fila:
            for b in g.barras:
                if b.tipo != "grelha_laje" or n not in (b.no_i, b.no_j):
                    continue
                o = b.no_j if b.no_i == n else b.no_i
                if o in viga_do_no:
                    p = g.no(o)
                    return viga_do_no[o], (p.x, p.y, p.z)
                if o not in vistos:
                    vistos.add(o)
                    prox.append(o)
        fila = prox
    return None


def _inercia_da_alma_no_plano(secao) -> float:
    """D-3915 (OBRA-9, OBRA-6 e OBRA-15, FOR*MSE.GRE do TQS V25): fator da inércia da nervura no plano do piso. Nas 38 seções T
    de nervura das três obras a I3 do superelemento é h·bw³/12, a da alma, sem a mesa (9 × 20 com capa de 4 e intereixo de 49:
    1,215·10⁻⁵ m⁴, e não os 4,02·10⁻⁴ do T); com a mesa o piso ficava 33 × mais rígido entre as vigas."""
    if secao.forma != "T_nervura" or secao.iz <= 0.0:
        return 1.0
    dim = dict(secao.dimensoes)
    bw = (dim["bw_inferior"] + dim["bw_superior"]) / 2
    return min(1.0, dim["h"] * bw ** 3 / 12.0 / secao.iz)


def _secao_do_pilar(pilar) -> list[tuple[float, float]]:
    """Contorno da seção do primeiro lance (m, global), ou [] se o pilar não tem lance."""
    from estructo.geometria.solidos import caixa_do_pilar
    lances = getattr(pilar, "lances", None) or []
    if not lances:
        return []
    try:
        return [(float(x), float(y)) for x, y in caixa_do_pilar(pilar, lances[0])]
    except Exception:                                   # noqa: BLE001 (seção sem contorno: fica o raio)
        return []


def _cordas_curtas(m, g, no_g, mapa, parceiro) -> dict[str, tuple]:
    """D-2561 (FOR0006MSE.GRE da Cobertura do EST-OP-TRANS-5, TQS V26, P8 30 × 60 a 45°): a linha da laje que corta o
    pilar por uma corda curta, em que as duas faces dividem a corda ao meio (não cabe o d/2 da G11 de cada lado), não tem
    P1 própria: as faces vão por RIGID ao nó central da viga (1503). São as y = 6,30 (corda de 3,6 cm, RIGID 1971 e
    1972) e x = 12,25 (13,6 cm, RIGID 2990 e 2991). A x = 11,90 (42 cm) guarda a P1 em cada face (5746 e 5750). Devolve
    {nó da grelha: (nó central, origem)}, só nos pilares com nó central (D-2406)."""
    saida: dict[str, tuple] = {}
    no_xy = {(round(no_g[k].x, 3), round(no_g[k].y, 3)): k for k in mapa}
    for v in g.vinculos:
        if v.no not in mapa or v.mola_regra is None or not any(o.motivo == "apoio_laje_grelha" for o in v.origem):
            continue
        k = {(a, b): c for a, b, c in v.mola_regra.coeficientes}
        kz = k.get(("UZ", "UZ"), 0.0)
        if kz <= 0.0:
            continue
        r = (-k.get(("UZ", "RY"), 0.0) / kz, k.get(("UZ", "RX"), 0.0) / kz)
        d = math.hypot(*r)
        n = no_g[v.no]
        dono = m.no_do_pilar(v.origem[0].elemento_id, m.nos[mapa[v.no]])
        if d <= 1e-6 or dono is None:
            continue
        q = m.nos[dono[0]]
        c_id = m.centrais.get((round(q.x, 3), round(q.y, 3), round(q.z, 3)))
        outra = no_xy.get((round(n.x + 2.0 * r[0], 3), round(n.y + 2.0 * r[1], 3)))     # a face do outro lado da corda
        if c_id is None or outra is None:
            continue
        saida[v.no] = (c_id, v.origem[0])
        if parceiro.get(v.no) == outra:                       # as duas faces num apoio só (elo entre elas na grelha)
            saida[outra] = (c_id, v.origem[0])
    return saida


def _dentro(poli, x: float, y: float) -> bool:
    """Ponto dentro do polígono ou na borda (1 mm), pelo número de cruzamentos do raio horizontal."""
    for (ax, ay), (bx, by) in zip(poli, poli[1:] + poli[:1]):
        if _dist_segmento((x, y), (ax, ay), (bx, by)) <= TOL:
            return True
    dentro = False
    for (ax, ay), (bx, by) in zip(poli, poli[1:] + poli[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            dentro = not dentro
    return dentro


def _cruzamento(pa, pb, a, c) -> float | None:
    """t em [0, 1] ao longo de pa–pb (planta) onde ele cruza o lado a–c, ou None (paralelos ou fora)."""
    rx, ry = pb[0] - pa[0], pb[1] - pa[1]
    sx, sy = c[0] - a[0], c[1] - a[1]
    den = rx * sy - ry * sx
    if abs(den) <= 1e-12:
        return None
    qx, qy = a[0] - pa[0], a[1] - pa[1]
    t = (qx * sy - qy * sx) / den
    u = (qx * ry - qy * rx) / den
    return t if (-1e-9 <= u <= 1.0 + 1e-9 and -1e-9 <= t <= 1.0 + 1e-9) else None


def _celula(x, y, z) -> tuple[int, int, int]:
    return (math.floor(x / TOL), math.floor(y / TOL), math.floor(z / TOL))


def _dist_segmento(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 <= 1e-12:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = min(1.0, max(0.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1])


def _nos_de_pilar(m: _Montagem, pilares: dict, z: float) -> list[tuple[str, object]]:
    """[(nó, pilar)] dos nós de pilar na cota `z`. D-3990: o topo de um pilar e o pé do que nasce no mesmo ponto são um nó só, que
    entra pelos dois, o de seção maior primeiro; antes valia o primeiro dos identificadores, e com o de cima, menor, as faces fora
    do alcance dele ficavam soltas do pilar."""
    out = []
    for n in m.nos.values():
        if abs(n.z - z) > TOL or n.id in m.centros_de_faixa:
            continue
        do_no = {o.elemento_id: pilares[o.elemento_id] for o in n.origem if o.motivo == "pilar" and o.elemento_id in pilares}
        out += [(n.id, p) for p in sorted(do_no.values(), key=lambda p: -_raio_do_pilar(p))]
    return out


def _pilar_da_face(m: _Montagem, nos_pilar: list, n: ct.NoAnalitico, apoio: tuple | None = None):
    """O (nó, pilar) mais perto da face `n` da laje entre os que a alcançam, ou None. D-3018 (OBRA-7, TELHADO, P1): o pilar
    menor que nasce sobre outro podia estar mais perto sem alcançar a face, e ela ficava solta. + TOL (24/12/2026): a face no
    canto exato do pilar (P5 40 × 80 do EST-OP-LAJES-PUN, linha x = 0,70) ficava solta no arredondamento. `apoio` (D-3990): o
    pilar da grelha a que o RIGID da face vai e o ponto (x, y) dele. Com o nó desse pilar no ponto, é ele: na OBRA-6
    (FOR0004MSE.GRE do TQS V25) as quatro faces do P17 19 × 40 vão ao 1467, o nó dele, e nenhuma ao P102, que nasce sobre
    ele a 10,5 cm do centro; as do P4 (Ø 40) vão ao 61, com a ligação do P4, e não ao P101, que nasce no mesmo ponto."""
    if apoio is not None:
        pid, (x, y) = apoio
        do_apoio = next((q for q in nos_pilar if q[1].id == pid
                         and math.hypot(m.nos[q[0]].x - x, m.nos[q[0]].y - y) <= gr.APOIOS_JUNTOS), None)
        if do_apoio is not None:
            return do_apoio
    d = [(math.hypot(m.nos[q[0]].x - n.x, m.nos[q[0]].y - n.y), q) for q in nos_pilar]
    return min((x for x in d if x[0] <= _raio_do_pilar(x[1][1]) + TOL), key=lambda x: x[0], default=(0.0, None))[1]


def _raio_do_pilar(pilar) -> float:
    lc = pilar.lances[0] if getattr(pilar, "lances", None) else pilar
    return 0.5 * math.hypot(float(getattr(lc, "b", 0.2) or 0.2), float(getattr(lc, "h", 0.2) or 0.2))


def _giros_sem_rigidez(nos: dict, barras, vinculos, candidatos: set) -> dict:
    """RR.42 (17/12/2026): a regra da grelha (`grelha._Gerador.giros_sem_rigidez`, OBRA-7, 07-TIPO-01, L505) nos nós de
    laje que o Modelo VI cria no pórtico (`candidatos`): nó em que todas as barras são colineares, alinhadas com X ou Y
    e sem rigidez à torção (fJ = 0 em todos os conjuntos, ou a torção liberada na ponta), sem vínculo, fica com o giro
    em torno desse eixo preso (GL inativo). O giro não tem rigidez nem recebe momento das barras (a carga da laje dá
    flexão, no outro giro), então nada muda no resto; sem isso o solver acusa mecanismo (OBRA-7: 13 nós das nervuradas
    L505 e L902 na face da viga, só com a barra da malha em Y, e o pórtico não montava). A grelha já deixa esses GL
    inativos; no pórtico ficam ativos UX, UY, UZ e RZ (o plano do piso e a flexão da barra). Devolve {nó: gl_ativos}."""
    por_no: dict[str, list] = {}
    for b in barras:
        if b.no_i in candidatos:
            por_no.setdefault(b.no_i, []).append((b, b.liberacoes_i))
        if b.no_j in candidatos:
            por_no.setdefault(b.no_j, []).append((b, b.liberacoes_j))
    com_vinculo = {v.no for v in vinculos}
    saida = {}
    for no, lista in sorted(por_no.items()):
        if no in com_vinculo:
            continue
        eixo = None
        for b, lib in lista:
            pa, pb = nos[b.no_i], nos[b.no_j]
            L = math.hypot(pb.x - pa.x, pb.y - pa.y)
            if L < 1e-9 or abs(pb.z - pa.z) > 1e-9:
                eixo = None
                break
            t = ((pb.x - pa.x) / L, (pb.y - pa.y) / L)
            if eixo is None:
                eixo = t
            elif abs(eixo[0] * t[1] - eixo[1] * t[0]) > 1e-6:
                eixo = None
                break
            fjs = [mod[3] for _c, mod in b.modificadores] or [1.0]
            if max(fjs) > 0.0 and not lib[3]:
                eixo = None
                break
        if eixo is None:
            continue
        ativos = list(nos[no].gl_ativos)
        if abs(abs(eixo[0]) - 1.0) < 1e-9:
            ativos[3] = False                                   # barras em X: RX sem rigidez
        elif abs(abs(eixo[1]) - 1.0) < 1e-9:
            ativos[4] = False                                   # barras em Y: RY sem rigidez
        else:
            continue
        saida[no] = tuple(ativos)
    return saida


def _medidas_laje_lisa(projeto, edificio, m, g, pav, oc, pilar_no: str, pilar, faces: list, parceiro: dict):
    """D-2593: (J, I transversal, material, direção) da ligação de 0,10 m da laje lisa no `pilar`, ou None quando a regra
    não vale e as faces ficam presas ao nó do pilar por elo rígido: viga do pórtico no pilar, vínculo da grelha sem a
    mola do pilar inteiro (`Grelha.mola_g11_desligado`) ou seção que não é um retângulo nos eixos x e y (sem medida no
    TQS). `faces`: [(nó da grelha, nó do pórtico, origem do elo)]."""
    from estructo.analitico.portico import fator_p1_superelemento
    from estructo.geometria import poligonos as pg
    from estructo.geometria.solidos import caixa_do_pilar
    from estructo.modelo import pavimento_tipo as pt
    from estructo.normas import materiais_6118 as m6118

    def criterio(nome):
        return _criterio(projeto, edificio, nome)

    no_pilar = [b for b in m.barras if pilar_no in (b.no_i, b.no_j)]
    # viga no pilar (a P1 dela) ou mudança de seção (elo ao lance, sem medida no TQS). D-3990: com o pilar que nasce sobre ele
    # (P102 sobre o P17 da OBRA-6) o TQS põe a mesma ligação: 3580, do nó da laje 1467 ao do pilar 2043
    do_pilar = {"lance_pilar", "pilar_sobre_pilar"} if m.pilar_da_grelha else {"lance_pilar"}
    # D-4084: a viga que só passa ao lado do centro (D-3911) tem o nó dela à parte, e as faces ficam com a ligação da laje lisa
    ao_lado = [b for b in no_pilar if m.central_so_no_centro and m.laje_lisa_viga_ao_lado and b.tipo == "portico" and b.origem
               and b.origem[0].motivo.startswith("trecho_viga") and m._afastamento(b, m.nos[pilar_no]) > gr.APOIOS_JUNTOS]
    no_pilar = [b for b in no_pilar if b not in ao_lado]
    if any(b.origem and b.origem[0].motivo not in do_pilar for b in no_pilar):
        return None
    no_pilar = [b for b in no_pilar if b.tipo != "elo_rigido"]
    regra = next((v.mola_regra for v in g.vinculos if v.no == parceiro.get(faces[0][0])), None)
    k = {(a, b): c for a, b, c in (regra.coeficientes if regra else ())}
    if not k.get(("RX", "RX")) or not k.get(("RY", "RY")) or ("UZ", "UZ") in k:
        return None
    dos_lados = m.laje_lisa_nos_lados and getattr(pilar, "forma", "") == "Retangular"      # D-3991
    if ("RX", "RY") in k and not dos_lados:
        return None
    p = pt.ler(pilar, pav, oc)
    lance = p.lance(pav)
    if lance is None:
        return None
    poli = caixa_do_pilar(p, lance, topo=True)
    lado_x, lado_y = (max(q[e] for q in poli) - min(q[e] for q in poli) for e in (0, 1))
    circular = getattr(p, "forma", "") == "Circular"      # VI.11e6c: a mesma regra, com o I do círculo (P3 e P11, D-2593)
    c_g, s_g = 1.0, 0.0
    if dos_lados and len(poli) == 4:
        # D-3991 (FOR0004MSE.GRE da OBRA-6): os «lados x e y» são os da SEÇÃO, antes do giro do pilar na planta: os 19 × 50 a
        # 0°, 90°, 180° e 27,2° têm todos I = 1,171·10⁻⁴ m⁴ e 13 520 tf·m/rad; com os lados da planta, os a 90° trocavam os dois
        lado_x, lado_y = math.dist(poli[0], poli[1]), math.dist(poli[1], poli[2])
        c_g, s_g = math.cos(p.angulo), math.sin(p.angulo)
    if not circular and (len(poli) != 4 or abs(abs(pg.area(poli)) - lado_x * lado_y) > 1e-6):
        return None
    linhas_y = [(m.nos[no].x, m.nos[no].y) for _g, no, org in faces if org.motivo.startswith("malha_y_")]
    if circular:                                          # a linha tangente ao círculo não conta (P3: x = 12,25)
        linhas_y = [q for q in linhas_y if abs(q[1] - m.nos[pilar_no].y) > 0.02]
    linhas_x = [(m.nos[no].y, m.nos[no].x) for _g, no, org in faces if org.motivo.startswith("malha_x_")]
    material = next((m.materiais[b.material_id] for b in g.barras if b.tipo == "grelha_laje"
                     and faces[0][0] in (b.no_i, b.no_j)), None)
    if not (linhas_y or linhas_x) or material is None:
        return None
    fator = criterio("portico_fator_modulo")
    ajuste = fator / material.fator_e                  # rigidez com o E do pórtico, seja qual for o do material
    # 4·I·Σ(1/Lᵢ) do pilar inteiro, desfeito o divisor de rotação da G11 que a grelha aplica
    k_xx, k_yy, k_xy = (k.get((a, b), 0.0) * regra.redmol for a, b in (("RX", "RX"), ("RY", "RY"), ("RX", "RY")))
    # I = x·y³/12 e y·x³/12, com x e y os lados da seção
    giro_x = k_xx * c_g * c_g + k_yy * s_g * s_g + 2.0 * k_xy * c_g * s_g
    giro_y = k_xx * s_g * s_g + k_yy * c_g * c_g - 2.0 * k_xy * c_g * s_g
    fck_pilar = min(m.materiais[b.material_id].fck for b in no_pilar)
    # P1 com Leqv = Lapo: o corte por LEPMOV·bw da viga não tem par na laje (hipótese, D-2593)
    inercia = (criterio("portico_p1_fator_inercia") * giro_y / 4.0 / criterio("portico_redmol") / fator
               * m6118.modulo_secante(fck_pilar) / m6118.modulo_secante(material.fck)               # D-183 e D-1661
               * fator_p1_superelemento(fck_pilar, criterio))                                       # D-2597
    comp = 0.10
    # última linha y, face de cima; sem linha y (pilar no bordo da laje), a última linha x, face da direita (VI.11e6c)
    xf, yf = max(linhas_y) if linhas_y else max(linhas_x)[::-1]
    c = m.nos[pilar_no]
    r = math.hypot(c.x - xf, c.y - yf)
    if r <= 1e-6:
        return None
    w = ((c.y - yf) / r, -(c.x - xf) / r)              # como na ligação da G11 (D-1972): t da face ao centro, w = (t1, −t0)
    fator_t = criterio("portico_p1_fator_torcao") or 2.4
    return fator_t * inercia * ajuste, giro_x * comp * ajuste, material.id, w


def _fator_g11(projeto, edificio, m, g, pilar_no: str, v) -> float:
    """D-2628 (VI.11d2s10; FOR0008MSE.GRE e FOR0008M.RSX do EST-OP-TRANS-16, TQS V26): a ligação P1 da laje maciça no
    pilar usa o Eci do PILAR, como a P1 das vigas (D-1661 e D-2597) e a da laje lisa (D-2593): k_n × Ecs(pilar)/Ecs(laje)
    × 1/(fator·αi) = Eci(pilar)/(1,1·Ecs(laje)) (NBR 6118:2023 8.2.8). Pilar C40 e laje C30: 1,200; tudo C30: 1,039."""
    from estructo.analitico.portico import fator_p1_superelemento
    from estructo.normas import materiais_6118 as m6118
    fck = m.fck_do_pilar(pilar_no)
    laje = next((x.fck for x in g.materiais if v.mola_regra is not None and x.id == v.mola_regra.material_id), None)
    if not fck or not laje:
        return 1.0
    return (m6118.modulo_secante(fck) / m6118.modulo_secante(laje)
            * fator_p1_superelemento(fck, lambda nome: _criterio(projeto, edificio, nome)))


def incorporar_lajes(projeto, edificio, snap: ct.AnalysisSnapshot, grelhas=None, mapas=None,
                     _hash: bool = True) -> ct.AnalysisSnapshot:
    """O pórtico `snap` com as barras de laje de todas as grelhas da transferência (ou das `grelhas` dadas, lista de
    (planta, ocorrência, nível, snapshot da grelha)) dentro dele (Modelo VI). As cargas do pórtico nas vigas divididas
    passam aos pedaços. `mapas` (dict, opcional) recebe, por (planta, ocorrência, nível), o nó do pórtico de cada nó da
    grelha que entrou. `_hash=False` (PG.60, uso interno): sem o hash, para um snapshot intermediário."""
    from estructo.analitico.transferencia import topos_dos_muros
    f_laje = _criterio(projeto, edificio, "inercia_lajes")
    m = _Montagem(snap, f_laje)
    m.ponta_face = _criterio(projeto, edificio, "grelha_comprimento_plastificado_trelicada")
    ligacao_p1 = _criterio(projeto, edificio, "portico_vi_laje_pilar_p1") >= 0.5
    no_central = _criterio(projeto, edificio, "portico_vi_no_central_da_viga") >= 0.5   # D-2406
    atravessa_central = _criterio(projeto, edificio, "portico_vi_atravessa_no_central") >= 0.5   # D-2983
    corda_curta = _criterio(projeto, edificio, "portico_vi_corda_curta_no_central") >= 0.5   # D-2561
    m.laje_na_viga_junto_da_p1 = _criterio(projeto, edificio, "portico_vi_laje_na_viga_junto_da_p1") >= 0.5   # D-3012
    m.p1_pela_face = _criterio(projeto, edificio, "portico_vi_p1_central_pela_face") >= 0.5   # D-2561
    laje_lisa = _criterio(projeto, edificio, "portico_vi_laje_lisa_no_central") >= 0.5   # D-2593
    plano_inteiro = _criterio(projeto, edificio, "portico_vi_laje_inercia_no_plano") >= 0.5   # D-3516
    plano_da_alma = _criterio(projeto, edificio, "portico_vi_nervura_plano_da_alma") >= 0.5   # D-3915
    mais_perto = _criterio(projeto, edificio, "portico_vi_nasce_laje_no_mais_perto") >= 0.5   # D-2407
    no_mais_perto = _criterio(projeto, edificio, "grelha_face_no_apoio_mais_perto") >= 0.5   # D-3890
    m.apoio_junto_do_centro = _criterio(projeto, edificio, "portico_vi_laje_no_apoio_junto_do_centro") >= 0.5   # D-4232
    m.apoio_fora_do_centro = _criterio(projeto, edificio, "portico_vi_no_do_apoio_fora_do_centro") >= 0.5   # D-3893
    m.pilar_da_grelha = _criterio(projeto, edificio, "portico_vi_face_no_pilar_da_grelha") >= 0.5   # D-3990
    m.laje_lisa_nos_lados = _criterio(projeto, edificio, "portico_vi_laje_lisa_lados_do_pilar") >= 0.5   # D-3991
    m.laje_lisa_viga_ao_lado = _criterio(projeto, edificio, "portico_vi_laje_lisa_viga_ao_lado") >= 0.5   # D-4084
    m.central_so_no_centro = _criterio(projeto, edificio, "portico_vi_central_so_no_centro_do_pilar") >= 0.5   # D-3911
    m.divisor_face = max(1.0, _criterio(projeto, edificio, "grelha_divisor_plastificacao"))
    pilares = {p.id: p for p in edificio.pilares}
    m._pilares = pilares
    if _criterio(projeto, edificio, "portico_vi_pilar_em_faixas") >= 0.5:   # D-2930
        snap = pf.cargas_nas_faixas(snap, pf.expandir(projeto, edificio, m))
    lajes_no_solo = {laje.id: laje for pav in edificio.pavimentos for laje in pav.lajes}
    if _criterio(projeto, edificio, "portico_vi_transicao_por_vao") >= 0.5:
        m.tramos_de_transicao = _tramos_de_transicao(projeto, edificio)      # D-4087
        m.eixos_das_vigas = {v.id: (p.id, [tuple(map(float, q)) for q in v.pontos]) for p in edificio.pavimentos for v in p.vigas}
    pavs = {p.id: p for p in edificio.pavimentos}
    estacas: dict = {}

    def estacas_da(laje, z: float) -> dict:
        """SE.5: {id: estaca com as molas} da laje da planta em montagem."""
        if laje is None:
            return {}
        if (laje.id, oc) not in estacas:
            estacas[laje.id, oc] = {e.id: e for e in res.do_radier(projeto, edificio, pavs[pav], pt.ler(laje, pav, oc), z)}
        return estacas[laje.id, oc]
    nascem_laje = {p.id for p in edificio.pilares if getattr(p, "nasce_em", "") == "Laje"}
    if grelhas is None:
        grelhas = [(pav, oc, nv, gr.gerar(projeto, edificio, pav, oc, nv))
                   for pav, oc, nv in gr.grelhas_da_transferencia(edificio)]

    # 1) a aproximação da IP.2 sai: vínculo/mola da base do pilar que nasce em laje e as faixas no plano
    bases = {}
    for v in list(m.vinculos):
        for o in v.origem:
            if o.motivo == "base_pilar" and o.elemento_id in nascem_laje:
                bases[v.no] = pilares[o.elemento_id]
                m.vinculos.remove(v)
                break
    m.barras = [b for b in m.barras if not any(o.motivo == "faixa_laje_pilar_solto" for o in b.origem)]
    nos_do_portico = set(m.nos)
    topos_muro = topos_dos_muros(snap)
    com_peca = {no for b in m.barras for no, off, solta in ((b.no_i, b.offset_i, b.liberacoes_caso_i), (b.no_j, b.offset_j, b.liberacoes_caso_j))
                if off and m.offsets[off].motivo == MOTIVO_APOIO_DA_PECA or solta and b.tipo == "portico"}      # PRE.6b e PRE.6j

    for pav, oc, nv, g in grelhas:
        chave = (pav, oc, nv)
        for s in g.secoes:
            m.secoes.setdefault(s.id, s)
        for mat in g.materiais:
            m.materiais.setdefault(mat.id, mat)
        da_placa = redutores_proprios(projeto, edificio, pav, oc)      # D-2851 e PRE.7
        no_g = {n.id: n for n in g.nos}
        for gid, zr in ({} if nv else rampas.cotas(edificio, pav, oc, g)).items():      # D-2910: a rampa inclinada até o patamar
            no_g[gid] = replace(no_g[gid], z=ct.arred(zr))
        viga_do_no: dict[str, str] = {}
        for b in g.barras:
            if b.tipo == "grelha_viga" and b.origem:
                for no in (b.no_i, b.no_j):
                    viga_do_no.setdefault(no, b.origem[0].elemento_id)
        da_estaca = [b for b in g.barras if b.tipo == "elo_rigido" and b.origem and b.origem[0].motivo == res.MOTIVO_LIGACAO]      # SE.5b
        usados = {no for b in g.barras if b.tipo == "grelha_laje" for no in (b.no_i, b.no_j)} | {b.no_i for b in da_estaca}
        vigas_no_no: dict[str, set] = {}           # D-3893: nó de apoio da grelha → vigas que chegam a ele
        for b in g.barras:
            if b.origem and (b.tipo == "grelha_viga" or b.origem[0].motivo == "trecho_rigido_viga"):
                for no in (b.no_i, b.no_j):
                    vigas_no_no.setdefault(no, set()).add(b.origem[0].elemento_id)
        # D-2981: nó da grelha → as vigas quase no mesmo eixo que passam por ele
        comuns = {n.id: {o.elemento_id for o in n.origem if o.motivo == gr.MOTIVO_MESMO_EIXO} for n in g.nos}
        mapa: dict[str, str] = {}
        secoes_g = {q.id: q for q in g.secoes}
        no_muro = {v.no: (o.elemento_id, o.motivo) for v in g.vinculos for o in v.origem if o.motivo in gr.MOTIVOS_MURO}
        # PRE.6b: o nó só da laje no eixo do apoio da peça não é o do pilar: na grelha a laje chega à peça, e aqui também
        da_peca = {b.no_i if b.origem[0].sentido > 0 else b.no_j for b in g.barras
                   if b.tipo == "elo_rigido" and b.origem and b.origem[0].motivo == MOTIVO_APOIO_DA_PECA}
        for gid in sorted(usados):
            n = no_g[gid]
            ident = m.no_coincidente(n.x, n.y, n.z)
            if gid in no_muro and gid not in viga_do_no and ident in topos_muro.get((no_muro[gid][0], oc), ()):
                ident = None                              # nó próprio da laje: a ligação ao muro é articulada
            if ident in com_peca and gid not in da_peca:
                ident = None
            if ident is None and gid in viga_do_no:
                ident = m.no_na_viga(n, viga_do_no[gid], chave)
                if ident is None:
                    m.aviso("VI-NO-VIGA", f"nó da laje em ({n.x:.2f}; {n.y:.2f}) longe do eixo da viga no pórtico: "
                                          "fica só na laje", viga_do_no[gid])
            if ident is None:
                ident = m.no_novo(n, chave)
            mapa[gid] = ident
            for viga_id in sorted(comuns[gid]):
                m.no_comum_na_viga(ident, viga_id)
        if mapas is not None:
            mapas[chave] = mapa
        for b in g.barras:
            if b.tipo != "grelha_laje":
                continue
            mods = dict(b.modificadores)
            fa, fy, fz, fj = mods.get("grelha", (1.0, 1.0, 1.0, 1.0))
            f = da_placa.get(b.origem[0].elemento_id, f_laje) if da_placa and b.origem else f_laje
            # D-3516: a redução da laje fissurada e o I/40 da faixa plastificada são da flexão da laje; no plano, a inércia inteira
            alma = _inercia_da_alma_no_plano(secoes_g[b.secao_id]) if plano_da_alma else 1.0
            novos = tuple((c, (fa, fy * (1.0 if c == "ELS" else f),
                               alma * (1.0 if plano_inteiro else fz * (1.0 if c == "ELS" else f)), fj)) for c in CONJUNTOS)
            ni, nj = mapa[b.no_i], mapa[b.no_j]
            if ni == nj:
                continue
            m.novas.append(replace(b, id=ct.id_curto("B", "vi", chave, b.id), no_i=ni, no_j=nj, offset_i=None,
                                   offset_j=None, modificadores=novos))
        for b in da_estaca:                          # D-2819: a barra RIGID da estaca à malha é elástica, como na grelha
            ni, nj = mapa[b.no_i], mapa[b.no_j]
            if ni != nj:
                m.novas.append(replace(b, id=ct.id_curto("B", "vi", chave, b.id), no_i=ni, no_j=nj,
                                       modificadores=tuple((c, (1.0, 1.0, 1.0, 1.0)) for c in CONJUNTOS)))
        # apoios da grelha: nas vigas saem (a viga é do pórtico); em pilar sem viga (G11) viram elo ao nó do pilar
        z = g.nos[0].z if g.nos else 0.0
        nos_pilar = _nos_de_pilar(m, pilares, z)
        # D-1817 (OBRA-9, P20/P22): o nó de laje dentro do pilar que a grelha liga às pontas da viga pelo trecho rígido
        # (`elo_rigido` da grelha, que não entra no pórtico) ficava solto, só com as barras de laje: a laje perdia a
        # ligação com o pilar ali (nós a −48 mm no P20). Como as barras RIGID do .GRE do TQS no pilar, vira elo rígido
        # ao nó do pilar
        presos = {}
        parceiro = {}       # D-2406: nó da grelha na outra ponta do RIGID (o apoio no pilar)
        alem_da_p1 = {}
        # D-1976: o centroide do pilar na grelha é o nó de apoio (`pilar|…`), à parte do nó da viga no mesmo ponto
        viga_no_ponto = {(round(no_g[k].x, 3), round(no_g[k].y, 3)): v_id for k, v_id in sorted(viga_do_no.items())}
        cordas_unicas = set()      # D-2628: faces de corda curta (as duas com uma mola G11 só)
        faces_g11 = {v.no for v in g.vinculos if v.no in mapa and v.mola_regra is not None}
        for b in g.barras:
            # o elo da estaca do radier não é do pilar, e a barra rígida da peça (PRE.6b), no pórtico, é o offset
            if b.tipo == "elo_rigido" and b.origem and b.origem[0].motivo not in (res.MOTIVO_LIGACAO, MOTIVO_APOIO_DA_PECA):
                # D-2567: o elo entre as duas faces de uma corda curta, com uma mola G11 só (D-186), não é ligação ao pilar
                par = (ligacao_p1 and b.origem[0].motivo == "apoio_laje_grelha" and b.no_i in faces_g11
                       and b.no_j in mapa and mapa[b.no_i] != mapa[b.no_j])
                if par:
                    m.elo(mapa[b.no_i], mapa[b.no_j], b.origem[0], "vi_laje_pilar")
                    parceiro.setdefault(b.no_i, b.no_j)
                    parceiro.setdefault(b.no_j, b.no_i)
                    cordas_unicas.add(b.no_i)
                    continue
                for no, outro in ((b.no_i, b.no_j), (b.no_j, b.no_i)):
                    if no in mapa:
                        presos.setdefault(no, b.origem[0])
                        parceiro.setdefault(no, outro)
                        v_id = viga_no_ponto.get((round(no_g[outro].x, 3), round(no_g[outro].y, 3)))
                        if b.origem[0].motivo.endswith("_pilar_atravessa") and v_id is not None:
                            alem_da_p1[no] = (v_id, no_g[outro])
                        elif b.origem[0].motivo == gr.MOTIVO_ATE_PILAR:
                            # D-2405 (FOR0006MSE.GRE do EST-OP-TRANS-5, TQS V26, Modelo VI): o RIGID 2991 da face do
                            # pilar girado vai ao nó 1503, o da V5 no centro (barras RIGID 33/34 até as faces), e esse
                            # nó vai ao pilar (3280) pela ligação de seção 14 (5728): a face gira com a viga, além da
                            # ligação P1, não com o pilar. A viga é a da ponta da linha no eixo (nó da viga na grelha)
                            achado = _viga_da_linha(g, no, viga_do_no)
                            # D-3890: com o RIGID no apoio de OUTRA viga, a face é dela (`faces_no_apoio_da_viga`)
                            if achado is not None and (not no_mais_perto or viga_do_no.get(outro) in (None, achado[0])):
                                alem_da_p1[no] = (achado[0], no_g[outro], achado[1])
        # D-2406: as faces da D-2405 primeiro (criam o nó central da viga); os outros RIGID ao mesmo apoio vão a ele
        pilar_do_apoio = {v.no: (v.origem[0].elemento_id, (no_g[v.no].x, no_g[v.no].y)) for v in g.vinculos
                          if m.pilar_da_grelha and v.origem and v.no in no_g and v.origem[0].elemento_id in pilares}     # D-3990
        lisas: dict[str, tuple] = {}      # D-2593: nó do pilar → (pilar, faces presas ao centroide dele)
        curtas: dict[str, tuple] = {}     # D-2561: face com a corda curta → (nó central da viga, origem)
        for gid, org in sorted(presos.items(), key=lambda kv: (not (kv[0] in alem_da_p1 and len(alem_da_p1[kv[0]]) > 2),
                                                               kv[0])):
            if no_central and gid not in alem_da_p1 and gid in parceiro:
                q = no_g[parceiro[gid]]
                c_id = m.centrais.get((round(q.x, 3), round(q.y, 3), round(q.z, 3)))
                if c_id is not None and c_id != mapa[gid]:
                    # FOR0006MSE.GRE: as cordas do canto da laje (1971 e 1972) e a linha que chega à face longa (2990)
                    # vão por RIGID ao 1503, o nó da V5, não ao nó do pilar
                    m.elo(c_id, mapa[gid], org, "vi_laje_pilar")
                    continue
            if gid in alem_da_p1 and len(alem_da_p1[gid]) > 2 and no_central and \
                    m.elo_no_central_da_viga(mapa[gid], alem_da_p1[gid][0], alem_da_p1[gid][1], org,
                                             alem_da_p1[gid][2]):
                continue
            # D-2983: a transversal que atravessa o pilar também vai ao nó central da viga, e não a um nó no vão dela
            if gid in alem_da_p1 and len(alem_da_p1[gid]) == 2 and no_central and atravessa_central and \
                    m.elo_no_central_da_viga(mapa[gid], alem_da_p1[gid][0], alem_da_p1[gid][1], org,
                                             tuple(getattr(alem_da_p1[gid][1], k) for k in "xyz"), atravessa=True):
                continue
            if gid in alem_da_p1 and m.elo_alem_da_p1(mapa[gid], *alem_da_p1[gid][:2], org,
                                                       *alem_da_p1[gid][2:]):
                continue
            n = m.nos[mapa[gid]]
            perto = _pilar_da_face(m, nos_pilar, n, pilar_do_apoio.get(parceiro.get(gid)))
            if perto is not None and perto[0] != n.id:
                if gid in parceiro:               # D-3018: o apoio da grelha a que a face se liga
                    q = no_g[parceiro[gid]]
                    m.faces_no_pilar.append((n.id, perto[0], (q.x, q.y, q.z), org, frozenset(vigas_no_no.get(q.id, ()))))
                if laje_lisa and not nv and perto[0] not in m.nos_de_faixa and org.motivo in ("malha_x_pilar", "malha_y_pilar"):
                    lisas.setdefault(perto[0], (perto[1], []))[1].append((gid, n.id, org))
                    continue
                m.elo(perto[0], n.id, org, "vi_laje_pilar")
        for no_p, (pilar, faces) in sorted(lisas.items()):
            medidas = _medidas_laje_lisa(projeto, edificio, m, g, pav, oc, no_p, pilar, faces, parceiro)
            if medidas is not None:
                m.ligacao_laje_lisa(no_p, [(no, org) for _g, no, org in faces], medidas, chave)
                continue
            for _g, no, org in faces:
                m.elo(no_p, no, org, "vi_laje_pilar")
        if no_central and corda_curta and m.centrais:
            curtas = _cordas_curtas(m, g, no_g, mapa, parceiro)
            for gid, (c_id, org) in sorted(curtas.items()):
                m.sem_elos_da_face(mapa[gid])
                m.elo(c_id, mapa[gid], org, "vi_laje_pilar")
        secoes = {b: _secao_do_pilar(p) for b, p in bases.items() if abs(m.xyz(b)[2] - z) <= TOL}
        sob_pilar: dict[str, list] = {}
        for v in g.vinculos:
            if v.no in curtas:
                continue
            if v.no not in mapa or any(o.motivo in ("apoio_viga_grelha", MOTIVO_NO_REQUADRO) for o in v.origem):      # D-4510: o requadro é do pórtico
                continue
            n = m.nos[mapa[v.no]]
            if any(o.motivo == rampas.MOTIVO_APOIO_RAMPA for o in v.origem):      # D-2910: fica no nó, nunca num pilar perto
                m.vinculos.append(replace(v, id=ct.id_curto("V", "vi", chave, v.id), no=n.id))
                continue
            if any(o.motivo == gr.MOTIVO_BASE_ELASTICA for o in v.origem) or res.tem_estaca(v):
                # BE.1 (D-2090): a mola do solo sob a laje sobre base elástica fica no nó da laje, nunca num pilar perto
                base = next((b for b, secao in secoes.items() if _dentro(secao, n.x, n.y)), None)
                if base is not None:                  # sob o pilar: na base dele, que os elos ligam à laje
                    sob_pilar.setdefault(base, []).append((n.x, n.y, v))
                else:
                    laje = lajes_no_solo.get(v.origem[0].elemento_id)
                    m.vinculos.append(_solo_no_no(laje, [(n.x, n.y, v)], n.id, ct.id_curto("V", "vi", chave, v.id), (n.x, n.y, n.z), estacas_da(laje, n.z)))
                continue
            if v.no in no_muro:                           # muro: nunca o pilar perto dele
                muro_id, motivo = no_muro[v.no]
                if motivo == gr.MOTIVO_MURO_ISOLADO:      # S.7e2: a reação vai ao cálculo isolado do muro
                    m.vinculos.append(replace(v, id=ct.id_curto("V", "vi", chave, v.id), no=n.id))
                elif v.no not in viga_do_no and not m.ligacao_no_muro(      # a viga já tem no pórtico os elos dela ao muro
                        n.id, topos_muro.get((muro_id, oc), ()), muro_id, v, g.materiais[0].id, chave):
                    m.diagnosticos.append(ct.Diagnostico("erro", "S3-SEM-DESTINO", f"laje no muro {muro_id} (ocorrência {oc}) "
                                                         "sem nós no pórtico", muro_id))
                continue
            perto = min(nos_pilar, key=lambda q: math.hypot(m.nos[q[0]].x - n.x, m.nos[q[0]].y - n.y), default=None)
            # D-1972: o apoio G11 é de um pilar (origem); o nó dele pode estar fora da cota da planta (D-1971, o topo do
            # P102 na cota do eixo da V205, 0,25 m abaixo): o nó do PRÓPRIO pilar, não o de outro pilar mais perto na cota
            proprio = m.no_do_pilar(v.origem[0].elemento_id, n) if v.origem else None
            if proprio is not None:
                perto = proprio
            na_fundacao = any(o.motivo == gr.MOTIVO_LAJE_NA_FUNDACAO for o in v.origem)
            if na_fundacao and pilares[v.origem[0].elemento_id].nasce_pavimento_id == pav:      # D-4281: o TQS liga à base do pilar (252 ao 255 e 210 ao 268, 1,50 m abaixo)
                perto = m.base_do_pilar(v.origem[0].elemento_id) or perto
            if perto is not None and (na_fundacao or math.hypot(m.nos[perto[0]].x - n.x, m.nos[perto[0]].y - n.y)
                                      <= _raio_do_pilar(perto[1]) + 0.5):
                if perto[0] != n.id and not (ligacao_p1 and perto[0] not in m.nos_de_faixa and m.ligacao_g11(
                        perto[0], n.id, v, chave, _fator_g11(projeto, edificio, m, g, perto[0], v),
                        v.no in cordas_unicas)):
                    m.elo(perto[0], n.id, v.origem[0], "vi_laje_pilar")
            else:
                m.vinculos.append(replace(v, id=ct.id_curto("V", "vi", chave, v.id), no=n.id))
        for base, molas in sorted(sob_pilar.items()):
            laje = lajes_no_solo.get(molas[0][2].origem[0].elemento_id)
            m.vinculos.append(_solo_no_no(laje, molas, base, ct.id_curto("V", "vi", chave, "solo", base), m.xyz(base), estacas_da(laje, m.xyz(base)[2])))
        # pilar que nasce na laje desta planta: base ligada aos nós de laje da seção
        laje_nos = [mapa[k] for k in sorted(mapa)]
        for base, pilar in sorted(bases.items(), key=lambda kv: kv[0]):
            xb = m.xyz(base)
            if abs(xb[2] - z) > TOL:
                continue
            r = _raio_do_pilar(pilar)
            poli = _secao_do_pilar(pilar)
            dist = {k: math.hypot(m.nos[k].x - xb[0], m.nos[k].y - xb[1]) for k in laje_nos if k != base}
            if poli:
                # VI.3c (D-1412): a seção do pilar, como o TQS (nós da laje nas faces, ligados por RIGID): nós de laje
                # dentro do contorno e nós novos onde as barras de laje cruzam o contorno
                dentro = [k for k in dist if _dentro(poli, m.nos[k].x, m.nos[k].y)]
                dentro += m.dividir_lajes_na_secao(poli, xb[2], chave, pilar.id)
            else:
                dentro = [k for k, d in dist.items() if d <= r]
            if not dentro and dist:
                # sem barra de laje pela seção: os nós no anel do mais próximo (hipótese, D-1411)
                # D-2407 (VI.11d2d, FOR0006MSE.GRE da Cobertura do EST-OP-TRANS-5, TQS V26): o P18 20 × 20 em (11; 11),
                # sem linha da malha pela seção, vai ao nó de laje MAIS PERTO (746, a 0,212 m) por um RIGID só (5766);
                # a D-1411 ligava os nós do anel até 5 cm além (3 nós, pé mais engastado: |M| 31 % acima do TQS).
                # Critério `portico_vi_nasce_laje_no_mais_perto` (0 volta ao anel da D-1411)
                dmin = min(dist.values())
                folga = 1e-3 if mais_perto else 0.05
                dentro = [k for k, d in dist.items() if d <= dmin + folga]
                m.aviso("VI-NASCE-LAJE", f"pilar que nasce em laje sem nó de laje na seção: ligado aos {len(dentro)} "
                                         f"nós a {dmin:.2f} m ({'D-2407, como o TQS' if mais_perto else 'hipótese, D-1411'})",
                        pilar.id)
            orig = ct.OrigemAnalitica(pilar.id, 0, "trecho_rigido", None, oc, 1, "vi_base_nasce_laje")
            for k in sorted(set(dentro)):
                m.elo(base, k, orig, "vi_base_nasce_laje")

    por_grelha = {chave: mapa for chave, mapa in (mapas or {}).items() if isinstance(chave, tuple)}
    escadas = ep.incorporar(projeto, edificio, m, grelhas, por_grelha, lambda nome: _criterio(projeto, edificio, nome)) \
        if mapas is not None else None                      # D-2936
    m.dividir_vigas()
    achadas = m._vigas_de_transicao(edificio)             # antes da D-2440, que muda os nós das pontas
    de_transicao = achadas[0] | achadas[1] if achadas else set()
    if _criterio(projeto, edificio, "portico_vi_transicao_no_do_superelemento") >= 0.5:   # D-2440
        n_trans = m.transicao_no_do_superelemento(edificio)
        if n_trans:
            m.aviso("VI-TRANSICAO-SUPER", f"vigas de transição ligadas ao nó do superelemento em {n_trans} pilares "
                                          "(D-2440, como o TQS)", "")
    if _criterio(projeto, edificio, "portico_vi_viga_na_base_da_fundacao") >= 0.5:   # D-4282
        m.vigas_na_base_da_fundacao(edificio, de_transicao)
    if _criterio(projeto, edificio, "portico_vi_face_no_apoio_da_viga") >= 0.5:
        m.faces_no_apoio_da_viga()
    if _criterio(projeto, edificio, "portico_vi_no_da_viga_no_apoio") >= 0.5:   # D-3918
        m.nos_centrais_no_apoio()
    if mapas is not None:
        mapas["_pedacos_laje"] = dict(m.pedacos_laje)
        mapas["_escadas"] = escadas
    barras = tuple(m.barras) + tuple(m.novas)
    for ident, ativos in _giros_sem_rigidez(m.nos, barras, m.vinculos, set(m.nos) - nos_do_portico).items():
        m.nos[ident] = replace(m.nos[ident], gl_ativos=ativos)
    usados_off = {o for b in barras for o in (b.offset_i, b.offset_j) if o}
    novo = replace(snap, nos=tuple(sorted(m.nos.values(), key=lambda n: n.id)), barras=barras,
                   secoes=tuple(sorted(m.secoes.values(), key=lambda s: s.id)),
                   materiais=tuple(sorted(m.materiais.values(), key=lambda x: x.id)),
                   offsets=tuple(sorted((o for o in m.offsets.values() if o.id in usados_off), key=lambda o: o.id)),
                   vinculos=tuple(m.vinculos), diagnosticos=tuple(m.diagnosticos),
                   estrategia=f"{snap.estrategia} + lajes no pórtico (Modelo VI, ADR-0016)", hash="",
                   **_cargas_nos_pedacos(snap, m.pedacos))
    return ct.com_hash(novo) if _hash else novo


def _com_hiperestatico_das_rpus(projeto, edificio, vi: ct.AnalysisSnapshot) -> ct.AnalysisSnapshot:
    """VI.11b2b (D-2533): o «ENGAST» (P·e) do caso «Hiperestático de protensão» nas barras de laje e de viga do pórtico
    em Modelo VI. O `hiperestatico.portico_com_hiperestatico` roda antes de as lajes entrarem e só vê as vigas; no TQS
    (EST-OP-PROTENDIDAS-5VI, FOR0003MSE.GRE, caso 5) o superelemento do pavimento leva o «ENGAST» de todas as barras da
    grelha dele. Com as lajes no pórtico, a repartição pela inércia (D-1231) se refaz com as linhas de laje e de viga
    juntas, como na grelha, em todas as ocorrências da planta."""
    from estructo.lajes import hiperestatico as hp
    if not any(c.id == hp.CASO for c in vi.casos):
        return vi
    eng = [e for e in vi.engastamentos if e.caso != hp.CASO]
    for pav in edificio.pavimentos:
        if getattr(pav, "rpus", None):
            eng += hp.engastamentos(vi, hp.pavimento_efetivo(projeto, edificio, pav))
    return replace(vi, engastamentos=tuple(sorted(eng, key=lambda e: e.id)))


def _projecao_das_rampas(edificio, pavimento_id: str, ocorrencia: int, g) -> dict[str, float]:
    """D-2910: {barra de laje da grelha: comprimento em planta / comprimento inclinado} das barras de rampa."""
    zs = rampas.cotas(edificio, pavimento_id, ocorrencia, g)
    if not zs:
        return {}
    nos = {n.id: n for n in g.nos}
    saida = {}
    for b in g.barras:
        if b.tipo == "grelha_laje":
            a, c = nos[b.no_i], nos[b.no_j]
            plano = math.hypot(c.x - a.x, c.y - a.y)
            dz = zs.get(c.id, c.z) - zs.get(a.id, a.z)
            if plano > 0.0 and abs(dz) > 1e-6:
                saida[b.id] = plano / math.hypot(plano, dz)
    return saida


def transferir_vi(projeto, edificio, portico: ct.AnalysisSnapshot, grelhas: list, *, agregado: str, metodo: str,
                  isolar: bool):
    """VI.2b/VI.3 (ADR-0016): no Modelo VI as lajes entram no pórtico (`incorporar_lajes`) com as cargas delas nas
    próprias barras (as da grelha carregada: distribuídas, concentradas, nodais e engastamentos de protensão), sem a
    transferência grelha → vigas (ANA-02). Só as cargas de outros elementos sobre as vigas da grelha (parede, escada)
    vão às vigas do pórtico como na D-184 (`transferencia.transferir(..., so_vigas=True)`). Sem as aproximações da IP.2
    (giro e recalque da laje, carga do pilar que nasce em laje pela grelha): o pilar está no pórtico, apoiado na laje.
    A grelha que não carregou fica de fora com o aviso S3-GRELHA-FORA, como no Modelo IV."""
    from estructo.analitico import transferencia as tr
    boas = [g for g in grelhas if not isinstance(g, tuple)]
    entradas = []
    for g in boas:
        pav, k = tr._parametro(g, "planta")
        entradas.append((pav, k, tr._parametro(g, "nivel_auxiliar", 0), g))
    mapas: dict = {}
    vi = incorporar_lajes(projeto, edificio, portico, grelhas=entradas, mapas=mapas, _hash=False)
    casos = {c.id for c in vi.casos}
    escadas = mapas["_escadas"]                              # D-2936: a escada no pórtico leva a carga nas barras dela
    if escadas["lances"]:
        vi = ep.sem_as_pontas(vi, escadas["lances"])
        entradas = [(*e[:3], ep.sem_as_pontas(e[3], escadas["lances"])) for e in entradas]
        grelhas = [g if isinstance(g, tuple) else ep.sem_as_pontas(g, escadas["lances"]) for g in grelhas]
        vi = replace(vi, cargas=(*vi.cargas, *ep.cargas(projeto, edificio, escadas, casos)))
    q, cc, nod, eng = list(vi.cargas), list(vi.cargas_concentradas), list(vi.cargas_nodais), list(vi.engastamentos)
    imp = list(vi.deformacoes_impostas)
    for pav, k, nivel, g in entradas:
        chave = (pav, k, nivel)
        lajes = {b.id for b in g.barras if b.tipo == "grelha_laje"}
        mapa = mapas.get(chave, {})
        inclinadas = {} if nivel else _projecao_das_rampas(edificio, pav, k, g)

        def nova(bid):
            return ct.id_curto("B", "vi", chave, bid)

        def na_rampa(c):
            """D-2910: a carga da grelha é por metro em planta; na barra inclinada, por metro dela, com o mesmo total."""
            f = inclinadas.get(c.barra_id)
            if f is None:
                return c
            if isinstance(c, ct.CargaConcentrada):
                return replace(c, posicao=c.posicao / f)
            return replace(c, q=tuple(x * f for x in c.q), trecho=c.trecho and tuple(x / f for x in c.trecho))
        for c in g.cargas:
            if c.barra_id in lajes and c.caso in casos:
                q.append(replace(na_rampa(c), id=ct.id_curto("Q", "vi", chave, c.id), barra_id=nova(c.barra_id)))
        for c in g.cargas_concentradas:
            if c.barra_id in lajes and c.caso in casos:
                cc.append(replace(na_rampa(c), id=ct.id_curto("C", "vi", chave, c.id), barra_id=nova(c.barra_id)))
        for c in g.engastamentos:
            if c.barra_id in lajes and c.caso in casos:
                eng.append(replace(c, id=ct.id_curto("E", "vi", chave, c.id), barra_id=nova(c.barra_id)))
        for c in g.deformacoes_impostas:                                    # TR.1
            if c.barra_id in lajes and c.caso in casos:
                imp.append(replace(c, id=ct.id_curto("DI", "vi", chave, c.id), barra_id=nova(c.barra_id)))
        for c in g.cargas_nodais:
            if c.no in mapa and c.caso in casos:
                nod.append(replace(c, id=ct.id_curto("N", "vi", chave, c.id), no=mapa[c.no]))
    vi = replace(vi, cargas=tuple(sorted(q, key=lambda c: c.id)),
                 cargas_concentradas=tuple(sorted(cc, key=lambda c: c.id)),
                 cargas_nodais=tuple(sorted(nod, key=lambda c: c.id)),
                 engastamentos=tuple(sorted(eng, key=lambda c: c.id)),
                 deformacoes_impostas=tuple(sorted(imp, key=lambda c: c.id)))
    pedacos = mapas.get("_pedacos_laje") or {}
    for _ in range(8):                                  # VI.3b: barras de laje divididas na seção (pedaço de pedaço)
        if not any(c.barra_id in pedacos for c in (*vi.cargas, *vi.cargas_concentradas, *vi.engastamentos,
                                                *vi.deformacoes_impostas)):
            break
        vi = replace(vi, **{k: tuple(sorted(v, key=lambda c: c.id))
                            for k, v in _cargas_nos_pedacos(vi, pedacos).items()})
    vi = _com_hiperestatico_das_rpus(projeto, edificio, vi)
    # PG.60: os passos intermediários sem o hash (`hash=""` desde `incorporar_lajes`); sai um só, o do pórtico pronto
    t = tr.transferir(vi, grelhas, agregado=agregado, metodo=metodo, isolar=isolar, so_vigas=True)
    aviso = ct.Diagnostico("aviso", "VI-LAJES-NO-PORTICO", "Modelo VI: as lajes de todas as plantas estão dentro do "
                           "pórtico com as cargas delas (ADR-0016); parede, ou escada que não entra nele, chega à viga do "
                           "pórtico como carga distribuída no trecho exato (D-184)")
    diagnosticos = tuple(sorted({d for d in t.portico.diagnosticos if d.codigo != "K4-LAJES-PORTICO"} | {aviso},
                                key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem)))
    return replace(t, portico=ct.com_hash(replace(t.portico, diagnosticos=diagnosticos)))
