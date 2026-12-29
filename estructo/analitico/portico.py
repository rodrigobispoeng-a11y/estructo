"""K.2: gerador do pórtico espacial do Modelo IV (docs/analise/MODELO-ANALITICO.md, seções 2 a 10). Sem Qt.

Do modelo físico e dos critérios sai o `AnalysisSnapshot` só com pilares e vigas em barras (a grelha do pavimento é o
K.3; as cargas, o K.4). Regras aplicadas, cada uma da especificação aprovada em 09/11/2026 (Q1 a Q5):
- pilar: nó no centroide da seção do lance em cada planta (cada ocorrência do tipo) e no topo; ajuste da base
  (rebaixo ou altura da fundação) e do topo (desnível) como nó próprio; mudança de centroide entre lances, elo rígido;
- viga: nó no centroide da seção (cota − DFS − h/2, Q2), nas pontas, vértices e encontros com outras vigas; no pilar,
  a viga liga ao nó do pilar por offset rígido (trecho rígido pela altura da viga, T1/T2, e excentricidade);
- vigas que se encontram em alturas diferentes: elo rígido; viga apoiada em viga sem engaste: rótula do giro em torno
  do y local na ponta apoiada (hipótese, DUVIDAS D-51);
- base dos pilares pela tabela 6.1; pilar nascendo em viga, sem vínculo (o nó é da viga); nascendo em laje, aviso (Q5);
- conjuntos de rigidez ELU vertical (com MULAXI), ELU horizontal e ELS (P5, P8, P9, P10), divisor de torção (P6);
- K.2b: mesa colaborante das lajes maciças ao lado de cada barra de viga (P11, NBR 6118 item 14.6.2.2), com a barra
  no centroide da seção T ligada aos nós (meio da alma) por offset vertical; diafragma pela inércia lateral das vigas
  com laje (P16, Q3 (b)).
- K.2c: pilar poligonal (contorno do lance, propriedades nos eixos locais, J aproximado); canto em L de vigas
  desenhado face a face, sem pilar, ligado por elo rígido.
- K.2d (D-61): canto em L oblíquo (tolerância b/(2·sen α)) e diafragma por nó mestre e escravos (critério, Q3 (a)).
K.9a2 (D-112): vigas de um nível auxiliar (PAX) na cota dele, com nó próprio só nos pilares a que elas chegam.
Corpos: um edifício por corpo (D-82, K.2e2). Pilar Em L e Em U pelas abas (K.2e3, D-83). Pendentes (K.2e): pilar Perfil sem polígono e
mecanismo por rótulas (com o solver). Lado inclinado: J por integração numérica (K.2e5a, D-180).
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace

from estructo import criterios as cr
from estructo.analitico import aco, articulacao, barras_soltas, checagem
from estructo.analitico import estabilidade_pre_moldada as e7
from estructo.analitico import contrato as ct
from estructo.analitico.apoio_da_peca import MOTIVO_APOIO_DA_PECA, barra_do_consolo
from estructo.analitico import molas_blocos
from estructo.analitico import muro_casca as mc
from estructo.analitico import rampas
from estructo.analitico import secao_peca as peca
from estructo.analitico import vtn as vt
from estructo.analitico.pilares_nascendo import ao_lado_do_de_baixo, apoia_a_planta, pendurado_na_viga
from estructo.criterios.catalogo.metalicas import EXCENTRICIDADE, SIM
from estructo.fundacoes import kv_nspt
from estructo.geometria import nucleo
from estructo.geometria import poligonos as pg
from estructo.geometria import secoes as sec
from estructo.geometria.solidos import caixa_do_pilar, circulo_de_16_lados
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacao_calculada as calculada
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo import pilar_inclinado as pi
from estructo.modelo.apoio_no_lado import preso_no_lado
from estructo.modelo.elementos import (APOIOS_PILAR, BASE_DO_PILAR, LAJES_DE_PAINEIS, excentricidade_do_trecho, inercia_do_trecho, recebe_no_x,
                                       pendura_a_viga, plantas_do_pilar, so_compatibiliza, trecho_em, trechos_ao_longo, trechos_do_pilar)
from estructo.modelo.ids import ordem_estavel
from estructo.modelo.pre_moldado import fck_do_pilar, fck_final_da_peca

GERADOR = "estructo.portico 1 (K.2)"
CORPO = "1"
LIVRE = (False,) * 6
P1_FRACAO_CURTA = 0.98     # T.1b3 (D-795): fração do trecho deformável curto que fica flexível (o resto no meio)
ROTULA_Y = (False, False, False, False, True, False)
ROTULA_YZ = (False, False, False, False, True, True)                  # D-1813: barra articulada (tirante)


MESMO_FUNDO = 0.005             # m: fundo da laje e da viga a menos disto são o mesmo (mesa inferior, D-3151)
FURO_ENCOSTADO = 0.005          # m, da face da viga ao furo: até aí está encostado (como `macicos_bi.NA_FACE`)


def livre_ate_o_furo(m, d, n, trecho, furo) -> float:
    """D-2734: distância do eixo da viga (ponto `m`, direção `d`, normal `n`) ao furo, só na parte dele dentro do vão
    (`trecho`, abscissas a partir de `m`); infinito quando o furo não passa pelo vão ou fica do outro lado da viga."""
    poli = [((q[0] - m[0]) * d[0] + (q[1] - m[1]) * d[1], (q[0] - m[0]) * n[0] + (q[1] - m[1]) * n[1]) for q in furo]
    for limite, sinal in ((trecho[0], 1.0), (trecho[1], -1.0)):
        recorte = []
        for a, b in zip(poli, poli[1:] + poli[:1]):
            fa, fb = sinal * (a[0] - limite), sinal * (b[0] - limite)
            if fa > pg.TOL:
                recorte.append(a)
            if (fa > pg.TOL) != (fb > pg.TOL):
                t = fa / (fa - fb)
                recorte.append((limite, a[1] + t * (b[1] - a[1])))
        poli = recorte
    if len(poli) < 3 or max(q[0] for q in poli) - min(q[0] for q in poli) <= 1e-3 or max(q[1] for q in poli) <= pg.TOL:
        return math.inf
    return max(0.0, min(q[1] for q in poli))


def _parametros(projeto, edificio) -> dict[str, ct.Parametro]:
    saida = {}
    for chave in ("portico_flexibilizar_ligacoes", "portico_lepmol", "portico_redmol", "portico_trecho_rigido",
                  "portico_trecho_rigido_fracao_h", "portico_trecho_rigido_h_maior", "portico_mulaxi", "portico_area_pilar_compatibilizacao", "portico_divisor_torcao_vigas",
                  "portico_secao_t", "portico_mesa_capa_nervurada", "portico_mesa_capa_minima",
                  "portico_mesa_meia_distancia", "portico_mesa_laje_com_desnivel", "portico_mesa_vao_eixo_efetivo", "portico_mesa_inferior", "portico_mesa_ponta_curta", "portico_apoio_em_viga_sob_pilar_nascendo", "portico_mesa_capa_fina_vi_retangular", "portico_mesa_nervurada_vi",
                  "portico_mesa_menor_aba", "portico_mesa_ate_o_furo", "portico_vi_mesa_do_lance", "portico_vi_escadas", "grelha_mesa_trelicada_retangular", "grelha_mesa_vi_na_flexao",
                  "portico_diafragma_fator_iz", "portico_diafragma_mestre_escravo",
                  "inercia_vigas", "inercia_pilares", "grelha_folga_laje_viga", "portico_fator_modulo",
                  "portico_mola_base_horizontal", "portico_mola_base_torcao", "portico_mola_base_rotacao", "portico_p1_comprimento",
                  "portico_p1_fator_inercia", "portico_p1_fator_torcao", "portico_vi_p1_modulo_tangente", "portico_j_pilar_poligonal",
                  "portico_inercia_do_trecho", "portico_apoio_ponta_no_centro", "portico_excentricidade_trechos",
                  "portico_eixo_fora_no_cruzamento", "portico_viga_apoiada_continua", "portico_vigas_sem_contato_soltas", "portico_vigas_sem_contato_folga", "vigas_canto_desenhado_liga", "portico_trecho_rigido_ponta_dentro_retangular", "portico_p1_corda_circular", "portico_p1_circular_poligono",
                  "portico_faixa_laje_pilar_solto", "portico_viga_area_da_alma", "portico_faixa_ilha_max_pilares", "portico_p1_lance_inteiro", "portico_trecho_rigido_face_retangular", "portico_trecho_rigido_no_bloco", "portico_p1_inclinada_corda_eixo", "portico_engaste_parcial", "articulacao_trecho_viga", "portico_rampa_cota_real", "portico_laje_rampa_so_inclinadas", "portico_faixa_espera_uma_rodada", "portico_faixa_ilha_fora_da_laje", "portico_faixa_caminho_pelos_pilares", "portico_rampa_area_da_alma",
                  "portico_mesa_nervurada_sem_vao", "portico_inercia_lateral_sem_laje_alma", "portico_faixa_segunda_adiada", "portico_largura_fora_de_pilar_cruzado", "portico_ponta_dentro_nao_encosta", "portico_bloco_no_unico", "portico_molas_dos_blocos", "portico_mesa_nervura_meio_vazio", "portico_mesa_flexao_sem_meio_vazio", "portico_mesa_trelicada_sem_vazio", "portico_mesa_mesma_laje_retangular", "portico_mesa_nervurada_uni_retangular", "portico_mola_da_laje", "portico_apoio_na_planta_com_laje", "portico_giro_da_laje", "portico_mola_da_laje_acoplada", "portico_recalque_da_laje", "portico_divisor_torcao_pilares", "p_delta_matriz_consistente", "p_delta_gama_f3", "segunda_ordem_modulo_tf_tqs",
                  "portico_viga_torcao_da_alma",
                  "portico_torcao_laminar_divisor", "portico_faixa_comprimento_max", "portico_faixa_desempate_so_girado",
                  "portico_faixa_secao_tqs", "portico_faixa_larguras_max", "portico_faixa_ordem_tqs", "portico_faixa_angulo_oposto", "portico_faixa_desempate_tqs",
                  "portico_parede_inercia_faixas", "portico_vtn", "portico_hiperestatico_sem_mulaxi", "portico_transicao_multiplicador", "portico_base_na_altura_fundacao", "portico_vigas_com_dfs",
                  "portico_viga_no_plano_do_piso", "portico_p1_de_lado_secao_lancada", "portico_p1_eixo_fora", "portico_inercia_lateral_vigas", "portico_secao_do_lance_de_baixo",
                  "portico_tirante_articulado", "portico_tirante_sem_mulaxi", "empuxo_pilar_no_trecho", "portico_p1_vigas_alinhadas", "portico_p1_perpendicular",
                  "portico_p1_braco_viga_continua", "portico_p1_braco_excentrico_no_pilar"):
        v = cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id)
        saida[chave] = ct.Parametro(chave, float(v.valor), v.escopo)
    # D-1970: o solver lê a regra já resolvida (2 = pelo modelo: VI sim, IV não)
    alinhadas = saida["portico_p1_vigas_alinhadas"]
    if round(alinhadas.valor) == 2:
        vi = getattr(edificio, "modelo_estrutural", "IV") == "VI"
        saida["portico_p1_vigas_alinhadas"] = ct.Parametro(alinhadas.chave, 1.0 if vi else 0.0,
                                                           f"{alinhadas.fonte} (pelo modelo {'VI' if vi else 'IV'})")
    if e7.sem_majoracao_axial(edificio, projeto.criterios):                                  # PRE.7 (D-3610)
        saida["portico_mulaxi"] = ct.Parametro("portico_mulaxi", 1.0, "edifício pré-moldado")
    if e7.usa_gama_z_inteiro(edificio, projeto.criterios):
        saida[e7.INTEIRO] = ct.Parametro(e7.INTEIRO, e7.GAMA_Z_INTEIRO, "NBR 9062, 5.1.2.12")
    saida["P9_els"] = ct.Parametro("P9_els", 1.0, "padrão do perfil (rigidez integral no ELS)")
    saida["P17_formulacao"] = ct.Parametro("P17_formulacao", "euler_bernoulli", "padrão")
    return saida


@dataclass
class _Estacao:
    """Ponto do eixo analítico da viga onde há nó: pilar (com o trecho [s0, s1] dentro dele) ou nó próprio."""
    s0: float
    s1: float
    tipo: str                       # "pilar" | "viga" | "ponta" | "vertice"
    pilar_no: str = ""
    pilar_id: str = ""
    pilar_nome: str = ""
    poligono: tuple = ()
    encontros: list = field(default_factory=list)    # (outra viga, ponto desenhado, rótula?)
    apoio_viga: bool = False        # a viga desta estação se apoia na outra aqui (ponto de apoio do vão, P11)
    muro_nos: list = field(default_factory=list)     # S.7d: (nó do topo do muro, muro, ocorrência) sob a viga aqui
    muro_apoio: list = field(default_factory=list)   # S.7e2: (muro não integrado, ocorrência) sob a viga aqui
    eixo_fora: bool = False         # D-1528: o eixo passa fora da seção do pilar (D-1523/D-1525): ligação rígida, sem P1
    centro: float | None = None     # D-1932: abscissa do apoio (projeção do centro do pilar) na viga que o atravessa reta
    projecao: float | None = None   # D-4238: abscissa da projeção do centro do pilar, antes de ir ao cruzamento com outra viga
    fundacao: tuple = ()            # D-3121/D-4237: contorno do bloco ou do topo da sapata que a viga encontra na planta dele
    na_sapata: bool = False         # D-4237: `fundacao` é o topo de uma sapata
    fundacao_lance: float = 0.0     # D-4237: pé-direito da planta da sapata (0 = planta mais baixa ou bloco, sem P1)


def ml_raio(pilar) -> float:
    from estructo.analitico import mola_laje as ml
    return ml.raio_do_pilar(pilar)


def fator_p1_superelemento(fck_pilar: float, criterio) -> float:
    """D-2597 (VI.11b2c7; FOR000nMSE.GRE do TQS em Modelo VI): o superelemento calcula a ligação P1 com o Eci do pilar, e o
    pórtico (.POR), com o módulo dele, fator·Ecs: razão Eci/(fator·Ecs) = 1/(fator·αi) (NBR 6118:2023 8.2.8). Medido no
    V26 (Secante+10 %): 1,039 com pilares C30 e 1,010 com C40. Na OBRA-9 (V22), com Eci no pórtico, as duas são iguais: a importação da pasta
    do TQS desliga o critério (`tqs/criterios_pasta`)."""
    if criterio("portico_vi_p1_modulo_tangente") < 0.5 or fck_pilar <= 0.0:
        return 1.0
    from estructo.normas import materiais_6118 as m6118
    return 1.0 / (criterio("portico_fator_modulo") * m6118.alfa_i(fck_pilar))


class _Gerador:
    def __init__(self, projeto, edificio) -> None:
        self.projeto, self.ed = projeto, edificio
        self._consolo_da_barra: dict[int, int] = {}              # PRE.6j: índice da barra da viga no pilar → o da barra do consolo
        self._pav_id, self._ligacoes_pre = "", {}                # PRE.6a: (planta, ocorrência) → ligações das vigas pré-moldadas
        self.par = _parametros(projeto, edificio)
        if edificio.pavimentos and float(cr.valor_efetivo("gama_z_cota_do_pavimento", projeto.criterios, edificio.norma,
                                                          edificio=edificio.id).valor) >= 0.5:        # D-3090
            self.par[ct.COTA_DA_BASE] = ct.Parametro(ct.COTA_DA_BASE, float(min(p.cota for p in edificio.pavimentos)),
                                                     "edifício")
        pre = e7.e_pre_moldado(edificio)                         # PRE.7: os redutores das peças pré-moldadas
        self.redutor_pilares = e7.redutor_dos_pilares(edificio, projeto.criterios) if pre else 1.0
        self.redutor_vigas = e7.redutor_das_vigas(edificio, projeto.criterios) if pre else 1.0
        if any(any(bm.deslocamento(b)) for b in edificio.barras_metalicas):                                     # MET.32 (D-3390)
            v = cr.valor_efetivo(EXCENTRICIDADE, projeto.criterios, edificio.norma, edificio=edificio.id)
            self.par[EXCENTRICIDADE] = ct.Parametro(EXCENTRICIDADE, 1.0 if v.valor == SIM else 0.0, v.escopo)
        self.nos: dict[str, dict] = {}
        self.barras: list[ct.BarraAnalitica] = []
        self.offsets: dict[str, ct.Offset] = {}
        self.secoes: dict[str, ct.SecaoAnalitica] = {}
        self.j_laminar_por_lance: dict[tuple, str] = {}          # D-1553: (seção, L, divisor, faixas) → seção laminar
        self.materiais: dict[str, ct.MaterialAnalitico] = {}
        self.vinculos: list[ct.Vinculo] = []
        self.cascas: list[ct.CascaAnalitica] = []          # S.7b3: muros integrados
        self.diag: list[ct.Diagnostico] = []
        self.instancias = edificio.instancias()
        self.pavs = {p.id: p for p in edificio.pavimentos}
        # (pav_id, ocorrência) → [(pilar, id do nó, polígono, centroide)] dos pilares que têm nó nesse nível
        self.pilares_no_nivel: dict[tuple[str, int], list] = defaultdict(list)
        self._lances = None                                 # D-3878: {(planta, ocorrência): lances}, na primeira viga que pede
        # K.9a2 (D-112): (planta, ocorrência, nível) → pilares com nó na cota do nível auxiliar
        self.pilares_no_auxiliar: dict[tuple[str, int, int], list] = defaultdict(list)
        # D-1967 (OBRA-4, FOR0001.POR do TQS V26): Σ(1/Lᵢ) da mola P1 com o lance inteiro entre plantas. Barra do pilar
        # → comprimento do trecho entre cortes que não são de nível auxiliar; nó do nível auxiliar → nó do topo do lance
        self.p1_lance_da_barra: dict[tuple[str, str], float] = {}
        self.p1_no_do_auxiliar: dict[str, str] = {}
        self.base_pilar: dict[str, str] = {}
        # D-1420: os pilares que nascem «sobre pilar» à espera do de baixo: [(pilar, nó da base, (pav_id, ocorrência),
        # seção)]
        self._sobre_pilar: list = []
        self._ao_lado: list = []               # D-3150: (pilar, base, pilar de baixo, nó dele, chave do nível)
        self.pilares_por_id = {p.id: p for p in edificio.pilares}
        # D-1520/D-1521: pilares com o topo mantido na planta (desnível só das vigas e da laje) e as vigas da planta
        # que chegam neles, geradas sem o DFS no pórtico, como o TQS: {(pilar_id, pav_id, ocorrência)}, {(viga_id, pav_id, ocorrência)}
        self._topo_na_planta: set[tuple] = set()
        self._vigas_sem_dfs: set[tuple[str, str, int]] = set()

    def p(self, chave: str):
        return self.par[chave].valor

    def p_pav(self, chave: str, pav) -> float:
        """Critério com escopo de pavimento: o valor efetivo na planta; diferente do edifício, vai aos parâmetros."""
        v = cr.valor_efetivo(chave, self.projeto.criterios, self.ed.norma, edificio=self.ed.id, pavimento=pav.id)
        if v.escopo == "pavimento":
            nome = f"{chave}@{pav.id}"
            self.par.setdefault(nome, ct.Parametro(nome, float(v.valor), f"pavimento ({pav.nome})"))
        return float(v.valor)

    def _ordem_barra(self, b) -> tuple:
        """A2 (revisão do código, 10/12/2026): barras do snapshot pela geometria (pontas e tipo), não pelo id, que leva o
        do elemento: quem percorre `snap.barras` soma na mesma ordem com quaisquer ids."""
        return (tuple(sorted((tuple(self.nos[b.no_i]["xyz"]), tuple(self.nos[b.no_j]["xyz"])))), b.tipo, b.id)

    def aviso(self, codigo, msg, ident=""):
        self.diag.append(ct.Diagnostico("aviso", codigo, msg, ident))

    def erro(self, codigo, msg, ident=""):
        self.diag.append(ct.Diagnostico("erro", codigo, msg, ident))

    # --- nós -------------------------------------------------------------------------------------------------
    def no(self, x, y, z, planta_id, ocorrencia, origem: ct.OrigemAnalitica, grupo: str = CORPO) -> str:
        """Nó do pórtico; `grupo` separa os nós de mesmo lugar de vigas que passam soltas uma da outra (D-3917)."""
        chave = (ct.arred(x), ct.arred(y), ct.arred(z), grupo)
        ident = ct.id_curto("N", *chave)
        if ident not in self.nos:
            self.nos[ident] = {"xyz": chave[:3], "planta_id": planta_id, "ocorrencia": ocorrencia, "origem": []}
        if origem not in self.nos[ident]["origem"]:
            self.nos[ident]["origem"].append(origem)
        return ident

    def xyz(self, ident):
        return self.nos[ident]["xyz"]

    # --- seções e materiais ------------------------------------------------------------------------------------
    def secao_retangular(self, b, h) -> str:
        ident = ct.id_curto("S", "retangular", ct.arred(b), ct.arred(h))
        if ident not in self.secoes:
            pr = sec.propriedades("retangular", {"b": b, "h": h})
            self.secoes[ident] = ct.SecaoAnalitica(ident, "Retangular", pr.area, pr.iy, pr.iz, pr.iyz, 0.0, pr.j,
                                                   pr.j_aproximado, (("b", ct.arred(b)), ("h", ct.arred(h))))
        return ident

    def secao_circular(self, d) -> str:
        """K.2e1: A = π·d²/4, I = π·d⁴/64, J = π·d⁴/32 (círculo, fórmula fechada; geometria.secoes)."""
        ident = ct.id_curto("S", "circular", ct.arred(d))
        if ident not in self.secoes:
            pr = sec.propriedades("circular", {"d": d})
            self.secoes[ident] = ct.SecaoAnalitica(ident, "Circular", pr.area, pr.iy, pr.iz, 0.0, 0.0, pr.j,
                                                   pr.j_aproximado, (("d", ct.arred(d)),))
        return ident

    def secao_poligonal(self, poligono, angulo) -> str:
        """Pilar poligonal (K.2c): propriedades nos eixos locais do pilar (y local = (cos a, sin a), z local
        perpendicular em planta), com o Iyz e o ângulo do eixo principal mais próximo do y local (|θ| ≤ 45°, positivo
        do y para o z local); J pela soma dos retângulos (MODELO-ANALITICO 4.2); com lado inclinado nos eixos locais,
        J por integração numérica (K.2e5a); pelo CT-D1-0 (D-180), o J do pórtico é o simbólico do TQS."""
        c, s_ = math.cos(angulo), math.sin(angulo)
        cx, cy = pg.centroide(list(poligono))
        locais = [((x - cx) * c + (y - cy) * s_, (y - cy) * c - (x - cx) * s_) for x, y in poligono]
        dims = tuple((f"v{i}_{eixo}", ct.arred(c_)) for i, (u, w) in enumerate(locais) for eixo, c_ in (("y", u), ("z", w)))
        ident = ct.id_curto("S", "poligonal", dims)
        if ident not in self.secoes:             # a seção se repete por lance: o J numérico sai uma vez só
            try:
                pr = sec.propriedades_poligono(locais)
            except sec.SecaoInvalida:
                return None
            if pr.iyz == 0.0:
                ang = 0.0
            elif abs(pr.iy - pr.iz) <= 1e-12 * (pr.iy + pr.iz):
                ang = math.copysign(math.pi / 4, -pr.iyz)
            else:                         # tan 2θ = −2·Iyz/(Iy − Iz) (Gere & Goodno, eixos principais de áreas planas)
                ang = 0.5 * math.atan(-2.0 * pr.iyz / (pr.iy - pr.iz))
            # D-180 (CT-D1-0, seção do pilar em L no .POR do TQS V26; não conferido no V22): I nos eixos principais e J = 1,0·10⁻⁵ m⁴,
            # valor simbólico (o TQS despreza a torção do pilar poligonal); o J da seção fica fora do pórtico
            self.secoes[ident] = ct.SecaoAnalitica(ident, "Poligonal", pr.area, pr.iy, pr.iz, pr.iyz, ang,
                                                   self.p("portico_j_pilar_poligonal"), False, dims, "tqs_torcao_desprezada")
        return ident

    def material_do_aco(self) -> str:
        self.materiais.setdefault(aco.MATERIAL, aco.material())
        return aco.MATERIAL

    def secao_de_aco(self, nome: str, t: float | None = None) -> str:
        s = aco.secao(nome, t)
        self.secoes.setdefault(s.id, s)
        return s.id

    def material(self, fck) -> str:
        ident = f"C{fck:g}"
        # D-261: "Secante+10%" no pórtico (PORFOR.LST do CT-D1, V26; 1,1 também no .POR do Mod-Padrão, V22)
        fator = self.p("portico_fator_modulo")
        self.materiais.setdefault(ident, ct.MaterialAnalitico(ident, float(fck), fator_e=float(fator)))
        return ident

    def offset(self, no, vetor, base, ponto, motivo) -> str | None:
        if math.hypot(*vetor) <= pg.TOL:
            return None
        v = tuple(ct.arred(c) for c in vetor)
        ident = ct.id_curto("O", no, v, motivo)
        self.offsets[ident] = ct.Offset(ident, no, v, base, tuple(ct.arred(c) for c in ponto), motivo)
        return ident

    def barra(self, tipo, ni, nj, v_ref, secao, material, origem, *, lib_i=LIVRE, lib_j=LIVRE, mola_i=None,
              mola_j=None, off_i=None, off_j=None, modificadores=(), trabalho="", inercia_faixas=None) -> None:
        if ni == nj and off_i is None and off_j is None:
            self.erro("K2-BARRA-CURTA", "barra sem comprimento", origem[0].elemento_id)
            return
        ident = ct.id_curto("B", tipo, [(o.elemento_id, o.intervalo, o.ocorrencia, o.motivo) for o in origem], ni, nj)
        self.barras.append(ct.BarraAnalitica(ident, tipo, ni, nj, tuple(ct.arred(c) for c in v_ref), secao, material,
                                             self.p("P17_formulacao"), lib_i, lib_j, mola_i, mola_j, off_i, off_j,
                                             tuple(modificadores), trabalho, tuple(origem),
                                             inercia_faixas=inercia_faixas))

    def elo(self, a, b, origens, motivo) -> None:
        if a == b:
            return
        xa, xb = self.xyz(a), self.xyz(b)
        d = (xb[0] - xa[0], xb[1] - xa[1], xb[2] - xa[2])
        vertical = math.hypot(d[0], d[1]) <= pg.TOL
        v_ref = (0.0, 1.0, 0.0) if vertical else (0.0, 0.0, 1.0)     # z local (ADR-0009, seção D)
        ni, nj = (a, b) if (xa < xb) else (b, a)
        self.barra("elo_rigido", ni, nj, v_ref, "", "", [ct.OrigemAnalitica(o[0], o[1], "trecho_rigido", None, o[2], 1,
                                                                             motivo) for o in sorted(origens)])

    # --- pilares -----------------------------------------------------------------------------------------------
    def niveis_auxiliares(self) -> list[tuple[float, str, int, int, list]]:
        """K.9a2 (D-112): (cota, planta, ocorrência, nível, [(viga resolvida, eixo analítico)]) de cada nível auxiliar
        com viga nesta ocorrência."""
        from estructo.modelo import desnivel_do_nivel
        saida = []
        pavs = {p.id: p for p in self.ed.pavimentos}
        for inst in self.instancias:
            pav = pavs[inst.pavimento_id]
            por_nivel = defaultdict(list)
            for v in pav.vigas:
                r = pt.ler(v, pav.id, inst.indice)
                n = _nivel(r)
                if n > 0 and len(r.pontos) >= 2 and pg.comprimento(r.pontos) > pg.TOL:
                    por_nivel[n].append((r, _eixo_analitico(r.pontos, r.b, r.alinhamento, r.excentricidade)))
            for n in sorted(por_nivel):
                saida.append((inst.cota - desnivel_do_nivel(pav, n), pav.id, inst.indice, n, por_nivel[n]))
        return saida

    def pilares(self) -> None:
        auxiliares = sorted(self.niveis_auxiliares(), key=lambda a: a[:4])
        for pilar in sorted(self.ed.pilares, key=ordem_estavel):
            area_reduzida = 1.0              # D-2996
            com_abas = pilar.forma in ("Em L", "Em U", "Em T") and all(lc.abas for lc in pilar.lances)      # K.2e3
            if pilar.forma not in ("Retangular", "Circular") and not com_abas \
                    and not all(lc.poligono for lc in pilar.lances):
                self.erro("K2-SECAO", f"{pilar.nome}: seção {pilar.forma} sem contorno no lance; desenhe o pilar como "
                          "poligonal (MODELO-ANALITICO 11)", pilar.id)
                continue
            if pi.eh_inclinado(pilar) and pilar.forma not in ("Retangular", "Circular"):
                self.erro("K2-INCLINADO", f"{pilar.nome}: pilar inclinado só retangular ou circular (D-576)", pilar.id)
                continue
            if getattr(pilar, "apoio_na_planta", False):
                self.apoio_na_planta(pilar)            # IP.1 (D-1370): nó da planta com as molas, sem barra
                continue
            plantas = plantas_do_pilar(self.ed, pilar)
            if not plantas:
                self.aviso("K2-SEM-ORIGEM", f"{pilar.nome}: nasce/morre inválidos, fora do pórtico", pilar.id)
                continue
            por_id = {pv.id: pv for pv in self.ed.pavimentos}
            # D-590: um lance por trecho físico, guardado na planta do topo; nós e origens com a planta e a ocorrência
            # do topo (a do lance), o nível da base no `pilares_no_nivel` da ocorrência de baixo
            niveis = [(por_id[t.topo.pavimento_id], t.topo, t.base) for t in trechos_do_pilar(self.ed, pilar)]
            anterior_topo = None         # nó do topo do lance de baixo
            anterior_corte = None        # e o corte dele nesse nível
            for k, (pav, inst, base_inst) in enumerate(niveis):
                p = pt.ler(pilar, pav.id, inst.indice)
                lance = p.lance(pav.id)
                if lance is None:
                    continue
                # D-3687: o concreto do lance é o dos pilares da planta a que ele chega (antes, o do 1º lance ia até o topo)
                mat = self.material_do_aco() if lance.perfil else self.material(fck_do_pilar(self.ed, pilar, pav))
                poligono = caixa_do_pilar(p, lance)
                cx, cy = pg.centroide(poligono)
                z0, z1 = base_inst.cota, inst.cota

                def em(z, p=p, lance=lance, cx=cx, cy=cy):
                    """D-576: o centroide do corte no nível z (pilar inclinado; o vertical fica em cx; cy)."""
                    ddx, ddy = pi.deslocamento_em(self.ed, p, z)
                    return cx + ddx - lance.dx, cy + ddy - lance.dy

                def corte_em(z, p=p, lance=lance, poligono=poligono):
                    """D-576: a seção do inclinado no nível z (o corte da base do lance andado pela reta do eixo)."""
                    if not pi.eh_inclinado(p):
                        return poligono
                    ddx, ddy = pi.deslocamento_em(self.ed, p, z)
                    return tuple((x + ddx - lance.dx, y + ddy - lance.dy) for x, y in poligono)
                primeiro, ultimo = k == 0, k == len(niveis) - 1
                # hipótese da especificação (3), D-51: a altura da fundação, quando preenchida, substitui o rebaixo
                # D-1552: o TQS apoia o pilar na cota do nascimento (a HFUN não desce a base); a regra antiga fica no
                # critério `portico_base_na_altura_fundacao`
                hfun = p.altura_fundacao if self.p("portico_base_na_altura_fundacao") >= 0.5 else None
                ajuste_base = (hfun or p.rebaixo_base) if primeiro else 0.0
                if primeiro and hfun and p.rebaixo_base:
                    self.aviso("K2-BASE", f"{pilar.nome}: altura da fundação e rebaixo preenchidos; vale a altura da "
                               "fundação (D-51)", pilar.id)
                if primeiro and ajuste_base < -pg.TOL:
                    self.aviso("K2-BASE", f"{pilar.nome}: ajuste da base negativo ignorado", pilar.id)
                    ajuste_base = 0.0
                z_piso = z1
                if ultimo:
                    z1 -= self.rebaixo_do_topo(pilar, p, (inst.pavimento_id, inst.indice))
                origem_no = ct.OrigemAnalitica(pilar.id, pilar.revisao, "no", None, inst.indice, 1, "pilar")
                no_nivel = self.no(*em(z0), z0, pav.id, inst.indice, origem_no)
                if lance.perfil:
                    secao = self.secao_de_aco(lance.perfil)       # MET.20b2
                elif lance.poligono or (lance.abas and pilar.forma in ("Em L", "Em U", "Em T")):
                    secao = self.secao_poligonal(poligono, p.angulo)        # K.2e3: o L e o U pelo contorno
                elif pilar.forma == "Circular":
                    secao = self.secao_circular(lance.b)          # K.2e1: diâmetro = b; seção exata, não o polígono
                else:
                    secao = self.secao_retangular(lance.b, lance.h)
                if secao is None:
                    self.erro("K2-SECAO", f"{pilar.nome}: contorno do pilar inválido para a seção (lados cruzados ou "
                              "sem área)", pilar.id)
                    break
                ang = p.angulo
                v_ref = (-math.sin(ang), math.cos(ang), 0.0)   # z local = direção de h (ADR-0009, seção D)
                f = self.redutor_pilares if e7.e_peca(self.ed, pilar, "Pilar") else self.p_pav("inercia_pilares", pav)     # PRE.7
                # S.11e3g (D-1054): com o VTN ligado, a área nas verticais do pórtico principal é × max(MULAXI, MULETR),
                # como o TQS; o VTN (`analitico.vtn`) refaz as verticais com × MULAXI para a envoltória
                fa = self.p("portico_mulaxi")
                if self.p("portico_vtn") >= 0.5:
                    fa = max(fa, self.p("portico_transicao_multiplicador"))
                mods = (("ELS", (1.0, 1.0, 1.0, 1.0)), ("ELU_horizontal", (1.0, f, f, 1.0)),
                        ("ELU_vertical", (fa, f, f, 1.0)))
                # S.11e3e (D-1052, Eng. Rodrigo 30/11/2026): divisor da inércia à torção do pilar de barra única, como o
                # pórtico do TQS (ELU e ELS); as lâminas do pilar-parede discretizado ficam com o J delas
                fj_pilar = 1.0 / self.p("portico_divisor_torcao_pilares")
                mods_barra = tuple((c, (fa, fy, fz, fj_pilar)) for c, (fa, fy, fz, _fj) in mods)
                comprimento = z1 - (z0 - ajuste_base)
                # D-1967: cortes que partem o lance para a mola P1 (o nível auxiliar não parte: o TQS conta o lance
                # inteiro entre plantas no Σ(1/Lᵢ))
                duros = sorted({0.0, ajuste_base, comprimento} | {z_e - (z0 - ajuste_base)
                                                                  for z_e in self._cotas_escada.get(pilar.id, ())
                                                                  if z0 + pg.TOL < z_e < z1 - pg.TOL})
                if lance.perfil:
                    mods = mods_barra = aco.SEM_REDUCAO
                laminas = self.laminas(pilar, p, lance) if not lance.perfil else ()
                # D-1553: com «Inércia à torção aproximada», o J do lance é o do modelo isolado de faixas do TQS
                # (`torcao_laminar`), já dividido pelo L106; o divisor dos pilares de barra única não se aplica
                laminar = self.secao_torcao_laminar(pilar, p, lance, secao, comprimento) if not lance.perfil else None
                if laminar is not None:
                    secao = laminar
                    mods_barra = tuple((c, (fa_, fy, fz, 1.0)) for c, (fa_, fy, fz, _fj) in mods)
                # D-2080: nas verticais, o pilar-parede com torção aproximada fica com a inércia do feixe de faixas
                # (área × fA, inércia própria × f), como o pórtico do TQS; vento e desaprumo seguem com f·I
                inercia_faixas = self.inercia_vertical_parede(pilar, p, lance, secao, fa, f) if not laminas and not lance.perfil else None
                if inercia_faixas is not None:
                    (fy_v, fz_v), _ = inercia_faixas
                    mods_barra = tuple((c, (m[0], fy_v, fz_v, m[3]) if c == "ELU_vertical" else m)
                                       for c, m in mods_barra)

                # D-2996 (OBRA-3 V22 e OBRA-8 V26, FOR0001.POR): o pilar de compatibilização tem a área × «Multipl de área
                # p/pilares de compatibilização» do CRITPOR (0,1), em todos os conjuntos; as inércias ficam. O MULAXI
                # multiplica essa área. A parede em lâminas ou em faixas (Modelo VI) fica com a área inteira: ali a área dá
                # também a inércia; no Modelo IV a parede é barra única e recebe o fator
                if p.trabalho == "Compatibilização" and not laminas and inercia_faixas is None:
                    k_area = area_reduzida = self.p("portico_area_pilar_compatibilizacao")
                    mods_barra = tuple((c, (k_area * m[0], *m[1:])) for c, m in mods_barra)

                # D-4080 (OBRA-9, FOR0001.POR/.RSX do TQS V25): o tirante fica com a área × 1 nas verticais (a mesma dos
                # outros casos); o MULAXI e o MULETR valem só para os pilares que levam a carga para baixo
                if p.trabalho == vt.TIRANTE and inercia_faixas is None and self.p("portico_tirante_sem_mulaxi") >= 0.5:
                    def sem_mulaxi(mm):
                        return tuple((c, (1.0, *m[1:]) if c == "ELU_vertical" else m) for c, m in mm)
                    mods, mods_barra = sem_mulaxi(mods), sem_mulaxi(mods_barra)

                # D-1813 (OBRA-9, FOR0001.POR do TQS V22): o pilar «Só tração (tirante)» entra no pórtico como barra
                # articulada nas duas pontas (P201 da Cobertura: seção 51 com o código de articulação, momentos e
                # cortantes nulos no .RSX, só a normal de tração); a torção fica presa para a barra não girar solta
                biarticulado = p.trabalho == "Só tração (tirante)" and self.p("portico_tirante_articulado") >= 0.5

                def barra_pilar(ni, nj, s0, s1):
                    o = ct.OrigemAnalitica(pilar.id, pilar.revisao, "barra", (ct.arred(s0), ct.arred(s1)),
                                           inst.indice, 1, "lance_pilar")
                    # D-1967: o trecho entre cortes «duros» (base, ajuste da base, escada, topo) que contém a barra
                    lo = max((h for h in duros if h <= s0 + pg.TOL), default=s0)
                    hi = min((h for h in duros if h >= s1 - pg.TOL), default=s1)
                    # D-4235 (OBRA-9, FOR*MSE.GRE do TQS V25): o desnível do topo também não encurta o lance do Σ(1/Lᵢ)
                    self.p1_lance_da_barra[(ni, nj)] = hi - lo + (z_piso - z1 if hi >= comprimento - pg.TOL else 0.0)
                    if not laminas:
                        rot, antes = ROTULA_YZ if biarticulado else LIVRE, len(self.barras)
                        self.barra("portico", ni, nj, v_ref, secao, mat, [o], lib_i=rot, lib_j=rot,
                                   modificadores=mods_barra, trabalho=p.trabalho,
                                   inercia_faixas=inercia_faixas[1] if inercia_faixas else None)
                        if primeiro and s0 <= pg.TOL and lance.perfil and not biarticulado and len(self.barras) > antes:
                            self._mola_da_placa_de_base(p, comprimento)
                        return
                    # U.11d (D-232, D-363): uma barra por lâmina no centro dela, ligada aos nós do centroide em cada
                    # nível por trecho rígido (offset da seção 5 do MODELO-ANALITICO; elo rígido como em McGuire,
                    # Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., 13.4); eixos da lâmina girados pelo
                    # ângulo do pilar (caixa_do_pilar)
                    c, s_ = math.cos(ang), math.sin(ang)
                    for lam in laminas:
                        uc, vc = lam.centro
                        d = (uc * c - vc * s_, uc * s_ + vc * c, 0.0)
                        e1 = ((lam.u1 - lam.u0) / lam.comprimento, (lam.v1 - lam.v0) / lam.comprimento)
                        e1 = (e1[0] * c - e1[1] * s_, e1[0] * s_ + e1[1] * c)
                        ponto_i, ponto_j = self.xyz(ni), self.xyz(nj)
                        self.barra("portico", ni, nj, (-e1[1], e1[0], 0.0),
                                   self.secao_retangular(lam.comprimento, lam.espessura), mat,
                                   [o, ct.OrigemAnalitica(pilar.id, pilar.revisao, "barra", None, inst.indice, 1,
                                                          f"lamina:{lam.id}")],
                                   off_i=self.offset(ni, d, "eixo_pilar", tuple(a + b for a, b in zip(ponto_i, d)),
                                                     "lamina_pilar"),
                                   off_j=self.offset(nj, d, "eixo_pilar", tuple(a + b for a, b in zip(ponto_j, d)),
                                                     "lamina_pilar"),
                                   modificadores=mods, trabalho=p.trabalho)
                if primeiro:
                    if ajuste_base > pg.TOL:
                        base = self.no(*em(z0 - ajuste_base), z0 - ajuste_base, pav.id, inst.indice, origem_no)
                        barra_pilar(base, no_nivel, 0.0, ajuste_base)
                        # D-1967: o pilar que nasce numa planta com outra embaixo (rebaixo da base acima da fundação)
                        # conta no Σ(1/Lᵢ) da P1 o andar de baixo inteiro, de planta a planta, não o trecho do rebaixo
                        # (OBRA-4: P919 nasce no lazer, 3,01, rebaixo 0,50; o .POR tem 1/3,11 + 1/3,42)
                        abaixo = [i.cota for i in self.instancias if i.cota < z0 - pg.TOL]
                        if abaixo and self.p("portico_p1_lance_inteiro") >= 0.5:
                            self.p1_lance_da_barra[(base, no_nivel)] = z0 - max(abaixo)
                    else:
                        base = no_nivel
                    self.base_pilar[pilar.id] = base
                    if p.nasce_em == APOIOS_PILAR[3]:
                        # D-1420: o apoio pode ser o topo de outro pilar, que talvez ainda não tenha nó (ordem pelo id)
                        self._sobre_pilar.append((p, base, (base_inst.pavimento_id, base_inst.indice), corte_em(z0)))
                    else:
                        self.vinculo_da_base(p, base, inst.indice)
                elif anterior_topo is not None and anterior_topo != no_nivel:
                    self.elo(anterior_topo, no_nivel, [(pilar.id, pilar.revisao, inst.indice)], "mudanca_secao")
                no_piso, corte_piso = no_nivel, corte_em(z0)
                if anterior_topo is not None and not primeiro and self.p("portico_secao_do_lance_de_baixo") >= 0.5:
                    # D-1812 (OBRA-9, FOR0001.POR do TQS V22): na planta em que o pilar muda de seção, as vigas ligam ao
                    # nó do topo do lance de BAIXO e o apoio (trecho rígido, P1, eixo fora) é a seção dele, a da fôrma
                    # da planta; o lance de cima sai desse nó pelo offset rígido. P22 34/40 → 34/19 no Superior: a
                    # V252 (40/55) liga ao nó 297 (centro do 34/40) com a P1 normal; com o 34/19 o eixo dela ficava
                    # 1 cm fora da seção e a P1 «de lado» (D-1811) era 6 × mais flexível
                    no_piso, corte_piso = anterior_topo, anterior_corte
                self.pilares_no_nivel[(base_inst.pavimento_id, base_inst.indice)].append((pilar, no_piso, corte_piso))
                topo = self.no(*em(z1), z1, pav.id, inst.indice, origem_no)
                # K.9a2: nível auxiliar dentro do lance (patamar a meia altura) parte o lance com nó próprio, ao qual as
                # vigas daquele nível ligam; sem nível auxiliar, o lance continua uma barra só
                de, s_de = no_nivel, ajuste_base
                # S.8a: a viga inclinada da escada em balanço chega ao pilar numa cota qualquer do lance: nó próprio
                for z_e in self._cotas_escada.get(pilar.id, ()):
                    if abs(z_e - z0) <= pg.TOL:
                        self._nos_pilar_escada[(pilar.id, ct.arred(z_e))] = no_nivel
                    elif abs(z_e - z1) <= pg.TOL:
                        self._nos_pilar_escada[(pilar.id, ct.arred(z_e))] = self.no(*em(z1), z1, pav.id, inst.indice,
                                                                                  origem_no)
                cortes = sorted([(z_aux, (pav_aux, k_aux, n_aux, vigas_aux))
                                 for z_aux, pav_aux, k_aux, n_aux, vigas_aux in auxiliares] +
                                [(z_e, None) for z_e in self._cotas_escada.get(pilar.id, ())
                                 if z0 + pg.TOL < z_e < z1 - pg.TOL], key=lambda c: c[0])
                for z_aux, aux in cortes:
                    if aux is None:
                        meio = self.no(*em(z_aux), z_aux, pav.id, inst.indice, origem_no)
                        s_meio = z_aux - (z0 - ajuste_base)
                        if meio != de:
                            barra_pilar(de, meio, s_de, s_meio)
                        de, s_de = meio, s_meio
                        self._nos_pilar_escada[(pilar.id, ct.arred(z_aux))] = meio
                        continue
                    pav_aux, k_aux, n_aux, vigas_aux = aux
                    # só o pilar em que alguma viga do nível chega (como o TQS: nó próprio só onde a viga apoia)
                    if z0 + pg.TOL < z_aux < z1 - pg.TOL and any(
                            self.estacoes_nos_pilares(eixo, r, [(pilar, "", corte_em(z_aux))]) for r, eixo in vigas_aux):
                        meio = self.no(*em(z_aux), z_aux, pav.id, inst.indice, origem_no)
                        s_meio = z_aux - (z0 - ajuste_base)
                        if meio != de:
                            barra_pilar(de, meio, s_de, s_meio)
                        de, s_de = meio, s_meio
                        self.pilares_no_auxiliar[(pav_aux, k_aux, n_aux)].append((pilar, meio, corte_em(z_aux)))
                        self.p1_no_do_auxiliar[meio] = topo
                if de != topo:
                    barra_pilar(de, topo, s_de, comprimento)
                anterior_topo = topo
                anterior_corte = corte_em(z1)
                if ultimo:                # o nível em que o pilar morre (o do topo do último lance)
                    self.pilares_no_nivel[(inst.pavimento_id, inst.indice)].append((pilar, topo, corte_em(z1)))
            if pilar.trabalho not in ("Compressão", "Tração e compressão"):
                area = f", com a área × {area_reduzida:g}".replace(".", ",") if area_reduzida < 1.0 else ""
                self.aviso("K2-TRABALHO", f"{pilar.nome}: \"{pilar.trabalho}\" entra como barra comum no solver "
                           f"linear{area} (não linearidade no G09)", pilar.id)

    def rebaixo_do_topo(self, pilar, p, nivel=None) -> float:
        """D-1520 (VI.5, OBRA-9, FOR0001.POR do TQS V22): o topo do pilar no pórtico desce só pelo rebaixo próprio
        («DFT» do TQS, `Pilar.desnivel_topo` diferente do topo pelas vigas e lajes); o topo que só acompanha o DFS das
        vigas e o rebaixo da laje (T.10h) fica na cota da planta, como o TQS: a barra 921 do P206 (vigas DFS −70 na
        Cobertura) vai de 4,08 a 7,30 (planta), e a 330 do P102 («DFT 25») de 0,45 a 3,83 (4,08 da Superior
        − 0,25), com as vigas da planta ligadas a esse nó nos dois casos. O desenho e o 3D continuam com o topo da T.10h."""
        desn = float(p.desnivel_topo or 0.0)
        if abs(desn) <= pg.TOL:
            return 0.0
        from estructo.tqs.importar_ldf import topo_pelas_vigas_e_lajes
        auto = topo_pelas_vigas_e_lajes(self.ed, pilar)
        if auto is not None and abs(auto - desn) <= 1e-4:
            self.aviso("K2-TOPO-PLANTA", f"{pilar.nome}: topo no pórtico na cota da planta; o desnível de "
                       f"{-desn * 100:+.0f} cm só acompanha as vigas e a laje (como o TQS, D-1520)", pilar.id)
            self._topo_na_planta.add((pilar.id, *nivel) if nivel else (pilar.id,))
            return 0.0
        return desn

    def pilares_sobre_pilares(self) -> None:
        """D-1420 (hipótese conferida no pórtico do TQS, OBRA-7 FOR0001.POR: a barra do 1º lance do P702, «NAS AP20»,
        vai do topo dele ao nó do topo do P20 com offset rígido de (0,275; −0,500) m na base, e o P929 sobre o P702 da
        mesma forma): o pilar que nasce em «Pilar, sapata, …» com a seção sobre a de um pilar com nó no nível (área
        comum, não só o centro dentro: P702 e P20 se sobrepõem 25 × 20 cm com os centros fora) não tem vínculo próprio:
        a base liga ao nó do de baixo no nível (o topo dele ou o nó do lance que passa) por trecho rígido (elo, McGuire, Gallagher e Ziemian, *Matrix Structural
        Analysis*, 2.ª ed., 13.4) e sai da lista de apoios das vigas do nível (a viga apoia no de baixo, como no TQS).
        Sem pilar embaixo (sapata, bloco, tubulão, muro), o vínculo da base continua o de sempre."""
        sobre = {(p.id, base) for p, base, *_r in self._sobre_pilar}     # a base de outro que nasce sobre pilar

        for p, base, chave, secao in self._sobre_pilar:
            candidatos = [(pg.area_comum(secao, sq), q.nome, q, no) for q, no, sq in self.pilares_no_nivel.get(chave, ())
                          if q.id != p.id and (q.id, no) not in sobre]
            candidatos = [c for c in candidatos if c[0] > pg.TOL ** 2]
            if not candidatos:
                self.vinculo_da_base(p, base, chave[1])
                continue
            _a, _n, baixo, no = max(candidatos, key=lambda c: (c[0], c[1]))
            nivel = self.pilares_no_nivel[chave]
            nivel[:] = [x for x in nivel if x[0].id != p.id]
            if ao_lado_do_de_baixo(self.ed, p):
                self._ao_lado.append((p, base, baixo, no, chave))
                continue
            self.elo(base, no, [(p.id, p.revisao, chave[1]), (baixo.id, baixo.revisao, chave[1])], "pilar_sobre_pilar")
            self.aviso("K2-SOBRE-PILAR", f"{p.nome}: nasce sobre o {baixo.nome}; base ligada ao topo dele por trecho "
                       "rígido, sem apoio próprio (hipótese D-1420)", p.id)

    def pilares_ao_lado(self) -> None:
        """D-3150 (OBRA-13, FOR0001.POR do TQS V22): o pilar que nasce com o centro fora do pilar de baixo, em cima da viga de
        transição que o recebe («RP», `ao_lado_do_de_baixo`). A base liga por trecho rígido ao nó da viga e não ao topo do
        pilar de baixo: a carga do P802 vai pela barra de 13 cm da V110 (147, 126 a 127) até o nó do P801. O nó é o da viga
        mais perto do centro, a até meia largura dela; sem ele, a base liga ao pilar de baixo (D-1420), com aviso."""
        for p, base, baixo, no, chave in self._ao_lado:
            x, y, z = self.xyz(base)
            sempre = {v.id: float(v.b) / 2 + 1e-3 for pav in self.ed.pavimentos if pav.id == chave[0] for v in pav.vigas
                      if v.transicao == "Sempre"}
            nos = [(math.hypot(self.xyz(n)[0] - x, self.xyz(n)[1] - y), n, b.origem[0]) for b in self.barras
                   if b.tipo == "portico" and b.origem and b.origem[0].motivo == "trecho_viga"
                   and b.origem[0].elemento_id in sempre and b.origem[0].ocorrencia == chave[1] for n in (b.no_i, b.no_j)]
            nos = [q for q in nos if q[0] <= sempre[q[2].elemento_id]]
            if nos:
                _d, alvo, o = min(nos, key=lambda q: (round(q[0], 6), q[1]))
                outro, texto = (o.elemento_id, o.elemento_revisao, chave[1]), "ligada por trecho rígido à viga que o recebe (D-3150)"
            else:
                alvo, outro = no, (baixo.id, baixo.revisao, chave[1])
                texto = "sem nó da viga que o recebe sob o centro; ligada por trecho rígido ao topo do pilar de baixo (D-1420)"
            self.elo(base, alvo, [(p.id, p.revisao, chave[1]), outro], "pilar_sobre_pilar")
            self.aviso("K2-SOBRE-PILAR", f"{p.nome}: nasce ao lado do {baixo.nome}; base {texto}", p.id)

    def blocos_com_varios_pilares(self, metalicos: dict | None = None) -> None:
        """D-1964 (hipótese conferida no pórtico do TQS V26, OBRA-4 FOR0001.POR, 00-TOPO-FUND: blocos 0013 = P5 + P6,
        0014 = P8 + P9, B13 = P13 + P803, 0016 = P15 + P16): o bloco com dois ou mais pilares é UM nó de apoio, no centro
        do bloco e na cota da base dos pilares, com um jogo só de molas (RESTRICOES do .POR: nó 5 no centro do 0013 com
        UX/UY 50 000 tf/m e o UZ do ELA do bloco); cada pilar liga a ele por trecho rígido (barras 99 e 100 do .POR com
        offset de (−1,31; 0,18) e (1,13; 0) m). Com um apoio por pilar o bloco de dois pilares tinha o dobro da mola
        horizontal e puxava o cortante do vento: núcleo P5/P6/P8/P9 da OBRA-4 com 228 kN contra 158 do TQS, pódio com
        492 contra 568. Aqui: nó no centroide do contorno do bloco, na menor cota das bases, elo rígido (McGuire,
        Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., 13.4) da base de cada pilar a ele e o vínculo do
        primeiro pilar (pelo nome) movido para lá, com as origens de todos (motivo «base_bloco»; a ação de cada pilar
        no bloco sai do equilíbrio do nó da base dele, `combinacoes.acoes_na_fundacao`). Só bloco cujos pilares têm
        apoio comum na base (não nasce em viga ou laje, nem sobre outro pilar ou apoio elástico na planta).
        SE.3f3 (D-2881): o bloco flexível da fundação discretizada fica com um apoio por pilar (`blocos_flexiveis`), que a malha dele liga.
        `metalicos`: o de `molas_blocos.aplicar` (D-3550)."""
        unico = self.p("portico_bloco_no_unico") >= 0.5
        pilares = {**{p.id: p for p in self.ed.pilares}, **(metalicos or {})}
        por_pilar = {i: sorted(ks) for i, ks in molas_blocos.apoios_por_pilar(self, ("base_pilar", ct.BASE_TRELICADO)).items()}
        trocas: dict[int, ct.Vinculo | None] = {}
        for pav in self.ed.pavimentos:
            # SE.6b2: o tubulão com dois ou mais pilares, do mesmo jeito, com o nó no eixo do fuste
            for bloco in molas_blocos.da_vez(self, [*(getattr(pav, "blocos", ()) or ()), *(getattr(pav, "tubuloes", ()) or ())], metalicos):
                quem = f"bloco {bloco.nome}" if hasattr(bloco, "contorno") else f"tubulão {bloco.nome}"
                membros = sorted((pilares[i] for i in bloco.pilares if i in pilares), key=lambda p: (p.nome, p.id))
                if len(membros) < 2:
                    continue
                # o que nasce sobre outro pilar (D-1420) não tem vínculo de base: cai no «!= 1»
                if any(p.nasce_em in ("Viga", "Laje") or getattr(p, "apoio_na_planta", False)
                       or str(getattr(p, "vinculo", "")).startswith("Elástico") or len(por_pilar.get(p.id, ())) != 1
                       for p in membros):
                    if unico:
                        self.aviso("D1964-BLOCO", f"{quem}: pilares sem apoio comum na base; um apoio por "
                                   "pilar (hipótese D-1964)", bloco.id)
                    continue
                if hasattr(bloco, "contorno") and molas_blocos.um_no_por_pilar(
                        self, pav, bloco, membros, [self.xyz(self.vinculos[por_pilar[i][0]].no) for i in bloco.pilares if i in pilares]):
                    self.blocos_flexiveis.add(bloco.id)
                    continue
                if not unico:
                    continue
                vinculos = [self.vinculos[por_pilar[p.id][0]] for p in membros]
                molas = {(v.restricoes, v.molas) for v in vinculos}
                if len(molas) > 1:
                    self.aviso("D1964-BLOCO", f"{quem}: molas diferentes nas bases dos pilares; o apoio "
                               f"único fica com as do {membros[0].nome} (hipótese D-1964)", bloco.id)
                c, s_ = math.cos(bloco.angulo), math.sin(bloco.angulo)
                contorno = getattr(bloco, "contorno", ())
                ux, uy = pg.centroide(contorno) if len(contorno) >= 3 else (0.0, 0.0)
                x = bloco.origem[0] + ux * c - uy * s_
                y = bloco.origem[1] + ux * s_ + uy * c
                bases = [v.no for v in vinculos]
                z = min(self.xyz(b)[2] for b in bases)
                primeiro = self.nos[bases[0]]
                centro = self.no(x, y, z, primeiro["planta_id"], primeiro["ocorrencia"],
                                 ct.OrigemAnalitica(bloco.id, bloco.revisao, "no", None, 1, 1, "bloco_no_unico"))
                for p, v in zip(membros, vinculos):
                    oc = v.origem[0].ocorrencia
                    self.elo(v.no, centro, [(p.id, p.revisao, oc)], "base_bloco")
                origens = tuple(ct.OrigemAnalitica(p.id, p.revisao, "apoio", None, v.origem[0].ocorrencia, 1,
                                                   "base_bloco") for p, v in zip(membros, vinculos))
                novo = replace(vinculos[0], id=ct.id_curto("V", centro), no=centro, origem=origens)
                k_bloco = getattr(bloco, "mola_vertical", None)
                if k_bloco:
                    # D-1858 (VI.10b3h3, OBRA-8 FOR0001.POR: nó 5 do bloco 0013, «EEERRR», UZ = 331 600 tf/m = o
                    # «ELA TZ 331626» do LDF do bloco): a mola vertical do bloco inteiro vai ao apoio único; os outros
                    # graus ficam os do vínculo da base (critérios)
                    r = list(novo.restricoes)
                    r[2] = False
                    novo = replace(novo, restricoes=tuple(r), molas=tuple(sorted(
                        [(g, k) for g, k in novo.molas if g != "UZ"] + [("UZ", float(k_bloco))])))
                trocas[por_pilar[membros[0].id][0]] = novo
                for p in membros[1:]:
                    trocas[por_pilar[p.id][0]] = None
                self.aviso("D1964-BLOCO", f"{quem}: um apoio só no centro para "
                           f"{', '.join(p.nome for p in membros)}, ligados por trechos rígidos (hipótese D-1964)",
                           bloco.id)
        if trocas:
            self.vinculos = [trocas.get(k, v) for k, v in enumerate(self.vinculos) if trocas.get(k, v) is not None]

    def apoio_na_planta(self, pilar) -> None:
        """IP.1 (D-1370, .POR do TQS: «Pilar 309 de fundação nasce no piso 5», nó das vigas da planta com as 6 molas
        da base, «EEEEEE», e nenhuma barra de pilar): em cada ocorrência da planta, um nó no centroide da seção, na cota
        dela, com o vínculo da base do pilar (as molas dele, `vinculo_da_base`); as vigas que chegam à seção apoiam nele
        como num pilar que morre na planta."""
        for inst in self.instancias:
            if inst.pavimento_id != pilar.nasce_pavimento_id:
                continue
            p = pt.ler(pilar, inst.pavimento_id, inst.indice)
            lance = p.lance(inst.pavimento_id)
            if lance is None:
                self.erro("K2-APOIO-PLANTA", f"{pilar.nome}: apoio na planta sem seção", pilar.id)
                return
            poligono = caixa_do_pilar(p, lance)
            cx, cy = pg.centroide(poligono)
            origem_no = ct.OrigemAnalitica(pilar.id, pilar.revisao, "no", None, inst.indice, 1, "apoio_na_planta")
            no = self.no(cx, cy, inst.cota, inst.pavimento_id, inst.indice, origem_no)
            elastico = str(getattr(p, "vinculo", "")).startswith("Elástico")
            apoio = no if elastico or self.p("portico_flexibilizar_ligacoes") < 0.5 \
                else self.ligacao_do_apoio(pilar, p, poligono, no, inst)
            self.vinculo_da_base(p, apoio, inst.indice)
            # IP.2c (D-1372, desligada pela D-3137; critério `portico_apoio_na_planta_com_laje`): no Modelo IV, UZ, RX e RY passam à
            # rigidez da grelha no nó do apoio (com a mola do CML junto); UX, UY e RZ ficam os do ELA
            # VI.10d9c (D-1674): a fundação sob a viga (vínculo dos critérios, não elástico) apoia no solo: sem a laje
            # D-2048 (OBRA-10, FOR0001.POR do TQS V22 em Modelo VI): os 7 apoios da Cobertura (P309–P315, nós 813–819)
            # ficam só com as molas de 0,01 tf/m do ELA; a laje já está no pórtico (`modelo_vi`) e a rigidez da grelha
            # no nó contava a laje duas vezes (canto do P315 com 1414 kN/m: uz −4,1 × −8,7 mm do TQS, balanço da V314)
            vi = getattr(self.ed, "modelo_estrutural", "IV") == "VI"
            # D-3137 (OBRA-12, FOR0001.POR em Modelo IV): também no IV o nó fica só com as 6 molas do ELA. A carga que a laje segura já
            # vem descontada na transferência da grelha, e a mola de giro da laje engastava os cantos das vigas do beiral
            molas = self.molas_da_laje(inst.pavimento_id, inst.indice, (cx, cy), apoio=pilar.id) \
                if elastico and not vi and self.p("portico_apoio_na_planta_com_laje") >= 0.5 else None
            if molas is not None and self.vinculos and self.vinculos[-1].no == no:
                v = self.vinculos[-1]
                novas = dict(v.molas)
                novas.update({"UZ": molas[0], "RX": molas[1], "RY": molas[2]})
                rest = tuple(False if i in (2, 3, 4) else r for i, r in enumerate(v.restricoes))
                self.vinculos[-1] = replace(v, restricoes=rest, molas=tuple(sorted(novas.items())))
                self.aviso("K2-APOIO-PLANTA", f"{pilar.nome}: apoio na planta com a rigidez da laje (Z {molas[0]:.0f} kN/m, "
                           f"giros {molas[1]:.0f} e {molas[2]:.0f} kN·m/rad, da grelha da planta; hipótese D-1372)",
                           pilar.id)
            self.base_pilar[pilar.id] = no
            self.pilares_no_nivel[(inst.pavimento_id, inst.indice)].append((pilar, no, poligono))
        if str(getattr(pilar, "vinculo", "")).startswith("Elástico"):
            self.aviso("K2-APOIO-PLANTA", f"{pilar.nome}: apoio elástico na planta (fundação fictícia do TQS), sem barra "
                       "de pilar, como no pórtico do TQS (D-1370)", pilar.id)
        else:
            self.aviso("K2-APOIO-PLANTA", f"{pilar.nome}: viga apoiada direto na fundação, nó na cota da planta com o "
                       "vínculo da base dos critérios, sem barra de pilar, como no pórtico do TQS (D-1674)", pilar.id)

    def ligacao_do_apoio(self, pilar, p, poligono, no, inst) -> str:
        """VI.10d9g (D-1862, .POR e .RSX do pórtico do TQS V26 da OBRA-4, vigas de equilíbrio V801–V803 nos blocos
        BE2–BE4): a viga apoiada direto na fundação (D-1674) passa contínua pelo nó da planta e esse nó liga ao apoio
        por UM trecho P1 de 0,10 m (barras 826/833/839, I = 0,004385 m⁴) e um trecho rígido de volta (827/834/840). O
        P1 fica no eixo x do bloco (ANG − 90°) e o giro da viga passa pela TORÇÃO dele, fator_torcao·G·I/L (839, caso 3:
        T = 22,81 tf·m com giro 2,53e−4 rad, 0,5 % da fórmula); I é a do P1 (`mola_p1`) com o apoio inteiro (70 × 70) e
        Σ(1/L) = 1/pé-direito de baixo, o lance fictício da mola G7 da grelha (D-1674): 3,11 m e fator 1,1 dão 0,004386.
        Aqui: barra vertical de 0,10 m do nó da viga até o nó do apoio, logo abaixo, com a mesma rigidez ao giro em
        cada eixo (em torno do x do bloco G·J/L do P1; em torno do eixo y do bloco e da vertical, a flexão do P1, E·I/L)
        e rígida no resto. Sem ela o apoio engastava cada ponta de viga separada e o balanço da V803 não devolvia nada
        ao vão: BE4 com 27,1 tf·m na permanente contra 22,7 do TQS. Hipótese: Leqv = Lapo (vigas de 70 cm, LEPMOV·bw
        maior que o apoio); devolve o nó do apoio."""
        comprimento = self.p("portico_p1_comprimento")
        ang = getattr(pilar, "angulo", 0.0) or 0.0
        u = (math.sin(ang), -math.cos(ang))                   # eixo x do bloco no TQS (ANG − 90°), o da torção do P1
        n = (-u[1], u[0])
        cx, cy = pg.centroide(poligono)
        ao_longo = [(x - cx) * u[0] + (y - cy) * u[1] for x, y in poligono]
        atraves = [(x - cx) * n[0] + (y - cy) * n[1] for x, y in poligono]
        lapo, capo = max(ao_longo) - min(ao_longo), max(atraves) - min(atraves)
        baixo = [i.cota for i in self.ed.instancias() if i.cota < inst.cota - pg.TOL]
        pe = (inst.cota - max(baixo)) if baixo else cr.valor_efetivo(
            "grelha_lance_fundacao", self.projeto.criterios, self.ed.norma, edificio=self.ed.id).valor
        inercia = (self.p("portico_p1_fator_inercia") * lapo * capo ** 3 / 12.0 / pe / self.p("portico_redmol")
                   / self.p("portico_fator_modulo"))
        g_e = 1.0 / 2.4                                       # G = E/2,4 (ν = 0,2, NBR 6118:2023 8.2.9)
        fator = self.p("portico_p1_fator_torcao") or 1.0 / g_e
        # barra vertical: x local = vertical, z local = v_ref = −u (convenção dos pilares, ADR-0009 seção D):
        # iz = giro em torno de u (o da viga), iy = em torno de n, J = em torno da vertical
        ident = ct.id_curto("S", "ligacao_apoio", ct.arred(inercia))
        if ident not in self.secoes:
            self.secoes[ident] = ct.SecaoAnalitica(ident, "Ligação P1 do apoio na planta", 1.0e2, inercia,
                                                   fator * g_e * inercia, 0.0, 0.0, inercia / g_e,
                                                   False, (("b", ct.arred(lapo)), ("h", ct.arred(capo))), "tqs_p1_apoio")
        pav = next(pv for pv in self.ed.pavimentos if pv.id == inst.pavimento_id)
        fck = fck_do_pilar(self.ed, pilar, pav)
        origem = ct.OrigemAnalitica(pilar.id, pilar.revisao, "apoio", None, inst.indice, 1, "apoio_na_planta")
        apoio = self.no(cx, cy, inst.cota - comprimento, inst.pavimento_id, inst.indice, origem)
        o = ct.OrigemAnalitica(pilar.id, pilar.revisao, "barra", None, inst.indice, 1, "ligacao_apoio")
        mods = tuple((c, (1.0, 1.0, 1.0, 1.0)) for c in ("ELS", "ELU_horizontal", "ELU_vertical"))
        self.barra("portico", apoio, no, (-u[0], -u[1], 0.0), ident, self.material(fck), [o], modificadores=mods)
        self.aviso("K2-P1-APOIO-PLANTA", f"{pilar.nome}: viga apoiada direto na fundação; nó da viga ligado ao apoio por "
                   f"trecho P1 de {comprimento:.2f} m (I = {inercia:.6f} m⁴, lance fictício de {pe:.2f} m), como o TQS "
                   "(D-1862)", pilar.id)
        return apoio

    def molas_da_laje(self, pavimento_id: str, ocorrencia: int, ponto, apoio: str | None = None, raio: float = 0.0):
        """IP.2c (D-1372): (kz, krx, kry) que a laje da planta dá ao ponto (`mola_laje`), ou None com o critério
        `portico_mola_da_laje` em 0, dentro do próprio cálculo das molas (o pórtico das mesas da grelha) ou sem grelha
        que resolva (aviso)."""
        from estructo.analitico import mola_laje as ml
        if self.p("portico_mola_da_laje") < 0.5 or ml.calculando():
            return None
        if not hasattr(self, "_cache_molas"):
            self._cache_molas = {}
        r = ml.molas_no_ponto(self.projeto, self.ed, pavimento_id, ocorrencia, ponto, no_do_apoio=apoio,
                              cache=self._cache_molas, raio=raio)
        if r is None:
            self.aviso("K2-MOLA-LAJE", f"sem a rigidez da laje em ({ponto[0]:.2f}; {ponto[1]:.2f}) m: a grelha da planta "
                       "não resolve ou não tem nó de laje perto; fica o apoio sem ela (D-1372)", apoio or pavimento_id)
            return None
        return r[:3]

    def rigidez_da_laje(self, pilar, no, ocorrencia, origem, plano: bool = False) -> bool:
        """IP.2i (D-1377): base do pilar que nasce em laje na rigidez 3 × 3 (UZ, RX, RY) que a laje dá ao ponto, com os
        termos acoplados (`mola_laje.rigidez_no_ponto`), como a laje do Modelo VI do TQS, que está no pórtico inteira e
        não só pela diagonal. A rigidez vai como mola de coeficientes (k = E × coef, D-183) com o material do pilar no
        pórtico: coef = K / Ecs, e o pórtico multiplica pelo seu fator de módulo (D-261), como a laje dentro do pórtico
        do TQS. False com o critério `portico_mola_da_laje_acoplada` em 0 ou sem a matriz (fica a diagonal, D-1372)."""
        from estructo.analitico import mola_laje as ml
        from estructo.analitico.solver.snapshot import modulos
        if (self.p("portico_mola_da_laje") < 0.5 or self.p("portico_mola_da_laje_acoplada") < 0.5
                or ml.calculando()):
            return False
        if not hasattr(self, "_cache_molas"):
            self._cache_molas = {}
        r = ml.rigidez_no_ponto(self.projeto, self.ed, pilar.nasce_pavimento_id, ocorrencia, self.xyz(no)[:2],
                                cache=self._cache_molas, raio=ml_raio(pilar))
        if r is None:
            return False
        k, _no_g = r
        pav = next((pv for pv in self.ed.pavimentos if pv.id == pilar.nasce_pavimento_id), None)
        fck = fck_do_pilar(self.ed, pilar, pav) if pav is not None else getattr(pilar, "fck", None)
        if not fck:
            return False
        mat = self.material(fck)
        e = modulos(float(fck))[0]
        gls = ("UZ", "RX", "RY")
        coef = tuple((gls[i], gls[j], k[i][j] / e) for i in range(3) for j in range(i, 3))
        regra = ct.MolaLigacao("laje_IP2i", 0.0, 1.0, False, coeficientes=coef, material_id=mat)
        self.vinculos.append(ct.Vinculo(ct.id_curto("V", no), no, (plano, plano, False, False, False, plano), (), "kN/m e kN·m/rad", False,
                                        origem, mola_regra=regra))
        self.aviso("K2-NASCE-LAJE", f"{pilar.nome}: nasce em laje; base na rigidez acoplada da laje (Z {k[0][0]:.0f} kN/m, "
                   f"giros {k[1][1]:.0f} e {k[2][2]:.0f} kN·m/rad e os termos cruzados, da grelha da planta) e presa no "
                   "plano por faixas da laje (hipóteses D-1371, D-1372 e D-1377)", pilar.id)
        return True

    def secao_torcao_laminar(self, pilar, p, lance, secao, comprimento) -> str | None:
        """D-1553: seção do lance com o J da torção laminar do TQS (modelo isolado de faixas do lance, rodadas
        EST-NUCLEO-1/2/3, `pilares.torcao_laminar`) quando `pilar_parede = "Inércia à torção aproximada"`; None nos
        outros casos. As faixas saem das lâminas do Estructo (`pilares.laminas`, as mesmas do «LAMINAS» do LDF) divididas
        pelos critérios L103/L117. Uma faixa só: o TQS fica com o J da seção (None)."""
        faixas = self.faixas_parede(pilar, p, lance)
        if faixas is None:
            return None
        from estructo.pilares.torcao_laminar import j_laminar
        if len(faixas) < 2 or comprimento <= pg.TOL:
            return None
        divisor = self.p("portico_torcao_laminar_divisor")
        chave = (secao, ct.arred(comprimento), ct.arred(divisor),
                 tuple((ct.arred(f.x), ct.arred(f.y), ct.arred(f.w), ct.arred(f.t)) for f in faixas))
        cache = self.j_laminar_por_lance
        if chave not in cache:
            base = self.secoes[secao]
            j = float(j_laminar(faixas, comprimento, divisor))
            ident = ct.id_curto("S", "laminar", base.dimensoes, ct.arred(comprimento), divisor, chave[3])
            self.secoes.setdefault(ident, replace(base, id=ident, j=j, j_aproximado=True,
                                                              fonte="tqs_torcao_laminar"))
            cache[chave] = ident
        return cache[chave]

    def faixas_parede(self, pilar, p, lance) -> list | None:
        """D-1553: faixas do lance do pilar com «Inércia à torção aproximada» (as do «LAMINAS» do LDF, já divididas
        pelo L103/L117, ou as das lâminas do Estructo divididas pelos critérios); None sem a opção ou sem lâminas."""
        if getattr(pilar, "pilar_parede", "Não") != "Inércia à torção aproximada":
            return None
        from estructo.pilares.laminas import laminas_do_pilar
        from estructo.pilares.torcao_laminar import faixa_do_retangulo, faixas_das_laminas
        if lance.faixas_torcao:              # as do TQS («LAMINAS» do LDF, importação): já divididas pelo L103/L117
            return [faixa_do_retangulo(r) for r in lance.faixas_torcao]
        if lance.poligono or p.forma not in ("Retangular", "Em L", "Em U", "Em T"):
            self.aviso("D1553-SEM-FAIXAS", f"{pilar.nome}: pilar {p.forma} sem lâminas; torção aproximada fica com o "
                       "J da seção", pilar.id)
            return None
        try:
            return faixas_das_laminas(laminas_do_pilar(p, lance), self.p("portico_faixa_comprimento_max"),
                                      self.p("portico_faixa_larguras_max"))
        except ValueError as exc:
            self.aviso("D1553-SEM-FAIXAS", f"{pilar.nome}: {exc}; torção aproximada fica com o J da seção", pilar.id)
            return None

    def inercia_vertical_parede(self, pilar, p, lance, secao, fa, f) -> tuple | None:
        """D-2080: (fatores do ELU_vertical (fIy, fIz), (ty, oy, tz, oz)) do lance do pilar-parede com «Inércia à
        torção aproximada», pela regra das faixas do TQS (`pilares.inercia_faixas`): I = (fA·ty + f·oy)·Iy; None sem
        a opção, com o critério desligado, com uma faixa só ou com o feixe diferente da seção. D-2991: só no Modelo VI, onde
        a regra foi medida; no Modelo IV o .RSX do TQS dá a mesma rigidez nas verticais e nos ventos (OBRA-8)."""
        if self.p("portico_parede_inercia_faixas") < 0.5 or getattr(self.ed, "modelo_estrutural", "IV") != "VI":
            return None
        faixas = self.faixas_parede(pilar, p, lance)
        if not faixas or len(faixas) < 2:
            return None
        from estructo.pilares import inercia_faixas as inf
        s = self.secoes[secao]
        r = inf.fatores(faixas, s.iy, s.iz, s.iyz)
        if r is None:
            self.aviso("D2080-FAIXAS", f"{pilar.nome}: as faixas não reproduzem a seção do lance; a inércia nas "
                       "verticais fica a da seção", pilar.id)
            return None
        ty, oy, tz, oz = r
        fator = tuple(ct.arred(x) for x in (ty, f * oy, tz, f * oz))
        # D-2080b: seção com Iyz (parede em L, U ou poligonal assimétrica, P5/P8/P9 da OBRA-8): com fA ≠ f os fatores
        # de Iy e Iz diferem e o produto de inércia do feixe também muda; vai junto (tyz, f·oyz) para o núcleo montar
        # o tensor inteiro (I_vert,yz = (fA·tyz + f·oyz)·Iyz) e girar aos eixos principais dele. Sem isso a barra
        # bloqueava em S2-SECAO-IYZ (modificadores diferentes em y e z com Iyz)
        if abs(s.iyz) > 1e-9 * max(abs(s.iy), abs(s.iz)):
            pr = inf.fatores_produto(faixas, s.iy, s.iz, s.iyz)
            if pr is not None:
                fator = fator + (ct.arred(pr[0]), ct.arred(f * pr[1]))
        return (fa * fator[0] + fator[1], fa * fator[2] + fator[3]), fator

    def laminas(self, pilar, p, lance) -> list:
        """U.11d: lâminas do lance (`pilares.laminas`) com `pilar_parede = "Discretizado"`; [] nos outros casos. Pilar
        circular ou poligonal discretizado: aviso e barra única (as lâminas só existem para retângulo, L e U)."""
        if getattr(pilar, "pilar_parede", "Não") != "Discretizado":
            return []
        from estructo.pilares.laminas import laminas_do_pilar
        if lance.poligono or p.forma not in ("Retangular", "Em L", "Em U", "Em T"):
            self.aviso("U11D-SEM-LAMINAS", f"{pilar.nome}: pilar {p.forma} sem lâminas; discretizado como barra única",
                       pilar.id)
            return []
        try:
            return laminas_do_pilar(p, lance)
        except ValueError as exc:
            self.erro("U11D-LAMINAS", f"{pilar.nome}: {exc}", pilar.id)
            return []

    def nasce_em_laje_no_solo(self, pilar, ponto) -> bool:
        """SE.4: a laje em que o pilar nasce está sobre base elástica (radier)?"""
        pav = next((pv for pv in self.ed.pavimentos if pv.id == pilar.nasce_pavimento_id), None)
        return any(kv_nspt.no_solo(laje) and pg.ponto_no_poligono(ponto, [tuple(q[:2]) for q in laje.contorno]) != pg.FORA
                   for laje in (pav.lajes if pav is not None else ()))

    def vinculo_da_base(self, pilar, no, ocorrencia) -> None:
        origem = (ct.OrigemAnalitica(pilar.id, pilar.revisao, "apoio", None, ocorrencia, 1, "base_pilar"),)
        if pilar.nasce_em == "Viga":
            return                        # o nó da base é da viga de transição (D-20); conferido depois das vigas
        if pilar.nasce_em == "Laje":
            # IP.2 (D-1371, hipótese): no TQS o pórtico avisa «Pilar nasce no piso N mas não aparece apoiando em viga
            # ==>> criada restrição de apoio» (PORFOR.LST da obra OBRA-10, V22). No Modelo IV do Estructo a laje não está no
            # pórtico: a base fica apoiada na vertical (a laje recebe a normal na grelha, `pilares_nascendo`), presa no
            # plano do piso por faixas da laje (`faixas_de_laje`, D-1050) e com os giros livres (a laje não engasta o
            # pilar no Modelo IV; a favor da segurança no topo do lance e nas vigas de cima). Sem o apoio, o piso que só
            # se apoia nesses pilares fica solto (OBRA-10: ático com 82 m no PP e γz 4,3).
            # IP.2c (D-1372): com o critério `portico_mola_da_laje`, a base fica nas molas que a laje dá ao ponto (UZ, RX
            # e RY tirados da grelha da planta, `mola_laje`), como a laje do Modelo VI do TQS; sem elas, o apoio vertical
            # SE.4 (D-2812): na laje sobre base elástica o solo prende a base no plano (com o giro vertical), como a fundação dos outros pilares
            plano = self.nasce_em_laje_no_solo(pilar, self.xyz(no)[:2])
            acoplada = self.rigidez_da_laje(pilar, no, ocorrencia, origem, plano)
            if acoplada:
                return
            molas = self.molas_da_laje(pilar.nasce_pavimento_id, ocorrencia, self.xyz(no)[:2],
                                       raio=ml_raio(pilar))       # IP.2h (D-1376): mesa rígida na seção
            if molas is not None:
                kz, krx, kry = molas
                self.vinculos.append(ct.Vinculo(ct.id_curto("V", no), no, (plano, plano, False, False, False, plano),
                                                (("RX", krx), ("RY", kry), ("UZ", kz)), "kN/m e kN·m/rad", False,
                                                origem))
                self.aviso("K2-NASCE-LAJE", f"{pilar.nome}: nasce em laje; base nas molas da laje (Z {kz:.0f} kN/m, giros "
                           f"{krx:.0f} e {kry:.0f} kN·m/rad, da grelha da planta) e presa no plano por faixas da laje "
                           "(hipóteses D-1371 e D-1372)", pilar.id)
                return
            restricoes = (plano, plano, True, False, False, plano)
            self.vinculos.append(ct.Vinculo(ct.id_curto("V", no), no, restricoes, (), "kN/m", False, origem))
            self.aviso("K2-NASCE-LAJE", f"{pilar.nome}: nasce em laje; base apoiada na vertical (a laje recebe a normal "
                       "na grelha), presa no plano por faixas da laje e com os giros livres (hipótese D-1371)", pilar.id)
            return
        # D-185 (CT-D1, rodada D1-2): o vínculo da aba Grelha/Pavimento (`Pilar.vinculo`) não chega ao pórtico do TQS
        # (V26, CT-D1); a base vem dos critérios do pórtico (.POR: EERRRE, UX, UY e RZ em mola, o resto preso, 0 = preso)
        if pilar.vinculo != "Conforme critérios" and not getattr(pilar, "apoio_na_planta", False):
            self.aviso("K2-VINCULO-GRELHA", f"{pilar.nome}: o vínculo \"{pilar.vinculo}\" vale na grelha; a base do "
                       "pórtico segue os critérios do pórtico (D-185)", pilar.id)
        # D-185: por pilar (aba Pórtico do TQS: "Articular o pilar: Base", "Coeficientes de mola"); vazio = P18
        mh = pilar.mola_base_horizontal if pilar.mola_base_horizontal is not None else self.p("portico_mola_base_horizontal")
        mz = pilar.mola_base_torcao if pilar.mola_base_torcao is not None else self.p("portico_mola_base_torcao")
        # S.11h: mola de giro em X e Y (TQS, .POR: RX e RY em mola, «E» nas RESTRICOES); articulada = giros livres
        mr = 0.0 if pilar.base_articulada_portico else (
            pilar.mola_base_rotacao if pilar.mola_base_rotacao is not None else self.p("portico_mola_base_rotacao"))
        giro = not pilar.base_articulada_portico and mr == 0.0
        # IP.1 (D-1370): translação em Z em mola (fundação fictícia do TQS, «EEEEEE» no .POR); None = restrito
        mv = getattr(pilar, "mola_base_vertical", None) or 0.0
        restricoes = (mh == 0.0, mh == 0.0, mv == 0.0, giro, giro, mz == 0.0)   # TQS: mola 0 = restrito
        molas = tuple((g, k) for g, k in (("RX", mr), ("RY", mr), ("RZ", mz), ("UX", mh), ("UY", mh), ("UZ", mv))
                      if k != 0.0)
        unidade, conferir = "kN/m e kN·m/rad (50 000 tf/m × 10, D-18)", False
        ident = ct.id_curto("V", no)
        self.vinculos.append(ct.Vinculo(ident, no, restricoes, tuple(sorted(molas)), unidade, conferir, origem))

    # --- vigas -------------------------------------------------------------------------------------------------
    def vigas(self) -> None:
        # VI.10b5 (C9): as plantas na ordem do edifício, não pelo id (que muda a cada importação): o nó comum a vigas
        # de duas plantas na mesma cota fica com a planta que chega primeiro, e ela não pode depender do id
        for pav in self.ed.pavimentos:
            fck = self.ed.fck_do_pavimento(pav)
            for inst in self.ed.instancias_de(pav.id):
                vigas = [(v, pt.ler(v, pav.id, inst.indice)) for v in sorted(pav.vigas, key=ordem_estavel)]
                niveis = sorted({n for _v, r in vigas for n in [getattr(r, "nivel_auxiliar", 0)]
                                 if isinstance(n, int) and not isinstance(n, bool) and n > 0} | {0})
                for n in niveis:                    # K.9a2: cada nível auxiliar à parte, na cota dele (D-112)
                    self.vigas_do_nivel(pav, inst, [(v, r) for v, r in vigas if _nivel(r) == n], self.material(fck), n)

    def material_da_viga(self, r, mat) -> str:
        """PRE.6d (D-2920): a viga pré-moldada leva o concreto da peça."""
        if r.perfil:
            return self.material_do_aco()
        fck = fck_final_da_peca(self.ed, r, "Viga")
        return mat if fck is None else self.material(fck)

    def vigas_do_nivel(self, pav, inst, vigas, mat, nivel: int = 0) -> None:
        from estructo.modelo import desnivel_do_nivel
        self._nivel, self._pav_id, self._ocorrencia = nivel, pav.id, inst.indice
        self._cota = inst.cota - desnivel_do_nivel(pav, nivel)
        pilares = (self.pilares_no_auxiliar.get((pav.id, inst.indice, nivel), []) if nivel
                   else self.pilares_no_nivel.get((pav.id, inst.indice), []))
        eixos = {}
        for v, r in vigas:
            if len(r.pontos) < 2 or pg.comprimento(r.pontos) <= pg.TOL:
                self.aviso("K2-SEM-ORIGEM", f"{v.nome}: viga sem eixo, fora do pórtico", v.id)
                continue
            eixos[v.id] = _eixo_analitico(r.pontos, r.b, r.alinhamento, r.excentricidade)
        self._nivel_lajes = self.lajes_do_nivel(pav, inst)
        self._lajes_da_rampa = self.lajes_da_rampa([(r, eixos[v.id]) for v, r in vigas if v.id in eixos])
        self._nivel_faixas = [(v.id, r, eixos[v.id]) for v, r in vigas if v.id in eixos]
        estacoes = {v.id: self.estacoes_nos_pilares(eixos[v.id], r, pilares) for v, r in vigas if v.id in eixos}
        if nivel == 0:
            for v, r in vigas:
                if v.id in eixos:
                    estacoes[v.id] += self.estacoes_nas_fundacoes(eixos[v.id], r, pav, pilares, estacoes[v.id])
            self.blocos_nas_estacoes(pav, eixos, estacoes)
        if nivel == 0:
            # D-1521 (FOR0001.POR do TQS: os nós das vigas ficam na cota da planta, com ou sem DFS): a viga que chega a
            # um pilar com o topo mantido na planta (D-1520) vai ao pórtico sem o DFS, com os nós no meio da alma como
            # uma viga da planta; com o DFS, ligava ao topo por um braço rígido de até DFS + h/2 (OBRA-13 Ático,
            # vigas 14/20 DFS 150: 1,60 m). A seção T, os muros e o desenho continuam com o DFS
            for v, _r in vigas:
                if any(e.tipo == "pilar" and (e.pilar_id, pav.id, inst.indice) in self._topo_na_planta for e in estacoes.get(v.id, ())):
                    self._vigas_sem_dfs.add((v.id, pav.id, inst.indice))
        if nivel == 0:
            for v, r in vigas:
                if v.id in eixos:
                    estacoes[v.id] += self.estacoes_nos_muros(eixos[v.id], r, pav, inst)
        self.encontros(vigas, eixos, estacoes, pilares)
        for v, r in vigas:
            if v.id in eixos:
                self.barras_da_viga(pav, inst, v, r, eixos[v.id], estacoes[v.id], self.material_da_viga(r, mat))

    def estacoes_nos_pilares(self, eixo, viga, pilares) -> list[_Estacao]:
        saida: list[_Estacao] = []
        total = pg.comprimento(eixo)
        acum = _acumulados(eixo)

        def cruza(poli):
            dentro = [acum[i] for i, q in enumerate(eixo) if pg.ponto_no_poligono(q, poli) != pg.FORA]
            # D-3378: a viga reta que cruza mais de uma parede do U liga no meio de cada travessia, com ou sem vértice nela
            paredes = _travessias(eixo, acum, poli)
            if len(paredes) > 1:
                dentro += [(s0 + s1) / 2 for s0, s1 in paredes if not any(s0 - pg.TOL <= s <= s1 + pg.TOL for s in dentro)]
            if not dentro:
                c = pg.centroide(poli)
                for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
                    if any(pg.segmentos_se_tocam(a, b, e0, e1) for e0, e1 in zip(poli, poli[1:] + poli[:1])):
                        t = _projecao(c, a, b)
                        dentro.append(acum[i] + t * math.dist(a, b))
                        break
            return dentro

        # D-2015 (VI.10d8j, FOR0001.POR do TQS V26 da OBRA-4): trechos do eixo dentro da seção de um pilar que a viga
        # cruza (o bloco P8924, 170/70, na V31): ali a viga é o trecho rígido do pilar cruzado, e o pilar ao lado cujo
        # centro cai na largura (P924, D-1523) não liga a ela (barras 91/92: a V31 vai de face a face do bloco)
        cruzados = []
        if self.p("portico_largura_fora_de_pilar_cruzado") >= 0.5:
            cruzados = [(_p.id, poli) for _p, _n, poli in pilares if cruza(poli)]

        dentro_nao_encosta = self.p("portico_ponta_dentro_nao_encosta") >= 0.5

        def dentro_de_outro(q, pilar_id):
            return dentro_nao_encosta and any(
                _p.id != pilar_id and pg.ponto_no_poligono(q, poli) != pg.FORA for _p, _n, poli in pilares)

        def em_pilar_cruzado(s, pilar_id):
            q = _ponto_em(eixo, s)
            return next((p for p, poli in cruzados if p != pilar_id and pg.ponto_no_poligono(q, poli) != pg.FORA), None)

        for pilar, no, poli in pilares:
            fora = False
            dentro = cruza(poli)
            if not dentro:
                # D-1523 (VI.5, OBRA-9, FOR0001.POR do TQS V22): o P205 nasce na V211 (30/40) com o centro 8 cm fora do
                # eixo dela; o eixo passa 1 cm fora da seção 14/30 e o pilar ficava solto, preso só por faixas da laje
                # (D-1050). No TQS o nó do pilar (443) liga ao nó do eixo da viga (444) pela barra rígida 483. Aqui: a
                # viga cuja largura cobre o centro da seção do pilar ganha a estação dele na projeção do centro, ligada
                # ao nó do pilar pelo offset rígido da ligação (o mesmo do pilar excêntrico à viga; elo rígido como em
                # McGuire, Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., 13.4)
                c = pg.centroide(poli)
                perto = None
                for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
                    if math.dist(a, b) <= pg.TOL:
                        continue
                    d = pg.distancia_ponto_segmento(c, a, b)
                    if d <= viga.b / 2 + 1e-3 and (perto is None or d < perto[0]):
                        perto = (d, acum[i] + _projecao(c, a, b) * math.dist(a, b))
                # D-4231 (OBRA-15, FOR0001.POR e FOR0007MSE.GRE do TQS V25, V903 no P28): com o centro além da ponta e o eixo
                # prolongado entrando no pilar declarado, a viga entra nele (D-3132, mais abaixo); não passa ao lado
                if perto is not None and any(abs(perto[1] - s) <= pg.TOL and entrada_no_pilar_declarado(viga, eixo, s, pilar.id, poli)
                                             for s in (0.0, total)):
                    perto = None
                if perto is not None and em_pilar_cruzado(perto[1], pilar.id):
                    self.aviso("K2-PILAR-NA-LARGURA", f"{viga.nome}: o centro do {pilar.nome} cai na largura da viga, "
                               "mas no trecho dela dentro de outro pilar; sem ligação (como o TQS, D-2015)", pilar.id)
                    continue
                if perto is not None:
                    dentro.append(perto[1])
                    fora = True
                    self.aviso("K2-PILAR-NA-LARGURA", f"{viga.nome}: o eixo passa a {perto[0] * 100:.0f} cm do centro do "
                               f"{pilar.nome}, fora da seção mas dentro da largura da viga; ligados por trecho rígido "
                               "(como o TQS, D-1523)", pilar.id)
                else:
                    # D-1525 (VI.5, OBRA-9, FOR0001.POR do TQS V26 em Modelo IV): a V207 (19/50) passa com o eixo a 2 cm
                    # da seção circular do P26 (Ø 40, centro a 22 cm do eixo) e a largura dela cobre 7 cm do pilar; o
                    # TQS apoia a viga no pilar (nó 216 do P26 é nó da V207, EIXO «23P26» no LDF). Aqui ela passava
                    # solta e o canto com a V209 descia 76 a 80 mm. A viga cuja largura entra pelo menos
                    # `_SOBREPOSICAO_MINIMA` na seção do pilar ganha a estação na projeção do centro, ligada pelo
                    # mesmo trecho rígido da D-1523
                    no_lado = preso_no_lado(poli, viga, self._perfil_que_nasce(pilar, no))                       # D-4165
                    if no_lado:
                        perto = (0.0, _abscissa(eixo, c))
                    for i, (a, b) in enumerate(zip(eixo, eixo[1:]) if not no_lado else ()):
                        if math.dist(a, b) <= pg.TOL:
                            continue
                        dx, dy = b[0] - a[0], b[1] - a[1]
                        t = ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / (dx * dx + dy * dy)
                        if not -1e-9 <= t <= 1.0 + 1e-9:     # projeção do centro fora do trecho: é a ponta encostada
                            continue
                        t = min(max(t, 0.0), 1.0)
                        d = min(pg.distancia_ponto_segmento(q, a, b) for q in poli)
                        if d <= viga.b / 2 - _SOBREPOSICAO_MINIMA and (perto is None or d < perto[0]):
                            perto = (d, acum[i] + t * math.dist(a, b))
                    if perto is not None and em_pilar_cruzado(perto[1], pilar.id):
                        self.aviso("K2-PILAR-NA-LARGURA", f"{viga.nome}: a largura da viga entra no {pilar.nome}, mas "
                                   "no trecho dela dentro de outro pilar; sem ligação (como o TQS, D-2015)", pilar.id)
                        continue
                    if perto is not None:
                        dentro.append(perto[1])
                        fora = True
                        cobre = viga.b / 2 - perto[0]
                        quanto = (f"cobre {cobre * 100:.0f} cm da seção" if cobre >= 0.005
                                  else "encosta na face")                                    # D-1845
                        self.aviso("K2-PILAR-NA-LARGURA", f"{pilar.nome}: nasce preso no lado da {viga.nome}, ligado a ela por trecho "
                                   "rígido (D-4165)" if no_lado else
                                   f"{viga.nome}: a largura da viga {quanto} do {pilar.nome} "
                                   "(eixo fora dela); apoiada nele por trecho rígido (como o TQS, D-1525/D-1845)",
                                   pilar.id)
            # D-1556 (OBRA-9, FOR0001.POR do TQS V26, barras 301/303): a ponta encostada vem depois da D-1523/D-1525. A V211
            # começa no canto com a V207, a 12 cm da face do P26, e passa por ele com o eixo 2,8 cm fora: o TQS liga na
            # projeção do centro e deixa o canto como nó próprio; a ponta encostada ligava pelo canto (braço de 32 cm)
            if not dentro:                # ponta encostada na face (pedido de 10/11/2026 09h17)
                for s, q in ((0.0, eixo[0]), (total, eixo[-1])):
                    if _distancia_poligono(q, poli) <= viga.b / 2 + 1e-3:
                        # D-2016 (VI.10d8k, FOR0001.POR do TQS V26 da OBRA-4, barras 1399/1400): a V253 termina dentro
                        # do P964 (19/30), a 3 cm da face do P962; o TQS liga a ponta só ao P964 (P1 da barra 1400) e
                        # o P962 fica com a V254. Ponta dentro da seção de outro pilar não encosta neste
                        if dentro_de_outro(q, pilar.id):
                            self.aviso("K2-PONTA-DENTRO", f"{viga.nome}: ponta dentro de outro pilar, a "
                                       f"{_distancia_poligono(q, poli) * 100:.0f} cm do {pilar.nome}; sem ligação a "
                                       "ele (como o TQS, D-2016)", pilar.id)
                            continue
                        entra = entrada_no_pilar_declarado(viga, eixo, s, pilar.id, poli)
                        if entra is not None:            # D-3132: apoio no meio do corte do eixo prolongado
                            meio = s + (entra[1] if s > 0.0 else -entra[1])
                            saida.append(_Estacao(min(s, meio), max(s, meio), "pilar", no, pilar.id, pilar.nome, poli, centro=meio))
                            continue
                        dentro.append(s)
            if not dentro and any(e.pilar_id == pilar.id for e in saida):        # D-3132
                continue
            if not dentro and pilar.id in (getattr(viga, "apoios", None) or ()):
                # D-1857 (OBRA-8 LAZER, V110 × P948, FOR0001.POR barra 603 → nó 450): apoio no pilar declarado (LDF
                # «P<n>» ou escolha do usuário) com o eixo fora da seção e longe dela: liga na projeção do centro pelo
                # trecho rígido da D-1523, como o TQS
                c = pg.centroide(poli)
                perto = None
                for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
                    if math.dist(a, b) <= pg.TOL:
                        continue
                    d = pg.distancia_ponto_segmento(c, a, b)
                    if perto is None or d < perto[0]:
                        perto = (d, acum[i] + _projecao(c, a, b) * math.dist(a, b))
                if perto is not None:
                    dentro.append(perto[1])
                    fora = True
                    self.aviso("K2-PILAR-NA-LARGURA", f"{viga.nome}: apoio declarado no {pilar.nome} com o eixo a "
                               f"{perto[0] * 100:.0f} cm do centro dele, fora da seção; ligados por trecho rígido "
                               "(como o TQS, D-1857)", pilar.id)
            if dentro:
                trechos = _trechos_dentro(eixo, sorted(dentro), poli)
                centro = _centro_na_travessia(eixo, acum, poli, self.p("portico_apoio_ponta_no_centro") >= 0.5) \
                    if len(trechos) == 1 and not fora else None
                for s0, s1 in trechos:
                    saida.append(_Estacao(s0, s1, "pilar", no, pilar.id, pilar.nome, poli, eixo_fora=fora,
                                          centro=centro))
        return saida

    def _perfil_que_nasce(self, pilar, no) -> str:
        """O perfil do pilar que nasce em viga no nó `no`; vazio no de concreto e no que só passa por ele."""
        return pilar.lances[0].perfil if pilar.nasce_em == "Viga" and self.base_pilar.get(pilar.id) == no else ""

    def estacoes_nas_fundacoes(self, eixo, viga, pav, pilares, ja) -> list[_Estacao]:
        """VI.10b3g (D-1853, OBRA-8 00-TOPO-FUND, FOR0001.POR do TQS, barra 66): o baldrame V23 começa na borda do bloco B3
        («40P8003» no LDF), 2,3 m longe do P3 que nasce nele; o TQS liga a ponta da viga ao nó da base do P3 por trecho
        rígido (offset 1,80; 1,05). Aqui a ponta ficava solta e a torre da escada, sobre o baldrame, pendurada.
        A ponta da viga que cai no contorno de um bloco ou sapata da planta (até meia largura da viga) sem estação num
        pilar dele ganha a estação do pilar do elemento mais perto, ligada ao nó da base por trecho rígido, sem P1
        (elo rígido como em McGuire, Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., 13.4)."""
        from estructo.modelo import blocos as mb, sapatas as ms, tubuloes as mt
        if not pilares:
            return []
        com_estacao = {e.pilar_id for e in ja if e.tipo == "pilar"}
        por_id = {}
        for pilar, no, poli in pilares:
            por_id.setdefault(pilar.id, (pilar, no, poli))
        saida: list[_Estacao] = []
        total = pg.comprimento(eixo)
        usados: set[tuple[str, float]] = set()
        for elementos, contorno in ((getattr(pav, "blocos", ()), mb.contorno_na_planta),
                                    (getattr(pav, "sapatas", ()), ms.contorno_na_planta),
                                    (getattr(pav, "tubuloes", ()), mt.contorno_na_planta)):
            for f in elementos:
                ids = [i for i in (f.pilares if isinstance(f.pilares, list) else []) if i in por_id]
                if not ids or any(i in com_estacao for i in ids):
                    continue
                poli_f = contorno(f)
                if len(poli_f) < 3:
                    continue
                for s, q in ((0.0, eixo[0]), (total, eixo[-1])):
                    if pg.ponto_no_poligono(q, poli_f) == pg.FORA and _distancia_poligono(q, poli_f) > viga.b / 2 + 1e-3:
                        continue
                    pilar, no, poli = min((por_id[i] for i in ids), key=lambda t: math.dist(q, pg.centroide(t[2])))
                    if (pilar.id, s) in usados:
                        continue
                    usados.add((pilar.id, s))
                    saida.append(_Estacao(s, s, "pilar", no, pilar.id, pilar.nome, poli, eixo_fora=True))
                    self.aviso("K2-PILAR-NA-LARGURA", f"{viga.nome}: ponta sobre a fundação do {pilar.nome}, longe da "
                               f"seção dele ({math.dist(q, pg.centroide(poli)):.2f} m); ligada à base por trecho rígido "
                               "(como o TQS, D-1853)", pilar.id)
        return saida

    def blocos_nas_estacoes(self, pav, eixos, estacoes) -> None:
        """D-3121 (OBRA-8, 00-TOPO-FUND, FOR0001.POR do TQS V26, 64 barras; `tools/bench/offsets_na_fundacao_tqs.py`): na planta
        da fundação o apoio da viga é o bloco, não a seção do pilar que nasce nele: o trecho deformável começa no contorno do
        bloco menos 0,3·h (NBR 6118:2023, 14.6.2.1), e a ponta liga ao nó da base sem o trecho flexível P1. Critério
        `portico_trecho_rigido_no_bloco`. O tubulão segue na seção do pilar até medir no TQS.

        D-4237 (OBRA-15, 02-FUND2, FOR*MSE.GRE e GREFOR.LST do TQS V25): na sapata também. O TQS lança a sapata como um pilar
        com as medidas do topo dela (a base inteira na sapata reta, a plataforma na chanfrada) e o pé-direito da planta: a viga
        deforma a partir do contorno desse topo menos 0,3·h, com a P1 dessas medidas. Na planta mais baixa o pé-direito é
        zero e não há P1, como nos blocos (e no FOR0001.POR da EST-OP-FUNDACOES)."""
        from estructo.modelo import blocos as mb
        from estructo.modelo import sapatas as ms
        if self.p("portico_trecho_rigido_no_bloco") < 0.5:
            return
        contornos = {i: tuple(mb.contorno_na_planta(f)) for f in getattr(pav, "blocos", ()) or ()
                     for i in (f.pilares if isinstance(f.pilares, list) else [])}
        lance = float(pav.pe_direito) if any(i.cota < self._cota - pg.TOL for i in self.ed.instancias()) else 0.0
        # (a sapata rebaixada conta na planta intermediária, como o TQS: S8 e S46, 1,50 m abaixo das vigas; na mais baixa, onde não há
        # medida, a viga acima da sapata segue na seção do pilar)
        topos = {i: tuple(ms.topo_na_planta(self.ed, pav.id, f)) for f in getattr(pav, "sapatas", ()) or ()
                 if lance > pg.TOL or f.desnivel_topo <= pg.TOL for i in (f.pilares if isinstance(f.pilares, list) else [])}
        for vid, ests in estacoes.items():
            for e in ests:
                poli = (contornos.get(e.pilar_id) or topos.get(e.pilar_id)) if e.tipo == "pilar" else None
                if poli and len(poli) >= 3 and pg.ponto_no_poligono(_ponto_em(eixos[vid], (e.s0 + e.s1) / 2), list(poli)) != pg.FORA:
                    e.fundacao = poli
                    e.na_sapata = e.pilar_id not in contornos
                    e.fundacao_lance = lance if e.na_sapata else 0.0

    def trecho_dentro_dos_blocos(self, ea, eb, eixo, sa, sb, h) -> bool:
        """D-3121: o trecho entre os apoios cabe inteiro nos blocos (dois pilares no mesmo bloco, V17 da OBRA-8; blocos quase
        encostados)? Com o contorno do bloco ele não teria parte deformável; vale a seção dos pilares, como antes."""
        if not (ea.fundacao or eb.fundacao):
            return False
        recuo = self.p("portico_trecho_rigido_fracao_h") * h
        a = _saida_do_poligono(eixo, ea.fundacao, sa, +1) - recuo if ea.fundacao else sa
        b = _saida_do_poligono(eixo, eb.fundacao, sb, -1) + recuo if eb.fundacao else sb
        return (bool(ea.fundacao) and ea.fundacao == eb.fundacao) or b - a <= pg.TOL

    def estacoes_nos_muros(self, eixo, viga, pav, inst) -> list[_Estacao]:
        """S.7d (D-193): viga apoiada no topo do muro integrado da mesma ocorrência. O topo do fuste fica na altura da
        viga (do fundo dela, com folga de 1 mm, ao topo) e o nó do topo do muro a até (b + t_topo)/2 +
        `grelha_folga_laje_viga` do eixo: a viga ganha nó na projeção dele, ligado ao nó do muro por elo rígido
        (apoio contínuo, discretizado no passo da malha do muro)."""
        saida: list[_Estacao] = []
        topo_v = self._cota - float(viga.dfs)
        fundo_v = topo_v - float(viga.h)
        folga = float(self.p("grelha_folga_laje_viga"))
        acum = _acumulados(eixo)
        todos = [(pm, im, m, topo, False) for pm, im, m, topo in self._topos_muro] + \
            [(pm, im, m, topo, True) for pm, im, m, topo in self._topos_isolados]
        for pav_m, inst_m, m, topo, isolado in todos:
            if pav_m.id != pav.id or inst_m.indice != inst.indice:
                continue
            alcance = (float(viga.b) + float(m.espessura_topo)) / 2.0 + folga
            for no in topo:
                x, y, z = no if isolado else self.xyz(no)
                if not fundo_v - 1e-3 <= z <= topo_v + 1e-3:
                    continue
                melhor = None
                for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
                    if math.dist(a, b) <= pg.TOL:
                        continue
                    d = pg.distancia_ponto_segmento((x, y), a, b)
                    if d <= alcance + pg.TOL and (melhor is None or d < melhor[0]):
                        melhor = (d, acum[i] + _projecao((x, y), a, b) * math.dist(a, b))
                if melhor is not None:
                    est = _Estacao(melhor[1], melhor[1], "muro")
                    if isolado:
                        est.muro_apoio.append((m, inst.indice))
                    else:
                        est.muro_nos.append((no, m, inst.indice))
                    saida.append(est)
        return saida

    def encontros(self, vigas, eixos, estacoes, pilares) -> None:
        dados = {v.id: (v, r) for v, r in vigas if v.id in eixos}
        ids = sorted(dados)
        pendentes = []
        self._cruzamentos_soltos = {}
        pav = next(p for p in self.ed.pavimentos if p.id == self._pav_id)
        ultima = self._ocorrencia == self.ed.instancias_de(pav.id)[-1].indice
        apoiam = [poli for p, n, poli in pilares
                  if apoia_a_planta(self.ed, pav, p, self.base_pilar.get(p.id) == n, ultima and p.morre_pavimento_id == pav.id)]
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                va, ra = dados[a]
                vb, rb = dados[b]
                desenhado = self.p("vigas_canto_desenhado_liga") >= 0.5        # 0: edifício lido do TQS (D-3919)
                achados = _encontros_de_vigas(ra, rb, desenhado)
                if achados and self.p("portico_vigas_sem_contato_soltas") >= 0.5:
                    ligados = _encontros_ligados(achados, ra, rb, desenhado, self.p("portico_vigas_sem_contato_folga"),
                                                 [poli for _p, _n, poli in pilares], apoiam)
                    self._cruzamentos_soltos.setdefault(b, []).extend(e[0] for e in achados if e not in ligados)
                    if not ligados:
                        if desenhado and (vb.id in va.apoios or va.id in vb.apoios):
                            self.aviso("K2-APOIO-SEM-CONTATO", f"{va.nome} × {vb.nome}: apoio declarado, mas há distância livre entre as "
                                       "alturas das duas; como no TQS, não se ligam (D-3917)", va.id)
                        continue
                    achados = ligados
                if not achados:
                    for v, outra in ((va, vb), (vb, va)):
                        if outra.id in v.apoios:
                            self.erro("K2-APOIO-SEM-ENCONTRO", f"{v.nome}: apoio declarado na {outra.nome}, mas os "
                                      "eixos não se encontram (nem a até meia largura da viga de apoio)", v.id)
                    continue
                for ponto, forma, ponta_de in achados:
                    dentro = [(p, n) for p, n, poli in pilares if pg.ponto_no_poligono(ponto, poli) != pg.FORA]
                    if dentro:
                        # encontro dentro do pilar: as duas ligam no nó dele
                        self.apoio_sob_pilar_nascendo(va, vb, ra, rb, eixos, estacoes, ponto, forma, ponta_de, dentro)
                        continue
                    lig = self.encontro_na_ligacao_fora(ponto, ((va, eixos[a], estacoes[a]),
                                                                 (vb, eixos[b], estacoes[b])))
                    if lig:
                        for vid in (a, b):        # o vértice do cruzamento também some (D-1529)
                            s = _abscissa(eixos[vid], ponto)
                            estacoes[vid].append(_Estacao(s, s, "ligacao"))
                        # D-2042 (OBRA-9, FOR0001.POR do TQS V22, barras 520/521 com offset 0,080; −0,130 no nó 291 do
                        # P12): a viga de eixo fora liga ao pilar no ponto do cruzamento, não na projeção do centro
                        # D-4086: só no cruzamento dos dois eixos; a ponta da outra que para ao lado do eixo não leva a estação consigo
                        e, vid = lig
                        outro = eixos[b if vid == a else a]
                        if self.p("portico_eixo_fora_no_cruzamento") >= 0.5 and \
                                min(pg.distancia_ponto_segmento(ponto, p0, p1) for p0, p1 in zip(outro, outro[1:])) <= JUNTAR_ESTACOES:
                            # D-4238: com dois cruzamentos, vale o que tira a viga da projeção do centro, em qualquer ordem
                            s = _abscissa(eixos[vid], ponto)
                            e.projecao = e.s0 if e.projecao is None else e.projecao
                            folga = abs(s - e.projecao) - abs(e.s0 - e.projecao)      # empate: o primeiro ao longo da viga
                            if folga > 1e-6 or (abs(folga) <= 1e-6 and s < e.s0):
                                e.s0 = e.s1 = s
                        continue
                    for (v, r, outra) in ((va, ra, vb), (vb, rb, va)):
                        s = _abscissa(eixos[v.id], ponto)
                        ponta = s <= 1e-3 or s >= pg.comprimento(eixos[v.id]) - 1e-3
                        if outra.id in v.apoios:
                            apoiada = True
                        elif v.id in outra.apoios:
                            apoiada = False
                        else:             # sem escolha: a ponta sobre o meio da outra apoia (T), D-30; X: D-991
                            apoiada = (forma == "T" and ponta_de == v.id) or (
                                forma == "X" and recebe_no_x(r, dados[outra.id][1]) == outra.id)
                        engastada = (r.engaste_inicio if s <= 1e-3 else r.engaste_fim) if ponta else True
                        pendentes.append((v, outra, s, ponto, apoiada, apoiada and ponta and not engastada))
        # VI.10b (D-1220, obra real com «Viga sem apoios» no TQS): a viga que não tem pilar, muro, apoio declarado nem se
        # apoia em outra viga não segura giro nenhum; a rótula da ponta que se apoia nela deixava o conjunto girar como
        # corpo rígido em torno do eixo dela (mecanismo, matriz singular, edifício inteiro sem pórtico). O TQS só avisa
        # (***001 AVISO: Viga sem apoios) e processa. Aqui a ponta que se apoia nessa viga fica contínua (o giro passa
        # pelo encontro, o único caminho que o conjunto tem) e a viga ganha o aviso K2-VIGA-SEM-APOIO.
        sustentada = {vid for vid, ests in estacoes.items() if any(e.tipo in ("pilar", "muro") for e in ests)}
        sustentada |= {v.id for v, _r in vigas if v.id in eixos and getattr(v, "apoios", None)}
        sustentada |= {v.id for v, _o, _s, _p, apoiada, _rot in pendentes if apoiada}
        # VI.10b (D-1221, obra real OBRA-2): a viga cujo único apoio é uma ponta sobre outra viga é um balanço que nasce
        # nessa viga; com a rótula o balanço gira livre em torno dela (mecanismo). A ponta fica contínua (engastada na
        # torção da viga que a recebe), como o balanço que nasce em viga, com o aviso K2-BALANCO-EM-VIGA.
        apoios_da = {vid: sum(1 for e in ests if e.tipo in ("pilar", "muro")) for vid, ests in estacoes.items()}
        for v, _o, _s, _p, apoiada, _rot in pendentes:
            if apoiada:
                apoios_da[v.id] = apoios_da.get(v.id, 0) + 1
        avisadas = set()
        div_padrao = self.p("portico_divisor_torcao_vigas")
        for v, outra, s, ponto, apoiada, rot in pendentes:
            # D-1930 (VI.10b3i, OBRA-2): a rótula da ponta apoiada em viga faz o papel da torção desprezível da viga que
            # recebe (o TQS não põe rótula: liga a ponta e divide a inércia à torção por 100). Quando a viga que recebe
            # tem divisor próprio menor que o dos critérios («TOR» do TQS; VPROT101 com 0,01, J × 100 no FOR0001.POR),
            # o projetista quis a torção dela: a ponta fica contínua. Com a rótula, a V124 deixava de ser engastada na
            # VPROT101 (M− 128 kN·m no TQS) e descarregava na V138, que saía com o dobro do Mk+ do TQS (93 × 48 kN·m)
            if rot and outra.divisor_torcao and outra.divisor_torcao < div_padrao:
                rot = False
            # D-2352 (VI.11z20, obra-padrão Tipo V10 sobre a V5: Mk na ponta −0,61 kN·m no VGESFS do TQS V26, 0 com a
            # rótula): no pórtico o TQS também liga a ponta (torção da que recebe com J/divisor), como na grelha (D-2302)
            if rot and self.p("portico_viga_apoiada_continua") >= 0.5:
                rot = False
            if rot and apoios_da.get(v.id, 0) == 1:
                rot = False
                self.aviso("K2-BALANCO-EM-VIGA", f"{v.nome}: o único apoio é a {outra.nome}; a ponta fica contínua "
                           "(balanço que nasce na viga), sem rótula (hipótese D-1221)", v.id)
            if rot and outra.id not in sustentada:
                rot = False
                if outra.id not in avisadas:
                    avisadas.add(outra.id)
                    self.aviso("K2-VIGA-SEM-APOIO", f"{outra.nome}: viga sem apoios (sem pilar, muro nem viga que a "
                               "receba); as vigas que se apoiam nela ficam contínuas no encontro, sem rótula "
                               "(hipótese D-1220; o TQS só avisa «Viga sem apoios»)", outra.id)
            est = _Estacao(s, s, "viga")
            est.encontros.append((outra.id, ponto, rot))
            est.apoio_viga = apoiada
            estacoes[v.id].append(est)

    def apoio_sob_pilar_nascendo(self, va, vb, ra, rb, eixos, estacoes, ponto, forma, ponta_de, dentro) -> None:
        """D-2442 (VI.11d2g, EST-OP-TRANS-5, FOR0001.POR do TQS V25): a V8 da Transição termina na V1 no ponto em que o
        P4 nasce nela. O encontro cai dentro do pilar e a estação dele é a base de um pilar que nasce em viga (carga,
        não apoio): o vão 1 virava balanço na mesa colaborante (a = 2·ℓ, aba de 1,20 m de cada lado). O TQS apoia a
        viga na V1 ali (seção 16 da V8, bf 1,067 = 0,20 + 2·0,1·0,75·5,78, NBR 6118 14.6.2.2): a estação do pilar fica
        marcada como apoio em viga da que termina. Critério `portico_apoio_em_viga_sob_pilar_nascendo`."""
        if self.p("portico_apoio_em_viga_sob_pilar_nascendo") < 0.5:
            return
        nascendo = [p for p, n in dentro if p.nasce_em == "Viga" and self.base_pilar.get(p.id) == n]
        if len(nascendo) != len(dentro):
            return                        # há um pilar de verdade no ponto: ele já é o apoio
        for v, r, outra, ro in ((va, ra, vb, rb), (vb, rb, va, ra)):
            if outra.id in v.apoios:
                apoiada = True
            elif v.id in outra.apoios:
                apoiada = False
            else:                         # como em `encontros`: a ponta sobre o meio da outra apoia (T), D-30; X: D-991
                apoiada = (forma == "T" and ponta_de == v.id) or (forma == "X" and recebe_no_x(r, ro) == outra.id)
            if not apoiada:
                continue
            ids = {p.id for p in nascendo}
            for e in estacoes.get(v.id, ()):
                if e.tipo == "pilar" and e.pilar_id in ids:
                    e.apoio_viga = True

    @staticmethod
    def encontro_na_ligacao_fora(ponto, vigas):
        """D-1529 (OBRA-9, FOR0001.POR do TQS V26): a V211 (30/40) passa com o eixo 1 cm fora do P12 (14/40), ligada a
        ele pelo trecho rígido da D-1523, e a V205 cruza a V211 a 1 cm da face do pilar, em cima da faixa da V211 que
        cobre o pilar. No TQS esse cruzamento não vira nó: as duas vigas chegam ao nó do pilar (291) por offsets rígidos
        (barras 378/379 e 520/521) e a V205 segue contínua por ele. Aqui o cruzamento virava um nó fora do pilar, com
        um trecho de 1 cm da V205 e outro de 13 cm da V211, e o giro do P12 trocava de sinal. O encontro de duas vigas
        cai na ligação quando uma delas tem a estação de eixo fora (D-1523/D-1525) num pilar, a outra também tem estação
        nele, a projeção do ponto no eixo da primeira fica dentro da projeção do pilar e a largura dela cobre o ponto
        até o pilar. O vértice do cruzamento (as duas vigas são poligonais com vértice ali) também some."""
        for k, (v, eixo, estacoes) in enumerate(vigas):
            outras = vigas[1 - k][2]
            for e in estacoes:
                if e.tipo != "pilar" or not e.eixo_fora:
                    continue
                if not any(o.tipo == "pilar" and o.pilar_id == e.pilar_id for o in outras):
                    continue              # a outra viga não chega ao pilar: o encontro é o apoio dela
                if _distancia_poligono(ponto, list(e.poligono)) > v.b / 2.0 + 1e-3:
                    continue
                proj = [_abscissa(eixo, q) for q in e.poligono]
                if min(proj) - pg.TOL <= _abscissa(eixo, ponto) <= max(proj) + pg.TOL:
                    return e, v.id
        return None

    def barras_da_viga(self, pav, inst, v, r, eixo, estacoes, mat) -> None:
        acum = _acumulados(eixo)
        lista = [e for e in estacoes if e.tipo != "ligacao"]
        engolidos = [e.s0 for e in estacoes if e.tipo == "ligacao"]
        for i, s in enumerate(acum):                       # pontas e vértices
            if 0 < i < len(eixo) - 1 and any(abs(s - x) <= JUNTAR_ESTACOES for x in engolidos):
                continue                                   # D-1529: vértice do cruzamento que caiu na ligação
            lista.append(_Estacao(s, s, "ponta" if i in (0, len(eixo) - 1) else "vertice"))
        lista.sort(key=lambda e: (e.s0, {"pilar": 0, "viga": 1, "vertice": 2, "muro": 2, "ponta": 3}[e.tipo]))
        fundidas: list[_Estacao] = []
        for e in lista:                                    # pilar engole o que cai dentro dele; iguais se juntam
            ult = fundidas[-1] if fundidas else None
            # D-1556: a estação de eixo fora (D-1523/D-1525) é um ponto, a projeção do centro; o vértice do eixo a menos de
            # JUNTAR_ESTACOES dela cai nela (V211 da OBRA-9: vértice a 0,3 mm da projeção do centro do P26 dava uma barra
            # de 0,3 mm e o pórtico em mecanismo no Modelo IV)
            if ult is not None and ult.tipo == "pilar" and ult.eixo_fora and e.tipo == "vertice" \
                    and e.s0 - ult.s1 <= JUNTAR_ESTACOES:
                continue
            if ult is not None and ult.tipo == "vertice" and e.tipo == "pilar" and e.eixo_fora \
                    and e.s0 - ult.s1 <= JUNTAR_ESTACOES and not ult.encontros:
                fundidas[-1] = e
                continue
            if ult is not None and ult.tipo == "pilar" and e.s0 <= ult.s1 + pg.TOL:
                if e.tipo == "pilar" and e.pilar_id != ult.pilar_id:
                    fundidas.append(e)
                else:
                    ult.s1 = max(ult.s1, e.s1)
                    if ult.eixo_fora:
                        # D-2140 (OBRA-3 02-SUPERIOR, FOR0001.POR do TQS, barras 235/275/276 no nó 179 do P23): o
                        # encontro que cai na estação de eixo fora (D-1523/D-1525/D-1857) liga no nó do pilar. A V118
                        # passa a 32 cm do P23 e a V110 termina nela; o encontro era engolido sem passar adiante, a
                        # ponta da V110 ficava solta e o pórtico virava mecanismo (UX e RY do nó)
                        ult.encontros += e.encontros
                        ult.apoio_viga = ult.apoio_viga or e.apoio_viga
                continue
            if ult is not None and abs(e.s0 - ult.s1) <= JUNTAR_ESTACOES and e.tipo != "pilar" and \
                    (abs(e.s0 - ult.s1) <= pg.TOL or ult.tipo != "pilar"):
                # D-1442 (10/12/2026, OBRA-4): estações a menos de JUNTAR_ESTACOES viram um nó só. Duas vigas com
                # desnível que se sobrepõem na ponta davam encontros a 0,66 cm um do outro: trechos de viga de 0,66,
                # 1,4 e 2,4 cm (rigidez 12EI/L³ de 1,4e13) e o resíduo do pórtico no limite de 1e-6 (o FLE da grelha,
                # #1198, só empurrava de um lado para o outro do limite)
                ult.encontros += e.encontros
                ult.apoio_viga = ult.apoio_viga or e.apoio_viga
                ult.muro_nos += e.muro_nos
                ult.muro_apoio += e.muro_apoio
                continue
            if ult is not None and abs(e.s0 - ult.s1) <= pg.TOL and e.tipo == "pilar" and ult.tipo != "pilar":
                e.encontros += ult.encontros
                fundidas[-1] = e
                continue
            fundidas.append(e)
        # D-1555 (OBRA-9, FOR0001.POR do TQS V26): todas as barras de viga ficam na cota da planta, com ou sem DFS; o
        # único offset vertical do .POR é o do pilar com o topo rebaixado (nó 304, +0,25). A V205 (DFS −10 cm) ficava 10 cm
        # acima do nó do P12: o braço vertical criava 84 kN de compressão e 70 kN de cortante horizontal na viga só com
        # carga vertical, e o P12 girava em y com o sinal trocado (−0,76 × +0,60 mrad no TQS-IV). A D-1521 fazia isso só
        # para a viga que chega ao pilar com o topo na planta; o critério `portico_vigas_com_dfs` = 1 volta a ela
        sem_dfs = ((v.id, pav.id, inst.indice) in self._vigas_sem_dfs
                   or self.p("portico_vigas_com_dfs") < 0.5) and not self._nivel                 # D-1521, D-1555
        z = self._cota - (0.0 if sem_dfs else r.dfs) - r.h / 2   # nós da viga no meio da alma; barra no centroide
        rampa = self.eh_rampa(r)
        if rampa:
            # D-2011: a rampa na cota real (`cotas_das_rampas`); no pilar, o nó dele na cota da rampa
            for k, e in enumerate(fundidas):
                if e.tipo != "pilar":
                    continue
                zr = self._z_rampa.get((e.pilar_id, v.id, inst.indice))
                no_r = self._nos_pilar_escada.get((e.pilar_id, zr)) if zr is not None else None
                if no_r is None:
                    self.aviso("K2-RAMPA-PILAR", f"{v.nome} no {e.pilar_nome}: o pilar não passa na cota da rampa; a "
                               "viga liga ao nó dele na planta (D-2011)", v.id)
                else:
                    fundidas[k] = replace(e, pilar_no=no_r)

        def z_no(s_e):
            return self._cota - self.dfs_da_rampa(r, eixo, s_e) - r.h / 2 if rampa else z
        origem_no = ct.OrigemAnalitica(v.id, v.revisao, "no", None, inst.indice, 1, "viga")
        desvios = self.desvios_da_viga(v, r, eixo, fundidas)
        acum_e = _acumulados(eixo)
        normais = _normais(eixo)

        def segmento(s0, s1):
            m = (s0 + s1) / 2
            return min(range(len(eixo) - 1), key=lambda i: 0.0 if acum_e[i] <= m <= acum_e[i + 1]
                       else min(abs(m - acum_e[i]), abs(m - acum_e[i + 1])))

        def deslocado(x, y, i):
            if desvios is None or abs(desvios[i]) <= pg.TOL:
                return x, y
            return x + normais[i][0] * desvios[i], y + normais[i][1] * desvios[i]

        nos = []
        segundos: dict[int, str] = {}     # D-2052: no vértice do degrau, o nó do trecho de depois
        for k_e, e in enumerate(fundidas):
            if e.tipo == "pilar":
                nos.append(e.pilar_no)
            else:
                x, y = _ponto_em(eixo, e.s0)
                grupo = f"solta|{v.id}" if any(math.dist(q, (x, y)) <= IGUAL_SOLTO for q in self._cruzamentos_soltos.get(v.id, ())) else CORPO
                ia = segmento(fundidas[k_e - 1].s1, e.s0) if k_e > 0 else segmento(e.s0, e.s0)
                ib = segmento(e.s0, fundidas[k_e + 1].s0) if k_e < len(fundidas) - 1 else ia
                if k_e == 0:
                    ia = ib
                nos.append(self.no(*deslocado(x, y, ia), z_no(e.s0), pav.id, inst.indice, origem_no, grupo))
                if desvios is not None and abs(desvios[ia] - desvios[ib]) > pg.TOL:
                    segundos[k_e] = self.no(*deslocado(x, y, ib), z_no(e.s0), pav.id, inst.indice, origem_no, grupo)
                    self.elo(nos[-1], segundos[k_e], [(v.id, v.revisao, inst.indice)], "degrau_excentricidade")
                if e.muro_apoio:                            # S.7e2: viga sobre o muro não integrado
                    m, k = e.muro_apoio[0]
                    self.apoio_muro_isolado(nos[-1], m, k, ct.OrigemAnalitica(v.id, v.revisao, "apoio", None, k, 1,
                                                                             "viga_sobre_muro"))
                if e.muro_nos:                              # S.7d: viga sobre o topo do muro, ao nó mais próximo
                    no_muro, m, k = min(e.muro_nos, key=lambda t: (math.hypot(self.xyz(t[0])[0] - x,
                                                                              self.xyz(t[0])[1] - y), t[0]))
                    self.elo(no_muro, nos[-1], [(v.id, v.revisao, k), (m.id, m.revisao, k)], "viga_sobre_muro")
        self._nos_de_encontro[(pav.id, inst.indice, v.id)] = [(e, n) for e, n in zip(fundidas, nos)]
        f = self.redutor_vigas if e7.e_peca(self.ed, v, "Viga") else self.p_pav("inercia_vigas", pav)                      # PRE.7
        divisor = r.divisor_torcao or self.p_pav("portico_divisor_torcao_vigas", pav)
        da_planta = self.ligacoes_da_planta(pav.id, inst.indice)
        if not r.divisor_torcao and v.id in lig.vigas_torcidas(da_planta):                   # PRE.6b (D-2839)
            divisor = min(divisor, lig.DIVISOR_DA_VIGA_TORCIDA)
        bracos = lig.bracos(da_planta.get(v.id), [(k, e.s0, e.s1) for k, e in enumerate(fundidas) if e.tipo == "viga" or
                                                 (e.tipo == "pilar" and not self.transicao(e))])
        fj = 1.0 / divisor
        flex = self.p("portico_flexibilizar_ligacoes") >= 0.5
        criadas = []                       # D-2010: (índice em self.barras, ini, fim, estação a, estação b)
        eixo_viga = eixo
        for k in range(len(fundidas) - 1):
            ea, eb = fundidas[k], fundidas[k + 1]
            sa, sb = ea.s1, eb.s0
            eixo = eixo_viga
            if desvios is not None:
                # D-2052: o eixo da barra é o do trecho dela (o eixo inteiro transladado; as abscissas não mudam)
                i_seg = segmento(sa, sb)
                dx, dy = deslocado(0.0, 0.0, i_seg)
                eixo = [(px + dx, py + dy) for px, py in eixo_viga]
            # D-1932: na viga que atravessa o pilar em linha reta, o apoio fica na projeção do centro do pilar
            if ea.tipo == "pilar" and ea.centro is not None:
                sa = ea.centro
            if eb.tipo == "pilar" and eb.centro is not None:
                sb = eb.centro
            if sb - sa <= pg.TOL:
                continue
            ini, fim = sa, sb
            if self.trecho_dentro_dos_blocos(ea, eb, eixo, sa, sb, r.h):
                ea, eb = replace(ea, fundacao=()), replace(eb, fundacao=())
            rk = self.viga_no_trecho(v, r, sa, sb)                    # D-411: a seção do trecho
            todas = self._nivel_lajes
            if self._lajes_da_rampa and not rampa:
                # D-2019: a laje da rampa é só das vigas inclinadas (ver `lajes_da_rampa`)
                self._nivel_lajes = [t for t in todas if t[0].id not in self._lajes_da_rampa]
            try:
                secao, zc, com_laje = self.secao_da_barra(pav, v, rk, eixo, sa, sb, fundidas, k, r)
            finally:
                self._nivel_lajes = todas
            # D-1560: no Modelo VI o eixo da viga fica no plano do piso, como no FOR0001.POR do TQS (OBRA-10: nenhuma
            # das 329 barras com offset tem componente vertical); abaixo, no centroide, a laje ligada por offset rígido
            # trava a torção da viga (girar a laje na borda obriga a viga a fletir de lado, Iz × P16).
            # D-1662 (VI.10b3b): no Modelo IV também (OBRA-2 e OBRA-3, FOR0001.POR do TQS V26: os nós das vigas na
            # cota do piso). No centroide, a viga presa ao pilar por braços rígidos de h/2 quase não tem normal e o
            # engastamento nos pilares de extremidade sai ~20 % menor (V50 da OBRA-2: N 4,6 × 16,2 kN, M− 5,7 × 7,2)
            if getattr(self.ed, "modelo_estrutural", "IV") == "VI" or self.p("portico_viga_no_plano_do_piso") >= 0.5:
                zc = 0.0
            z_barra = self._cota - (0.0 if sem_dfs else rk.dfs) - zc
            z_bi = z_bj = z_barra
            if rampa:                                   # D-2011: a barra inclinada, de ponta a ponta na cota real
                z_bi = self._cota - self.dfs_da_rampa(r, eixo, sa) - zc
                z_bj = self._cota - self.dfs_da_rampa(r, eixo, sb) - zc
            fator = self.p("portico_diafragma_fator_iz")              # P16, Q3 (b); 1 desliga
            mestre = self.p("portico_diafragma_mestre_escravo") >= 0.5   # Q3 (a) no lugar do P16 (D-61)
            fiz = fator if com_laje and fator > 1.0 and not mestre else None
            # D-1816 (OBRA-9 e OBRA-10, .RSX do TQS V22 em Modelo VI): a inércia lateral (em torno do eixo vertical) de
            # toda barra de viga é a da alma retangular, h·bw³/12, sem a redução de 15.7.3 e sem o P16 (o «10» do .POR
            # não vale: a laje no pórtico faz o diafragma); medida pela flexão no plano de 199 barras, razão 1,000
            modo_lateral = self.modo_inercia_lateral()
            da_peca = self.secoes[secao].forma in (peca.FORMA, aco.FORMA)           # PRE.6d: a inércia lateral e a área da própria peça
            if da_peca and (modo_lateral == 1 or not com_laje):
                fiz = 1.0
            elif modo_lateral == 1:
                fiz = (rk.h * rk.b ** 3 / 12.0) / self.secoes[secao].iz
            elif modo_lateral == 3 and not com_laje and not mestre and self.p("portico_inercia_lateral_sem_laje_alma") >= 0.5:
                # D-2012 (VI.10d8i, FOR0001.POR/.RSX do TQS V26 da OBRA-4 em Modelo IV): a viga SEM laje tem I3 = 0 na
                # seção do .POR (a com laje tem o «10»), e o TQS usa a alma retangular h·bw³/12 sem a redução de
                # 15.7.3 (a mesma da D-1816): com 0,4 da alma, as pontas livres da cobertura do pódio (12,55 m) andavam
                # 1,15–1,43 × o TQS; com a alma inteira 0,97–0,99
                fiz = (rk.h * rk.b ** 3 / 12.0) / self.secoes[secao].iz
            elif modo_lateral == 3 and fiz is not None:
                # D-1936 (VI.10b3n, FOR0001.POR do TQS V26 da OBRA-2 em Modelo IV): o «10» da seção é a inércia lateral
                # em m⁴, fixa, das vigas com laje (117 barras da Cobertura); a viga sem laje fica com a da seção
                fiz = fator / self.secoes[secao].iz
            # PB.8b (D-1252) / EO.5a (D-1362): o divisor da inércia à flexão da viga no TQS («FLE f», `BeamInertia`)
            # vale também no pórtico: só a flexão vertical (Iy); a viga-faixa V901 100/30 da OBRA-3 tem FLE 0,5
            ffle = 1.0 / v.divisor_flexao if v.divisor_flexao else 1.0
            fj_k, ffle = self.divisores_do_trecho(r, (sa + sb) / 2, fj, ffle)
            fa = 1.0
            if not da_peca and self.p("portico_rampa_area_da_alma" if rampa else "portico_viga_area_da_alma") >= 0.5 and \
                    self.secoes[secao].area > rk.b * rk.h + pg.TOL:
                # D-2213 (VI.10d8m, OBRA-4, FOR0001.POR/.RSX do TQS V26): a viga inclinada da rampa trava o piso pela
                # força normal; no .POR a seção dela (V8003/V8004, 25/50) não tem área própria (A = 0: a da alma b·h)
                # e a mesa da laje da rampa só entra nas inércias. Com a área da T (0,18–0,20 m² × 0,125) a rampa
                # levava 25 % mais normal que o TQS e a faixa norte do pódio (6,43 m) andava 0,04 mm menos no vento X
                fa = rk.b * rk.h / self.secoes[secao].area
            mods = tuple((c, (fa, fy * ffle, fiz if fiz is not None else fy, fj_k))
                         for c, fy in (("ELS", 1.0), ("ELU_horizontal", f), ("ELU_vertical", f)))
            if r.perfil:                                   # MET.20b2: só o diafragma da laje e o divisor que o usuário deu
                mods = tuple((c, (1.0, ffle, fiz if fiz is not None else 1.0, 1.0)) for c, _m in mods)
            off_i = off_j = None
            assenta_i, assenta_j = bracos.get((k, "inicio")), bracos.get((k + 1, "fim"))        # PRE.6b
            solidaria_i, solidaria_j = (a is not None and a[lig.ATE_O_PILAR] for a in (assenta_i, assenta_j))      # PRE.6j
            if solidaria_i:
                off_i = self.ate_o_eixo_da_viga(segundos.get(k, nos[k]), (*_ponto_em(eixo, sa), z_bi))
            elif assenta_i is not None:
                ini, off_i = self.braco_da_peca(v, segundos.get(k, nos[k]), eixo, z_bi, sa, assenta_i, sb)
            elif ea.tipo == "pilar":
                ini, off_i = self.ligacao(ea, eixo, self.h_do_apoio(r, rk, sa, -1), z_bi, sa, +1, sb, eb.tipo)
            elif abs(z_bi - z_no(ea.s0)) > pg.TOL:
                off_i = self.offset(segundos.get(k, nos[k]), (0.0, 0.0, z_bi - z_no(ea.s0)), "altura_viga",
                                    (*_ponto_em(eixo, sa), z_bi), "centroide_secao_t")
            if solidaria_j:
                off_j = self.ate_o_eixo_da_viga(nos[k + 1], (*_ponto_em(eixo, sb), z_bj))
            elif assenta_j is not None:
                fim, off_j = self.braco_da_peca(v, nos[k + 1], eixo, z_bj, sb, assenta_j, sa)
            elif eb.tipo == "pilar":
                fim, off_j = self.ligacao(eb, eixo, self.h_do_apoio(r, rk, sb, +1), z_bj, sb, -1, sa, ea.tipo)
            elif abs(z_bj - z_no(eb.s0)) > pg.TOL:
                off_j = self.offset(nos[k + 1], (0.0, 0.0, z_bj - z_no(eb.s0)), "altura_viga",
                                    (*_ponto_em(eixo, sb), z_bj), "centroide_secao_t")
            # D-1528 (OBRA-9, FOR0001.POR do TQS V26 em Modelo IV): a viga com o eixo fora da seção do pilar (D-1523/
            # D-1525) chega ao nó do pilar só pelo offset rígido, sem o trecho flexível P1 (V211 no P12 e no P26, V207
            # no P26: barras 301/303/304/305/283/284 sem P1; a V205, com o eixo dentro do P12, tem a P1 273)
            # D-1811 (OBRA-9, .RSX do TQS V22 em Modelo VI): lá a mesma V211 tem a mola P1 de lado; critério
            # `portico_p1_eixo_fora` (padrão: pelo modelo, VI com a P1, IV só o trecho rígido da D-1528)
            p1_fora = self.p1_eixo_fora()
            mola_i = self.mola_p1(ea, eixo, rk, sa, mat, (pav, inst)) if flex and ea.tipo == "pilar" and not self.ligacao_de_aco(rk, ea) and not self.transicao(ea) \
                and not self.no_apoio_na_planta(ea) and (ea.fundacao_lance > pg.TOL if ea.fundacao else not ea.eixo_fora or p1_fora) else None
            mola_j = self.mola_p1(eb, eixo, rk, sb, mat, (pav, inst)) if flex and eb.tipo == "pilar" and not self.ligacao_de_aco(rk, eb) and not self.transicao(eb) \
                and not self.no_apoio_na_planta(eb) and (eb.fundacao_lance > pg.TOL if eb.fundacao else not eb.eixo_fora or p1_fora) else None
            if fim - ini <= pg.TOL:
                self.erro("K2-BARRA-CURTA", f"{v.nome}: trecho deformável sem comprimento entre os apoios", v.id)
                continue
            # PRE.6b (D-2837): a P1 é o nó monolítico da viga com o pilar; a peça assentada liga pela barra rígida
            mola_i, mola_j = None if assenta_i is not None else mola_i, None if assenta_j is not None else mola_j
            molas = [m for m in (mola_i, mola_j) if m is not None and m.comprimento > 0.0]
            if molas and sum(m.comprimento for m in molas) >= fim - ini - 1e-9:
                # T.1b3 (D-795, hipótese conservadora, a confirmar no TQS): trecho deformável menor que os trechos P1
                # (pilares quase encostados). O trecho deformável inteiro fica flexível, repartido entre as pontas com
                # P1: a ligação mais flexível possível, que aumenta o momento positivo dos vãos e a flecha (lado da
                # segurança, como a D-473); 2 % no meio ficam com a seção da viga para o solver ter o trecho central
                parte = P1_FRACAO_CURTA * (fim - ini) / len(molas)
                mola_i = replace(mola_i, comprimento=parte) if mola_i is not None and mola_i.comprimento > 0 else mola_i
                mola_j = replace(mola_j, comprimento=parte) if mola_j is not None and mola_j.comprimento > 0 else mola_j
                self.aviso("K2-P1-CURTA", f"{v.nome}: trecho deformável de {100 * (fim - ini):.1f} cm entre os apoios, "
                           "menor que os trechos flexíveis P1; o trecho inteiro fica flexível (hipótese conservadora, "
                           "D-795)", v.id)
            lib_i = ROTULA_Y if any(rot for _o, _p, rot in ea.encontros) else LIVRE
            lib_j = ROTULA_Y if any(rot for _o, _p, rot in eb.encontros) else LIVRE
            if solidaria_i or solidaria_j:
                criadas += self.viga_ate_o_pilar(v, inst.indice, eixo, (segundos.get(k, nos[k]), nos[k + 1]), (sa, sb), (ini, fim), z_barra,
                                                 (assenta_i if solidaria_i else None, assenta_j if solidaria_j else None), (ea, eb), secao, mat,
                                                 {"lib": (lib_i, lib_j), "mola": (mola_i, mola_j), "off": (off_i, off_j)}, mods, rk.trabalho)
                continue
            n_antes = len(self.barras)
            self.barra("portico", segundos.get(k, nos[k]), nos[k + 1], (0.0, 0.0, 1.0), secao, mat,
                       [ct.OrigemAnalitica(v.id, v.revisao, "barra", (ct.arred(sa), ct.arred(sb)), inst.indice, 1,
                                           "trecho_viga")],
                       lib_i=lib_i, lib_j=lib_j, mola_i=mola_i, mola_j=mola_j, off_i=off_i, off_j=off_j, modificadores=mods,
                       trabalho=rk.trabalho)
            if len(self.barras) > n_antes:
                criadas.append((n_antes, ini, fim, ea, eb))
                self._trecho_deformavel[self.barras[n_antes].id] = (ini, fim)
        eixo = eixo_viga
        self.engaste_parcial(v, criadas)
        self.articulacoes_em_trecho(v, criadas)
        if r.trabalho != "Viga":
            self.aviso("K2-TRABALHO", f"{v.nome}: \"{r.trabalho}\" entra como barra comum no solver linear (G09)", v.id)

    def desvios_da_viga(self, v, r, eixo, fundidas) -> list[float] | None:
        """D-2052 (VI.10f4, OBRA-7, FOR0001.POR do TQS V26): o trecho da viga com excentricidade própria («EXC» do
        trecho) fica com o eixo deslocado também no pórtico, com um elo rígido no degrau: a V614 dos pisos tipo tem as
        barras do trecho 35/80 em x = 25,760 (nós 7130–7132 no 13º piso, no eixo do P6) e as do resto em x = 25,835, com
        o degrau em y = 20,902 (nós 7132 → 7133). Sem ele, a carga trocava entre o P1 e o P6 (≈ 3–4 tf por piso tipo).
        Só quando os degraus caem em vértices retos e o trecho deslocado não tem encontro com outra viga nem muro (o
        nó seria de outra viga); senão aviso e o eixo de antes. Critério `portico_excentricidade_trechos`."""
        if self.p("portico_excentricidade_trechos") < 0.5:
            return None
        desvios = _desvios_dos_trechos(r, eixo)
        if desvios is None:
            return None
        normais = _normais(eixo)
        degraus = [k for k in range(1, len(desvios)) if abs(desvios[k - 1] - desvios[k]) > pg.TOL]
        if any(abs(normais[k - 1][0] * normais[k][0] + normais[k - 1][1] * normais[k][1] - 1.0) > 1e-6 for k in degraus):
            self.aviso("K2-DEGRAU-VIGA", f"{v.nome}: trechos com excentricidades diferentes num vértice com mudança de "
                       "direção; eixo sem o degrau (D-2052)", v.id)
            return None
        acum = _acumulados(eixo)
        for e in fundidas:
            if e.tipo == "pilar" or (e.tipo in ("vertice", "ponta") and not e.encontros and not e.muro_nos
                                     and not e.muro_apoio):
                continue
            if any(abs(desvios[i]) > pg.TOL for i in range(len(desvios)) if acum[i] - pg.TOL <= e.s0 <= acum[i + 1] + pg.TOL):
                self.aviso("K2-DEGRAU-VIGA", f"{v.nome}: encontro com outra viga ou muro no trecho com excentricidade "
                           "própria; eixo sem o degrau (D-2052)", v.id)
                return None
        return desvios

    def engaste_parcial(self, v, criadas) -> None:
        """D-2010 (VI.10d8h, OBRA-4, FOR0001.POR/.RSX do TQS V26): o engaste parcial do TQS na ponta da viga («ARE/ARD
        ENG f», `Viga.fixidez_inicio`/`fixidez_fim`) é uma mola de giro na flexão vertical na ponta da barra,
        K = f/(1 − f)·3·E·I/L (fator de fixidez de Monforton e Wu), com L o vão deformável da viga entre a ponta e o
        apoio seguinte (pilar fora de transição, muro ou viga em que ela se apoia): a V312 no P9 tem no .POR f = 0,5 e
        L = 4,10 m, do nó da ligação P1 no P9 à ponta deformável no P10, e o .RSX dá K = 3·E·I/L. Critério
        `portico_engaste_parcial` (1 sim, 0 a ponta contínua de antes)."""
        if self.p("portico_engaste_parcial") < 0.5 or not criadas or self.barras[criadas[0][0]].origem[0].elemento_id != v.id:
            return
        if self.ligacoes_da_peca(v, criadas) is not None:                   # PRE.6a: já em `articulacoes_em_trecho`
            return

        def apoio(e) -> bool:
            return (e.tipo == "pilar" and not self.transicao(e)) or e.tipo == "muro" or bool(e.apoio_viga)

        for f, ordem, campo, ponta in ((getattr(v, "fixidez_inicio", 0.0), criadas, "fixidez_i", 3),
                                       (getattr(v, "fixidez_fim", 0.0), criadas[::-1], "fixidez_j", 4)):
            if not 0.0 < f < 1.0 or not apoio(ordem[0][ponta]):
                continue
            vao = 0.0
            for _k, ini, fim, ea, eb in ordem:
                vao += fim - ini
                if apoio(eb if ponta == 3 else ea):
                    break
            k = ordem[0][0]
            self.barras[k] = replace(self.barras[k], **{campo: (ct.arred(f), ct.arred(vao))})

    def braco_da_peca(self, v, no, eixo, z, s_no, ligacao, s_vizinho) -> tuple[float, str | None]:
        """PRE.6b (ADR-0022, D-2837): (abscissa, offset) da ponta da barra, do nó de apoio ao ponto em que a peça assenta."""
        s = self.ponto_da_peca(v, s_no, ligacao, s_vizinho)
        (x, y), (nx, ny, nz) = _ponto_em(eixo, s), self.xyz(no)
        return s, self.offset(no, (x - nx, y - ny, z - nz), "eixo_do_apoio", (x, y, z), MOTIVO_APOIO_DA_PECA)

    def ponto_da_peca(self, v, s_no: float, ligacao, s_vizinho: float) -> float:
        """PRE.6b: a abscissa em que a peça assenta, até o meio do trecho."""
        s, limite = ligacao[lig.APOIO], abs(s_vizinho - s_no) / 2
        if abs(s - s_no) > limite:
            self.aviso("K2-APOIO-DA-PECA", f"{v.nome}: o ponto de apoio passa do meio do trecho até o nó seguinte, em s = "
                       f"{s_no:.2f} m; a barra rígida para no meio dele (PRE.6b)", v.id)
            s = s_no + math.copysign(limite, s - s_no)
        return s

    def ate_o_eixo_da_viga(self, no, ponto) -> str | None:
        """PRE.6j: o offset do nó do pilar ao ponto do eixo da viga, também na viga fora do centro dele."""
        return self.offset(no, tuple(p - n for p, n in zip(ponto, self.xyz(no))), "eixo_pilar", ponto, "eixo_da_viga")

    def viga_ate_o_pilar(self, v, ocorrencia: int, eixo, nos, origem, trecho, z: float, assentos, estacoes, secao, mat, pontas, mods,
                         trabalho: str) -> list[tuple]:
        """PRE.6j (D-2975): a viga solidarizada vai de nó a nó dos pilares, com um nó no ponto do consolo em que a peça assenta (`assentos`, None
        na ponta sem consolo), e uma barra rígida liga o pilar a ele, para o peso próprio. Devolve as barras dela como em `criadas`."""
        from estructo.analitico.grelha import FATOR_E_RIGID, LADO_RIGID
        (sa, sb), (ini, fim) = origem, trecho
        cortes, no_consolo = [(sa, ini, nos[0])], {}
        for lado, a, s_no, s_la in ((0, assentos[0], sa, sb), (1, assentos[1], sb, sa)):
            if a is None:
                continue
            s = self.ponto_da_peca(v, s_no, a, s_la)
            no_consolo[lado] = self.no(*_ponto_em(eixo, s), z, self._pav_id, ocorrencia, ct.OrigemAnalitica(v.id, v.revisao, "no", None, ocorrencia, 1, "viga"))
            if no_consolo[lado] != cortes[-1][2]:
                cortes.append((s, s, no_consolo[lado]))
        cortes.append((sb, fim, nos[1]))
        criadas = []
        for q, ((s0, d0, ni), (s1, d1, nj)) in enumerate(zip(cortes, cortes[1:])):
            lados = (q == 0, q == len(cortes) - 2)
            campos = {f"{nome}_{x}": valor for nome, par in pontas.items() for x, valor, na_ponta in zip("ij", par, lados) if na_ponta}
            self.barra("portico", ni, nj, (0.0, 0.0, 1.0), secao, mat, [ct.OrigemAnalitica(
                v.id, v.revisao, "barra", (ct.arred(s0), ct.arred(s1)), ocorrencia, 1, "trecho_viga")], modificadores=mods, trabalho=trabalho, **campos)
            criadas.append((len(self.barras) - 1, d0, d1, *estacoes))
            self._trecho_deformavel[self.barras[-1].id] = (d0, d1)
        rigido = f"{mat}_RIGID"
        self.materiais.setdefault(rigido, replace(self.materiais[mat], id=rigido, fator_e=FATOR_E_RIGID, nota="barra rígida do consolo (PRE.6j)"))
        for lado, no in no_consolo.items():
            ni, nj = (nos[0], no) if lado == 0 else (no, nos[1])
            self.barra("elo_rigido", ni, nj, (0.0, 0.0, 1.0), self.secao_retangular(LADO_RIGID, LADO_RIGID), rigido, [ct.OrigemAnalitica(
                v.id, v.revisao, "trecho_rigido", None, ocorrencia, 1 if lado == 0 else -1, MOTIVO_APOIO_DA_PECA)],
                modificadores=tuple((c, (1.0, 1.0, 1.0, 1.0)) for c, _f in mods), **{f"off_{'ij'[lado]}": pontas["off"][lado]})
            self._consolo_da_barra[criadas[-lado][0]] = len(self.barras) - 1
        return criadas

    def ligacoes_da_planta(self, pavimento_id: str, ocorrencia: int) -> dict[str, list[dict]]:
        chave = (pavimento_id, ocorrencia)
        if chave not in self._ligacoes_pre:
            self._ligacoes_pre[chave] = lig.ligacoes(self.ed, *chave, self.projeto.criterios)
        return self._ligacoes_pre[chave]

    def ligacoes_da_peca(self, v, criadas) -> list[dict] | None:
        """PRE.6a (ADR-0022): as ligações da viga pré-moldada nesta ocorrência; None na viga moldada no local."""
        return self.ligacoes_da_planta(self._pav_id, self.barras[criadas[0][0]].origem[0].ocorrencia).get(v.id)

    def _fator_da_ligacao(self, k: int, sj: float, vao: float) -> float:
        """MET.43 (D-4490): o fator da barra de aço `k` que dá a mola de rigidez `sj`."""
        b = self.barras[k]
        return articulacao.fator_da_mola(sj, 1000 * self.materiais[b.material_id].e_proprio, self.secoes[b.secao_id].iy * dict(b.modificadores)["ELS"][1], vao)

    def _mola_da_placa_de_base(self, pilar, comprimento: float) -> None:
        """MET.43c (D-4492): a mola da placa de base semirrígida no pé da última barra criada, a primeira do `pilar`."""
        m = pilar.semirrigidas.get(BASE_DO_PILAR)
        if m and not pilar.base_articulada_portico:              # a articulada numa ocorrência só já solta o apoio
            self.barras[-1] = replace(self.barras[-1], articulacao_i=(ct.arred(self._fator_da_ligacao(-1, m["sj"], comprimento)), 0.0 if m.get("lateral_livre") else 1.0,
                                                                      1.0, 1.0, ct.arred(comprimento)))

    def articulacoes_em_trecho(self, v, criadas) -> None:
        """AT.1 (D-2290, «Articular um trecho» do TQS, docs.tqs.com.br doc. 3778): cada `Viga.articulacoes` vai à ponta da
        barra do trecho que começa («inicio») ou termina («fim») no apoio da abscissa s, como (f_flexão, f_lateral,
        f_torção, f_translação, vão), com o vão até o apoio seguinte no sentido do trecho (como o da D-2010).
        Liberações e molas saem no solver (`articulacao.molas_e_liberacoes`). Critério `articulacao_trecho_viga`."""
        if not criadas or self.barras[criadas[0][0]].origem[0].elemento_id != v.id:
            return
        arts = self.ligacoes_da_peca(v, criadas)
        if arts is None:
            arts = [a for a in (getattr(v, "articulacoes", None) or []) if isinstance(a, dict) and articulacao.articulada(a)]
            if self.p("articulacao_trecho_viga") < 0.5:
                return
        if not arts:
            return

        def apoio(e) -> bool:
            return (e.tipo == "pilar" and not self.transicao(e)) or e.tipo == "muro" or bool(e.apoio_viga)

        apoios = sorted({(e.s0 + e.s1) / 2 for _k, _i, _f, ea, eb in criadas for e in (ea, eb) if apoio(e)})
        comprimento = max(self.barras[k].origem[0].intervalo[1] for k, *_r in criadas)
        intervalos = [(k, *self.barras[k].origem[0].intervalo) for k, *_r in criadas]
        fck_da_peca = fck_final_da_peca(self.ed, v, "Viga")
        for a in arts:
            s, lado = float(a.get("s", 0.0)), a.get("lado", "inicio")
            k = lig.barra_da_ponta(intervalos, a) if "face" in a else articulacao.barra_da_ponta(intervalos, s, lado)
            if k is None and "face" in a:                    # PRE.6a: contínua, daria menos positivo que o real
                self.erro("K2-LIGACAO-SEM-TRECHO", f"{v.nome}: ligação da peça pré-moldada em s = {s:.2f} m sem barra da viga "
                          "nessa ponta; confira o apoio dela (PRE.6a)", v.id)
                continue
            if k is None:
                self.aviso("K2-ARTICULACAO-SEM-TRECHO", f"{v.nome}: articulação em s = {s:.2f} m sem trecho de viga "
                           "nessa ponta; ignorada (D-2290)", v.id)
                continue
            vao = articulacao.vao_do_trecho(s, lado, apoios, comprimento)
            campo = "articulacao_i" if lado == "inicio" else "articulacao_j"
            campos = {}
            if a.get(articulacao.SJ) and v.perfil:           # MET.43
                a = {**a, "flexao": self._fator_da_ligacao(k, a[articulacao.SJ], max(vao, 1e-3))}
            if articulacao.articulada(a):
                campos[campo] = (*(ct.arred(f) for f in articulacao.fatores(a)), ct.arred(max(vao, 1e-3)))
            if a.get(lig.CALCULADA) and (mudou := calculada.fator_velho(a, arts, self.secoes[self.barras[k].secao_id], vao, fck_da_peca)):
                self.aviso("K2-LIGACAO-VELHA", f"{v.nome}: {mudou}", v.id)                    # PRE.6c
            if a.get(lig.ROTULA_NO_PESO) and articulacao.fatores(a)[0] > 0.0:        # PRE.6a: livre só no peso próprio
                campos["rotula_caso_i" if lado == "inicio" else "rotula_caso_j"] = True
            if a.get(lig.ATE_O_PILAR) and k in self._consolo_da_barra:               # PRE.6j: no peso próprio, solta do pilar
                q = self._consolo_da_barra[k]
                livres = {gl for gl, f in zip((4, 5, 3, 0), articulacao.fatores(a)) if gl == 4 or f <= 0.0 or gl == 0 and f < 0.5}
                self.barras[q] = barra_do_consolo(self.barras[q], a, livres)
                if a.get(lig.ROTULA_NO_PESO):
                    campos["liberacoes_caso_i" if lado == "inicio" else "liberacoes_caso_j"] = articulacao.SOLTA
            self.barras[k] = replace(self.barras[k], **campos)

    # --- seção T (P11) e diafragma (P16) -------------------------------------------------------------------------
    def lajes_da_rampa(self, vigas_eixos) -> set:
        """D-2019 (VI.10d8m, OBRA-4, FOR0001.POR do TQS V26): a laje da rampa (L8005 «INC» sem «LANCE», importada plana,
        D-1673) é a mesa e o diafragma só das vigas inclinadas que a contornam (V8003/V8004: barras 1156–1170 com I3 =
        10). A viga plana da planta que corre por cima da borda dela (y = 88,95 da TIPO_01, barras 1178 e 1181) sai
        retangular e com I3 = 0 (sem laje) no .POR; no Estructo ganhava mesa e o «10» da laje e prendia a faixa norte
        do pódio (vento X 0,88–0,95 do TQS). Laje da rampa: a que tem duas ou mais arestas do contorno sobre o eixo de
        vigas inclinadas (`eh_rampa`) do nível, de duas vigas diferentes (a laje plana vizinha encosta numa só) e com laje entre elas (D-2935: a L303 da OBRA-7, plana,
        tem o recorte da rampa e encosta nas duas por fora; as vigas da planta perdiam a mesa e o «10»). Critério `portico_laje_rampa_so_inclinadas` (1); 0 = a laje vale para
        todas as vigas ao lado (antes da D-2019). Devolve os ids dessas lajes."""
        if self.p("portico_laje_rampa_so_inclinadas") < 0.5:
            return set()
        inclinadas = [(r, eixo) for r, eixo in vigas_eixos if self.eh_rampa(r)]
        if not inclinadas:
            return set()
        return rampas.lajes_sobre_vigas_inclinadas(inclinadas, [(x.id, c) for x, _rl, c, _v in self._nivel_lajes])

    def lajes_do_nivel(self, pav, inst) -> list:
        """Lajes maciças da ocorrência: (laje resolvida, contorno, furos e aberturas)."""
        aberturas = defaultdict(list)
        for a in pav.aberturas:
            ra = pt.ler(a, pav.id, inst.indice)
            if len(ra.contorno) >= 3:
                aberturas[ra.laje_id].append([tuple(map(float, q)) for q in ra.contorno])
        saida = []
        for laje in sorted(pav.lajes, key=ordem_estavel):
            r = pt.ler(laje, pav.id, inst.indice)
            if len(r.contorno) < 3 or getattr(r, "nivel_auxiliar", 0) != getattr(self, "_nivel", 0):
                continue                                  # K.9a2: mesa só das lajes do mesmo nível da viga
            vazios = [[tuple(map(float, q)) for q in f] for f in r.furos if len(f) >= 3] + aberturas[laje.id]
            saida.append((laje, r, [tuple(map(float, q)) for q in r.contorno], vazios))
        return saida

    def h_do_apoio(self, r, rk, s, lado):
        """D-1973 (OBRA-9, V201 no P1 do Superior, FOR0001.POR do TQS V22): no pilar em que a viga contínua muda de
        altura, o trecho rígido dos dois lados sai da MAIOR altura (S1 14/25 e S2 14/40: as barras 334 e 335 com offset
        0,03 = 0,15 − 0,3·0,40 dos dois lados; o Estructo dava 0,075 ao S1). Critério `portico_trecho_rigido_h_maior`
        (1 sim, 0 a altura do próprio trecho). Devolve a viga do trecho com a altura usada."""
        if self.p("portico_trecho_rigido_h_maior") < 0.5:
            return rk
        trechos = trechos_ao_longo(r)
        if len(trechos) == 1:
            return rk
        _b, h, _dfs = trecho_em(trechos, s + lado * 1e-3)
        return replace(rk, h=h) if h > rk.h else rk

    def divisores_do_trecho(self, r, s, fj, ffle) -> tuple[float, float]:
        """D-2040 (OBRA-9, .POR do TQS V22 em Modelo VI): o trecho com inércia própria («INE a b c d e» do LDF, D-1622)
        usa os divisores dele no pórtico, como o TQS. A V216 da Superior tem «INE 0.0 5.00 0.00 1 1» só no S1 (P29–P20) e
        nenhum «TOR» na viga: a seção 43 do .POR (19 × 60, só nesse trecho) leva o divisor 5 à torção, e o trecho
        carrega torção de 2 a 4 kN·m ao longo do vão e 7,6 no P29 (caso VTN do FOR0001.RSX); com o divisor 100 dos
        critérios a viga quase não torcia (0,4) e o P29 levava 9,8 contra 8,7 kN·m do TQS no topo do lance de baixo.
        Divisor à torção só com «e» = 1 (torção própria; 2 = a da viga ou a dos critérios); à flexão só se «c» > 0
        (0 = a da viga). A mesa máxima do trecho (a) entra em `mesa_maxima_do_trecho` (D-2935). Critério
        `portico_inercia_do_trecho` (1); 0 = a viga inteira com os divisores dela (antes da D-2040)."""
        if self.p("portico_inercia_do_trecho") < 0.5:
            return fj, ffle
        ine = inercia_do_trecho(r, s)
        if not ine:
            return fj, ffle
        if ine.get("torcao_propria") and float(ine.get("divisor_torcao") or 0.0) > 0.0:
            fj = 1.0 / float(ine["divisor_torcao"])
        if float(ine.get("divisor_flexao") or 0.0) > 0.0:
            ffle = 1.0 / float(ine["divisor_flexao"])
        return fj, ffle

    def mesa_maxima_do_trecho(self, r, s) -> float:
        """D-2935 (OBRA-7, FOR0010MSE.GRE e FOR0014MSE.GRE): soma das abas (m) que o «INE a b c d e» do trecho deixa, com «a» a
        largura colaborante máxima (alma mais abas): «INE 30» na viga de 0,20 m dá bf = 0,30; «INE 25» na de 0,25 m, a retangular.
        O «d» = 2 (sem mesa colaborante) deixa a retangular; nenhuma obra lida tem (hipótese). A mesa fixa («INF») também não apareceu e
        fica de fora (hipótese, D-2040)."""
        ine = inercia_do_trecho(r, s) if self.p("portico_inercia_do_trecho") >= 0.5 else None
        if not ine or r.mesa == "Fixa":
            return math.inf
        if not ine.get("mesa", True):
            return 0.0
        maxima = float(ine.get("mesa_max") or 0.0) / 100.0
        return max(0.0, maxima - r.b) if maxima > 0.0 else math.inf

    def viga_no_trecho(self, v, r, sa, sb):
        """D-411: a viga lida com a seção (b, h) do meio da barra entre sa e sb; a mudança de seção dentro da barra
        (fora de um apoio) fica com a seção do meio e avisa (hipótese: o degrau no meio do vão sem nó no pórtico).
        D-798: o desnível do topo do trecho (`dfs` dele) vem junto; a barra fica no centroide da seção do trecho, abaixo
        do topo dele, ligada aos nós por offset rígido como a mudança de altura."""
        trechos = trechos_ao_longo(r)
        if len(trechos) == 1:
            return r
        if any(sa + pg.TOL < m < sb - pg.TOL for m, *_resto in trechos[1:]):
            self.aviso("K2-SECAO-TRECHO", f"{v.nome}: mudança de seção ou de desnível do topo fora de apoio; o pórtico "
                       "usa a do meio da barra (D-411, D-798)", v.id)
        b, h, dfs = trecho_em(trechos, (sa + sb) / 2)
        return replace(r, b=b, h=h, dfs=dfs)

    def secao_da_barra(self, pav, v, r, eixo, sa, sb, fundidas, k, lida=None):
        """Seção da barra de viga entre as abscissas sa e sb: retangular, ou com a mesa colaborante das lajes de cada
        lado (P11). Devolve (id da seção, profundidade do centroide abaixo do topo, há laje ao lado). `lida`: a viga da
        repetição com a caixa dela, quando `r` tem a do trecho (PRE.6d, D-2920: a peça pré-moldada tem seção própria)."""
        self._mesa_so_dimensionamento = False
        self._abas_flexao = None
        self._so_alma_flexao = None
        # a peça pré-moldada tem uma mesa só, a mesma na rigidez e na flexão: fica sem a do lance (D-3878)
        com_lance = not peca.trabalha_como_peca(self.ed, r)
        abas = self.abas(pav, v, r, eixo, sa, sb, fundidas, k, com_lance) if self._nivel_lajes or self.lances_da_planta(pav) else [(0.0, 0.0), (0.0, 0.0)]
        so_alma = self._mesa_so_dimensionamento
        flexao = self._abas_flexao
        limite = self.mesa_maxima_do_trecho(r, (sa + sb) / 2)
        so_alma_flexao = so_alma if self._so_alma_flexao is None else self._so_alma_flexao       # D-3878: a das lajes, sem o lance
        limite_flexao = limite
        if (so_alma or so_alma_flexao) and (inercia_do_trecho(r, (sa + sb) / 2) or {}).get("mesa", True):
            # D-3371: onde a rigidez já é a da alma (treliçada, unidirecional, furo da nervurada encostado na viga), a largura
            # máxima do «INE» não corta a mesa da capa na flexão (BCs do RELGER)
            limite, limite_flexao = math.inf if so_alma else limite, math.inf if so_alma_flexao else limite
        if limite < math.inf:
            abas = _abas_ate(abas, limite)
        if limite_flexao < math.inf and flexao is not None:
            flexao = _abas_ate(flexao, limite_flexao)
        com_laje = self.laje_ao_lado(r, eixo, sa, sb)
        if r.perfil:                                       # MET.20b2: sem a mesa da laje (a viga mista é da MET.23)
            return self.secao_de_aco(r.perfil), aco.altura_do_centroide(r.perfil), com_laje
        nada = (0.0, 0.0, 0.0)
        inf_flexao = nada if not self._nivel_lajes or limite < math.inf else self.abas_inferiores(v, r, eixo, sa, sb, abas)
        ie, id_, hi = nada if so_alma or inf_flexao == nada or self._so_flexao_inf else inf_flexao
        if peca.trabalha_como_peca(self.ed, r):
            sem_mesa = self.p("portico_secao_t") < 0.5
            achada = peca.secao(self.ed, pav, lida or r, r.b, r.h, peca.SEM_ABAS if sem_mesa else abas,
                                self.projeto.criterios, so_alma)
            if achada is None:
                return self.secao_retangular(r.b, r.h), r.h / 2, com_laje
            self.secoes.setdefault(achada[0].id, achada[0])
            return achada[0].id, achada[1], com_laje
        # D-1414/D-1415: no Modelo VI a mesa vem das lajes maciças ao lado e das nervuradas com capa (a treliçada não dá mesa,
        # ver `abas`): o TQS V26 põe a viga em T no superelemento e no .POR ao lado de laje maciça (EST-VI5-MACICA-V:
        # V6 bf 1,80, V5 bf 0,80; OBRA-9: hf = espessura da maciça) e retangular ao lado de treliçada (OBRA-10 19 × 60)
        if (self.p("portico_secao_t") < 0.5
                or not any(b > 0 for b in (abas[0][0], abas[1][0], *inf_flexao))):
            return self.secao_retangular(r.b, r.h), r.h / 2, com_laje
        (be, he), (bd, hd) = abas
        pr = sec.viga_com_mesas(r.b, r.h, be, he, bd, hd, ie, id_, hi)
        dims = (("bw", r.b), ("h", r.h), ("b_esq", be), ("hf_esq", he), ("b_dir", bd), ("hf_dir", hd))
        if ie > 0 or id_ > 0:                                   # D-3151: só quando existe, para não mudar as outras seções
            dims += (("b_esq_inf", ie), ("b_dir_inf", id_), ("hf_inf", hi))
        elif inf_flexao != nada:                                # D-3153: a mesa de baixo só na flexão, ao lado da treliçada
            dims += tuple(zip(("b_esq_inf_flexao", "b_dir_inf_flexao", "hf_inf_flexao"), inf_flexao))
            so_alma = so_alma or not any(b > 0 for b in (abas[0][0], abas[1][0]))
        if flexao is not None and any(abs(f[0] - x[0]) > pg.TOL for f, x in zip(flexao, abas)):
            # D-2363: a mesa da flexão da viga (`mesas_da_viga`) maior que a da rigidez, só nas dimensões
            dims += (("b_esq_flexao", flexao[0][0]), ("b_dir_flexao", flexao[1][0]))
        if flexao is not None and any(f[0] > pg.TOL and abs(f[1] - x[1]) > pg.TOL for f, x in zip(flexao, abas)):
            # D-3878: a espessura também, quando a da rigidez é a do lance da escada, mais fino que a laje do outro lado
            dims += (("hf_esq_flexao", flexao[0][1]), ("hf_dir_flexao", flexao[1][1]))
        if so_alma:
            # D-2326b: a mesa fica nas dimensões (flexão da viga, `mesas_da_viga`) e a rigidez é a da alma b × h
            ident = ct.id_curto("S", "T_alma", *(ct.arred(x) for _n, x in dims))
            if ident not in self.secoes:
                alma = sec.propriedades("retangular", {"b": r.b, "h": r.h})
                self.secoes[ident] = ct.SecaoAnalitica(ident, "T", alma.area, alma.iy, alma.iz, alma.iyz, 0.0, alma.j,
                                                       alma.j_aproximado, tuple((n, ct.arred(x)) for n, x in dims))
            return ident, r.h / 2, com_laje
        so_flexao = ("inf_flexao",) if inf_flexao != nada and not (ie > 0 or id_ > 0) else ()    # as mesmas medidas, outra rigidez
        so_flexao += tuple(n for n, _x in dims if n == "hf_esq_flexao")
        ident = ct.id_curto("S", "T", *so_flexao, *(ct.arred(x) for _n, x in dims))
        if ident not in self.secoes:
            j, aproximado = pr.j, True
            if self.p("portico_viga_torcao_da_alma") >= 0.5:
                # D-2535: a torção da viga em T é a da alma b × h (Saint-Venant), como na grelha (`secao_da_viga`); no TQS
                # J = |T|·L/(G·Δθ) do .RSX dá a alma em toda viga de laje, no Modelo IV e no VI
                alma = sec.propriedades("retangular", {"b": r.b, "h": r.h})
                j, aproximado = alma.j, alma.j_aproximado
            self.secoes[ident] = ct.SecaoAnalitica(ident, "T", pr.area, pr.iy, pr.iz, pr.iyz, 0.0, j, aproximado,
                                                   tuple((n, ct.arred(x)) for n, x in dims))
        return ident, pr.zc, com_laje

    def abas(self, pav, v, r, eixo, sa, sb, fundidas, k, com_lance=True) -> list[tuple[float, float]]:
        """Largura e espessura da aba de cada lado (esquerda, direita do sentido do eixo), NBR 6118, item 14.6.2.2:
        b1 ≤ 0,1·a e ≤ 0,5·b2 (b2 = distância livre até a viga vizinha), b3 ≤ 0,1·a e ≤ b4 (balanço até o bordo
        livre); a = distância entre pontos de momento nulo, pelo vão ℓ entre os apoios da viga: ℓ (sem continuidade),
        0,75·ℓ (um apoio contínuo), 0,60·ℓ (dois), 2·ℓ (balanço). "Máxima": sem o limite de 0,1·a. "Fixa":
        `mesa_largura` total, repartida entre os lados com laje. Hipóteses em DUVIDAS D-53. `com_lance`: o lado sem laje
        leva a mesa do lance da escada (D-3878), que a flexão não usa."""
        from estructo.analitico import grelha as gr          # (import aqui: a grelha importa este módulo)
        # vão entre os apoios da própria viga (pilares e vigas em que ela se apoia); vértices e encontros em que outra
        # viga se apoia nesta não partem o vão (revisão do K.2b)
        # o pilar que nasce na viga (transição) é carga para ela, não apoio
        # D-3151 (OBRA-13, V207): nem o pilar de compatibilização que morre nela, como na grelha (D-3133)
        sup = [e for e in fundidas if (e.tipo == "pilar" and not self.compatibiliza_e_morre(e)
                                         and (not self.transicao(e) or pendura_a_viga(self.pilares_por_id[e.pilar_id])))
               or e.apoio_viga]
        apoios = [((e.s0 + e.s1) / 2) for e in sup]
        inicio, fim_viga = fundidas[0].s0, fundidas[-1].s1
        antes = [x for x in apoios if x <= (sa + sb) / 2]
        depois = [x for x in apoios if x > (sa + sb) / 2]
        entre_paredes = False
        if antes and depois:
            esq, dir_ = max(antes), min(depois)
            pe, pd = sup[apoios.index(esq)], sup[apoios.index(dir_)]
            entre_paredes = pe.tipo == "pilar" and pe.tipo == pd.tipo and pe.pilar_id == pd.pilar_id
            continuas = (esq > inicio + pg.TOL) + (dir_ < fim_viga - pg.TOL)
            def faces(x):
                e = sup[apoios.index(x)]
                # D-2565: no pilar girado, as faces são os cortes do eixo no contorno (os nós da viga no .GRE do
                # TQS), não a projeção dos cantos
                # D-3378: do pilar em U que apoia a viga em cada parede, só a parede da estação
                varias = sum(1 for o in sup if o.tipo == "pilar" and o.pilar_id == e.pilar_id) > 1 and e.tipo == "pilar"
                corte = _corte_no_contorno(eixo, x, e.poligono, varias) if e.poligono else None
                if corte is not None:
                    return corte
                proj = [_abscissa_reta(eixo, x, q) for q in e.poligono] if e.poligono else [e.s0, e.s1]
                return min(proj), max(proj)

            continuas_inf = continuas
            curta = self.p("portico_mesa_ponta_curta")
            if curta > 0.0:
                # D-2988: o pedaço da viga além do pilar da ponta, até o eixo da viga do canto, não é balanço nem dá
                # continuidade ao vão (OBRA-10, V211, V218, V309 e V320: BCs do RELGER com 0,75·ℓ)
                for x, ponta, outros in ((esq, inicio, [a for a in apoios if a < esq - pg.TOL]),
                                         (dir_, fim_viga, [a for a in apoios if a > dir_ + pg.TOL])):
                    if outros or sup[apoios.index(x)].tipo != "pilar" or abs(ponta - x) <= pg.TOL:
                        continue
                    f0, f1 = faces(x)
                    if (f0 - ponta if ponta < x else ponta - f1) <= curta + pg.TOL:
                        continuas -= 1
            ell = dir_ - esq
            if self.p("portico_mesa_vao_eixo_efetivo") >= 0.5:
                # VI.11u (D-2315): ℓ entre os eixos efetivos (14.6.2.4), como o «L» do RELGER do TQS: cada apoio vale
                # a face do lado do vão menos mín(t/2; 0,3·h); t pela projeção do contorno do pilar no eixo (a
                # estação é um ponto)
                f0, f1 = faces(esq), faces(dir_)
                ell = max((f1[0] + min(0.5 * (f1[1] - f1[0]), 0.3 * r.h))
                          - (f0[1] - min(0.5 * (f0[1] - f0[0]), 0.3 * r.h)), pg.TOL)
            a = ell * {0: 1.0, 1: 0.75, 2: 0.60}[continuas]
            self._a_inferior = ell * {0: 0.0, 1: 0.25, 2: 0.20}[continuas_inf]        # D-3151, D-3153
        elif antes or depois:                               # balanço: do apoio até a ponta livre
            a = 2.0 * (fim_viga - max(antes) if antes else min(depois) - inicio)
            self._a_inferior = a + 2.0 * self.meia_viga_na_ponta(v, eixo, fim_viga if antes else inicio)
        else:
            a = fim_viga - inicio                           # sem apoio (mecanismo, acusado à parte)
            self._a_inferior = 2.0 * (a + sum(self.meia_viga_na_ponta(v, eixo, s) for s in (inicio, fim_viga)))
        m = _ponto_em(eixo, (sa + sb) / 2)
        p0, p1 = _ponto_em(eixo, sa), _ponto_em(eixo, sb)
        L = math.dist(p0, p1)
        if L <= pg.TOL:
            return [(0.0, 0.0), (0.0, 0.0)]
        d = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        outras = [(rr, ee) for vid, rr, ee in self._nivel_faixas if vid != v.id]
        obst_vigas = [gr._faixa(q0, q1, rr.b) for rr, ee in outras for q0, q1 in zip(ee, ee[1:])
                      if math.dist(q0, q1) > pg.TOL]
        # D-2734: o furo da laje limita a mesa no vão inteiro, não só no meio da barra
        ate_o_furo = self.p("portico_mesa_ate_o_furo") >= 0.5 and r.mesa != "Fixa"
        porta = ate_o_furo and entre_paredes        # D-3378: o poço dentro do núcleo não corta a mesa da viga da porta
        meio = (sa + sb) / 2
        trecho = ((max(antes) if antes else inicio) - meio, (min(depois) if depois else fim_viga) - meio)
        furo_na_viga = False
        lados = []
        lajes_lados = []
        do_lance = False                                    # D-3878: há lado com a mesa do lance da escada, só na rigidez
        so_flexao_vi, fina_vi = [], False                   # D-2985: lados com a mesa da capa só na flexão (Modelo VI)
        for n in ((-d[1], d[0]), (d[1], -d[0])):            # esquerda, direita
            ts = r.b / 2 + 0.01
            q = (m[0] + n[0] * ts, m[1] + n[1] * ts)
            achada = no_furo = None
            for laje, rl, contorno, vazios in self._nivel_lajes:
                if pg.ponto_no_poligono(q, contorno) == pg.FORA:
                    continue
                if all(pg.ponto_no_poligono(q, vz) == pg.FORA for vz in vazios):
                    achada = (laje, rl, contorno, vazios)
                    break
                no_furo = no_furo or (laje, rl, contorno, vazios)
            if achada is None and ate_o_furo:              # não há outra laje dentro do furo: o lado é o da laje furada
                achada = no_furo
            if achada is None:
                lance = self.lance_que_chega(pav, r, q, n, d, L) if com_lance else None
                if lance is not None:
                    do_lance = True
                    lados.append((lance.s[1] - lance.s[0], False, lance.h, math.inf, lance.s[1] - lance.s[0]))
                else:
                    lados.append(None)
                continue
            laje, rl, contorno, vazios = achada
            livre = math.inf
            if ate_o_furo:
                livre = min((livre_ate_o_furo(m, d, n, trecho, vz) for vz in vazios), default=math.inf) - r.b / 2
                livre = math.inf if porta else 0.0 if livre <= FURO_ENCOSTADO else livre
                vazios = []
            lajes_lados.append(laje.id)
            hf_laje = rl.espessura
            vao_nervuras = math.inf
            capa = float(getattr(getattr(rl, "nervura", None), "capa", 0.0) or 0.0)
            # D-2935 (OBRA-7, FOR*MSE.GRE): no Modelo VI a nervurada de capa 0,07 dá mesa à viga como no IV: meio vazio das nervuras
            com_capa = (rl.tipo == "Nervurada" and capa >= self.p("portico_mesa_capa_minima") - pg.TOL
                        and self.p("portico_mesa_nervurada_vi") >= 0.5)
            if rl.tipo != "Maciça" and not com_capa and getattr(self.ed, "modelo_estrutural", "IV") == "VI":
                # D-1415: no Modelo VI a treliçada e a nervurada de capa fina não dão mesa à viga, como o TQS V26 (vigas ao lado
                # delas retangulares no FOR000xMSE.GRE da OBRA-9 e da OBRA-10); a laje já está no pórtico (ADR-0016)
                fina = capa < self.p("portico_mesa_capa_minima") - pg.TOL
                if (capa > pg.TOL and self.p("portico_mesa_capa_nervurada") >= 0.5
                        and self.p("grelha_mesa_vi_na_flexao") >= 0.5):
                    # D-2985 (OBRA-10, VIGAS/RELGER.LST do TQS V26 em Modelo VI): sem mesa só na rigidez; a flexão usa a
                    # mesa da capa (Esp.LS 0,04, BCs 1,28 na V306), como no Modelo IV (D-2326b)
                    so_flexao_vi.append(len(lados))
                    fina_vi = fina_vi or fina
                elif self.p("portico_mesa_capa_fina_vi_retangular") >= 0.5 and fina:
                    # D-2046 (OBRA-9, FOR0001.POR do TQS V26 em Modelo VI): como no IV (D-1557), a capa fina de um lado
                    # deixa a viga RETANGULAR também do lado da maciça: as 82 barras de viga entre maciça e treliçada
                    # saem retangulares no .POR (V211 seção 40, 30×40, sem mesa), nenhuma em L
                    self.aviso("K2-MESA-TIPO", f"{v.nome}: laje {rl.tipo.lower()} de capa fina ao lado; sem mesa "
                               "colaborante dos dois lados no pórtico, como o TQS (D-2046)", v.id)
                    return [(0.0, 0.0), (0.0, 0.0)]
                else:
                    lados.append(None)
                    continue
            if (rl.tipo in ("Treliçada", *LAJES_DE_PAINEIS) and self.p("portico_mesa_capa_nervurada") >= 0.5
                    and self.p("grelha_mesa_trelicada_retangular") >= 0.5):
                # VI.11z5 (D-2326): com a mesa da capa ligada (a da grelha, `mesas_do_portico`), a treliçada deixa a viga
                # retangular dos dois lados, como o FOR0004M.GRE do TQS V26 na obra-padrão (V1, V2, V3, V5 e V6 do
                # Piso 2 ao lado da treliçada de capa 0,04, sem mesa); a nervurada segue com a capa (D-1056)
                # D-2326b: só na rigidez; a mesa da capa segue para a flexão da viga (o TQS dimensiona com o BCs do
                # RELGER, 0,90 na V5 do Piso 2, com a capa): a seção da barra fica T com a inércia da alma
                self.aviso("K2-MESA-TIPO", f"{v.nome}: laje {rl.tipo.lower()} ao lado; sem mesa colaborante na rigidez da "
                           "grelha, como o TQS (D-2326)", v.id)
                self._mesa_so_dimensionamento = True
            if rl.tipo != "Maciça":
                # S.3c (D-1056, 30/11/2026): laje nervurada ou treliçada ao lado: a mesa é a capa, como a grelha do TQS
                # V26 (Cobertura nervurada do Mod-Padrão; conferência na pasta privada)
                capa = float(getattr(getattr(rl, "nervura", None), "capa", 0.0) or 0.0)
                # D-1962 (OBRA-4, FOR0001.POR do TQS V26 em Modelo IV × VIGAS/RELGER.LST): a regra do TQS é pela
                # espessura da mesa, não pelo tipo da laje: as vigas da torre ao lado da nervurada PavPlus (capa 0,10,
                # Esp.LS 0,10) saem em T no pórtico com hf = 0,10 e I2 = 0,4·I(T) em 20 seções. Capa abaixo do limite
                # (a de 0,04 das treliçadas da OBRA-9, D-1557) deixa a viga retangular dos dois lados
                if self.p("portico_mesa_capa_nervurada") < 0.5 and capa < self.p("portico_mesa_capa_minima") - pg.TOL:
                    # D-1557 (OBRA-9, FOR0001.POR do TQS V26 em Modelo IV × VIGAS/RELGER.LST): o TQS usa uma espessura
                    # de mesa por vão (Esp.LS, a menor dos dois lados) e, quando ela é a capa de uma treliçada ou
                    # nervurada (0,04), a viga fica RETANGULAR no pórtico, mesmo com maciça do outro lado (V211 com a
                    # L208 maciça e a L207 treliçada: seção 42, I2 = 0,4·b·h³/12). Todas as vigas com Esp.LS 0,04 saem
                    # retangulares; as com Esp.LS ≥ 0,08 (maciças) saem em T
                    self.aviso("K2-MESA-TIPO", f"{v.nome}: laje {rl.tipo.lower()} ao lado; sem mesa colaborante dos "
                               "dois lados no pórtico, como o TQS (D-1557)", v.id)
                    return [(0.0, 0.0), (0.0, 0.0)]
                if capa <= pg.TOL:
                    self.aviso("K2-MESA-TIPO", f"{v.nome}: laje {rl.tipo.lower()} ao lado sem capa (ou "
                               "critério `portico_mesa_capa_nervurada` desligado); sem mesa colaborante desse lado", v.id)
                    lados.append(None)
                    continue
                hf_laje = capa
                vao_nervuras = self.vao_entre_nervuras(rl, d)
            desnivel = abs(r.dfs - rl.rebaixo)
            if pg.TOL < desnivel < hf_laje - pg.TOL and self.p("portico_mesa_laje_com_desnivel") < 0.5:
                # D-1856 (OBRA-8, VIGAS/RELGER.LST do TQS, 8 vigas em 3 plantas: V303/V307/V327/V330 do 04-TIPO_02
                # com a L301–L304 maciça de 15 cm rebaixada 10 cm, V230–V233 do 03-TIPO_01 com 12 cm a 10 cm): laje que
                # encosta na viga com o topo fora do topo dela não dá mesa no TQS (BCs = 0, Esp.LS = 0; seção retangular
                # no .POR, I2 = 0,4·b·h³/12). Antes a mesa ia inteira no topo da viga, como se a laje fosse rente
                self.aviso("K2-MESA-DESNIVEL", f"{v.nome}: laje {laje.nome} com o topo {desnivel * 100:.0f} cm fora do "
                           "da viga; sem mesa desse lado, como o TQS (D-1856)", v.id)
                lados.append(None)
                continue
            if desnivel >= hf_laje - pg.TOL:
                self.aviso("K2-MESA-DESNIVEL", f"{v.nome}: laje {laje.nome} não encosta na viga (desnível do topo ≥ "
                           f"{'capa' if rl.tipo != 'Maciça' else 'espessura'}); sem mesa desse lado", v.id)
                lados.append(None)
                continue
            fim = None
            for t0, t1 in gr._intervalos(m, n, (contorno, vazios + obst_vigas)):
                if t0 - pg.TOL <= ts <= t1 + pg.TOL:
                    fim = t1
            if fim is None:
                lados.append(None)
                continue
            q_fim = (m[0] + n[0] * fim, m[1] + n[1] * fim)
            folga = self.p_pav("grelha_folga_laje_viga", pav)
            vizinha = any(pg.distancia_ponto_segmento(q_fim, q0, q1) <= rr.b / 2 + folga + pg.TOL
                          for rr, ee in outras for q0, q1 in zip(ee, ee[1:]))
            distancia = max(0.0, fim - r.b / 2)
            if (rl.tipo == "Nervurada" and self.p("portico_mesa_nervurada_uni_retangular") >= 0.5
                    and getattr(getattr(rl.nervura, "forma", None), "tipo", "") == "unidirecional"):
                # D-2551 (VI.11e3e5): na grelha e no pórtico do TQS V26 a viga ao lado de nervurada unidirecional é
                # retangular (FOR0003M.GRE e FOR0001.POR da EST-OP-LAJES-UNI2), com a capa de 5 cm que na bidirecional
                # dá mesa (D-2307); a mesa da capa segue na flexão da viga (BCs do RELGER), como na treliçada (D-2326b).
                # Só a laje que daria mesa: a que não encosta na viga (desnível) não tira a mesa do outro lado
                self.aviso("K2-MESA-TIPO", f"{v.nome}: laje nervurada unidirecional ao lado; sem mesa colaborante na "
                           "rigidez, como o TQS (D-2551)", v.id)
                self._mesa_so_dimensionamento = True
            so_na_flexao = (rl.tipo in ("Treliçada", *LAJES_DE_PAINEIS) and self.p("portico_mesa_capa_nervurada") >= 0.5
                            and self.p("grelha_mesa_trelicada_retangular") >= 0.5) or (
                rl.tipo == "Nervurada" and self.p("portico_mesa_nervurada_uni_retangular") >= 0.5
                and getattr(getattr(rl.nervura, "forma", None), "tipo", "") == "unidirecional")
            if rl.tipo != "Maciça" and livre <= pg.TOL and not so_na_flexao:
                # furo encostado na viga: alma na rigidez, com a mesa da capa na flexão (BCs do RELGER), como acima
                self.aviso("K2-MESA-FURO", f"{v.nome}: furo da laje {laje.nome} encostado na viga; sem mesa colaborante "
                           "na rigidez, como o TQS (D-2734)", v.id)
                self._mesa_so_dimensionamento = so_na_flexao = True
            if so_na_flexao:
                livre = math.inf
            furo_na_viga = furo_na_viga or livre <= pg.TOL
            lados.append((distancia, vizinha, hf_laje, vao_nervuras, max(0.0, livre)))
        if (len(lajes_lados) == 2 and lajes_lados[0] == lajes_lados[1]
                and self.p("portico_mesa_mesma_laje_retangular") >= 0.5
                and not self.no_contorno_da_laje(lajes_lados[0], m, d, r.b)):
            # D-1966 (OBRA-4, FOR0001.POR do TQS V26 em Modelo IV): a viga com a MESMA laje dos dois lados (viga dentro
            # da laje) sai retangular no pórtico do TQS (V514, V522, V523 em todos os pisos tipo; 7 vigas a 6,43 m);
            # nenhuma viga assim com mesa
            # D-3910: só a viga que atravessa a laje; a que corre no contorno dela, com a laje dando a volta, tem as duas abas
            self.aviso("K2-MESA-MESMA-LAJE", f"{v.nome}: mesma laje dos dois lados; sem mesa colaborante no pórtico, "
                       "como o TQS (D-1966)", v.id)
            return [(0.0, 0.0), (0.0, 0.0)]
        if so_flexao_vi:
            macica = any(x is not None for i, x in enumerate(lados) if i not in so_flexao_vi)
            if macica and not fina_vi:                      # capa grossa: a rigidez fica com a mesa da maciça (D-1415)
                lados = [None if i in so_flexao_vi else x for i, x in enumerate(lados)]
                self._mesa_so_dimensionamento = False
            else:
                self._mesa_so_dimensionamento = True
        com = [x for x in lados if x is not None]
        # D-1557: uma espessura de mesa por vão, a menor dos lados com laje (Esp.LS do RELGER.LST do TQS)
        hf_vao = min((x[2] for x in com), default=0.0)
        lados = [None if x is None else (x[0], x[1], hf_vao, *x[3:]) for x in lados]
        if furo_na_viga:
            # D-2734: furo da maciça encostado na viga; a mesa zera dos dois lados (uma aba só por vão, D-2327)
            self.aviso("K2-MESA-FURO", f"{v.nome}: furo de laje encostado na viga; sem mesa colaborante no vão, como o "
                       "TQS (D-2734)", v.id)
            return [(0.0, 0.0), (0.0, 0.0)]
        saida, flexao = [], []
        for x in lados:
            if x is None:
                saida.append((0.0, 0.0))
                flexao.append((0.0, 0.0))
                continue
            distancia, vizinha, hf, vao_nervuras, livre = x
            if r.mesa == "Fixa" and r.mesa_largura:
                b = max(0.0, r.mesa_largura - r.b) / len(com)
            else:
                # D-1558: o TQS V26 não limita a mesa pela geometria da laje (OBRA-9 R02, OBRA-13, OBRA-11, OBRA-3: a
                # mesa do .POR é 0,1·a mesmo com a viga vizinha a menos de 2·0,1·a ou o bordo livre a menos de 0,1·a,
                # e passa até da distância livre); o critério `portico_mesa_meia_distancia` = 0 faz como ele (só
                # 0,1·a), 1 segue a NBR (0,5·b2 pela vizinha, b4 pelo bordo livre)
                if self.p("portico_mesa_meia_distancia") < 0.5:
                    limite = math.inf
                else:
                    limite = 0.5 * distancia if vizinha else distancia
                # D-3950: no TQS a largura máxima da viga só corta a mesa calculada; sem o limite da laje, a «Máxima» é
                # 0,1·a, não uma aba infinita (rigidez NaN, o pórtico não saía)
                ate_a_laje = r.mesa == "Máxima" and limite < math.inf
                if r.mesa == "Máxima" and not ate_a_laje:
                    self.aviso("K2-MESA-MAXIMA", f"{v.nome}: mesa «Máxima» limitada a 0,1·a de cada lado, como o TQS "
                               "(D-3950); para outra largura, use a mesa «Fixa»", v.id)
                b = min(limite if ate_a_laje else min(0.1 * a, limite), livre)
                b_flexao = b
                # D-1965: ao lado de nervurada, b1 ≤ 0,5·b2 com b2 = vão livre entre as nervuras paralelas à viga
                if vao_nervuras < math.inf and self.p("portico_mesa_nervurada_sem_vao") >= 0.5:
                    b = min(limite, livre, 0.5 * vao_nervuras)      # D-3910: o meio vazio, também no vão curto (0,1·a menor que ele)
                b = min(b, 0.5 * vao_nervuras)
                if self.p("portico_mesa_flexao_sem_meio_vazio") < 0.5:
                    b_flexao = min(b_flexao, 0.5 * vao_nervuras)       # D-3910: a da flexão nunca passa de 0,1·a (NBR 6118, 14.6.2.2)
            if b > pg.TOL and not 0 < hf < r.h:
                self.aviso("K2-MESA-ESPESSURA", f"{v.nome}: laje ao lado com espessura ≥ altura da viga; sem mesa "
                           "colaborante", v.id)
                b = b_flexao = 0.0
            if r.mesa == "Fixa" and r.mesa_largura:
                b_flexao = b
            saida.append((b, hf) if b > pg.TOL else (0.0, 0.0))
            flexao.append((b_flexao, hf) if b_flexao > pg.TOL else (0.0, 0.0))
        if r.mesa != "Fixa" and self.p("portico_mesa_menor_aba") >= 0.5:
            # VI.11z5 (D-2327): uma aba só por vão, a menor dos lados com laje, como a espessura (Esp.LS, D-1557): o TQS
            # V26 dá à V8 do Piso 2 da obra-padrão (maciça 0,1·a = 0,364 de um lado, nervurada com o meio vazio 0,2245
            # do outro) bf = 0,599 = 0,15 + 2·0,2245 no FOR0004M.GRE e no FOR0001.POR
            abas = [x[0] for x in saida if x[0] > pg.TOL]
            if len(abas) == 2:
                saida = [(min(abas), x[1]) for x in saida]
            abas = [x[0] for x in flexao if x[0] > pg.TOL]
            if len(abas) == 2:
                flexao = [(min(abas), x[1]) for x in flexao]
        # VI.11z36 (D-2363): o meio vazio da nervurada (D-1965) limita a mesa só na rigidez (.GRE e .POR); a flexão da
        # viga usa a mesa até 0,1·a, como o «BCs» do RELGER do TQS V26 (obra-padrão, Piso 2: V8 vão 1 0,88 = 0,15 +
        # 2·0,364 com bf 0,599 no .GRE; V5 vão 5 0,90; V1 vão 4 0,51; V4 vão 1 0,52. OBRA-4: vigas da torre ao lado
        # da PavPlus com BCs de 0,50 a 0,81 pelo vão, bf 0,425 fixo no .POR). Vai para `secao_da_barra` à parte
        self._abas_flexao = flexao
        if do_lance:
            # D-3878: a flexão é a da viga sem o lance, com a espessura e a largura só das lajes
            so_alma, self._mesa_so_dimensionamento, self._abas_flexao = self._mesa_so_dimensionamento, False, None
            so_lajes = self.abas(pav, v, r, eixo, sa, sb, fundidas, k, com_lance=False)
            self._so_alma_flexao = self._mesa_so_dimensionamento
            self._mesa_so_dimensionamento, self._abas_flexao = so_alma, self._abas_flexao or so_lajes
        return saida

    def lances_da_planta(self, pav) -> list:
        """Os lances que entram no pórtico do Modelo VI lançados nesta ocorrência da planta (D-3878); vazio com o critério em 0."""
        if self._nivel or getattr(self.ed, "modelo_estrutural", "IV") != "VI" or min(self.p("portico_vi_mesa_do_lance"), self.p("portico_vi_escadas")) < 0.5:
            return []
        if self._lances is None:
            from estructo.analitico import escadas_no_portico as ep
            self._lances = defaultdict(list)
            for g in ep.grupos(self.ed):
                for p in g.pecas:
                    if p.lance and not g.motivo:
                        self._lances[(p.planta, p.ocorrencia)].append(p)
        return self._lances.get((pav.id, self._ocorrencia), [])

    def lance_que_chega(self, pav, r, q, n, d, L):
        """D-3878 (FOR0004MSE.GRE do EST-OP-ESCADA e FOR0008MSE.GRE da OBRA-4, TQS V26 em Modelo VI): o lance de escada lançado na planta que chega
        à viga pela ponta é mesa dela na rigidez, qualquer que seja a cota da ponta. O TQS muda a seção a cada pedaço da viga; aqui o trecho entre
        apoios tem uma seção só, e conta quando os lances encostam em mais de metade dele. `q`: ponto a 1 cm da face da viga, no lado `n`, no
        meio do trecho, de direção `d` e comprimento `L`. O lance que corre ao longo da viga não conta. Critério `portico_vi_mesa_do_lance`."""
        if abs(r.dfs) > pg.TOL:
            return None
        encostados, trechos = [], []
        for p in self.lances_da_planta(pav):
            (ux, uy), (x, y) = p.u, q
            s, t = x * ux + y * uy, -x * uy + y * ux
            if (abs(n[0] * ux + n[1] * uy) < math.cos(math.radians(5.0)) or not p.s[0] <= s <= p.s[1]
                    or min(s - p.s[0], p.s[1] - s) > r.b):
                continue
            # abscissa ao longo da viga, a mesma para os dois sentidos do lance
            a, b = sorted((d[0] * -uy + d[1] * ux) * (w - t) for w in p.t)
            a, b = max(a, -L / 2), min(b, L / 2)
            if b - a > pg.TOL:
                encostados.append(p)
                trechos.append((a, b))
        soma, fim = 0.0, -math.inf                          # a união: lances um sobre o outro contam uma vez
        for a, b in sorted(trechos):
            soma, fim = soma + max(0.0, b - max(a, fim)), max(fim, b)
        return min(encostados, key=lambda p: p.h) if soma > L / 2 else None

    def compatibiliza_e_morre(self, est) -> bool:
        """D-3133: a estação é de um pilar de compatibilização (D-3853: ou de tração) que morre nesta ocorrência da planta
        sem apoiá-la, como na grelha. No nível auxiliar ele só passa, e a grelha do nível apoia nele."""
        if self._nivel:
            return False
        pilar = self.pilares_por_id.get(est.pilar_id)
        pav = next((p for p in self.ed.pavimentos if p.id == self._pav_id), None)
        if pilar is None or pav is None or not (so_compatibiliza(pav, pilar) or pendurado_na_viga(self.ed, pav, pilar)):
            return False
        trechos = trechos_do_pilar(self.ed, pilar)
        return bool(trechos) and (trechos[-1].topo.pavimento_id, trechos[-1].topo.indice) == (self._pav_id, self._ocorrencia)

    def no_contorno_da_laje(self, laje_id, m, d, b) -> bool:
        """D-3910: o trecho de viga de meio `m` e direção `d` corre sobre um lado do contorno da laje (até meia largura `b`)."""
        contorno = next(c for x, _rl, c, _v in self._nivel_lajes if x.id == laje_id)
        return any(pg.distancia_ponto_segmento(m, q0, q1) <= b / 2 and
                   abs(d[0] * (q1[1] - q0[1]) - d[1] * (q1[0] - q0[0])) <= 0.05 * math.dist(q0, q1)
                   for q0, q1 in zip(contorno, contorno[1:] + contorno[:1]) if math.dist(q0, q1) > pg.TOL)

    def meia_viga_na_ponta(self, v, eixo, s) -> float:
        """D-3151: meia largura da viga em que a ponta livre `s` do balanço termina; 0 sem viga nela."""
        q = _ponto_em(eixo, s)
        return max((rr.b / 2 for vid, rr, ee in self._nivel_faixas if vid != v.id
                    if any(pg.distancia_ponto_segmento(q, q0, q1) <= rr.b / 2 for q0, q1 in zip(ee, ee[1:]))), default=0.0)

    def abas_inferiores(self, v, r, eixo, sa, sb, abas) -> tuple[float, float, float]:
        """D-3151 (FOR0001.POR do TQS V22/V25 da OBRA-3, OBRA-11, OBRA-12 e OBRA-13, campos bf e hf inferiores da SECOES): a viga com a
        laje maciça encostada embaixo, fundo com fundo, tem mesa inferior. De cada lado com laje, b = 0,1·a (NBR 6118, 14.6.2.2),
        com `a` = trecho de momento negativo do vão, o que sobra do da mesa de cima: 0 no vão biapoiado, 0,25·ℓ com um apoio
        contínuo, 0,20·ℓ com dois (D-3153) e 2·ℓ no balanço, até a face de fora da viga da ponta. Com treliçada ou nervurada
        encostada do outro lado, nada na rigidez (OBRA-3, V901, vãos 2 a 6), só na flexão da viga (`_so_flexao_inf`, D-3153). Chamada logo
        depois de `abas`, que acha o vão. Devolve (esquerda, direita, espessura)."""
        nada = (0.0, 0.0, 0.0)
        self._so_flexao_inf = False
        b = 0.1 * self._a_inferior
        if b <= pg.TOL or r.mesa in ("Fixa", "Sem mesa") or self.p("portico_mesa_inferior") < 0.5:
            return nada
        p0, p1 = _ponto_em(eixo, sa), _ponto_em(eixo, sb)
        L = math.dist(p0, p1)
        if L <= pg.TOL:
            return nada
        m, d = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2), ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        lados = []
        for n in ((-d[1], d[0]), (d[1], -d[0])):            # esquerda, direita
            q = (m[0] + n[0] * (r.b / 2 + 0.01), m[1] + n[1] * (r.b / 2 + 0.01))
            aqui = [(laje.id, rl) for laje, rl, contorno, vazios in self._nivel_lajes if pg.ponto_no_poligono(q, contorno) != pg.FORA
                    and all(pg.ponto_no_poligono(q, vz) == pg.FORA for vz in vazios)]
            if any(rl.tipo != "Maciça" and rl.rebaixo < r.dfs + r.h - pg.TOL and rl.rebaixo + rl.espessura > r.dfs + pg.TOL
                   for _id, rl in aqui):
                self._so_flexao_inf = True                  # nervurada ou treliçada encostada: retangular, como em cima (D-1557)
            lados.append(next(((ident, rl.espessura) for ident, rl in aqui
                               if rl.tipo == "Maciça" and abs(r.dfs + r.h - rl.rebaixo - rl.espessura) <= MESMO_FUNDO), None))
        com = [x for x in lados if x is not None]
        if not com or len(com) == 2 and com[0][0] == com[1][0] and self.p("portico_mesa_mesma_laje_retangular") >= 0.5:
            return nada
        hf = min(x[1] for x in com)
        if hf + max(x[1] for x in abas) >= r.h - pg.TOL:    # a laje é da altura da viga
            return nada
        return tuple(b if x is not None else 0.0 for x in lados) + (hf,)

    def vao_entre_nervuras(self, rl, d) -> float:
        """D-1965 (OBRA-4, FOR0001.POR do TQS V26 em Modelo IV, SECOES campos 11/12): ao lado da nervurada PavPlus
        (intereixo 0,61, vazios 0,485 embaixo e 0,455 em cima, capa 0,10) a mesa do pórtico é bw + 0,235 por lado em
        TODAS as vigas da torre, qualquer que seja o vão (19/45, 19/50, 19/60 e 19/100 com bf 0,425; dos dois lados
        0,66; 15/50 0,385; 14/30 0,375; 6,43 a 55,39 m): 0,235 = 0,5·(0,485 + 0,455)/2, a regra b1 ≤ 0,5·b2 da NBR 6118,
        14.6.2.2, com b2 = distância livre entre as faces das nervuras paralelas à viga (média do vazio embaixo e em
        cima). Nervuras paralelas à viga: as da direção da fôrma (ângulo da nervura) mais perto da viga; sem nervura
        nessa direção (unidirecional atravessada), sem limite. `portico_mesa_nervura_meio_vazio` = 0 desliga."""
        if self.p("portico_mesa_nervura_meio_vazio") < 0.5:
            return math.inf
        if rl.tipo == "Treliçada" and self.p("portico_mesa_trelicada_sem_vazio") >= 0.5:
            # VI.11x (D-2318, obra-padrão, Piso 2, RELGER e VGESFS do TQS V26): ao lado da treliçada (vigotas a 0,42,
            # vazio 0,33, capa 0,04) a mesa vai até 0,1·a sem o limite de meio vazio: V5 vão 1 BCs 0,90 = 0,15 +
            # 2·0,375 (a = 0,75·5,0), V1 vão 1 0,50, V6 vão 2 0,88; com o limite, 0,165 do lado da treliçada
            return math.inf
        nerv = getattr(rl, "nervura", None)
        forma = getattr(nerv, "forma", None)
        if forma is None:
            return math.inf
        ang = math.radians(getattr(nerv, "angulo", 0.0) or 0.0)
        ao_longo_de_x = (abs(d[0] * math.cos(ang) + d[1] * math.sin(ang))
                         >= abs(-d[0] * math.sin(ang) + d[1] * math.cos(ang)))
        if ao_longo_de_x:          # nervuras que correm em x da fôrma: vazio medido em y (`formas_nervura`)
            inter, vi, vs = forma.intereixo_x, forma.vazio_inferior_x, forma.vazio_superior_x
        else:
            inter, vi, vs = forma.intereixo_y, forma.vazio_inferior_y, forma.vazio_superior_y
        if inter <= pg.TOL or vi + vs <= pg.TOL:
            return math.inf
        return (vi + vs) / 2

    def laje_ao_lado(self, r, eixo, sa, sb) -> bool:
        """Há laje (de qualquer tipo) encostada na viga, de algum lado, em algum ponto da barra (diafragma, P16)."""
        p0, p1 = _ponto_em(eixo, sa), _ponto_em(eixo, sb)
        L = math.dist(p0, p1)
        if L <= pg.TOL or not self._nivel_lajes:
            return False
        d = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        for f in (0.1, 0.25, 0.5, 0.75, 0.9):
            m = _ponto_em(eixo, sa + f * (sb - sa))
            for n in ((-d[1], d[0]), (d[1], -d[0])):
                q = (m[0] + n[0] * (r.b / 2 + 0.01), m[1] + n[1] * (r.b / 2 + 0.01))
                if any(pg.ponto_no_poligono(q, c) != pg.FORA and all(pg.ponto_no_poligono(q, vz) == pg.FORA
                                                                     for vz in vazios)
                       for _l, _r, c, vazios in self._nivel_lajes):
                    return True
        return False

    def transicao(self, est) -> bool:
        """O nó é a base de um pilar que nasce em viga (a viga passa contínua por baixo dele)."""
        pilar = self.pilares_por_id.get(est.pilar_id)
        return pilar is not None and pilar.nasce_em == "Viga" and self.base_pilar.get(pilar.id) == est.pilar_no

    def no_apoio_na_planta(self, est) -> bool:
        """IP.1 (D-1370, .POR do TQS: a barra da viga chega direto ao nó do apoio, sem o trecho flexível P1): o nó é
        de um apoio elástico na planta (pilar sem lance, sem Σ(1/Lᵢ) para a fórmula)."""
        return getattr(self.pilares_por_id.get(est.pilar_id), "apoio_na_planta", False)

    def modo_inercia_lateral(self) -> int:
        """Inércia lateral das vigas, critério `portico_inercia_lateral_vigas` resolvido: 0 = a da seção × P16 (vigas
        com laje), 1 = a da alma retangular h·bw³/12 sem redução nem P16 (D-1816, Modelo VI), 3 = o P16 como inércia
        fixa em m⁴ nas vigas com laje (D-1936, Modelo IV); 2 = pelo modelo (VI → 1, IV → 3)."""
        modo = round(self.p("portico_inercia_lateral_vigas"))
        if modo == 2:
            return 1 if getattr(self.ed, "modelo_estrutural", "IV") == "VI" else 3
        return modo

    def inercia_lateral_da_alma(self) -> bool:
        """D-1816: a inércia lateral das vigas é a da alma retangular (h·bw³/12, sem redução nem P16)?"""
        return self.modo_inercia_lateral() == 1

    def p1_eixo_fora(self) -> bool:
        """D-1811: a viga com o eixo fora da seção do pilar ganha a mola P1 (de lado)? Critério `portico_p1_eixo_fora`:
        0 não (D-1528), 1 sim, 2 pelo modelo estrutural (Modelo VI sim, Modelo IV não)."""
        modo = round(self.p("portico_p1_eixo_fora"))
        if modo == 2:
            return getattr(self.ed, "modelo_estrutural", "IV") == "VI"
        return modo == 1

    def mola_p1(self, est, eixo, viga, s, material_viga: str | None = None, andar: tuple = ()) -> ct.MolaLigacao:
        """S.3f (P1; CT-D1, rodadas D1-0 e D1-1 no TQS V26.8.42, campos da barra de ponta no .POR; D-183, D-188): a
        ligação viga–pilar flexibilizada é um trecho de 0,10 m na ponta da viga com a inércia à flexão vertical
            I = 0,75·Leqv·Capo³/12·Σ(1/Lᵢ)/REDMOL·(E_grelha/E_pórtico),
        Leqv = mín(LEPMOV·bw; Lapo), Capo = dimensão do pilar na direção da viga, Lapo = a perpendicular, Σ(1/Lᵢ) dos
        lances do pilar que chegam ao nó (abaixo e acima, só os do próprio pilar, D-4234), E_grelha/E_pórtico = 1/portico_fator_modulo (a grelha usa
        Ecs, D-261). O 0,75 e o 0,10 são medidos (todos os apoios do CT-D1 batem), sem fonte escrita do TQS. Pilar sem
        pilar poligonal (L, U, T): Capo e Lapo pelas cordas no apoio (D-375, como a mola G7); viga inclinada em pilar
        retangular pelas cordas (T.1b3, D-795). De lado, Leqv = Lapo (D-4236); na sapata, as medidas do topo dela (D-4237)."""
        from estructo.analitico import grelha as gr          # (import aqui: a grelha importa este módulo)
        lepmov, redmol = self.p("portico_lepmol"), self.p("portico_redmol")
        texto = "P1: trecho de 0,10 m com a inércia do pilar equivalente (medida no CT-D1, D-188)"
        sem = ct.MolaLigacao(texto, lepmov, redmol)
        t = gr._direcao_em(eixo, s) or (1.0, 0.0)
        n = (-t[1], t[0])
        poli = list(est.fundacao or est.poligono)         # D-4237: na sapata, o pilar equivalente é o topo dela
        if len(poli) < 3:
            return sem
        cx, cy = pg.centroide(poli)
        locais = [((x - cx) * t[0] + (y - cy) * t[1], (x - cx) * n[0] + (y - cy) * n[1]) for x, y in poli]
        inclinada = gr._inclinacao_no_retangulo(poli, t)
        cordas = None
        circular = getattr(self.pilares_por_id.get(est.pilar_id), "forma", "") == "Circular" and not est.fundacao
        de_lado = bool(getattr(est, "eixo_fora", False)) and not est.fundacao
        if de_lado:
            inclinada = None             # D-1811: de lado, a caixa do pilar nos eixos da viga (sem cordas)
        if not circular and not de_lado and not gr._eh_retangulo(poli):
            # D-375: pilar poligonal (L, U, T): Capo e Lapo pelas cordas no apoio, a mesma regra da mola G7 da grelha
            # (`grelha.cordas_no_apoio`). Conferido no .POR do TQS V26 (29/11/2026): com o Capo e o Lapo do GREFOR.LST a
            # inércia do trecho de 0,10 m bate com 0,75·Leqv·Capo³/12·Σ/REDMOL·(E_grelha/E_pórtico) na L e na U
            cordas = gr.cordas_no_apoio(poli, _ponto_em(eixo, s), t)
            if cordas is None:
                self.aviso("K2-P1-SEM-FORMULA", f"{viga.nome} no {est.pilar_nome}: o eixo da viga não corta o pilar "
                           "poligonal; trecho flexível P1 sem fórmula (D-375), o solver bloqueia", est.pilar_id)
                return sem
        # U.11d: as barras das lâminas de um trecho têm os mesmos nós; o lance conta uma vez
        # D-1814 (OBRA-9, .RSX do TQS V22): na mudança de seção o lance de cima sai do nó do pilar pelo elo rígido
        # (D-1812); ele também chega à ligação e conta no Σ(1/Lᵢ) (P22: V252, V218 e V219 com 2,12 × a mola de um lance só)
        # D-1967 (OBRA-4, FOR0001.POR do TQS V26: P5, P6 e P10 com patamar da escada a meia altura): o TQS conta o lance
        # INTEIRO entre plantas, não a barra partida no nível auxiliar (V406 no P5: Σ = 2/3,06, não 2/1,53, 80 ligações
        # com 0,5 × a mola); no nó do nível auxiliar, os lances do nó do topo (V901 a 53,76: 1/3,06 + 1/3,26)
        inteiro = self.p("portico_p1_lance_inteiro") >= 0.5
        no_p1 = self.p1_no_do_auxiliar.get(est.pilar_no, est.pilar_no) if inteiro else est.pilar_no
        nos_pilar = {no_p1} | {b.no_i if b.no_j == no_p1 else b.no_j for b in self.barras
                               if b.tipo == "elo_rigido" and no_p1 in (b.no_i, b.no_j)
                               and b.origem[0].motivo == "mudanca_secao"}
        no_apoio = [b for b in self.barras if nos_pilar & {b.no_i, b.no_j} and b.origem[0].motivo == "lance_pilar"]
        # D-4234 (OBRA-15, FOR*MSE.GRE do TQS V25): só os lances do próprio pilar do apoio; o que nasce no topo dele não conta
        no_apoio = [b for b in no_apoio if b.origem[0].elemento_id == est.pilar_id] or no_apoio
        lances = [(self.p1_lance_da_barra.get((a, b)) if inteiro else None) or math.dist(self.xyz(a), self.xyz(b))
                  for a, b in {(b.no_i, b.no_j) for b in no_apoio}]
        lances_mat = {b.material_id for b in no_apoio}
        soma = sum(1.0 / L for L in ([est.fundacao_lance] if est.fundacao else lances) if L > pg.TOL)
        if soma <= 0.0:
            return sem
        if not est.fundacao:
            soma = self._soma_no_pavimento_repetido(no_apoio, self.xyz(no_p1)[2], andar) or soma
        capo = max(u for u, _w in locais) - min(u for u, _w in locais)
        lapo = max(w for _u, w in locais) - min(w for _u, w in locais)
        if inclinada is not None and self.p("portico_p1_inclinada_corda_eixo") >= 0.5:
            # D-1969 (OBRA-4, FOR0001.POR do TQS V26: P18 95 × 25 com a viga 14/30 a 22° em 5 pisos, P20, P409 e P934):
            # na viga inclinada em relação aos lados do pilar retangular o TQS toma Capo e Lapo pelas cordas no apoio
            # com o EIXO REAL da viga (a regra D-375 do poligonal, `grelha.cordas_no_apoio`), não pelas cordas da
            # D-795 pelo centro: 13 de 13 ligações inclinadas da obra batem com o .POR (antes P18 1,83 ×, P20 34 ×)
            cordas_inc = gr.cordas_no_apoio(poli, _ponto_em(eixo, s), t)
            if cordas_inc is not None:
                capo, lapo = cordas_inc
                self.aviso("K2-P1-INCLINADA", f"{viga.nome} no {est.pilar_nome}: viga a "
                           f"{math.degrees(math.acos(min(1.0, inclinada[0]))):.1f}° do lado do pilar; trecho flexível "
                           f"P1 com Capo × Lapo = {capo:.3f} × {lapo:.3f} m pelas cordas no eixo da viga (D-1969, "
                           "como o TQS V26)", est.pilar_id)
                inclinada = None
        if inclinada is not None:
            # T.1b3 (D-795, hipótese a confirmar no TQS): as cordas do pilar ao longo e através da viga, a regra que a
            # D-794 mediu para a mola G7 no GREFOR.LST (P13 19 × 30, viga a 33,4°)
            cos_phi, a_t, a_n = inclinada
            sin_phi = math.sqrt(max(0.0, 1.0 - cos_phi ** 2))
            capo = min(a_t / cos_phi, a_n / sin_phi if sin_phi > 1e-12 else math.inf)
            lapo = min(a_n / cos_phi, a_t / sin_phi if sin_phi > 1e-12 else math.inf)
            self.aviso("K2-P1-INCLINADA", f"{viga.nome} no {est.pilar_nome}: viga a "
                       f"{math.degrees(math.acos(cos_phi)):.1f}° do lado do pilar; trecho flexível P1 com Capo e Lapo pelas "
                       "cordas do pilar (hipótese da D-795, medida só na grelha, D-794)", est.pilar_id)
        if cordas is not None:
            capo, lapo = cordas
            self.aviso("K2-P1-CORDAS", f"{viga.nome} no {est.pilar_nome}: trecho flexível P1 com Capo × Lapo = "
                       f"{capo:.3f} × {lapo:.3f} m pelas cordas do pilar no apoio (regra medida no TQS V26, D-375)",
                       est.pilar_id)
        secao_cheia = None
        if circular and self.p("portico_p1_corda_circular") >= 0.5 and self.p("portico_p1_circular_poligono") >= 0.5:
            # D-3912 (OBRA-9, GREFOR.LST e FOR*MSE.GRE do TQS V25, P26 Ø 40 em três plantas): o círculo é o polígono de 16
            # lados do TQS e a regra é a do pilar poligonal (D-375), com Capo e Lapo pelas cordas no apoio: a V16 e a V3, a
            # 14,8 cm do centro, saem no GREFOR com Lapo = 0,40 e Capo = 0,263 (a D-2044, medida com LEPMOL 1,5, dava o mesmo).
            # A viga que passa ao lado do círculo (V2, V13, V207 e V211, bw de 19 a 30) não tem apoio no GREFOR e a P1 dela é a
            # do pilar inteiro: a inércia do polígono no lugar de Leqv·Capo³/12, a mesma para todas (as seis batem a 0,6 %)
            poli16 = circulo_de_16_lados(poli)      # o do desenho tem a área do círculo (D-81)
            corda = gr.cordas_no_apoio(poli16, _ponto_em(eixo, s), t)
            de_lado = False
            if corda is not None:
                capo, lapo = corda
            else:
                secao_cheia = 16 / 24.0 * math.dist(poli16[0], (cx, cy)) ** 4 * math.sin(math.pi / 8) * (2 + math.cos(math.pi / 8))
            self.aviso("K2-P1-CIRCULAR", f"{viga.nome} no {est.pilar_nome}: trecho flexível P1 " + (
                f"com Capo × Lapo = {capo:.3f} × {lapo:.3f} m pelas cordas do pilar circular" if secao_cheia is None else
                "com a inércia da seção do pilar circular (a viga passa ao lado dele)") + " (D-3912)", est.pilar_id)
        elif circular and not de_lado and self.p("portico_p1_corda_circular") >= 0.5:
            # D-2044 (OBRA-9, .RSX do TQS V22 em Modelo VI, caso VTN): a V16 (19/50) passa com o eixo a 14,8 cm do centro
            # do P26 (Ø 40). Pelos giros da ponta da viga e do nó (barra 223 no Térreo, 13,0 kN·m com 0,266 mrad; barra 25
            # no Subsolo) a mola é a de um pilar com Capo = Lapo = a corda do círculo no eixo da viga, 2·√(0,20² −
            # 0,148²) = 0,269 (3,5 × mais flexível que com o diâmetro; a razão entre a P1 do P26 e a do P23 no mesmo
            # pórtico bate a 1 %). Viga pelo centro: a corda é o diâmetro, nada muda
            corda = gr.cordas_no_apoio(poli, _ponto_em(eixo, s), t)
            if corda is not None and corda[0] < max(capo, lapo) - 1e-6:
                capo = lapo = corda[0]
                self.aviso("K2-P1-CORDA-CIRCULAR", f"{viga.nome} no {est.pilar_nome}: eixo fora do centro do pilar "
                           f"circular; trecho flexível P1 com Capo = Lapo = corda {corda[0]:.3f} m (D-2044)", est.pilar_id)
        if de_lado:
            # D-1811 (OBRA-9, .RSX do TQS V22 em Modelo VI, caso VTN): a V211 (30/40) passa 1 cm fora do P12 (14 × 40,
            # 40 ao longo da viga). A ponta dela gira 2,98 mrad e o pilar 0,10; o momento que passa (18,6 kN·m) dá
            # K = 6,46·10³ kN·m/rad, a P1 com Capo = 0,14 (o lado PERPENDICULAR à viga, a direção do ramo rígido) e
            # Lapo = 0,40: 0,75·min(1,5·0,30; 0,40)·0,14³/12·Σ(1/Lᵢ)/1,1 = 3,65·10⁻⁵ m⁴ (medido 3,65·10⁻⁵). A V205, com o
            # eixo dentro do mesmo pilar, bate com a P1 de sempre (1,92·10⁻⁵)
            # D-4230 (OBRA-15, FOR*MSE.GRE do TQS V25): Capo e Lapo de lado são o B e o H da seção como lançada, sem o giro. A V902
            # chega ao P25 (19 × 60 girado 90°) e ao P27 (50 × 19 girado 180°) do mesmo jeito, ao longo do lado maior e fora
            # da seção: 1,04·10⁻⁴ com Capo = 0,19 no P25 e 7,19·10⁻⁴ com Capo = 0,50 no P27. No P12 da OBRA-9 o B é o 14
            lados = self.secao_lancada(est) if self.p("portico_p1_de_lado_secao_lancada") >= 0.5 else None
            capo, lapo = lados or (lapo, capo)
            self.aviso("K2-P1-DE-LADO", f"{viga.nome} no {est.pilar_nome}: eixo fora da seção, ligação com a mola P1 "
                       f"de lado (Capo × Lapo = {capo:.3f} × {lapo:.3f} m, como o Modelo VI do TQS, D-1811)", est.pilar_id)
        # D-4236 (OBRA-15, FOR*MSE.GRE do TQS V25): de lado vale o Lapo inteiro, sem o limite LEPMOV·bw
        leqv = lapo if de_lado else min(lepmov * viga.b, lapo)
        secao = leqv * capo ** 3 / 12.0 if secao_cheia is None else secao_cheia
        inercia = self.p("portico_p1_fator_inercia") * secao * soma / redmol / self.p("portico_fator_modulo")
        # C3 (D-1661, .POR do TQS V22 da OBRA-3, pilares C30 e vigas C40): a mola é a rigidez do PILAR equivalente; o
        # trecho de 0,10 m fica com o material da viga, então a inércia leva Ecs(pilar)/Ecs(viga). As 232 ligações da
        # OBRA-3 saem do .POR com 0,842 = Ecs(C30)/Ecs(C40) (NBR 6118:2023 8.2.8) da fórmula; na OBRA-2 (tudo C30), 1
        inercia *= self.razao_modulos(lances_mat, material_viga)
        if getattr(self.ed, "modelo_estrutural", "IV") == "VI":
            # D-2597: no Modelo VI as vigas ligam ao pilar pela P1 do superelemento, com o Eci do pilar
            inercia *= fator_p1_superelemento(min((self.materiais[m].fck for m in lances_mat if m in self.materiais),
                                                  default=0.0), self.p)
        return ct.MolaLigacao(texto, lepmov, redmol, True, comprimento=self.p("portico_p1_comprimento"), inercia=inercia,
                              fator_torcao=self.p("portico_p1_fator_torcao"))         # D-188, 29/11/2026

    def _soma_no_pavimento_repetido(self, no_apoio: list, z: float, andar: tuple) -> float:
        """D-3942 (FOR0004MSE.GRE da EST-SONDA-ESCADA-R2, TQS V26.8, Tipo × 2 que é o último pavimento): no Modelo VI a P1 da viga
        vem do superelemento da planta, um só para as repetições, e tem o Σ(1/Lᵢ) da grelha dela: o pé-direito do tipo dos dois
        lados (D-183), também na última repetição, onde o pilar morre (D-2591). I = 2,813·10⁻⁴ m⁴ nos dois andares (30 × 30, C50,
        h = 3,40 m), o dobro do Σ = 1/h do último. 0 fora desse caso (vale a soma dos lances)."""
        if not andar or getattr(self.ed, "modelo_estrutural", "IV") != "VI" or getattr(andar[0], "repeticoes", 1) <= 1:
            return 0.0
        pav, inst = andar
        meios = [(self.xyz(b.no_i)[2] + self.xyz(b.no_j)[2]) / 2.0 for b in no_apoio]
        abaixo, acima = any(m < z for m in meios), any(m > z for m in meios)
        continua = acima or (abaixo and inst.indice > 1)
        return (abaixo + continua) / float(pav.pe_direito)

    def secao_lancada(self, est) -> tuple[float, float] | None:
        """D-4230: B e H do retângulo do pilar no apoio, na ordem em que a seção foi lançada; None se ele não é retangular."""
        from estructo.analitico import grelha as gr          # (import aqui: a grelha importa este módulo)
        if len(est.poligono) != 4 or not gr._eh_retangulo(list(est.poligono)):
            return None
        pilar = self.pilares_por_id.get(est.pilar_id)
        for lance in pilar.lances if pilar is not None else ():
            caixa = caixa_do_pilar(pilar, lance)
            # o lance deste apoio, pelos lados e pelo giro (o pilar inclinado desloca o contorno)
            if len(caixa) == 4 and all(
                    math.dist([a - b for a, b in zip(p, caixa[0])], [a - b for a, b in zip(q, est.poligono[0])]) <= 1e-3
                    for p, q in zip(caixa, est.poligono)):
                return float(lance.b), float(lance.h)
        return None

    def ligacao_de_aco(self, viga, est) -> bool:
        """MET.20b2 (D-3072): a viga ou o pilar é de aço: a barra vai até o eixo do pilar, sem os trechos do concreto."""
        return bool(viga.perfil) or aco.de_aco(self.pilares_por_id.get(est.pilar_id))

    def razao_modulos(self, materiais_pilar, material_viga) -> float:
        """D-1661: Ecs do pilar / Ecs do material da viga (NBR 6118:2023 8.2.8; o αE do agregado e o fator do pórtico
        são os mesmos nos dois e se cancelam). Lances do pilar com fck diferentes: o menor (o mais flexível, a favor do
        momento positivo da viga); sem material conhecido, 1."""
        from estructo.normas import materiais_6118 as m6118
        fcks = [self.materiais[m].fck for m in materiais_pilar if m in self.materiais]
        if not fcks or material_viga not in self.materiais:
            return 1.0
        return m6118.modulo_secante(min(fcks)) / m6118.modulo_secante(self.materiais[material_viga].fck)

    def ligacao(self, est, eixo, viga, z, s_apoio, sentido, s_vizinho, tipo_vizinho="pilar"):
        """Offset da ponta da barra no pilar: do nó do pilar ao começo do trecho deformável (seção 5)."""
        # viga de transição (D-51): contínua sob o pilar que nasce nela, sem trecho rígido nem mola
        rigido = self.p("portico_trecho_rigido") >= 0.5 and viga.apoia_pilar_pelas_faces and not self.transicao(est) \
            and not self.ligacao_de_aco(viga, est)
        s = s_apoio
        base = "eixo_pilar"
        poligono = est.fundacao or est.poligono          # D-3121: na planta da fundação, o contorno do bloco
        if rigido:
            face = _saida_do_poligono(eixo, poligono, s_apoio, sentido)
            extensao = abs(face - s_apoio) - self.p("portico_trecho_rigido_fracao_h") * viga.h
            if extensao <= pg.TOL:
                extensao = 0.0
                if abs(face - s_apoio) > pg.TOL:
                    self.aviso("K2-TRECHO-NULO", f"{viga.nome} no {est.pilar_nome}: trecho rígido nulo (a fração da "
                               "altura da viga passa da face do pilar)", est.pilar_id)
            limite = abs(s_vizinho - s_apoio) / 2
            vizinho = _ponto_em(eixo, s_vizinho)
            if est.na_sapata and tipo_vizinho != "pilar" and (
                    pg.ponto_no_poligono(vizinho, list(poligono)) != pg.DENTRO or min(
                        pg.distancia_ponto_segmento(vizinho, a, b) for a, b in zip(poligono, poligono[1:] + poligono[:1])) <= JUNTAR_ESTACOES):
                # D-4237 (as vigas V1 a V4 da OBRA-15 têm um vértice bem no contorno da sapata): a viga ou o vértice vizinho, fora
                # da sapata, não tem trecho rígido e não divide o vão com ela
                limite = extensao
            s = s_apoio + sentido * min(extensao, limite)
            base = "altura_viga"
            # D-1554 (OBRA-4, núcleos P8/P9 no .POR do TQS V26: V409, V410, V411 e V425): a viga desenhada até a face
            # (ou pouco dentro dela) também tem o trecho deformável até a face menos a fração da altura, entrando no
            # pilar além do ponto desenhado; não passa do eixo da parede em que entra (meio da corda do eixo da viga
            # dentro do pilar, a partir da face)
            alvo = face - sentido * self.p("portico_trecho_rigido_fracao_h") * viga.h
            # D-1968 (OBRA-4, FOR0001.POR do TQS V26: V523 no P13 28/150, desenhada até a face y = 47,83, barra
            # deformável a partir de 47,68 = face − 0,3·0,50): no pilar retangular também, critério
            # `portico_trecho_rigido_face_retangular` (0 = só no poligonal, a regra da D-1554)
            # (só com a viga desenhada até a face: a ponta dentro do retangular, como a viga que dobra no vértice da
            # D-1932, segue no ponto desenhado até medir no TQS)
            na_face = abs(face - s_apoio) <= pg.TOL and self.p("portico_trecho_rigido_face_retangular") >= 0.5
            # D-2043 (OBRA-9, FOR0001.POR do TQS V22, nó 297: a V219 14/50 começa 10 cm dentro da face do pilar 34 × 40 e
            # a barra 645 sai com o offset 0,05 = 0,20 − 0,3·0,50): a ponta desenhada dentro do retangular, antes da face
            # menos a fração da altura, também; critério `portico_trecho_rigido_ponta_dentro_retangular`
            dentro = abs(face - s_apoio) > pg.TOL and self.p("portico_trecho_rigido_ponta_dentro_retangular") >= 0.5
            if (na_face or dentro or len(poligono) > 4) and (s_apoio - alvo) * sentido > pg.TOL:
                meio = face - sentido * _corda_no_poligono(eixo, poligono, face, -sentido) / 2
                s = alvo if (alvo - meio) * sentido >= 0.0 else meio
                s = s if (s - s_apoio) * sentido <= limite else s_apoio + sentido * limite
        x, y = _ponto_em(eixo, s)
        nx, ny, nz = self.xyz(est.pilar_no)
        ident = self.offset(est.pilar_no, (x - nx, y - ny, z - nz), base, (x, y, z), "ligacao_viga_pilar")
        return s, ident

    # --- encontros de vigas: elo rígido quando os nós não coincidem ----------------------------------------------
    def faixas_de_laje(self) -> None:
        """S.11e3d (D-1050): pilar sem viga no piso (laje lisa ou laje sem viga até o pilar) fica preso no plano do
        piso por faixas da laje, como no pórtico do Modelo IV do TQS (no R2 da ponte, 30/11: os pilares internos do
        1º piso, só com laje, ligados por barras fictícias de laje rígidas no plano). Sem elas o nó do pilar fica solto
        no plano e a linha de pilares vira um pilar de dois andares, mais rígido no pé.

        Regra (hipótese D-1050, a mais próxima do TQS sem copiar números dele): na ocorrência de planta com laje, o nó
        do pilar a que nenhuma barra de outro elemento chega e que está na laje ganha até duas faixas até os nós de
        pilar já presos da mesma planta (o mais perto e, se houver, o mais perto numa direção a mais de 45° da
        primeira), com o caminho sobre a laje (nove pontos do segmento, todos em laje); depois de ligado, ele também serve de apoio aos seguintes (ordem por
        x e y). Planta só com pilares soltos: o primeiro é a semente. Seção da faixa: o painel da laje no plano, largura
        igual ao comprimento da faixa e espessura da laje (A = L·h, Iz = h·L³/12, flexão no plano do piso); fora do
        plano nada (Iy = J = 0: a flexão da laje é da grelha, não do pórtico). Com o diafragma por nó mestre ligado
        (Q3 (a)) os nós já ficam no plano do mestre e não há faixa."""
        if self.p("portico_faixa_laje_pilar_solto") < 0.5 or self.p("portico_diafragma_mestre_escravo") >= 0.5:
            return
        pavs = {p.id: p for p in self.ed.pavimentos}
        # IP.2 (D-1371): o apoio só vertical da base do pilar que nasce em laje não prende o plano
        apoiados = {v.no for v in self.vinculos if any(v.restricoes[:2]) or any(g in ("UX", "UY") for g, _k in v.molas)
                    or (v.mola_regra is not None and v.mola_regra.regra != "laje_IP2i")}   # IP.2i: só Z e giros
        por_no: dict[str, set[str]] = defaultdict(set)
        for b in self.barras:                             # todas as origens: o elo guarda as dos dois elementos
            for n in (b.no_i, b.no_j):
                por_no[n] |= {o.elemento_id for o in b.origem}
        for c in self.cascas:                             # S.7d: muro integrado (casca) também prende o nó
            for n in c.nos:
                por_no[n] |= {o.elemento_id for o in c.origem}
        rot = (False,) * 6
        mods = tuple((c, (1.0, 1.0, 1.0, 1.0)) for c in ("ELS", "ELU_horizontal", "ELU_vertical"))
        ilha_max = int(round(self.p("portico_faixa_ilha_max_pilares")))
        raiz = self._grupos_sem_pilares() if ilha_max > 0 else None
        for inst in self.instancias:
            pav = pavs[inst.pavimento_id]
            lajes = []
            for laje in sorted(pav.lajes, key=ordem_estavel):
                r = pt.ler(laje, pav.id, inst.indice)
                if len(r.contorno) < 3 or getattr(r, "nivel_auxiliar", 0):
                    continue                              # K.9a2: o patamar no nível auxiliar não é o piso
                vazios = [[tuple(map(float, q)) for q in f] for f in r.furos if len(f) >= 3]
                vazios += [[tuple(map(float, q)) for q in ra.contorno] for ra in (pt.ler(a, pav.id, inst.indice)
                                                                                     for a in pav.aberturas)
                           if ra.laje_id == laje.id and len(ra.contorno) >= 3]
                lajes.append((laje, float(r.espessura), [tuple(map(float, q)) for q in r.contorno], vazios))
            if not lajes:
                continue

            def na_laje(ponto):
                for laje, h, contorno, vazios in lajes:
                    if pg.ponto_no_poligono(ponto, contorno) != pg.FORA and not any(
                            pg.ponto_no_poligono(ponto, v) == pg.DENTRO for v in vazios):
                        return laje, h
                return None

            nivel = self.pilares_no_nivel.get((pav.id, inst.indice), [])
            ilha = self._pilares_em_ilha(nivel, por_no, raiz, ilha_max, apoiados) if raiz else set()
            poligonos = {no: [tuple(map(float, q)) for q in (pol or ())] for _p, no, pol in nivel}
            soltos, presos = [], []
            ilha_na_laje: dict = {}                    # D-2211: raiz da ilha → (laje, espessura) de um pilar dela
            if ilha and self.p("portico_faixa_ilha_fora_da_laje") >= 0.5:
                # D-2211 (VI.10d8m, OBRA-4, FOR0001.POR do TQS V26): o pilar da ilha fora da laje (P970 14/30, no vazio
                # junto ao núcleo, a 6,43 m) também ganha as duas barras de diafragma (1124 e 1125, ao P18 e ao P13)
                # quando outro pilar da mesma ilha está na laje (P21 na L208); a ilha sem nenhum pilar na laje (P964,
                # P968, P971) fica sem elas, como no .POR
                for pilar, no, poligono in nivel:
                    if no in ilha and any(na_laje(q) for q in [self.xyz(no)[:2]] + [tuple(map(float, q))
                                                                                  for q in (poligono or ())]):
                        ilha_na_laje[raiz(no)] = next(na_laje(q) for q in [self.xyz(no)[:2]] + [
                            tuple(map(float, q)) for q in (poligono or ())] if na_laje(q))
            for pilar, no, poligono in nivel:
                if no in apoiados or no not in self.nos:
                    continue
                nasce_aqui = (getattr(pilar, "nasce_em", "") == "Laje" and self.base_pilar.get(pilar.id) == no)
                if por_no[no] - {pilar.id} and not nasce_aqui and no not in ilha:
                    presos.append(no)
                    continue
                pontos = [self.xyz(no)[:2]] + [tuple(map(float, q)) for q in (poligono or ())]
                if any(na_laje(q) for q in pontos) or (no in ilha and raiz(no) in ilha_na_laje):
                    soltos.append((pilar, no))
                elif nasce_aqui:                          # IP.2: a base tem de estar na laje
                    self.aviso("K2-NASCE-LAJE", f"{pav.nome}: {pilar.nome} nasce em laje, mas a base não cai em "
                               "nenhuma laje da planta; fica solta no plano do piso", pilar.id)
            if not soltos:
                continue
            soltos.sort(key=lambda t: (self.xyz(t[1])[0], self.xyz(t[1])[1]))
            if not presos:
                presos.append(soltos.pop(0)[1])           # planta só de laje lisa: o primeiro pilar é a semente
            presos_por_viga = set(presos)                 # D-2428: os presos antes de qualquer faixa
            adiar = self.p("portico_faixa_segunda_adiada") >= 0.5
            ligados: dict[str, set[str]] = defaultdict(set)   # D-2014: faixas que chegam a cada nó (feitas ou recebidas)
            adiados = []

            def candidatos(no, x0):
                cands = []
                for m in presos:
                    if no in ilha and raiz(m) == raiz(no):
                        continue                          # D-1960: a ilha se prende fora dela
                    xm = self.xyz(m)
                    # caminho pela laje: 9 pontos internos do segmento, todos em laje (fora de furo e abertura); a seção
                    # usa a laje do meio
                    pontos = [(x0[0] + (xm[0] - x0[0]) * k / 10, x0[1] + (xm[1] - x0[1]) * k / 10) for k in range(1, 10)]
                    if self.p("portico_faixa_caminho_pelos_pilares") >= 0.5:
                        # D-2212 (VI.10d8m, OBRA-4, FOR0001.POR do TQS V26): o trecho do caminho dentro da seção dos
                        # dois pilares não é vazio (P13 ao P10 a 3,01 m, barra 529: o nó do P10 25/150 fica na ponta
                        # dele e 1 dos 9 pontos caía dentro do próprio pilar, fora da laje)
                        pols = [pp for pp in (poligonos.get(no), poligonos.get(m)) if pp and len(pp) >= 3]
                        pontos = [q for q in pontos if not any(pg.ponto_no_poligono(q, pp) != pg.FORA for pp in pols)]
                    achados = [na_laje(q) for q in pontos]
                    achou = (achados[len(achados) // 2] if all(achados) else None) if achados else None
                    if achou is None and (no in ilha or (m in ilha and self.p("portico_faixa_ilha_fora_da_laje") >= 0.5)):
                        # D-1960: a barra de diafragma do TQS liga a ilha ao corpo do piso também por cima de um
                        # vazio (escada, poço): o piso em volta é o mesmo diafragma; a seção é a da laje do pilar
                        achou = na_laje(x0[:2]) or next((a for a in achados if a), None)
                        if achou is None:
                            # D-2211: P970 ao P18 todo por cima do vazio do núcleo (barra 1124 do .POR); a seção é a
                            # da laje de outro pilar da ilha
                            achou = na_laje(xm[:2]) or ilha_na_laje.get(raiz(no)) or ilha_na_laje.get(raiz(m))
                    d = math.hypot(xm[0] - x0[0], xm[1] - x0[1])
                    if achou and d > pg.TOL:
                        cands.append((round(d, 6), xm[1], xm[0], m, achou))
                pol0 = poligonos.get(no)
                if self.p("portico_faixa_desempate_tqs") >= 0.5 and (
                        self.p("portico_faixa_desempate_so_girado") < 0.5 or _secao_girada(pol0)):
                    # D-2539: só no pilar de seção girada em planta (o P7 da EST-OP-GEOMETRIA); o de lados paralelos à
                    # malha, nas quatro malhas regulares lidas no .POR, fica com a ordem de y e x (o P7 da
                    # EST-OP-PROTENDIDAS-19V ao P3 e ao P6, não ao P8)
                    # D-2428 (VI.11c, EST-OP-GEOMETRIA, FOR0001.POR do TQS V25): na malha regular os candidatos empatam na
                    # distância entre os nós; o TQS prefere o pilar preso por viga ao solto já preso por faixa e, entre
                    # eles, o de face mais perto (P7 girado do Piso 1 ao P11, vão livre 5,40 m, não ao P3, 5,48 m, e ao
                    # P8 preso por viga, não ao P6 preso por faixa, todos a 6,00 m de eixo)
                    cands.sort(key=lambda c: (c[0], c[3] not in presos_por_viga,
                                              _distancia_faces(pol0, poligonos.get(c[3])), c[1], c[2]))
                else:
                    cands.sort(key=lambda c: c[:3])
                return cands

            def segunda(x0, primeira, cands, fora=()):
                """D-1050: a mais perto numa direção a mais de 45° da primeira faixa."""
                xa = self.xyz(primeira[3])
                u = ((xa[0] - x0[0]) / primeira[0], (xa[1] - x0[1]) / primeira[0])
                for c in cands:
                    if c[3] == primeira[3] or c[3] in fora:
                        continue
                    xm = self.xyz(c[3])
                    if abs(u[0] * (xm[0] - x0[0]) + u[1] * (xm[1] - x0[1])) / c[0] < math.cos(math.radians(45)):
                        return c
                return None

            def faixa(no, c, pav=pav, inst=inst):
                d, _y, _x, m, (laje, h) = c
                secao = ct.id_curto("S", "faixa_laje", ct.arred(d), ct.arred(h))
                if self.p("portico_faixa_secao_tqs") >= 0.5:
                    # D-2539: a seção única das barras de diafragma do TQS (seção 3 do .POR: b = 10 m,
                    # h = 0,01 m, rígida na força normal), qualquer que seja o comprimento da faixa e a espessura da laje
                    secao = ct.id_curto("S", "faixa_laje_tqs")
                    if secao not in self.secoes:
                        self.secoes[secao] = ct.SecaoAnalitica(secao, "Faixa de laje", FAIXA_TQS_AREA, 0.0,
                                                               FAIXA_TQS_H * FAIXA_TQS_B ** 3 / 12.0, 0.0, 0.0, 0.0, True,
                                                               (("b", FAIXA_TQS_B), ("h", FAIXA_TQS_H)))
                elif secao not in self.secoes:
                    self.secoes[secao] = ct.SecaoAnalitica(secao, "Faixa de laje", d * h, 0.0, h * d ** 3 / 12.0,
                                                           0.0, 0.0, 0.0, True, (("b", ct.arred(d)),
                                                                                 ("h", ct.arred(h))))
                a, b = sorted((no, m), key=lambda q: self.xyz(q))
                origem = ct.OrigemAnalitica(laje.id, laje.revisao, "barra", None, inst.indice, 1,
                                            "faixa_laje_pilar_solto")
                self.barra("portico", a, b, (0.0, 0.0, 1.0), secao, self.material(self.ed.fck_do_pavimento(pav)),
                           [origem], lib_i=rot, lib_j=rot, modificadores=mods)
                ligados[no].add(m)
                ligados[m].add(no)

            if self.p("portico_faixa_ordem_tqs") >= 0.5:
                self._faixas_na_ordem_do_tqs(soltos, presos, ilha, pav, candidatos, faixa)
                continue
            for k_solto, (pilar, no) in enumerate(soltos):
                x0 = self.xyz(no)
                cands = candidatos(no, x0)
                escolhidos = cands[:1]
                if no in ilha:
                    escolhidos = cands[:2]                # D-1960: os dois mais perto fora da ilha, como o TQS
                elif cands:
                    c2 = segunda(x0, cands[0], cands[1:])
                    if c2 is not None and adiar and any(
                            math.hypot(self.xyz(q)[0] - x0[0], self.xyz(q)[1] - x0[1]) < c2[0] - pg.TOL
                            for _p, q in soltos[k_solto + 1:] if q not in ilha):
                        # D-2014: um pilar ainda solto está mais perto que a segunda faixa: a faixa dele, se vier até
                        # aqui, é a segunda (TQS: P20 da OBRA-4 preso ao P14 e ao P21, sem a faixa de 14,7 m ao P13)
                        adiados.append((pilar, no, cands[0]))
                    elif c2 is not None:
                        escolhidos.append(c2)
                if not escolhidos:
                    self.aviso("S11-FAIXA-LAJE", f"{pav.nome}: {pilar.nome} sem viga e sem caminho pela laje até outro "
                               "pilar; fica solto no plano do piso", pilar.id)
                    continue
                for c in escolhidos:
                    faixa(no, c)
                presos.append(no)
                if no in ilha:
                    self.aviso("S11-FAIXA-LAJE", f"{pav.nome}: {pilar.nome} numa ilha de vigas sem ligação ao resto do "
                               f"piso, preso no plano por {len(escolhidos)} faixa(s) da laje (hipótese D-1960, como o "
                               "TQS)", pilar.id)
                    continue
                if adiados and adiados[-1][1] == no:
                    continue                              # D-2014: o aviso sai no fim, com a contagem final
                self.aviso("S11-FAIXA-LAJE", f"{pav.nome}: {pilar.nome} sem viga, preso no plano do piso por "
                           f"{len(escolhidos)} faixa(s) da laje (hipótese D-1050, como o TQS)", pilar.id)
            for pilar, no, primeira in adiados:          # D-2014: a segunda faixa que nenhum pilar trouxe
                if len(ligados[no]) < 2:
                    x0 = self.xyz(no)
                    c2 = segunda(x0, primeira, candidatos(no, x0), fora=ligados[no])
                    if c2 is not None:
                        faixa(no, c2)
                self.aviso("S11-FAIXA-LAJE", f"{pav.nome}: {pilar.nome} sem viga, preso no plano do piso por "
                           f"{len(ligados[no])} faixa(s) da laje (hipóteses D-1050 e D-2014, como o TQS)", pilar.id)

    def _faixas_na_ordem_do_tqs(self, soltos, presos, ilha, pav, candidatos, faixa) -> None:
        """D-2018 (OBRA-4, FOR0001.POR do TQS V26): ordem e escolha das barras de diafragma do pilar solto como no TQS.

        - Ordem: a do nome do pilar (número natural: P14, P15, P16, P19, P20, P21, P970), a da lista do LDF.
        - Escolha: a faixa mais perto e a seguinte mais perto que não fique do lado oposto da primeira (ângulo entre as
          duas abaixo de `portico_faixa_angulo_oposto`, 165°); não há o mínimo de 45° da D-1050 (no .POR a segunda
          chega a 2° e a 24° da primeira; com 180° (sem limite) o .POR difere em mais faixas).
        - Espera: o pilar sem dois presos ao alcance, ou com um pilar ainda solto (com caminho pela laje e fora do lado
          oposto) mais perto que a segunda faixa, passa para a rodada seguinte: a faixa desse vizinho, quando vier, é a
          segunda (no piso de 9,49 m da OBRA-4 a ordem do .POR é P14, P15, P19, P21, P16, P20). Uma rodada sem nenhum
          pilar preso solta a espera do primeiro da lista que tem caminho até algum preso.
        - Pilar de ilha (D-1960): as duas mais perto fora da ilha, como antes."""
        lim = math.cos(math.radians(self.p("portico_faixa_angulo_oposto")))
        restantes = sorted(soltos, key=lambda t: (_chave_nome(t[0].nome), self.xyz(t[1])[0], self.xyz(t[1])[1]))
        feitos_nos: set[str] = set()

        def com_caminho(no, x0, q):
            """O pilar ainda solto q tem caminho pela laje até o nó (o mesmo teste dos presos)."""
            presos.append(q)
            try:
                return any(c[3] == q for c in candidatos(no, x0))
            finally:
                presos.pop()

        def escolha(no, esperar=True):
            x0 = self.xyz(no)
            cands = candidatos(no, x0)
            if no in ilha or not cands:
                return cands[:2]
            d1, _y, _x, m1, _l = cands[0]
            xa = self.xyz(m1)
            u = ((xa[0] - x0[0]) / d1, (xa[1] - x0[1]) / d1)

            def fora_do_oposto(xm, d):
                return (u[0] * (xm[0] - x0[0]) + u[1] * (xm[1] - x0[1])) / d >= lim

            for c in cands[1:]:
                if not fora_do_oposto(self.xyz(c[3]), c[0]):
                    continue
                if esperar:
                    for _p, q in restantes:
                        if q == no or q in feitos_nos:
                            continue
                        xq = self.xyz(q)
                        dq = math.hypot(xq[0] - x0[0], xq[1] - x0[1])
                        if pg.TOL < dq < c[0] - pg.TOL and fora_do_oposto(xq, dq) and com_caminho(no, x0, q):
                            return cands[:1]              # espera o vizinho ainda solto
                return [cands[0], c]
            return cands[:1]

        def prender(pilar, no, esc, feitos):
            for c in esc:
                faixa(no, c)
            presos.append(no)
            feitos_nos.add(no)
            feitos.append((pilar, no, esc))

        primeira = True                 # D-2210: a espera só na primeira rodada, como o .POR (P920 → P919 a 6,43 m)
        while restantes:
            feitos = []
            for pilar, no in restantes:
                esc = escolha(no, esperar=primeira or self.p("portico_faixa_espera_uma_rodada") < 0.5)
                if len(esc) >= 2:
                    prender(pilar, no, esc, feitos)
            if not feitos:
                for pilar, no in restantes:              # ninguém pronto: o primeiro com caminho deixa de esperar
                    esc = escolha(no, esperar=False)
                    if esc:
                        prender(pilar, no, esc, feitos)
                        break
            if not feitos:
                for pilar, _no in restantes:
                    self.aviso("S11-FAIXA-LAJE", f"{pav.nome}: {pilar.nome} sem viga e sem caminho pela laje até outro "
                               "pilar; fica solto no plano do piso", pilar.id)
                return
            restantes = [t for t in restantes if t[1] not in feitos_nos]
            primeira = False
            for pilar, no, esc in feitos:
                if no in ilha:
                    self.aviso("S11-FAIXA-LAJE", f"{pav.nome}: {pilar.nome} numa ilha de vigas sem ligação ao resto do "
                               f"piso, preso no plano por {len(esc)} faixa(s) da laje (hipótese D-1960, como o TQS)",
                               pilar.id)
                else:
                    self.aviso("S11-FAIXA-LAJE", f"{pav.nome}: {pilar.nome} sem viga, preso no plano do piso por "
                               f"{len(esc)} faixa(s) da laje (hipóteses D-1050 e D-2018, como o TQS)", pilar.id)

    def _grupos_sem_pilares(self):
        """D-1960: raiz de cada nó no grafo das barras e cascas que não são lance de pilar (vigas, elos, trechos, muros):
        dois pilares no mesmo grupo estão ligados por elementos do piso."""
        pilares = {p.id for p in self.ed.pilares}
        pai: dict[str, str] = {}

        def raiz(n):
            pai.setdefault(n, n)
            while pai[n] != n:
                pai[n] = pai[pai[n]]
                n = pai[n]
            return n
        for b in self.barras:
            if b.origem and all(o.elemento_id in pilares for o in b.origem):
                continue                                  # lance de pilar: liga pisos, não o plano
            pai[raiz(b.no_i)] = raiz(b.no_j)
        for c in self.cascas:
            for k in range(1, len(c.nos)):
                pai[raiz(c.nos[0])] = raiz(c.nos[k])
        return raiz

    def _pilares_em_ilha(self, nivel, por_no, raiz, ilha_max, apoiados) -> set[str]:
        """D-1960 (hipótese, lida no .POR do TQS V26 da OBRA-4): no piso, os pilares com viga se agrupam pelos elementos
        do piso que os ligam; o grupo com mais pilares é o corpo do piso e fica como está; grupo menor com até
        `ilha_max` pilares é uma ilha (vigas ligadas só entre si) e os pilares dele ganham faixas da laje como o pilar
        sem viga. Grupos maiores que o limite não se ligam entre si (no TQS, o piso de 12,55 m da OBRA-4)."""
        grupos: dict[str, list[str]] = defaultdict(list)
        for pilar, no, _pol in nivel:
            if no in apoiados or no not in self.nos or not (por_no[no] - {pilar.id}):
                continue
            grupos[raiz(no)].append(no)
        if len(grupos) < 2:
            return set()
        corpo = max(grupos, key=lambda r: (len(grupos[r]), [-c for c in min(self.xyz(n) for n in grupos[r])]))
        return {n for r, nos in grupos.items() if r != corpo and len(nos) <= ilha_max for n in nos}

    def diafragmas(self) -> None:
        """Q3 (a), D-61: por ocorrência de planta com laje, nó mestre no centroide das lajes (na cota da planta) e os nós
        das vigas e dos pilares da planta como escravos em UX, UY e RZ. Um corpo só (as juntas ainda não separam)."""
        ligado = self.p("portico_diafragma_mestre_escravo") >= 0.5
        travados = self.topos_travados()                   # S.7b4: nós do topo do muro presos pela laje
        if not ligado and not travados:
            return
        ja_escravo: set[str] = set()
        # nó com apoio em UX, UY ou RZ não entra (restrição contraditória com o mestre, seção 10)
        apoiados = {v.no for v in self.vinculos if v.restricoes[0] or v.restricoes[1] or v.restricoes[5]}
        pavs = {p.id: p for p in self.ed.pavimentos}
        for inst in self.instancias:                       # pela cota: o escravo fica no mestre da planta de baixo
            pav = pavs[inst.pavimento_id]
            if not ligado and (pav.id, inst.indice) not in travados:
                continue                                  # P16 na planta sem muro travado
            area = sx = sy = 0.0
            for laje in pav.lajes:
                r = pt.ler(laje, pav.id, inst.indice)
                if len(r.contorno) < 3 or getattr(r, "nivel_auxiliar", 0):
                    continue                              # K.9a2: o patamar no nível auxiliar não é o piso
                for poli, sinal in [(r.contorno, 1.0)] + [(f, -1.0) for f in r.furos if len(f) >= 3]:
                    a = abs(pg.area_assinada(poli))
                    if a <= pg.TOL_AREA:                # contorno degenerado (pontos alinhados): sem área
                        continue
                    cx, cy = pg.centroide(poli)
                    area, sx, sy = area + sinal * a, sx + sinal * a * cx, sy + sinal * a * cy
            if area <= pg.TOL:
                continue
            vigas = {v.id for v in pav.vigas if not getattr(pt.ler(v, pav.id, inst.indice), "nivel_auxiliar", 0)}
            escravos = {n for b in self.barras if b.tipo == "portico" and b.origem
                        and b.origem[0].elemento_id in vigas and b.origem[0].ocorrencia == inst.indice
                        for n in (b.no_i, b.no_j)}
            escravos |= {no for _p, no, _poli in self.pilares_no_nivel.get((pav.id, inst.indice), [])}
            escravos |= travados.get((pav.id, inst.indice), set())
            com_apoio = escravos & apoiados
            if com_apoio:
                self.aviso("K2-DIAFRAGMA", f"{pav.nome}: {len(com_apoio)} nó(s) com apoio fora do diafragma (o "
                           "vínculo já prende o plano; restrição contraditória com o mestre)", pav.id)
            repetidos = escravos & ja_escravo
            if repetidos:
                self.aviso("K2-DIAFRAGMA", f"{pav.nome}: {len(repetidos)} nó(s) já escravos do diafragma de "
                           "outra planta ficam só nele (um escravo nunca fica em dois mestres)", pav.id)
            escravos -= ja_escravo | apoiados
            if not escravos:
                continue
            ja_escravo |= escravos
            ident = ct.id_curto("N", "mestre_diafragma", pav.id, inst.indice, CORPO)
            origem = ct.OrigemAnalitica(pav.id, 0, "no", None, inst.indice, 1, "mestre_diafragma")
            self.nos[ident] = {"xyz": (ct.arred(sx / area), ct.arred(sy / area), ct.arred(inst.cota)),
                               "planta_id": pav.id, "ocorrencia": inst.indice, "origem": [origem]}
            self._diafragmas.append(ct.DiafragmaRigido(
                ct.id_curto("D", pav.id, inst.indice, CORPO), ident, tuple(sorted(escravos)), ("UX", "UY", "RZ"),
                pav.id, inst.indice, CORPO,
                (ct.OrigemAnalitica(pav.id, 0, "apoio", None, inst.indice, 1, "diafragma_mestre_escravo"),)))
            if pav.aberturas:
                self.aviso("K2-DIAFRAGMA", f"{pav.nome}: planta com aberturas; diafragma rígido por hipótese "
                           "(semirrígido fica a decidir, MODELO-ANALITICO 6.2)", pav.id)
        if self._diafragmas and ligado:
            self.aviso("K2-DIAFRAGMA", "diafragma por nó mestre (Q3 (a), D-61): axial das vigas no plano do piso nulo "
                       "e restrição linear (rever com P-Δ no G09); o P16 fica desligado")
        elif self._diafragmas:
            self.aviso("S7-MURO-DIAFRAGMA", "diafragma por nó mestre só nas plantas em que a laje trava o topo de muro "
                       "integrado (D-193 item 5, hipótese D-197): nelas o axial das vigas no plano do piso é nulo; nas "
                       "outras vale o P16")

    def topos_travados(self) -> dict[tuple[str, int], set[str]]:
        """S.7b4 (D-193 item 5): a laje apoiada no muro integrado trava o topo do fuste pelo diafragma da planta. Um nó
        do topo fica travado quando há laje da ocorrência, de qualquer tipo (D-193 item 5: "a laje trava"), fora de furo e
        abertura, a até máx(t_base + t_topo, 3·t_topo − t_base)/4 + folga do nó, a distância da superfície média do
        fuste à face mais afastada do topo (`muro_casca`: x_m = a + (t_base + t_topo)/4) mais a folga laje–viga da
        grelha (o mesmo alcance dos dois lados, hipótese D-197); e o topo do fuste está na altura dessa laje, entre a
        face de cima e o fundo: rebaixo ≤ dfs ≤ rebaixo + espessura (os dois positivos para baixo da cota da planta).
        O resto do topo fica livre (em balanço), com aviso. As etapas sem travamento (`EtapaMuro.travado_pela_laje`) entram no S.7g."""
        saida: dict[tuple[str, int], set[str]] = {}
        for pav, inst, m, topo in getattr(self, "_topos_muro", ()):
            nivel, self._nivel = getattr(self, "_nivel", 0), 0
            try:
                lajes = self.lajes_do_nivel(pav, inst)
            finally:
                self._nivel = nivel
            tb, tt, dfs = float(m.espessura_base), float(m.espessura_topo), float(m.dfs)
            alcance = max(tb + tt, 3.0 * tt - tb) / 4.0 + self.p_pav("grelha_folga_laje_viga", pav) + pg.TOL
            lajes = [(c, vazios) for laje, r, c, vazios in lajes      # o topo dentro da altura da laje rebaixada
                     if _no_intervalo(dfs, float(getattr(r, "rebaixo", laje.rebaixo)),
                                      float(getattr(r, "espessura", laje.espessura)))]
            nos = [n for n in topo if any(_distancia_a_regiao(self.nos[n]["xyz"][:2], c, vazios) <= alcance
                                          for c, vazios in lajes)]
            if nos:
                saida.setdefault((pav.id, inst.indice), set()).update(nos)
            if len(nos) < len(topo):
                parte = "sem laje apoiada" if not nos else f"travado pela laje em {len(nos)} de {len(topo)} nós"
                self.aviso("S7-MURO-TOPO", f"muro {m.nome}: topo {parte}; o resto do topo fica livre, em balanço "
                           "(D-193 item 5)", m.id)
        return saida

    def p_el(self, chave: str, elemento_id: str) -> float:
        """Critério com escopo de elemento: o valor efetivo no elemento; diferente do edifício, vai aos parâmetros."""
        v = cr.valor_efetivo(chave, self.projeto.criterios, self.ed.norma, edificio=self.ed.id, elemento=elemento_id)
        if v.escopo == "elemento":
            nome = f"{chave}@{elemento_id}"
            self.par.setdefault(nome, ct.Parametro(nome, float(v.valor), "elemento"))
        return float(v.valor)

    def muros(self) -> None:
        """S.7b3 (D-193, ADR-0012): cada muro integrado (`Muro.integrado`), em cada ocorrência da planta, entra em
        cascas (`muro_casca.malha_do_muro`): fuste e base sobre o solo (Winkler, kv de Bowles pela tensão admissível do
        muro ou pelo critério, D-195), ou engastado por opção explícita. Os nós vão pela posição, como os das barras: o
        nó do muro que cai sobre um nó de pilar ou de viga é o mesmo nó. Modificadores (D-196): (1, 1) no ELS; nos
        ELU, f_membrana = 1 e f_flexao = inercia_pilares (a parede como pilar-parede, NBR 6118 15.7.3)."""
        from estructo.analitico import empuxo_muro as em
        from estructo.modelo import muros as mu
        f_elu = float(self.p("inercia_pilares"))
        for inst in self.instancias:
            pav = self.pavs[inst.pavimento_id]
            for m in sorted(getattr(pav, "muros", ()) or (), key=ordem_estavel):
                if not m.integrado:
                    self.muro_isolado(m, pav, inst)
                    continue
                problema = mu.problema_da_linha(m)
                if problema or len(mu._trechos(m.pontos)) == 0:
                    self.erro("S7-MURO-LINHA", f"muro {m.nome}: {problema or 'linha sem trecho'}", m.id)
                    continue
                engastada = self.p_el("muros_base_engastada", m.id) >= 0.5
                kv = self.p_el("muros_kv", m.id)
                if not engastada and kv <= 0.0:
                    if m.tensao_admissivel is None or not m.tensao_admissivel > 0:
                        self.erro("S7-MURO-SOLO", f"muro {m.nome}: sem tensão admissível do solo nem kv nos critérios "
                                  "para a base sobre o solo (D-195)", m.id)
                        continue
                    kv = mc.kv_de_bowles(float(m.tensao_admissivel))
                kh = kv * self.p_el("muros_kh_relativo", m.id)
                if not engastada and kh <= 0.0:
                    self.erro("S7-MURO-SOLO", f"muro {m.nome}: kh nulo deixa a base solta no plano (D-195)", m.id)
                    continue
                fck = m.fck or self.ed.fck_do_pavimento(pav)
                mat = self.material(fck)
                self.p_el("muros_empuxo_repouso_travado", m.id)          # vai aos parâmetros (S.7c, cargas)
                z_fundo = mu.cota_do_topo(m, inst.cota) - float(m.altura)
                # S.7c: aterro e NA; S.7g: de todas as etapas, para as fileiras do modelo de cada etapa
                cortes = tuple(sorted({y for e in mu.etapas_efetivas(self.ed, m) for y in em.cortes(m, e, z_fundo)}))
                malha = mc.malha_do_muro(m, inst.cota, material_id=mat,
                                         conjuntos=("ELS", "ELU_horizontal", "ELU_vertical"),
                                         tamanho=self.p_el("muros_malha_tamanho", m.id), kv=kv, kh=kh,
                                         engastada=engastada, corpo=CORPO, planta_id=pav.id, ocorrencia=inst.indice,
                                         cortes_fuste=cortes, pontos_linha=self.apoios_no_topo(m, pav, inst))
                novo = {}
                for n in malha.nos:
                    novo[n.id] = self.no(n.x, n.y, n.z, pav.id, inst.indice, n.origem[0])
                mods = (("ELS", (1.0, 1.0)), ("ELU_horizontal", (1.0, f_elu)), ("ELU_vertical", (1.0, f_elu)))
                for c in malha.cascas:
                    self.cascas.append(replace(c, nos=tuple(novo[n] for n in c.nos), modificadores=mods))
                for v in malha.vinculos:
                    self.vinculos.append(replace(v, no=novo[v.no]))
                self._topos_muro.append((pav, inst, m, [novo[n] for n in malha.topo]))
                if engastada:
                    self.aviso("S7-MURO-ENGASTE", f"muro {m.nome}: base engastada por opção (D-193 item 3: a base "
                               "sobre o solo é o padrão; o engaste muda a estabilidade)", m.id)
        if self.cascas:
            self.aviso("S7-MURO-PARCIAL", "muro integrado em cascas: entram o peso próprio, o travamento do topo pela "
                       "laje (S.7b4), o aterro (S.7c) e as vigas e pilares apoiados no topo, por elo rígido ao nó do "
                       "topo (S.7d); não entram a viga ou o pilar que chega ao fuste abaixo do topo (pilar que "
                       "atravessa o muro não liga a ele) nem a viga que chega no plano do fuste por elos na seção")

    def muro_isolado(self, m, pav, inst) -> None:
        """S.7e2 (hipótese D-360): o muro não integrado não entra no pórtico, mas apoia o que se apoia nele. Os pontos
        do topo (os mesmos nós que a malha do muro integrado teria, `muro_casca.malha_do_muro`) dão à viga sobre o
        muro apoio rígido só em Z (vínculo, sem travar o pórtico no plano), e o pilar que nasce no topo mantém o
        vínculo da base; as reações desses vínculos são as cargas do cálculo isolado do muro
        (`esforcos_muro.cargas_no_muro_isolado`)."""
        from estructo.modelo import muros as mu
        if mu.problema_da_linha(m) or not mu._trechos(m.pontos):
            return
        malha = mc.malha_do_muro(m, inst.cota, material_id="", conjuntos=(), engastada=True,
                                 tamanho=self.p_el("muros_malha_tamanho", m.id), planta_id=pav.id,
                                 ocorrencia=inst.indice, pontos_linha=self.apoios_no_topo(m, pav, inst))
        xyz = {n.id: (n.x, n.y, n.z) for n in malha.nos}
        self._topos_isolados.append((pav, inst, m, [xyz[n] for n in malha.topo]))

    def apoio_muro_isolado(self, no, m, k, origem_peca) -> None:
        """Vínculo em Z (S.7e2) no nó da peça apoiada no muro não integrado `m`."""
        ident = ct.id_curto("V", no)
        if any(v.id == ident for v in self.vinculos):
            return
        origem = (ct.OrigemAnalitica(m.id, m.revisao, "apoio", None, k, 1, "apoio_muro_isolado"), origem_peca)
        self.vinculos.append(ct.Vinculo(ident, no, (False, False, True, False, False, False), (), "kN/m", False,
                                        origem))
        self.aviso_muro_isolado(m)

    def aviso_muro_isolado(self, m) -> None:
        if m.id in self._muros_com_apoio:
            return
        self._muros_com_apoio.add(m.id)
        self.aviso("S7-MURO-ISOLADO", f"muro {m.nome}: não integrado; as peças apoiadas nele têm apoio rígido em Z "
                   "no topo (sem travar o pórtico no plano, hipótese D-360) e as reações vão ao cálculo isolado do "
                   "muro (S.7e2)", m.id)

    def apoios_no_topo(self, m, pav, inst) -> list[tuple[float, float]]:
        """S.7d: pontos da planta que a malha do muro `m` (nesta ocorrência) tem de ter como nó do topo: a base dos
        pilares que nascem no topo e, das vigas do nível do pavimento cuja altura contém o topo, os vértices do eixo
        ao alcance da linha e os cruzamentos do eixo com a superfície média do fuste (mesmos alcances de
        `pilares_nos_muros` e `estacoes_nos_muros`)."""
        from estructo.modelo import muros as mu
        folga = float(self.p("grelha_folga_laje_viga"))
        tt = float(m.espessura_topo)
        xm = mc.x_media(m)
        linha = mu.paralela(m.pontos, mu.deslocamento_esquerda(m, xm))
        segs = [(a, b) for a, b in zip(linha, linha[1:]) if math.dist(a, b) > pg.TOL]

        def dist(p):
            return min(pg.distancia_ponto_segmento(p, a, b) for a, b in segs)

        z_topo = mu.cota_do_topo(m, inst.cota)
        saida = []
        for pid, base in sorted(self.base_pilar.items()):
            xb, yb, zb = self.xyz(base)
            if abs(zb - z_topo) <= 1e-3 and dist((xb, yb)) <= tt / 2.0 + folga + pg.TOL:
                saida.append((xb, yb))
        for v in sorted(pav.vigas, key=ordem_estavel):
            r = pt.ler(v, pav.id, inst.indice)
            if _nivel(r) != 0 or len(r.pontos) < 2 or pg.comprimento(r.pontos) <= pg.TOL:
                continue
            topo_v = inst.cota - float(r.dfs)
            if not topo_v - float(r.h) - 1e-3 <= z_topo <= topo_v + 1e-3:
                continue
            eixo = _eixo_analitico(r.pontos, r.b, r.alinhamento, r.excentricidade)
            alcance = (float(r.b) + tt) / 2.0 + folga + pg.TOL
            saida += [p for p in eixo if dist(p) <= alcance]
            for p0, p1 in zip(eixo, eixo[1:]):
                for a, b in segs:
                    x = _cruzamento(p0, p1, a, b)
                    if x is not None:
                        saida.append(x)
        return saida

    def pilares_nos_muros(self) -> None:
        """S.7d (D-193): pilar que nasce no topo do muro integrado (a base dele na cota do topo do fuste, com o
        centroide a até (t_topo)/2 + `grelha_folga_laje_viga` da linha do topo): a base liga ao nó mais próximo do
        topo (a malha tem nó na projeção dela, `apoios_no_topo`) por elo rígido e perde o vínculo externo (o muro é o
        apoio). O pilar que atravessa o muro
        (nasce abaixo do topo) não liga ao fuste (fora deste item)."""
        if not self._topos_muro and not self._topos_isolados:
            return
        folga = float(self.p("grelha_folga_laje_viga"))
        pilares = {p.id: p for p in self.ed.pilares}
        for pid, base in sorted(self.base_pilar.items()):
            xb, yb, zb = self.xyz(base)
            for _pav, inst, m, topo in self._topos_isolados:      # S.7e2: o vínculo da base fica e leva o muro
                if abs(topo[0][2] - zb) > 1e-3:
                    continue
                linha = min(pg.distancia_ponto_segmento((xb, yb), a[:2], b[:2]) for a, b in zip(topo, topo[1:]))
                if linha > float(m.espessura_topo) / 2.0 + folga + pg.TOL:
                    continue
                k = inst.indice
                o = ct.OrigemAnalitica(m.id, m.revisao, "apoio", None, k, 1, "apoio_muro_isolado")
                self.vinculos = [replace(v, origem=(o, *v.origem)) if v.no == base and v.origem[0] != o else v
                                 for v in self.vinculos]
                if any(v.no == base for v in self.vinculos):
                    self.aviso_muro_isolado(m)
                break
            melhor = None
            for _pav, inst, m, topo in self._topos_muro:
                alcance = float(m.espessura_topo) / 2.0 + folga
                xyz = [self.xyz(no) for no in topo]
                if abs(xyz[0][2] - zb) > 1e-3:
                    continue
                linha = min(pg.distancia_ponto_segmento((xb, yb), a[:2], b[:2]) for a, b in zip(xyz, xyz[1:]))
                if linha > alcance + pg.TOL:            # a distância à linha do topo decide (a malha tem nó ali)
                    continue
                for no, (x, y, _z) in zip(topo, xyz):
                    d = math.hypot(x - xb, y - yb)
                    if melhor is None or d < melhor[0]:
                        melhor = (d, no, m, inst.indice)
            if melhor is None:
                continue
            _d, no, m, k = melhor
            p = pilares[pid]
            self.vinculos = [v for v in self.vinculos if v.no != base]
            self.elo(no, base, [(p.id, p.revisao, k), (m.id, m.revisao, k)], "pilar_no_muro")
            self.aviso("S7-PILAR-NO-MURO", f"{p.nome}: nasce no topo do muro {m.nome}; a base liga ao fuste por "
                           "elo rígido, sem vínculo externo (S.7d)", p.id)

    # --- escada em balanço (S.8a, K.10d2) --------------------------------------------------------------------------
    def vigas_de_escada(self) -> list:
        """As vigas inclinadas das escadas em balanço com pilar no Início e no Fim (`escadas.viga_inclinada`), por
        ocorrência: [(planta, instância, VigaInclinada)]; guarda em `_cotas_escada` as cotas em que cada pilar precisa
        de nó (a chegada da viga)."""
        from estructo.modelo import escadas as esc
        self._cotas_escada: dict[str, list[float]] = defaultdict(list)
        saida = []
        for inst in self.instancias:
            pav = self.pavs[inst.pavimento_id]
            for e in sorted(getattr(pav, "escadas", ()) or (), key=ordem_estavel):
                v = esc.viga_inclinada(self.ed, e, pav.id, inst.indice)
                if v is None:
                    continue
                saida.append((pav, inst, e, v))
                for pid, z in ((v.pilar_inicio, v.vertices[0][2]), (v.pilar_fim, v.vertices[-1][2])):
                    if ct.arred(z) not in self._cotas_escada[pid]:
                        self._cotas_escada[pid].append(ct.arred(z))
        return saida

    def dfs_da_rampa(self, r, eixo, s_eixo: float) -> float:
        """D-2011: desnível do topo (m, positivo para baixo) da viga inclinada no ponto `s_eixo` do eixo analítico,
        linear de `dfs` no início a `dfs_fim` no fim (`Viga.dfs_fim`, rampa VR do TQS)."""
        total = pg.comprimento(eixo)
        t = min(max(s_eixo / total, 0.0), 1.0) if total > pg.TOL else 0.0
        return float(r.dfs) + (float(r.dfs_fim) - float(r.dfs)) * t

    def eh_rampa(self, r) -> bool:
        return (getattr(r, "dfs_fim", None) is not None and self.p("portico_rampa_cota_real") >= 0.5
                and not _nivel(r))

    def cotas_das_rampas(self) -> dict:
        """D-2011 (VI.10d8h, OBRA-4, FOR0001.POR do TQS V26): a viga inclinada (rampa, `dfs_fim`) fica no pórtico na
        cota real, de `dfs` a `dfs_fim` (V8003/V8004 da OBRA-4: barras 1155–1169 de 6,43 a 4,72 m), e o pilar que ela
        cruza ganha nó na cota da rampa no centro dele (nós 865 a 5,04 e 869 a 5,64), como a viga da escada em balanço
        (S.8a). As outras vigas com DFS seguem na cota da planta (D-1555). Guarda a cota em `_cotas_escada` (que cria o
        nó no lance) e devolve {(pilar, viga, ocorrência): cota do nó}."""
        saida: dict = {}
        if self.p("portico_rampa_cota_real") < 0.5:
            return saida
        for pav in self.ed.pavimentos:
            for inst in self.ed.instancias_de(pav.id):
                for v in sorted(pav.vigas, key=ordem_estavel):
                    r = pt.ler(v, pav.id, inst.indice)
                    if not self.eh_rampa(r) or len(r.pontos) < 2 or pg.comprimento(r.pontos) <= pg.TOL:
                        continue
                    eixo = _eixo_analitico(r.pontos, r.b, r.alinhamento, r.excentricidade)
                    acum = _acumulados(eixo)
                    for pilar in sorted(self.ed.pilares, key=ordem_estavel):
                        lances = getattr(pilar, "lances", ()) or ()
                        raio = max([math.hypot(getattr(lc, "b", 0.0) or 0.0, getattr(lc, "h", 0.0) or 0.0) / 2
                                    for lc in lances] + [0.0])
                        if raio <= 0.0:
                            continue
                        c = (float(pilar.x), float(pilar.y))
                        perto = None
                        for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
                            if math.dist(a, b) <= pg.TOL:
                                continue
                            d = pg.distancia_ponto_segmento(c, a, b)
                            if d <= raio and (perto is None or d < perto[0]):
                                perto = (d, acum[i] + _projecao(c, a, b) * math.dist(a, b))
                        if perto is None:
                            continue
                        z = ct.arred(inst.cota - self.dfs_da_rampa(r, eixo, perto[1]))
                        saida[(pilar.id, v.id, inst.indice)] = z
                        if z not in self._cotas_escada[pilar.id]:
                            self._cotas_escada[pilar.id].append(z)
        return saida

    def escadas_em_balanco(self) -> None:
        """S.8a: a viga inclinada da escada em balanço como barras do pórtico entre os pilares. Os nós ficam nos vértices
        do eixo, no topo da seção (`VigaInclinada.vertices`); cada barra desce até o centroide por offset vertical de
        (h/2)/cos α (h na perpendicular à rampa, α a inclinação do trecho), como as vigas descem h/2. O salto vertical
        do patamar é elo rígido; cada ponta liga ao nó do pilar na mesma cota por elo rígido (o pilar ganha nó nessa
        cota, `pilares`). A torção da viga é de equilíbrio (a carga dos degraus é excêntrica e só a viga a leva aos
        pilares): sem o divisor de torção das vigas (P6). Hipótese D-199: a NBR 6118 reduz a rigidez à torção na
        análise (14.6.7.2) e só deixa desprezar a torção de compatibilidade (17.5.1.2); com o divisor das vigas a torção
        de equilíbrio quase sumiria, então a viga da escada fica com a rigidez integral. Inércias à flexão com `inercia_vigas` no ELU, como as vigas."""
        revisao_pilar = {p.id: p.revisao for p in self.ed.pilares}
        for pav, inst, e, v in self._vigas_escada:
            fck = getattr(e, "fck", None) or self.ed.fck_do_pavimento(pav)
            mat = self.material(fck)
            secao = self.secao_retangular(v.b, v.h)
            origem_no = ct.OrigemAnalitica(e.id, e.revisao, "no", None, inst.indice, 1, "viga_escada")
            nos = [self.no(x, y, z, pav.id, inst.indice, origem_no) for x, y, z in v.vertices]
            f = self.p_pav("inercia_vigas", pav)
            mods = tuple((c, (1.0, fy, fy, 1.0)) for c, fy in (("ELS", 1.0), ("ELU_horizontal", f), ("ELU_vertical", f)))
            s = 0.0
            for k, (a, b) in enumerate(zip(v.vertices, v.vertices[1:])):
                planta = math.hypot(b[0] - a[0], b[1] - a[1])
                real = math.dist(a, b)
                if planta <= pg.TOL:                         # salto vertical do patamar
                    self.elo(nos[k], nos[k + 1], [(e.id, e.revisao, inst.indice)], "salto_escada")
                    s += real
                    continue
                desce = -(v.h / 2.0) * real / planta          # (h/2)/cos α, vertical
                off_i = self.offset(nos[k], (0.0, 0.0, desce), "altura_viga", (a[0], a[1], a[2] + desce),
                                    "centroide_viga_escada")
                off_j = self.offset(nos[k + 1], (0.0, 0.0, desce), "altura_viga", (b[0], b[1], b[2] + desce),
                                    "centroide_viga_escada")
                self.barra("portico", nos[k], nos[k + 1], (0.0, 0.0, 1.0), secao, mat,
                           [ct.OrigemAnalitica(e.id, e.revisao, "barra", (ct.arred(s), ct.arred(s + real)), inst.indice,
                                               1, "trecho_escada")],
                           off_i=off_i, off_j=off_j, modificadores=mods)
                s += real
            for pid, no in ((v.pilar_inicio, nos[0]), (v.pilar_fim, nos[-1])):
                alvo = self._nos_pilar_escada.get((pid, ct.arred(self.xyz(no)[2])))
                if alvo is None:
                    self.erro("K2-APOIO-SEM-ENCONTRO", f"{v.nome}: a viga da escada não encontra o pilar na cota da "
                              "ponta (o pilar não passa nessa cota)", e.id)
                    continue
                self.elo(alvo, no, [(e.id, e.revisao, inst.indice), (pid, revisao_pilar[pid], inst.indice)], "apoio_escada_pilar")
        if self._vigas_escada:
            self.aviso("S8-ESCADA-BALANCO", "escada em balanço: viga inclinada entre os pilares no pórtico, com a "
                       "torção dos degraus por momentos concentrados ao longo da viga (S.8a)")

    def elos_de_encontro(self) -> None:
        por_ponto = defaultdict(list)
        for (pav_id, ocorrencia, viga_id), itens in self._nos_de_encontro.items():
            for e, no in itens:
                for outra_id, ponto, _rot in e.encontros:
                    chave = (pav_id, ocorrencia, tuple(sorted((viga_id, outra_id))), ct.arred(ponto[0]), ct.arred(ponto[1]))
                    por_ponto[chave].append((viga_id, no))
        vigas = {v.id: v for p in self.ed.pavimentos for v in p.vigas}
        feitos = set()
        for chave, itens in sorted(por_ponto.items()):
            nos = sorted({n for _v, n in itens})
            if len(nos) == 2 and tuple(nos) not in feitos:   # D-1442: dois encontros juntados no mesmo par de nós
                feitos.add(tuple(nos))
                origens = [(vid, vigas[vid].revisao, chave[1]) for vid in sorted({v for v, _n in itens})]
                self.elo(nos[0], nos[1], origens, "encontro_vigas")

    def conferir_nascimentos(self) -> None:
        for pilar in self.ed.pilares:
            base = self.base_pilar.get(pilar.id)
            if pilar.nasce_em != "Viga" or base is None:
                continue
            ligadas = sum(1 for b in self.barras for o in b.origem if b.tipo == "portico" and (b.no_i == base or
                          b.no_j == base) and o.elemento_id != pilar.id)
            if not ligadas:
                self.erro("K2-NASCE-VIGA", f"{pilar.nome}: nasce em viga, mas nenhuma viga da planta passa sob ele",
                          pilar.id)

    def conferir_conectividade(self) -> None:
        """Seção 10: nó solto e grupo de barras sem caminho até um vínculo (mecanismo) são erro."""
        pai = {n: n for n in self.nos}

        def raiz(n):
            while pai[n] != n:
                pai[n] = pai[pai[n]]
                n = pai[n]
            return n
        usados = set()
        # S.11e3d (D-1050): a faixa da laje só prende no plano (sem rigidez vertical) e não é caminho até um apoio
        faixas = [b for b in self.barras if b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto"]
        usados |= {n for b in faixas for n in (b.no_i, b.no_j)}
        arestas = [(b.no_i, b.no_j) for b in self.barras if not (b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto")]
        arestas += [(c.nos[k], c.nos[(k + 1) % 4]) for c in self.cascas for k in range(4)]   # S.7b3
        for a, b in arestas:
            usados |= {a, b}
            pai[raiz(a)] = raiz(b)
        # o mestre do diafragma (D-61) não tem barra; a restrição só vale no plano e não conta como apoio vertical
        usados |= {d.mestre for d in getattr(self, "_diafragmas", ())}
        for n, d in sorted(self.nos.items()):
            if n not in usados:
                self.erro("K2-NO-SOLTO", "nó sem barra", d["origem"][0].elemento_id if d["origem"] else "")
        apoiados = {raiz(v.no) for v in self.vinculos} | {raiz(c.nos[0]) for c in self.cascas if all(k > 0 for k in c.apoio_elastico)}
        grupos = defaultdict(set)
        for b in list(self.barras) + list(self.cascas):
            for o in b.origem:
                grupos[raiz(b.no_i if hasattr(b, "no_i") else b.nos[0])].add(o.elemento_id)
        nomes = {p.id: p.nome for p in self.ed.pilares} | {v.id: v.nome for p in self.ed.pavimentos for v in p.vigas} \
            | {m.id: m.nome for p in self.ed.pavimentos for m in (getattr(p, "muros", ()) or ())} \
            | {la.id: la.nome for p in self.ed.pavimentos for la in p.lajes} | {b.id: b.nome for b in self.ed.barras_metalicas}
        for r, elementos in sorted(grupos.items()):
            if r not in apoiados:
                lista = sorted(nomes.get(e, e) for e in elementos)
                self.erro("K2-SEM-APOIO", "barras sem caminho até um apoio (mecanismo): " + ", ".join(lista[:8])
                          + ("…" if len(lista) > 8 else ""), min(elementos))

    def gerar(self) -> ct.AnalysisSnapshot:
        self._nos_de_encontro = {}
        self._diafragmas: list = []
        self._topos_muro: list = []
        self._topos_isolados: list = []       # S.7e2: (pav, inst, muro não integrado, [(x, y, z) do topo])
        self._muros_com_apoio: set = set()
        self._vigas_escada = self.vigas_de_escada()
        self._z_rampa = self.cotas_das_rampas()          # D-2011: depois da escada, que cria `_cotas_escada`
        self._nos_pilar_escada: dict[tuple[str, float], str] = {}
        self._trecho_deformavel: dict[str, tuple[float, float]] = {}      # MET.20c2: barra de viga → abscissas das pontas
        soltas = barras_soltas.BarrasSoltas(self)
        soltas.preparar()                # MET.20c2: as cotas em que as barras chegam aos pilares
        self.pilares()
        self.pilares_sobre_pilares()      # D-1420: depois de todos os topos existirem
        self.blocos_flexiveis: set[str] = set()          # SE.3f3: com um nó de apoio por pilar
        self.memoria_das_molas: dict = {}                # de `molas_blocos`, no edifício
        # D-3550: as fundações com pilar metálico esperam as barras de aço (`barras_soltas`)
        self.fundacoes_metalicas = molas_blocos.com_pilar_metalico(self.ed) if round(self.p("portico_molas_dos_blocos")) else set()
        self.blocos_com_varios_pilares()  # D-1964: depois das bases de todos os pilares
        molas_blocos.aplicar(self)       # P.12e6: molas dos blocos pela sondagem, no apoio de cada um
        self.muros()                     # S.7d: antes das vigas, que ganham nó sobre os nós do topo do muro
        self.vigas()
        self.pilares_ao_lado()           # D-3150: com os nós das vigas
        self.pilares_nos_muros()
        self.escadas_em_balanco()
        self.elos_de_encontro()
        soltas.ligar()                   # MET.20c2
        self.faixas_de_laje()
        self.diafragmas()
        self.conferir_nascimentos()
        self.conferir_conectividade()
        self.aviso("K2-PARAMETRO", "diafragma (P16) "
                   "lido como multiplicador da inércia lateral das vigas com laje ao lado (a conferir, D-18); vão da "
                   "mesa colaborante (P11) aproximado pela barra (D-53)")
        if getattr(self.ed, "juntas", None) or len(getattr(self.ed, "corpos", ()) or ()) > 1:
            # D-82 (Eng. Rodrigo, 11/11/2026 22h12): cada corpo é um edifício do projeto, com o seu pórtico
            self.aviso("K2-CORPOS", "corpos e juntas dentro do edifício não separam o pórtico: lance cada corpo como "
                       "um edifício do projeto (D-82)")
        from estructo.analitico.grelha import hash_do_modelo     # PG.36: uma vez por global
        hash_origem = hash_do_modelo(self.projeto, self.ed)
        nos = tuple(sorted((ct.NoAnalitico(i, *d["xyz"], ct.TODOS_GL, CORPO, d["planta_id"], d["ocorrencia"],
                                           tuple(sorted(d["origem"], key=_chave_origem)))
                            for i, d in self.nos.items()), key=lambda n: (n.x, n.y, n.z, n.id)))
        conjuntos = (ct.ConjuntoRigidez("ELS", "P9: rigidez integral"),
                     ct.ConjuntoRigidez("ELU_horizontal", "P8: inercia_vigas e inercia_pilares; vento e horizontais"),
                     ct.ConjuntoRigidez("ELU_vertical", "P8 e MULAXI (P5) na área dos pilares; casos verticais"))
        snap = ct.AnalysisSnapshot(
            ct.VERSAO_ESQUEMA, self.projeto.revisao, hash_origem, "IV", GERADOR,
            tuple(sorted(self.par.values(), key=lambda x: x.chave)), nos,
            tuple(sorted(self.barras, key=self._ordem_barra)), tuple(sorted(self.secoes.values(), key=lambda x: x.id)),
            tuple(sorted(self.materiais.values(), key=lambda x: x.id)),
            tuple(sorted(self.offsets.values(), key=lambda x: x.id)), tuple(sorted(self.vinculos, key=lambda x: x.id)),
            conjuntos, tuple(sorted(set(self.diag), key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem))),
            diafragmas=tuple(sorted(self._diafragmas, key=lambda d: d.id)),
            cascas=tuple(sorted(self.cascas, key=lambda c: c.id)))
        # K.6: checagem sem solver; nó solto e grupo sem apoio o gerador já deu com os nomes dos elementos
        return checagem.anexar(ct.com_hash(snap), omitir=("K6-NO-SOLTO", "K6-SEM-APOIO"))


def gerar(projeto, edificio) -> ct.AnalysisSnapshot:
    """Pórtico espacial do Modelo IV do edifício (sem grelha; as cargas entram com `cargas.carregar_portico`, K.4b2). Erro nos diagnósticos bloqueia o solver."""
    return _Gerador(projeto, edificio).gerar()


def entrada_no_pilar_declarado(viga, eixo, s, pilar_id, poli) -> tuple[float, float] | None:
    """D-3132 (VI.11f4g, OBRA-10): (face, meio) em m além da ponta `s` do eixo (0 ou o comprimento), da reta do eixo
    prolongada para dentro do pilar escolhido como apoio (`Viga.apoios`, «P<n>» do LDF), com a ponta desenhada a até meia
    largura da viga da seção. None se a ponta já toca o pilar, se ele não foi escolhido ou se a reta não entra nele."""
    if pilar_id not in (getattr(viga, "apoios", None) or ()):
        return None
    fim = s > pg.TOL
    q, dentro = (eixo[-1], eixo[-2]) if fim else (eixo[0], eixo[1])
    L = math.dist(q, dentro)
    if L <= pg.TOL or not 1e-3 < _distancia_poligono(q, poli) <= viga.b / 2 + 1e-3 or pg.ponto_no_poligono(q, poli) != pg.FORA:
        return None
    u = ((q[0] - dentro[0]) / L, (q[1] - dentro[1]) / L)
    longe = (q[0] + u[0] * viga.b, q[1] + u[1] * viga.b)
    face = min((t * viga.b for a, b in zip(poli, poli[1:] + poli[:1])
                if (t := _corte_segmentos(q, longe, a, b)) is not None), default=None)
    if face is None:
        return None
    corda = _corda_no_poligono([dentro, q], poli, L + face, +1)
    return (face, face + corda / 2) if corda > 1e-3 else None


def _abas_ate(abas, limite: float) -> list[tuple[float, float]]:
    """As abas (largura, espessura) reduzidas na mesma proporção até a soma `limite`."""
    total = sum(b for b, _hf in abas)
    if total <= limite + pg.TOL:
        return abas
    return [(b * limite / total, hf) if limite > pg.TOL else (0.0, 0.0) for b, hf in abas]


def _trechos_dentro(eixo, dentro, poli) -> list[tuple[float, float]]:
    """D-1421 (hipótese conferida no pórtico do TQS, OBRA-7 FOR0001.POR, V1030 sobre as abas do P13 em U): a viga que
    cruza um pilar não convexo duas vezes (uma aba, a abertura, a outra aba) apoia em cada travessia, cada uma com o seu
    trecho rígido até o nó do pilar, e segue contínua entre elas (com os nós dos encontros no meio, a V1010); antes o
    trecho rígido ia da primeira à última travessia e a viga que chega no meio ficava solta (mecanismo). Abscissas
    `dentro` em ordem; parte onde o meio do eixo entre duas seguidas sai do polígono."""
    trechos = [[dentro[0], dentro[0]]]
    for s in dentro[1:]:
        meio = _ponto_em(eixo, (trechos[-1][1] + s) / 2.0)
        if s - trechos[-1][1] > pg.TOL and pg.ponto_no_poligono(meio, poli) == pg.FORA:
            trechos.append([s, s])
        else:
            trechos[-1][1] = s
    return [(a, b) for a, b in trechos]


# --- geometria do eixo -------------------------------------------------------------------------------------------
def _nivel(r) -> int:
    """K.9a2: nível auxiliar do elemento resolvido; valor inválido conta como a planta (a validação acusa)."""
    n = getattr(r, "nivel_auxiliar", 0)
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 0


def _chave_origem(o: ct.OrigemAnalitica):
    return (o.elemento_id, o.papel, o.intervalo or (), o.ocorrencia, o.motivo)


def _deslocamento_lateral(b: float, alinhamento: str, excentricidade: float) -> float:
    """Distância do eixo da seção à linha desenhada, positiva à esquerda (mesma regra de `solidos.faixa_viga`)."""
    if alinhamento == "Face superior":
        return -b / 2 + excentricidade
    if alinhamento == "Face inferior":
        return b / 2 + excentricidade
    return excentricidade


def _desvios_dos_trechos(r, eixo) -> list[float] | None:
    """D-2052 (VI.10f4): deslocamento lateral (m, positivo à esquerda) do eixo de cada trecho da viga em relação ao eixo
    analítico da viga inteira, pelo «EXC» e pela largura do trecho (`secoes_trecho`); None quando nenhum trecho se
    desloca ou o eixo analítico não tem um segmento por trecho desenhado."""
    pts = [tuple(map(float, q)) for q in r.pontos]
    pts = [q for k, q in enumerate(pts) if k == 0 or math.dist(q, pts[k - 1]) > pg.TOL]
    if len(pts) != len(eixo) or len(pts) < 3:
        return None
    exc0 = float(getattr(r, "excentricidade", 0.0) or 0.0)
    base = _deslocamento_lateral(r.b, r.alinhamento, exc0)
    larguras = {t["trecho"]: float(t["b"]) for t in getattr(r, "secoes_trecho", None) or []
                if isinstance(t, dict) and "trecho" in t and "b" in t}
    desvios = [_deslocamento_lateral(larguras.get(i, r.b), r.alinhamento, excentricidade_do_trecho(r, i)) - base
               for i in range(len(pts) - 1)]
    return desvios if any(abs(d) > pg.TOL for d in desvios) else None


def _normais(eixo) -> list[tuple[float, float]]:
    """Normal à esquerda (unitária) de cada segmento do eixo."""
    saida = []
    for a, c in zip(eixo, eixo[1:]):
        L = math.dist(a, c)
        saida.append((-(c[1] - a[1]) / L, (c[0] - a[0]) / L))
    return saida


def _eixo_analitico(pontos, b, alinhamento, excentricidade) -> list[tuple[float, float]]:
    """Linha do centroide da seção em planta: a desenhada deslocada, com os vértices na interseção das paralelas."""
    pts = [tuple(map(float, p)) for p in pontos]
    pts = [p for k, p in enumerate(pts) if k == 0 or math.dist(p, pts[k - 1]) > pg.TOL]
    d = _deslocamento_lateral(b, alinhamento, excentricidade)
    if abs(d) <= pg.TOL:
        return pts
    normais = []
    for a, c in zip(pts, pts[1:]):
        L = math.dist(a, c)
        normais.append((-(c[1] - a[1]) / L, (c[0] - a[0]) / L))
    saida = [(pts[0][0] + normais[0][0] * d, pts[0][1] + normais[0][1] * d)]
    for k in range(1, len(pts) - 1):
        n0, n1 = normais[k - 1], normais[k]
        soma = (n0[0] + n1[0], n0[1] + n1[1])
        cos = (1 + n0[0] * n1[0] + n0[1] * n1[1]) / 2
        if cos <= 1e-6:
            saida.append((pts[k][0] + n1[0] * d, pts[k][1] + n1[1] * d))
        else:
            fator = d / (2 * cos)
            saida.append((pts[k][0] + soma[0] * fator, pts[k][1] + soma[1] * fator))
    saida.append((pts[-1][0] + normais[-1][0] * d, pts[-1][1] + normais[-1][1] * d))
    return saida


def _acumulados(eixo) -> list[float]:
    s = [0.0]
    for a, b in zip(eixo, eixo[1:]):
        s.append(s[-1] + math.dist(a, b))
    return s


def _cruzamento(p0, p1, a, b):
    """Ponto de cruzamento dos segmentos p0–p1 e a–b (None se paralelos ou sem cruzamento)."""
    d1 = (p1[0] - p0[0], p1[1] - p0[1])
    d2 = (b[0] - a[0], b[1] - a[1])
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) <= 1e-12:
        return None
    w = (a[0] - p0[0], a[1] - p0[1])
    t = (w[0] * d2[1] - w[1] * d2[0]) / den
    u = (w[0] * d1[1] - w[1] * d1[0]) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return (p0[0] + t * d1[0], p0[1] + t * d1[1])
    return None


def _centro_na_travessia(eixo, acum, poli, pontas: bool = False) -> float | None:
    """D-1932 (VI.10b3k, OBRA-2, FOR0001.POR do TQS V26 em Modelo IV): a VPROT101 (V801) passa reta pelo P29 com um
    vértice do eixo dentro dele, 13 cm antes do centro (o ponto onde a V122 encosta); o TQS põe o nó da viga na
    projeção do centro do pilar (nó 486, y = 11,5468 = y do P29; o vértice vira o nó 402, só da V122) e as duas barras da
    viga chegam a ele sem trecho rígido (568 e 570). Aqui o apoio ia ao vértice: o vão da esquerda terminava 13 cm antes
    e o M− lido na ponta da barra saía 15 kN·m menor. Abscissa da projeção do centro quando o eixo entra e sai do
    polígono (as pontas fora) e os vértices de dentro são seguidos e sem mudança de direção (< 1°); senão None (viga
    que termina no pilar ou dobra dentro dele: segue o vértice, sem conferência no TQS)."""
    dentro = [i for i, q in enumerate(eixo) if pg.ponto_no_poligono(q, poli) != pg.FORA]
    if not dentro or dentro != list(range(dentro[0], dentro[-1] + 1)) or (dentro[0] == 0 and dentro[-1] == len(eixo) - 1):
        return None
    if dentro[0] == 0 or dentro[-1] == len(eixo) - 1:
        # D-2041 (OBRA-9, FOR0001.POR do TQS V22, P29 da Superior): a V207 termina dentro do P29 no canto com a V216
        # (eixo 5,5 cm além do centro); o TQS põe a ponta dela na projeção do centro (nó 402, barra 437 de 19,200 a
        # 19,476, P1 perpendicular 438) e a V216, com o eixo fora do centro, sai do nó do pilar com o offset dela
        # (barra 574). A ponta que termina no pilar vai à projeção do centro quando ela fica no trecho reto de dentro
        if not pontas:
            return None
        if dentro[0] == 0:
            a, b = eixo[dentro[-1] + 1], eixo[0]
        else:
            a, b = eixo[dentro[0] - 1], eixo[-1]
        ux, uy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(ux, uy)
        if L <= pg.TOL:
            return None
        idx = range(0, dentro[-1] + 1) if dentro[0] == 0 else range(dentro[0] - 1, len(eixo) - 1)
        for i in idx:
            p, q = eixo[i], eixo[i + 1]
            vx, vy = q[0] - p[0], q[1] - p[1]
            m = math.hypot(vx, vy)
            if m > pg.TOL and abs(ux * vy - uy * vx) / (L * m) > math.sin(math.radians(1.0)):
                return None
        t = _projecao(pg.centroide(poli), a, b)
        ponto = (a[0] + t * ux, a[1] + t * uy)
        if not 0.0 <= t <= 1.0 or pg.ponto_no_poligono(ponto, poli) == pg.FORA:
            return None
        return (acum[dentro[-1] + 1] - t * L) if dentro[0] == 0 else (acum[dentro[0] - 1] + t * L)
    a, b = eixo[dentro[0] - 1], eixo[dentro[-1] + 1]
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(ux, uy)
    if L <= pg.TOL:
        return None
    for i in range(dentro[0] - 1, dentro[-1] + 1):
        p, q = eixo[i], eixo[i + 1]
        vx, vy = q[0] - p[0], q[1] - p[1]
        m = math.hypot(vx, vy)
        if m > pg.TOL and abs(ux * vy - uy * vx) / (L * m) > math.sin(math.radians(1.0)):
            return None
    c = pg.centroide(poli)
    t = _projecao(c, a, b)
    ponto = (a[0] + t * ux, a[1] + t * uy)
    if pg.ponto_no_poligono(ponto, poli) == pg.FORA:
        return None
    return acum[dentro[0] - 1] + t * L


def _projecao(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    return 0.0 if L2 <= 0 else min(max(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2, 0.0), 1.0)


def _abscissa(eixo, p) -> float:
    """Abscissa (m) do ponto do eixo mais perto de p."""
    acum = _acumulados(eixo)
    melhor = (math.inf, 0.0)
    for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
        t = _projecao(p, a, b)
        q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        melhor = min(melhor, (math.dist(p, q), acum[i] + t * math.dist(a, b)))
    return melhor[1]


def _abscissa_reta(eixo, s, p) -> float:
    """Abscissa de p projetado na reta do trecho do eixo que contém s, sem prender às pontas do eixo (VI.11u, D-2315:
    o contorno do pilar na ponta da viga passa da ponta do eixo)."""
    acum = _acumulados(eixo)
    i = max(0, min(len(eixo) - 2, next((k for k in range(len(eixo) - 1) if s <= acum[k + 1] + pg.TOL),
                                       len(eixo) - 2)))
    a, b = eixo[i], eixo[i + 1]
    L = math.dist(a, b)
    if L <= pg.TOL:
        return s
    return acum[i] + ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L


def _travessias(eixo, acum, poli) -> list[tuple[float, float]]:
    """D-3378: abscissas de entrada e saída do eixo em cada parede do pilar não convexo (L, U) que ele cruza; vazio no convexo."""
    if not _concavo(poli):
        return []
    trechos: list[tuple[float, float]] = []
    for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
        comp = math.dist(a, b)
        if comp <= pg.TOL:
            continue
        ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
        lado = [(q[1] - a[1]) * ux - (q[0] - a[0]) * uy for q in poli]
        cortes = {0.0, comp}
        for q, r, dq, dr in zip(poli, poli[1:] + poli[:1], lado, lado[1:] + lado[:1]):
            if min(dq, dr) <= 0.0 <= max(dq, dr) and abs(dq - dr) > 1e-12:
                t = dq / (dq - dr)
                cortes.add(min(max((q[0] + t * (r[0] - q[0]) - a[0]) * ux + (q[1] + t * (r[1] - q[1]) - a[1]) * uy, 0.0), comp))
        ordem = sorted(cortes)
        for c0, c1 in zip(ordem, ordem[1:]):
            meio = (c0 + c1) / 2
            if c1 - c0 <= pg.TOL or pg.ponto_no_poligono((a[0] + ux * meio, a[1] + uy * meio), poli) == pg.FORA:
                continue
            s0, s1 = acum[i] + c0, acum[i] + c1
            if trechos and s0 - trechos[-1][1] <= pg.TOL:
                trechos[-1] = (trechos[-1][0], s1)
            else:
                trechos.append((s0, s1))
    return trechos


def _concavo(poli) -> bool:
    giros = [(b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
             for a, b, c in zip(poli, poli[1:] + poli[:1], poli[2:] + poli[:2])]
    return len(poli) >= 3 and min(giros) < -pg.TOL and max(giros) > pg.TOL


def _corte_no_contorno(eixo, s, poli, por_parede: bool = False) -> tuple[float, float] | None:
    """D-2565: abscissas em que a reta do eixo, no trecho que contém s, entra e sai do contorno convexo do pilar. None
    quando não corta ou o contorno não é convexo (pilar em L ou U: fica a projeção da D-2315). `por_parede` (D-3378): no
    contorno não convexo, a entrada e a saída da parede em que s está."""
    concavo = _concavo(poli)
    if len(poli) < 3 or (concavo and not por_parede):
        return None
    acum = _acumulados(eixo)                     # o mesmo trecho de `_abscissa_reta`
    i = next((k for k in range(len(eixo) - 1) if s <= acum[k + 1] + pg.TOL), len(eixo) - 2)
    a, b = eixo[i], eixo[i + 1]
    comp = math.dist(a, b)
    if comp <= pg.TOL:
        return None
    n = (-(b[1] - a[1]) / comp, (b[0] - a[0]) / comp)
    lado = [(q[0] - a[0]) * n[0] + (q[1] - a[1]) * n[1] for q in poli]
    cortes = []
    for q, r, dq, dr in zip(poli, poli[1:] + poli[:1], lado, lado[1:] + lado[:1]):
        if min(dq, dr) <= 0.0 <= max(dq, dr) and abs(dq - dr) > 1e-12:
            t = dq / (dq - dr)
            cortes.append(_abscissa_reta(eixo, s, (q[0] + t * (r[0] - q[0]), q[1] + t * (r[1] - q[1]))))
    if len(cortes) < 2 or max(cortes) - min(cortes) <= pg.TOL:
        return None
    if concavo:
        cortes.sort()
        return next(((c0, c1) for c0, c1 in zip(cortes[::2], cortes[1::2]) if c0 - pg.TOL <= s <= c1 + pg.TOL), None)
    return min(cortes), max(cortes)


def _abscissa_no_meio(pontos, p) -> bool:
    s = _abscissa(pontos, p)
    return 1e-3 < s < pg.comprimento(pontos) - 1e-3


def _no_intervalo(dfs: float, rebaixo: float, espessura: float) -> bool:
    """O topo do muro (dfs abaixo da cota da planta) está na altura da laje: rebaixo ≤ dfs ≤ rebaixo + espessura."""
    return rebaixo - pg.TOL <= dfs <= rebaixo + espessura + pg.TOL


def _distancia_a_regiao(p, contorno, vazios) -> float:
    """Distância (m) do ponto à região do contorno sem os vazios: 0 dentro dela (ou na borda), senão a menor
    distância às arestas do contorno e dos vazios."""
    dentro = pg.ponto_no_poligono(p, contorno) != pg.FORA
    if dentro and all(pg.ponto_no_poligono(p, v) != pg.DENTRO for v in vazios):
        return 0.0
    return min(pg.distancia_ponto_segmento(p, a, b) for poli in [contorno, *vazios]
               for a, b in zip(poli, poli[1:] + poli[:1]))


def _ponto_em(eixo, s) -> tuple[float, float]:
    acum = _acumulados(eixo)
    for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
        L = acum[i + 1] - acum[i]
        if s <= acum[i + 1] + pg.TOL or i == len(eixo) - 2:
            t = 0.0 if L <= 0 else (s - acum[i]) / L
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
    return eixo[-1]


# D-1525: quanto a largura da viga tem de entrar na seção do pilar para a viga se apoiar nele. Era 1 cm (hipótese, para
# não ligar a viga que só encosta na face). D-1845 (VI.10b4e, OBRA-3 R02, 02-SUPERIOR.LDF e FOR0001.POR do TQS V26): a
# V118 (19/55, eixo em x = 2,0276) passa encostada na face do P23 (30/30, centro em x = 1,7826: face em 1,9326 = face
# da viga), sobreposição 0; o LDF lista o P23 entre os apoios da V118 («52P23») e o .POR liga as barras 282/284 da V118
# ao nó 184 do P23. Sem o apoio, o balanço da V118 até o P109 (que nasce nela) descia 1,2 mm (TQS 0,18) e o P109
# pendurava carga no P21 pelas vigas curtas do Hall e da Cobertura. Agora basta encostar (folga de 1 mm para o
# arredondamento das coordenadas). A ponta encostada continua com a regra da face (D-1433)
_SOBREPOSICAO_MINIMA = -0.001


_DISTANCIA_RS = getattr(nucleo.modulo(), "distancia_ao_poligono", None)      # PG.81


def _distancia_poligono(p, poli) -> float:
    if _DISTANCIA_RS is not None and (d := _DISTANCIA_RS(p, poli)) is not None:
        return d
    if pg.ponto_no_poligono(p, poli) != pg.FORA:
        return 0.0
    return min(pg.distancia_ponto_segmento(p, a, b) for a, b in zip(poli, poli[1:] + poli[:1]))


def _saida_do_poligono(eixo, poli, s, sentido) -> float:
    """Abscissa em que o eixo, andando de s no sentido dado, sai do polígono (a face do pilar). Fora dele ou sobre a
    face (viga desenhada até a face do pilar): s. Eixo que corre pela própria face (D-4233): o fim da face."""
    onde = pg.ponto_no_poligono(_ponto_em(eixo, s), poli)
    if onde == pg.FORA:
        return s
    if onde != pg.DENTRO:
        return s + sentido * _corda_no_poligono(eixo, poli, s, sentido)
    acum = _acumulados(eixo)
    if not -pg.TOL <= s <= acum[-1] + pg.TOL:                 # D-3132: o apoio no eixo prolongado
        return s + sentido * _corda_no_poligono(eixo, poli, s, sentido)
    cortes = []
    for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
        for c, d in zip(poli, poli[1:] + poli[:1]):
            t = _corte_segmentos(a, b, c, d)
            if t is not None:
                cortes.append(acum[i] + t * math.dist(a, b))
    adiante = [c for c in cortes if (c - s) * sentido > pg.TOL]
    if not adiante:
        return acum[-1] if sentido > 0 else 0.0
    return min(adiante, key=lambda c: abs(c - s))


def _corda_no_poligono(eixo, poli, s, sentido) -> float:
    """D-1554: comprimento da reta do eixo (o trecho da ponta, prolongado) dentro do polígono, a partir de s andando no
    sentido dado, até a primeira saída (0 se não entra). No meio de um eixo com vértices, a reta do trecho em que s está."""
    acum = _acumulados(eixo)
    if sentido > 0:
        i = next((k for k in range(1, len(eixo)) if s < acum[k] - pg.TOL), len(eixo) - 1)
    else:
        i = next((k for k in range(len(eixo) - 1, 0, -1) if s > acum[k - 1] + pg.TOL), 1)
    a, b = eixo[i - 1], eixo[i]
    L = math.dist(a, b)
    if L <= pg.TOL:
        return 0.0
    d = ((b[0] - a[0]) / L * sentido, (b[1] - a[1]) / L * sentido)
    p = _ponto_em(eixo, s)
    longe = (p[0] + d[0] * 1e3, p[1] + d[1] * 1e3)
    cortes = [t * 1e3 for c, e in zip(poli, poli[1:] + poli[:1])
              if (t := _corte_segmentos(p, longe, c, e)) is not None and t * 1e3 > 1e-6]
    if not cortes:
        return 0.0
    meio = min(cortes) / 2
    if pg.ponto_no_poligono((p[0] + d[0] * meio, p[1] + d[1] * meio), poli) == pg.FORA:
        return 0.0
    return min(cortes)


def _corte_segmentos(a, b, c, d) -> float | None:
    r = (b[0] - a[0], b[1] - a[1])
    q = (d[0] - c[0], d[1] - c[1])
    den = r[0] * q[1] - r[1] * q[0]
    if abs(den) < 1e-15:
        return None
    t = ((c[0] - a[0]) * q[1] - (c[1] - a[1]) * q[0]) / den
    u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
    return t if -1e-12 <= t <= 1 + 1e-12 and -1e-12 <= u <= 1 + 1e-12 else None


def _corte_retas(a, b, c, d) -> tuple[float, float] | None:
    """Interseção das retas a–b e c–d (infinitas); None se paralelas."""
    r = (b[0] - a[0], b[1] - a[1])
    q = (d[0] - c[0], d[1] - c[1])
    den = r[0] * q[1] - r[1] * q[0]
    if abs(den) < 1e-12 * max(1.0, math.hypot(*r) * math.hypot(*q)):
        return None
    t = ((c[0] - a[0]) * q[1] - (c[1] - a[1]) * q[0]) / den
    return (a[0] + t * r[0], a[1] + t * r[1])


# D-1442 (10/12/2026): distância ao longo da viga abaixo da qual duas estações (encontro, vértice, ponta) viram um nó só;
# trecho de viga de poucos centímetros no pórtico só piora o condicionamento (hipótese: 5 cm, menor que qualquer
# largura de viga ou dimensão de pilar)
JUNTAR_ESTACOES = 0.05


def _sem_contato_na_altura(ra, rb, ponto, folga: float = 0.0) -> bool:
    """D-3917: as faixas de altura das duas vigas no `ponto` do encontro (do topo, na cota do piso menos o DFS, ao fundo) têm folga entre si:
    os eixos se cruzam em planta, mas uma viga passa por baixo da outra. O fundo de uma encostado no topo da outra ainda é contato.
    Na mudança de seção valem os dois trechos: a V137 da OBRA-2 fica a 0,13 m do trecho de 50 cm da V102 e encosta no de 98 cm, e as
    duas se ligam. A viga inclinada (`dfs_fim`) fica de fora: as rampas têm regra própria (D-2011/D-2998). `folga`: a distância livre a mais
    que ainda liga; 0 como o TQS (EST-NIVEIS-SONDA2: o apoio declarado liga com 0 e não liga com 0,10 m ou mais)."""
    if getattr(ra, "dfs_fim", None) is not None or getattr(rb, "dfs_fim", None) is not None:
        return False
    faixas = []
    for r in (ra, rb):
        trechos, s = trechos_ao_longo(r), _abscissa(r.pontos, ponto)
        juntos = [t for t, fim in zip(trechos, [t[0] for t in trechos[1:]] + [math.inf]) if t[0] - 1e-3 <= s <= fim + 1e-3]
        faixas.append((min(d for _s, _b, _h, d in juntos), max(d + h for _s, _b, h, d in juntos)))
    (topo_a, fundo_a), (topo_b, fundo_b) = faixas
    return topo_a > fundo_b + folga + pg.TOL or topo_b > fundo_a + folga + pg.TOL


IGUAL_SOLTO = 2e-3            # m, D-3917: nó da viga no cruzamento em que ela passa solta (a precisão para igualar nós)


def _pilares_da_viga(r, pilares) -> int:
    """Quantos dos contornos `pilares` o corpo da viga alcança: o eixo a até meia largura deles (D-3917)."""
    eixo = [tuple(q) for q in r.pontos]
    n = 0
    for poli in pilares:
        poli = list(poli)
        perto = any(pg.distancia_ponto_segmento(q, a, b) <= r.b / 2 + pg.TOL for q in poli for a, b in zip(eixo, eixo[1:]))
        n += perto or any(pg.ponto_no_poligono(q, poli) != pg.FORA for q in (*eixo, _ponto_em(eixo, _abscissa(eixo, pg.centroide(poli)))))
    return n


def passa_solta(ra, rb, desenhado: bool, folga: float, pilares, apoiam=None) -> bool:
    """D-3917: as vigas se encontram em planta e a análise não as liga. O dimensionamento (`vigas.entrada`) pergunta aqui, para não contar
    como apoio a viga que a análise soltou. Os outros argumentos, como em `_encontros_ligados`."""
    achados = _encontros_de_vigas(ra, rb, desenhado)
    return bool(achados) and not _encontros_ligados(achados, ra, rb, desenhado, folga, pilares, apoiam)


def _encontros_ligados(achados, ra, rb, desenhado: bool, folga: float, pilares, apoiam=None) -> list:
    """D-3917: os encontros (`_encontros_de_vigas`) em que o TQS liga as duas vigas, medidos na EST-NIVEIS-SONDA e na SONDA2 (V26.8, 26/12/2026).
    - Com distância livre na altura, nem o apoio declarado liga. No lançamento do Estructo só se soltam as vigas que têm cada uma dois
      pilares ou mais: as outras (ponta em T ou que passa do eixo, canto) ficariam sem apoio ou em balanço, e continuam ligadas. No
      edifício lido do TQS (`desenhado` falso) o apoio do LDF já é o que o TQS aceitou.
    - O cruzamento em X sem quem recebe e quem apoia («N» nas duas) não liga nem com as duas no mesmo nível. No lançamento do Estructo a
      mais alta recebe (D-991), como a ponte manda ao TQS.
    `pilares`: os contornos de todos os da planta; `apoiam`: os que chegam de baixo (ou penduram a viga), quando não são todos."""
    apoiam = pilares if apoiam is None else apoiam
    declarado = rb.id in (ra.apoios or ()) or ra.id in (rb.apoios or ())
    if declarado and not desenhado:
        return achados
    saida = []
    for e in achados:
        q, forma, ponta = e
        if any(_distancia_a_regiao(q, poli, ()) <= max(ra.b, rb.b) / 2 + pg.TOL for poli in pilares):
            liga = True          # no pilar (ou com o eixo a até meia largura da face) cada uma vai ao nó dele, na altura que for
        elif _sem_contato_na_altura(ra, rb, q, folga):
            liga = desenhado and (bool(ponta) or min(_pilares_da_viga(ra, apoiam), _pilares_da_viga(rb, apoiam)) < 2)
        else:
            liga = desenhado or forma != "X"
        if liga:
            saida.append(e)
    return saida


def _encontros_de_vigas(ra, rb, canto_desenhado: bool = True) -> list[tuple[tuple[float, float], str, str]]:
    """Encontros dos eixos desenhados de duas vigas: (ponto, "L"/"T"/"X", id da viga cuja ponta encontra).
    Ponta a até meia largura do eixo da outra conta (viga desenhada até a face da outra); o ponto do encontro em T é a
    projeção da ponta no eixo da que recebe. Todos os cruzamentos do par entram. `canto_desenhado` (D-3919): o canto em L
    das pontas que não se tocam (K.2c) conta; no edifício lido do TQS, não: as vigas ligadas têm o mesmo nó na planta."""
    saida = []
    for v, o in ((ra, rb), (rb, ra)):
        for q in (v.pontos[0], v.pontos[-1]):
            if any(math.dist(q, x) <= 1e-3 for x in (o.pontos[0], o.pontos[-1])):
                saida.append((tuple(q), "L", v.id))
                continue
            perto = min(((pg.distancia_ponto_segmento(q, a, b), a, b) for a, b in zip(o.pontos, o.pontos[1:])),
                        key=lambda t: t[0])
            if perto[0] <= o.b / 2 + 1e-3:
                t = _projecao(q, perto[1], perto[2])
                ponto = (perto[1][0] + t * (perto[2][0] - perto[1][0]), perto[1][1] + t * (perto[2][1] - perto[1][1]))
                if _abscissa_no_meio(o.pontos, ponto):
                    saida.append((ponto, "T", v.id))
    for a, b in zip(ra.pontos, ra.pontos[1:]):
        for c, d in zip(rb.pontos, rb.pontos[1:]):
            t = _corte_segmentos(a, b, c, d)
            if t is None:
                continue
            x = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            if not any(math.dist(x, e[0]) <= max(ra.b, rb.b) for e in saida):
                saida.append((x, "X", ""))
    # canto em L desenhado face a face, sem pilar (K.2c): as retas das pontas se cortam a até meia largura da outra
    # viga de cada ponta, com ângulo de pelo menos 30° entre elas (sequência quase colinear não é canto). Canto
    # oblíquo (K.2d, D-61): a ponta desenhada até a face da outra fica a b/(2·sen α) do corte dos eixos
    for qa, viz_a in ((ra.pontos[0], ra.pontos[1]), (ra.pontos[-1], ra.pontos[-2])) if canto_desenhado else ():
        for qb, viz_b in ((rb.pontos[0], rb.pontos[1]), (rb.pontos[-1], rb.pontos[-2])):
            da, db = (viz_a[0] - qa[0], viz_a[1] - qa[1]), (viz_b[0] - qb[0], viz_b[1] - qb[1])
            na, nb = math.hypot(*da), math.hypot(*db)
            if na <= pg.TOL or nb <= pg.TOL:
                continue
            seno = abs(da[0] * db[1] - da[1] * db[0]) / (na * nb)
            if seno < 0.5 - 1e-9:                          # 30° exatos entram (sen 30° em ponto flutuante < 0,5)
                continue
            x = _corte_retas(qa, viz_a, qb, viz_b)
            if x is None or math.dist(qa, x) > rb.b / (2 * seno) + 1e-3 or math.dist(qb, x) > ra.b / (2 * seno) + 1e-3:
                continue
            if not any(math.dist(x, e[0]) <= max(ra.b, rb.b) for e in saida):
                saida.append((x, "L", ""))
    unicos = []
    for e in saida:                       # L achado pelos dois lados: um só
        if not any(math.dist(e[0], u[0]) <= 1e-3 for u in unicos):
            unicos.append(e)
    return unicos


# D-2539: barra de diafragma do .POR do TQS (A = 10⁴ m², b = 10 m, h = 0,01 m). Aqui A = 10³ m²: já é rígida na força
# normal (~10³ × o maior pilar), e área maior piora o condicionamento do solver (com 10⁵, deslocamentos a 2·10⁻⁶)
FAIXA_TQS_AREA, FAIXA_TQS_B, FAIXA_TQS_H = 1.0e3, 10.0, 0.01


def _secao_girada(pol) -> bool:
    """D-2539: o lado maior da seção do pilar não é paralelo a x nem a y (folga de 1°)."""
    if not pol or len(pol) < 3:
        return False
    q = [tuple(map(float, v)) for v in pol]
    dx, dy = max(((q[(k + 1) % len(q)][0] - q[k][0], q[(k + 1) % len(q)][1] - q[k][1]) for k in range(len(q))),
                 key=lambda v: math.hypot(*v))
    return min(abs(dx), abs(dy)) > math.sin(math.radians(1.0)) * math.hypot(dx, dy)


def _distancia_faces(a, b) -> float:
    """D-2428: menor distância entre os contornos de dois pilares (0 sem contorno)."""
    if not a or not b or len(a) < 2 or len(b) < 2:
        return 0.0
    a = [tuple(map(float, q)) for q in a]
    b = [tuple(map(float, q)) for q in b]
    d = math.inf
    for pontos, pol in ((a, b), (b, a)):
        for p in pontos:
            for k in range(len(pol)):
                d = min(d, pg.distancia_ponto_segmento(p, pol[k], pol[(k + 1) % len(pol)]))
    return round(d, 6)


def _chave_nome(nome: str):
    """D-2018: ordem natural do nome do pilar (P2 antes de P10; P970 depois de P21)."""
    return tuple((0, int(t)) if t.isdigit() else (1, t) for t in re.findall(r"\d+|\D+", nome or ""))
