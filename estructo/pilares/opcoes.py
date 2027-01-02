"""Opções do dimensionamento de pilares lidas da Central de critérios (U.10e; regra do Eng. Rodrigo de 13/11/2026:
toda opção configurável, normativa ou de decisão do engenheiro, fica nos critérios, categoria Pilares).

`opcoes_dos_criterios` dá o valor efetivo de cada chave `pilares_*` no ponto pedido (escritório, edifício,
pavimento, elemento) e `OpcoesPilar.kw_lance()` / `kw_arranjo()` os repassam aos motores (`secoes_lance`,
`arranjos`, `transversal`). Sem Qt.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.pilares.arranjos import BITOLAS_PADRAO
from estructo.pilares.esbeltez import (
    CASO_D_MAIOR_EXTREMO,
    M1D_MIN_COEF,
)
from estructo.pilares.obliqua import METODO_CURVATURA, METODO_KAPPA_ITERATIVO

# D-1080: texto do critério `pilares_segunda_ordem_metodo` → método do pilar-padrão (`obliqua.METODOS`)
METODOS_SEGUNDA_ORDEM = {"Rigidez κ aproximada (15.8.3.3.3)": METODO_KAPPA_ITERATIVO,
                         "Curvatura aproximada (15.8.3.3.2)": METODO_CURVATURA}

# D-2626: a seção do TQS Pilar: malha de 20 × 20 quadros e Es = 21·10⁶ tf/m² (critério do TQS) em MPa
DIVISOES_MALHA_TQS = 20
ES_TQS = 2100.0 * 98.0665

NORMA_PADRAO = "NBR 6118:2023 + Emenda 2026"
# D-2062: opções do critério `pilares_estribo_por_bitola`
ESTRIBO_TABELA = "Tabela do escritório (φ10→5; 12,5 a 20→6,3; 25→8)"


@dataclass(frozen=True)
class OpcoesPilar:
    caso_d: str = CASO_D_MAIOR_EXTREMO
    altera_mb_tqs: bool = False
    m1d_min_coef: tuple[float, float] = M1D_MIN_COEF
    gama_f_max_m0: float = 1.5
    dispensa_pela_cortante: bool = True      # IP.2f (D-1374): como o TQS
    emenda_traspasse: bool = True
    taxa_maxima: float = 0.08            # D-2065: As,máx/Ac da 17.3.5.3.2 (critério `pilares_taxa_maxima`)
    # D-4539: entre eixos das barras, com o limite da 18.4.2.2 (critério `pilares_espacamento_maximo`, 30 cm de fábrica como o TQS)
    espacamento_maximo_mm: float = 400.0
    fator_vertice: float = 1.25
    bitolas: tuple[float, ...] = BITOLAS_PADRAO
    bitolas_estribo: tuple[float, ...] = (5.0, 6.3, 8.0, 10.0)
    passo_estribo: float = 10.0          # mm
    saltos_canto: int = 0                # U.10b2b: cantos até n bitolas acima das intermediárias (0 = bitola única)
    # U.10b2n (D-228): uniformização entre lances (`pilares.uniformizacao`)
    lance_superior_nao_excede: bool = True
    selecao_bitolas_lances: str = "Por lance"
    porcentagem_lances: float = 10.0     # %
    mesma_distribuicao_lances: bool = True   # D-419
    # D-2063: a regra do lance de cima pula o lance recusado. Padrão da classe False (testes do U.10b2n); o dos
    # critérios é True
    regra_atravessa_recusado: bool = False
    # D-2064: aço crescente de cima para baixo na prumada (a regra também compara a área); desligado por padrão
    aco_crescente_prumada: bool = False
    uniformizar_lances: bool = True          # PG.13: desligado, sem a uniformização (estudo rápido)
    circular_curvatura: bool = False         # PG.14: 2ª ordem do circular pela curvatura aproximada (D-981)
    envoltoria_octogono: bool = True         # PG.19: envoltória mínima em 8 pontos, em vez de 24 (D-982)
    envoltoria_circunscrita: bool = False    # D-2448: os 8 pontos sobre a elipse, como o TQS; True = octógono por fora
    # D-1080 (05/12/2026): 2ª ordem local do retangular pelo pilar-padrão com rigidez κ aproximada, como o TQS
    metodo_segunda_ordem: str = METODO_KAPPA_ITERATIVO
    # D-1081: o M1d,mín só pela envoltória mínima (15.3.2), sem entrar na seção intermediária, como o TQS
    minimo_so_envoltoria: bool = True
    # D-1760: seção intermediária com αb·M1d,A + M2 de cada direção (sem o «≥ M1d,A», que fica no topo e na base), como
    # o TQS Pilar
    intermediaria_alfa_b: bool = True
    # FR.2a (procedimento França 9300, D-1063): pilar que nasce em sapata, ℓe do 1º lance com este acréscimo (m; a cota
    # da sapata pode descer na obra); 0 = desligado
    acrescimo_sapata: float = 0.0
    # D-1841: ℓe por direção da seção (o nível só trava a direção em que tem viga ou laje), como o TQS Pilar
    le_por_direcao: bool = True
    # D-2432: no ℓ por direção, a laje do nível só trava onde não há viga na direção (como o TQS: uma viga por direção)
    le_viga_antes_da_laje: bool = True
    # D-2449: ℓe = distância entre os eixos dos elementos que travam, mesmo menor que o lance (TQS: INICIA.LST)
    le_entre_eixos: bool = True
    # D-2433: um Nd por combinação no lance inteiro, o da base (como o TQS Pilar); padrão da classe False (calculadora
    # direta e testes antigos); o dos critérios, sim
    n_da_base: bool = False
    # D-3019: a envoltória mínima com a 2ª ordem do próprio M1d,mín, mesmo na combinação que a dispensa (como o TQS Pilar);
    # padrão da classe False (calculadora direta e testes antigos); o dos critérios, sim
    envoltoria_com_2a_ordem: bool = False
    # D-3131: multiplicador do As nas combinações de tração, como o TQS Pilar (2); padrão da classe 1, só o equilíbrio
    fator_as_tracao: float = 1.0
    # D-1842: coeficiente de fluência φ(t∞, t0) da 15.8.4, para os lances com λ > 90
    fluencia_phi: float = 2.5
    # D-2021: no método geral do lance esbelto, o ℓe da direção esbelta quando a outra tem λ ≤ 35 (15.8.2) e o pico do
    # diagrama da 2ª ordem em 1,10·fcd (Figura 15.1). Padrão da classe False (testes do U.7/D-1842); o dos critérios, sim
    le_direcao_esbelta: bool = False
    segunda_ordem_1_10_fcd: bool = False
    # D-3510: 90 < λ ≤ 140 pelo pilar-padrão N-M-1/r com a rigidez secante, como o TQS Pilar, em vez do método geral.
    # Padrão da classe False (testes do D-1842/D-2021); o dos critérios, sim
    esbelto_nm1r: bool = False
    # U.11d2 (D-4530): no pilar «Discretizado» com mais de uma lâmina, as faixas com os esforços de cada lâmina do pórtico
    faixas_do_portico: bool = True
    # U.11d4 (D-4635): os critérios L103 e L117 do pórtico, que dividem as lâminas da barra única nas faixas do torsor
    faixa_comprimento_max: float = 1.0
    faixa_larguras_max: float = 5.0
    # D-2060: a maior bitola com até esta fração de área acima do arranjo de menor peso (como o TQS Pilar); 0 = só o
    # menor peso. O padrão da classe é 0 (calculadora direta e testes do U.10b1); o dos critérios é 10 %
    folga_bitola_maior: float = 0.0
    # D-2062: φt mínimo pela tabela do escritório (φ10→5; 12,5–20→6,3; 25→8). Padrão da classe False (calculadora
    # direta e testes da 18.4.3); o dos critérios é a tabela
    estribo_tabela: bool = False
    # VI.11c2w (D-2431, critério `pilares_materiais_kgf_tqs`): fck do lance e fyk das barras e dos estribos de classe
    # lidos em kgf/cm² como o TQS (C30 = 29,42 MPa, CA-50 = 490,3 MPa; `normas.materiais_6118`), só no cálculo
    materiais_kgf_tqs: bool = False
    # VI.11d2s9 (D-2626, critério `pilares_secao_malha_tqs`): na seção retangular, o encurtamento limite do concreto no
    # centro do quadro extremo de uma malha de 20 × 20, como o TQS Pilar; em todas as formas, Es = 2100 tf/cm² (205,9 GPa)
    secao_malha_tqs: bool = False

    @property
    def divisoes_malha(self) -> int:
        """`SecaoConcreto.divisoes_malha` da seção do lance (D-2626)."""
        return DIVISOES_MALHA_TQS if self.secao_malha_tqs else 0

    def fck_calculo(self, fck: float) -> float:
        """MPa: o fck do dimensionamento do lance (D-2431)."""
        from estructo.normas import materiais_6118 as pm6118
        return pm6118.fck_kgf_tqs(fck) if self.materiais_kgf_tqs else fck

    def fck_classe(self, fck_calculo: float) -> float:
        """MPa: a classe de que saiu o fck do cálculo, para εc2, εcu, n e ηc do diagrama (D-2431); 0 = o próprio fck."""
        from estructo.normas import materiais_6118 as pm6118
        return pm6118.classe_do_fck_kgf_tqs(fck_calculo) if self.materiais_kgf_tqs else 0.0

    def aco_calculo(self):
        """O `Aco` das barras longitudinais do cálculo (D-2431, D-2626); None = o padrão (CA-50 da classe)."""
        if not (self.materiais_kgf_tqs or self.secao_malha_tqs):
            return None
        from estructo.concreto.secao import Aco
        from estructo.normas import materiais_6118 as pm6118
        kw = {"es": ES_TQS} if self.secao_malha_tqs else {}                        # D-2626
        return Aco(fyk=pm6118.fyk_kgf_tqs(500.0) if self.materiais_kgf_tqs else 500.0, **kw)

    def criterio_lances(self):
        """`uniformizacao.CriterioLances` destas opções."""
        from estructo.pilares.uniformizacao import CriterioLances
        return CriterioLances(self.selecao_bitolas_lances, self.porcentagem_lances, self.lance_superior_nao_excede,
                              self.mesma_distribuicao_lances, self.regra_atravessa_recusado,
                              self.aco_crescente_prumada)

    def kw_lance(self) -> dict:
        """Argumentos de `secoes_lance.analisar_lance_pilar_padrao`."""
        kw = {"caso_d": self.caso_d, "altera_mb_tqs": self.altera_mb_tqs, "m1d_min_coef": self.m1d_min_coef,
              "minimo_so_envoltoria": self.minimo_so_envoltoria,
              "intermediaria_alfa_b": self.intermediaria_alfa_b, "fluencia_phi": self.fluencia_phi}
        if self.n_da_base:                    # D-2433 (sem ele, os argumentos ficam como antes)
            kw["n_da_base"] = True
        if self.envoltoria_com_2a_ordem:      # D-3019
            kw["envoltoria_com_2a_ordem"] = True
        kw.update(self.kw_tracao())
        if self.le_direcao_esbelta or self.segunda_ordem_1_10_fcd:
            kw["metodo_geral_tqs"] = (self.le_direcao_esbelta, self.segunda_ordem_1_10_fcd)
        if self.esbelto_nm1r:                 # D-3510
            kw["esbelto_nm1r"] = True
        if self.envoltoria_octogono:          # 8 pontos sobre a elipse (D-2448) ou do octógono circunscrito (D-982)
            kw.update(n_pontos_envoltoria=8, envoltoria_circunscrita=self.envoltoria_circunscrita)
        return kw

    def kw_tracao(self) -> dict:
        """D-3131: o fator do As na tração para as análises do lance (vazio = só o equilíbrio, os argumentos de antes)."""
        return {"fator_as_tracao": self.fator_as_tracao} if self.fator_as_tracao != 1.0 else {}

    def kw_cortante(self) -> dict:
        """Argumentos de `transversal.cortante_modelo_i`."""
        kw = {"gama_f_max": self.gama_f_max_m0, "dispensa_pela_cortante": self.dispensa_pela_cortante}
        if self.materiais_kgf_tqs:                       # D-2431: fywk do CA-50 em kgf/cm²
            from estructo.normas import materiais_6118 as pm6118
            kw["fywk"] = pm6118.fyk_kgf_tqs(500.0)
        return kw

    def kw_estribo(self) -> dict:
        """Argumentos de `transversal.estribo_do_lance` (U.10c2)."""
        return {"bitolas_t": self.bitolas_estribo, "passo": self.passo_estribo, "tabela_bitola": self.estribo_tabela,
                **self.kw_cortante()}

    def kw_arranjo(self) -> dict:
        """Argumentos de `arranjos.menor_arranjo` (inclui os do lance)."""
        kw = {"bitolas": self.bitolas, "emenda_traspasse": self.emenda_traspasse, "taxa_maxima": self.taxa_maxima,
              "espacamento_maximo_mm": self.espacamento_maximo_mm,
              "fator_vertice": self.fator_vertice, "saltos_canto": self.saltos_canto, **self.kw_lance()}
        if (aco := self.aco_calculo()) is not None:      # D-2431/D-2626 (sem eles, os argumentos ficam como antes)
            kw["aco"] = aco
        return kw


def opcoes_dos_criterios(sobrescritas=(), norma: str = NORMA_PADRAO, **escopo) -> OpcoesPilar:
    """Opções efetivas no ponto dado (`edificio`, `pavimento`, `elemento` como em `criterios.valor_efetivo`)."""
    from estructo.criterios import valor_efetivo

    def v(chave):
        return valor_efetivo(chave, sobrescritas, norma, **escopo).valor

    from estructo.desenho import ferros
    escritorio = v("bitolas_disponiveis")                 # preferência geral do escritório (P.8a)
    try:
        bitolas = ferros.filtrar(sorted(v("pilares_bitolas_longitudinais")), escritorio)
    except ValueError:
        raise ValueError("nenhuma bitola longitudinal disponível nos critérios de pilares e do escritório") from None
    try:
        estribos = ferros.filtrar(sorted(v("pilares_bitolas_estribos")), escritorio)
    except ValueError:
        raise ValueError("nenhuma bitola de estribo disponível nos critérios de pilares e do escritório") from None
    return OpcoesPilar(
        caso_d=v("pilares_alfa_b_caso_d"),
        altera_mb_tqs=v("pilares_m1d_min_altera_mb"),
        m1d_min_coef=(v("pilares_m1d_min_parcela_fixa"), v("pilares_m1d_min_parcela_h")),
        gama_f_max_m0=v("pilares_gama_f_max_m0"),
        dispensa_pela_cortante=bool(v("pilares_dispensa_minimo_cortante_tqs")),
        emenda_traspasse=v("pilares_emenda_traspasse"),
        taxa_maxima=float(v("pilares_taxa_maxima")) / 100.0,
        espacamento_maximo_mm=float(v("pilares_espacamento_maximo")) * 1000.0,        # D-4539
        fator_vertice=v("pilares_tolerancia_vertice"),
        bitolas=bitolas,
        bitolas_estribo=estribos,
        passo_estribo=v("pilares_passo_espacamento_estribos") * 1000.0,
        saltos_canto=int(round(v("pilares_bitolas_mistas_saltos"))),
        lance_superior_nao_excede=v("pilares_lance_superior_nao_excede"),
        selecao_bitolas_lances=v("pilares_selecao_bitolas_lances"),
        porcentagem_lances=v("pilares_porcentagem_admissivel_lances"),
        mesma_distribuicao_lances=v("pilares_mesma_distribuicao_lances"),
        regra_atravessa_recusado=bool(v("pilares_regra_atravessa_recusado")),
        aco_crescente_prumada=bool(v("pilares_aco_crescente_prumada")),
        uniformizar_lances=v("pilares_uniformizar_lances"),
        circular_curvatura=v("pilares_circular_segunda_ordem") != "Método geral",
        envoltoria_octogono=v("pilares_envoltoria_minima_pontos") != "Elipse com 24 pontos",
        envoltoria_circunscrita=v("pilares_envoltoria_minima_pontos") == "Octógono circunscrito (8 pontos)",
        metodo_segunda_ordem=METODOS_SEGUNDA_ORDEM[v("pilares_segunda_ordem_metodo")],
        minimo_so_envoltoria=bool(v("pilares_minimo_so_envoltoria")),
        intermediaria_alfa_b=bool(v("pilares_intermediaria_alfa_b")),
        acrescimo_sapata=float(v("pilares_acrescimo_sapata")),
        le_por_direcao=bool(v("pilares_le_por_direcao")),
        le_viga_antes_da_laje=bool(v("pilares_le_viga_antes_da_laje")),                # D-2432
        le_entre_eixos=bool(v("pilares_le_entre_eixos")),                              # D-2449
        n_da_base=bool(v("pilares_n_da_base_no_lance")),                               # D-2433
        envoltoria_com_2a_ordem=bool(v("pilares_envoltoria_minima_2a_ordem")),         # D-3019
        fator_as_tracao=float(v("pilares_fator_as_tracao")),                           # D-3131
        fluencia_phi=float(v("pilares_coeficiente_fluencia")),
        le_direcao_esbelta=bool(v("pilares_le_direcao_esbelta")),
        segunda_ordem_1_10_fcd=bool(v("pilares_segunda_ordem_1_10_fcd")),
        esbelto_nm1r=bool(v("pilares_esbeltos_nm1r")),                                 # D-3510
        faixas_do_portico=bool(v("pilares_faixas_do_portico")),                        # D-4530
        faixa_comprimento_max=float(v("portico_faixa_comprimento_max")),
        faixa_larguras_max=float(v("portico_faixa_larguras_max")),
        folga_bitola_maior=float(v("pilares_folga_bitola_maior")) / 100.0,
        estribo_tabela=v("pilares_estribo_por_bitola") == ESTRIBO_TABELA,
        materiais_kgf_tqs=bool(v("pilares_materiais_kgf_tqs")),                       # D-2431
        secao_malha_tqs=bool(v("pilares_secao_malha_tqs")))                           # D-2626
