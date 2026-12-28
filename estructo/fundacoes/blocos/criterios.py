"""Critérios dos blocos sobre estacas lidos do catálogo (`estructo.criterios`, categoria Fundações). Sem Qt.

Regra geral do Eng. Rodrigo (13/11/2026): toda opção configurável, por norma ou por decisão do engenheiro, fica nos
critérios. Aqui os valores efetivos (padrão → escritório → edifício → elemento) viram os parâmetros que os módulos dos
blocos recebem, inclusive as escolhas (método de reações, estacas sem tração, solução da treliça, tirantes) com os
tipos de critério do P.8a.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from estructo import criterios as cr


@dataclass(frozen=True)
class ParametrosBlocos:
    espacamento_min_d: float
    folga_borda: float                  # m
    eficiencia_grupo: bool
    fator_horizontal: float
    beta: float
    tg_min: float
    fracao_distribuicao: float
    consumo_cimento: float              # kg/m³
    wk_pele: float                      # mm
    phi_pele: float                     # mm
    phi_tirante: float                  # mm
    phi_d_linha: float                  # mm
    metodo_reacoes: str                 # "Rígido 6 GL (R2)", "Nokkentved (R1)", "Grelha sobre molas (R3)" ou "Placa…(R4)"
    estacas_sem_tracao: bool
    solucao_trelica: str                # "elástica" ou "mínimo aço"
    tirantes: str                       # "contorno", "delaunay" ou "todas"
    momento_nao_absorvido: str = "travamento"   # D-210: "travamento" ou "recusar"
    folgas_3d: bool = True              # D-384: folgas do detalhe (Eng. Rodrigo, 23/11/2026: ligada como padrão)
    tg_altura: float = 0.57             # D-247: tg θ alvo das bielas na altura automática (provisório)
    estacas_bloco_maior: float = 4.0    # D-253: acima disto, desenho de bloco maior (pranchas 006/007)
    bitolas_disponiveis: tuple | None = None   # bitolas do escritório (P.8a; otimização, item 6); None = todas
    embutimento_min: float = 0.05       # m, aviso (D-653)
    altura_min: float = 0.40            # m, aviso (D-653)
    flexivel: str = "automático (D-211)"   # Q.7, D-650: "automático (D-211)", "só bielas e tirantes", "sempre pelo sólido"
    estacas_comprimento: float = 12.0   # m, D-255: comprimento da estaca sem comprimento (rigidez axial do flexível)
    gama_solo: float = 18.0             # kN/m³, Q.4d (D-700): solo sobre o topo do bloco
    secao_pilar_b1: str = "retangular"  # Q.5j1/Q.5k8 (D-702): padrão do TQS; "quadrado equivalente", "nenhuma"
    taxa_pilar_fusco: float = 0.03      # Q.5j2 (D-703): ρ do pilar no Fusco A (Fig. 11.2-c), 1 % a 3 %
    gama_n: float = 1.2                 # D-704: γn sobre os esforços do dimensionamento do bloco (padrão do TQS)
    braco: str = "TQS"                  # D-706: "TQS" (z = d − x/2 do MBT) ou "β·d" (D-202)
    mult_malha: float = 1.25            # D-705: multiplicador da malha uniforme vinda da treliça (padrão do TQS)
    no_pilar: str = "área ampliada (Fusco, TQS)"   # D-2074: nó do pilar na área ampliada ou por quarto do pilar
    gama_n_no_estaca: float = 0.0       # D-2079: 1 = o nó da estaca com γn; 0 = sem, como o TQS (TensEst)
    tirante_principal: str = "MBT do TQS"   # D-2365: «MBT do TQS» ou «treliça do Estructo»
    largura_no: float = 0.85           # D-2446: fração da largura do bloco que limita o espraiamento sob o pilar (0 = sem)
    coef_altura_util: float = 0.9       # D-2365: COEFRED do TQS, z = coef·(h − estaca no bloco − x/2); 0 = d − x/2
    mbt_varios: float = 1.0             # D-3786: o MBT também com vários pilares, pelo pilar envolvente do TQS
    mbt_triangular: float = 1.0         # D-3787: o MBT do TQS no bloco de três estacas em triângulo
    mbt_cinco: float = 1.0              # D-3861: e no de cinco, em pentágono ou em quadrado com uma no centro
    mbt_excentrico: float = 1.0         # D-3122: o MBT também com o pilar fora do centro das estacas, como o TQS
    quadrado_tolerancia: float = 0.09   # m, D-2365: bloco «quadrado» (x e y igualados pela maior, com o MBT do TQS)

    tirante_7_24: str = "CEB-FIP do TQS"    # D-2444: 7 a 24 estacas, «CEB-FIP do TQS» ou «treliça do Estructo»
    ceb_mult: float = 1.25              # D-2444: multiplicador da principal de 7 a 24 estacas (padrão do TQS)
    bielas_rasas: bool = False          # D-2590: treliça sem solução aceita bielas até 25°, com aviso (obra do TQS)

    def reacoes(self):
        """Função de reações do critério (assinatura `f(bloco, carga)`)."""
        from estructo.fundacoes.blocos import reacoes as rc
        if self.metodo_reacoes.startswith("Nokkentved"):
            return rc.nokkentved
        if self.metodo_reacoes.startswith("Grelha"):
            from estructo.fundacoes.blocos import grelha as gr
            if self.estacas_sem_tracao:
                return lambda bloco, carga: gr.grelha_sobre_molas(bloco, carga, frozenset(e.id for e in bloco.estacas))
            return gr.grelha_sobre_molas
        if self.metodo_reacoes.startswith("Placa"):
            from estructo.fundacoes.blocos import placa as pl
            if self.estacas_sem_tracao:
                return lambda bloco, carga: pl.placa_sobre_molas(bloco, carga, frozenset(e.id for e in bloco.estacas))
            return pl.placa_sobre_molas
        if self.estacas_sem_tracao:
            return lambda bloco, carga: rc.rigido_6gl(bloco, carga, frozenset(e.id for e in bloco.estacas))
        return rc.rigido_6gl

    def d_linha(self, bloco) -> float:
        """Cota do eixo do tirante com a bitola do critério (mm → m): max(cobrimento, embutimento) + φ/2 (D-202)."""
        from estructo.fundacoes.blocos.bielas import d_linha_padrao
        return d_linha_padrao(bloco, self.phi_d_linha / 1000.0)

    def trelica(self, bloco) -> dict:
        """Argumentos de `bielas.montar` (β, d', tirantes, tg θ mínima, momento não absorvido)."""
        return dict(beta=self.beta, d_linha=self.d_linha(bloco), tirantes=self.tirantes, tg_min=self.tg_min,
                    momento_nao_absorvido=self.momento_nao_absorvido, braco=self.braco)

    def complementares(self) -> dict:
        """Argumentos de `complementares.calcular` (distribuição, cimento e pele)."""
        return dict(fracao_distribuicao=self.fracao_distribuicao, consumo_cimento=self.consumo_cimento,
                    phi_pele=self.phi_pele, wk_pele=self.wk_pele)

    def armacao(self):
        """`armacao.Parametros` com as bitolas do motor restritas às disponíveis do escritório (otimização, item 6)."""
        from estructo.desenho import ferros
        from estructo.fundacoes.blocos import armacao as ar
        base = ar.Parametros(folgas_3d=bool(self.folgas_3d))
        return replace(base, bitolas=ferros.filtrar(base.bitolas, self.bitolas_disponiveis))

    def usa_flexivel(self, bloco) -> bool:
        """Q.7 (D-650): o bloco vai ao modelo sólido? Automático: quando a D-211 o classifica como flexível
        (`comparacao.rigido`)."""
        if self.flexivel.startswith("só"):
            return False
        if self.flexivel.startswith("sempre"):
            return True
        from estructo.fundacoes.blocos.comparacao import rigido
        return not rigido(bloco)

    def mbt_tqs(self, bloco, nec, combinacoes):
        """D-2365: `Necessidades` com os tirantes principais pelo MBT do TQS e o bloco quadrado igualado, quando o
        critério pede e o bloco cabe no MBT (`mbt_tqs.aplica`); senão, a da treliça."""
        from estructo.fundacoes.blocos import ceb_tqs
        from estructo.fundacoes.blocos import mbt_tqs as mb
        if self.tirante_7_24.startswith("CEB"):                    # D-2444: 7 a 24 estacas
            ceb = ceb_tqs.aplicar(bloco, nec, combinacoes, self.gama_n, self.phi_d_linha / 1000.0, self.ceb_mult,
                                  self.quadrado_tolerancia)
            if ceb is not None:
                return ceb
        if not self.tirante_principal.startswith("MBT"):
            return nec
        d = bloco.altura - self.d_linha(bloco)
        fx = mb.faixas(bloco, combinacoes, self.gama_n, self.coef_altura_util, d, self.largura_no, self.mbt_excentrico >= 0.5,
                       self.mbt_varios >= 0.5, self.mbt_cinco >= 0.5)
        if fx is None:
            casos = tuple(n for n, liga in ((3, self.mbt_triangular), (5, self.mbt_cinco)) if liga >= 0.5)
            a_s = mb.tirante_poligonal(bloco, combinacoes, self.gama_n, self.coef_altura_util, d, self.largura_no, casos)
            return nec if a_s is None else mb.nos_lados(bloco, nec, a_s)
        centro = mb.quadrado_com_centro(bloco.estacas)
        if len(bloco.pilares) > 1 or centro:                             # D-3786 e D-3861: a treliça, com as posições reais, fica como piso
            fx = mb.com_piso(fx, nec.faixas)
        # D-2446: a malha uniforme que substitui as faixas que não cabem (D-2077) não fica abaixo do MBT
        # D-3861: fora da grade a malha é a armação do bloco e leva o multiplicador da D-705, como no TQS
        fator = self.mult_malha if centro else 1.0
        soma = {d: fator * sum(f.as_cm2 for f in fx if f.direcao == d) for d in ("x", "y")}
        nec = replace(nec, faixas=fx, as_uniforme_x=max(nec.as_uniforme_x, soma["x"]),
                      as_uniforme_y=max(nec.as_uniforme_y, soma["y"]), avisos=tuple(nec.avisos) + (
            "tirantes principais pelo MBT do TQS: a mesma reação em todas as estacas (n·Rmáx com o peso próprio), "
            "Rs = Rd·c/z com o nó a ap/4 (ap/3 na grade 3 × 2) do eixo do pilar (D-2365, D-2447, D-3860)",))
        return mb.igualar_quadrado(bloco, nec, self.quadrado_tolerancia)

    def ancoragem(self) -> dict:
        """Argumentos de `nos.verificar` (bitola do tirante, mm)."""
        # D-2079: o γn sai da tensão do nó da estaca (o TQS confere o TensEst sem ele); fica no tirante e no pilar
        return dict(phi_tirante=self.phi_tirante, no_pilar=self.no_pilar,
                    gama_n_estaca=self.gama_n if self.gama_n_no_estaca < 0.5 else 1.0)


_CAMPOS = {"espacamento_min_d": "blocos_espacamento_min_d", "folga_borda": "blocos_folga_borda",
           "eficiencia_grupo": "blocos_eficiencia_grupo", "fator_horizontal": "blocos_fator_horizontal",
           "beta": "blocos_beta_bielas", "tg_min": "blocos_tg_min",
           "fracao_distribuicao": "blocos_fracao_distribuicao", "consumo_cimento": "blocos_consumo_cimento",
           "wk_pele": "blocos_wk_pele", "phi_pele": "blocos_phi_pele", "phi_tirante": "blocos_phi_tirante",
           "phi_d_linha": "blocos_phi_d_linha", "metodo_reacoes": "blocos_metodo_reacoes",
           "estacas_sem_tracao": "blocos_estacas_sem_tracao", "solucao_trelica": "blocos_solucao_trelica",
           "tirantes": "blocos_tirantes", "momento_nao_absorvido": "blocos_momento_nao_absorvido",
           "tg_altura": "blocos_tg_altura", "estacas_bloco_maior": "blocos_estacas_bloco_maior",
           "folgas_3d": "blocos_folgas_3d", "embutimento_min": "blocos_embutimento_min",
           "altura_min": "blocos_altura_min", "flexivel": "blocos_flexivel",
           "estacas_comprimento": "estacas_comprimento", "gama_solo": "blocos_gama_solo",
           "secao_pilar_b1": "blocos_secao_pilar_b1", "taxa_pilar_fusco": "blocos_taxa_pilar_fusco",
           "gama_n": "blocos_gama_n", "mult_malha": "blocos_mult_malha", "braco": "blocos_braco_bielas",
           "no_pilar": "blocos_no_pilar", "gama_n_no_estaca": "blocos_gama_n_no_estaca",
           "tirante_principal": "blocos_tirante_principal", "coef_altura_util": "blocos_coef_altura_util",
           "mbt_excentrico": "blocos_mbt_pilar_excentrico", "mbt_varios": "blocos_mbt_varios_pilares",
           "mbt_triangular": "blocos_mbt_triangular", "mbt_cinco": "blocos_mbt_cinco_estacas",
           "largura_no": "blocos_largura_no_superior",
           "quadrado_tolerancia": "blocos_quadrado_tolerancia",
           "tirante_7_24": "blocos_tirante_7_24", "ceb_mult": "blocos_ceb_mult",
           "bielas_rasas": "blocos_bielas_rasas"}


def parametros(sobrescritas=(), norma: str = "NBR 6118:2023", edificio: str | None = None,
               elemento: str | None = None) -> ParametrosBlocos:
    """Valores efetivos para um bloco (`elemento` = id do bloco)."""
    v = {campo: cr.valor_efetivo(chave, sobrescritas, norma, edificio=edificio, elemento=elemento).valor
         for campo, chave in _CAMPOS.items()}
    v["bitolas_disponiveis"] = tuple(float(b) for b in cr.valor_efetivo("bitolas_disponiveis", sobrescritas, norma).valor)
    return ParametrosBlocos(**v)
