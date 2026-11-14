"""P.6i3d5a: cálculo completo da sapata lançada (de um pilar) por combinação: solo (P.6i3d1–d2), flexão e cortante
(P.6i3d3) e punção (P.6i3d4) nas combinações de cálculo, com a envoltória da armadura inferior. Sem Qt; kN, m, kPa.

Materiais: fck da sapata ou o das fundações do edifício; fyk da sapata ou 500 MPa (CA-50); cobrimento da sapata ou o do
edifício em contato com o solo (`modelo.blocos.cobrimento_do_bloco`). Bitola da malha inferior: `phi_mm` (padrão
10 mm, a do arranjo de partida do editor; o arranjo final sai com ela). ρ da punção = √(ρx·ρy) da armadura adotada na
combinação (SapataCalc).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.fundacoes.sapatas import cargas as sc
from estructo.fundacoes.sapatas import flexao as fx
from estructo.fundacoes.sapatas import puncao as pc

PHI_PADRAO = 10.0      # mm


@dataclass(frozen=True)
class ResultadoELU:
    combinacao: str
    flexao: fx.ResultadoFlexao | None
    puncao: pc.ResultadoPuncao | None
    motivo: str = ""             # sem contato (tração, resultante fora): sem flexão nem punção


@dataclass(frozen=True)
class ResultadoSapata:
    solo: tuple = ()                                   # sc.ResultadoSolo por combinação
    elu: tuple[ResultadoELU, ...] = ()
    armadura: dict = field(default_factory=dict)       # "x" e "y": (fx.Arranjo | None, combinação que governa)
    erro: str | None = None                            # cálculo não feito (associada, base não retangular…)

    def _junta(self, valores):
        valores = list(valores)
        if any(v is False for v in valores):
            return False
        if not valores or any(v is None for v in valores):
            return None
        return True

    @property
    def solo_atende(self) -> bool | None:
        # a pressão × σadm só se verifica nas características: nas de cálculo ela sai sem veredito e não conta
        return self._junta(v.atende for r in self.solo for i, v in enumerate(r.verificacoes)
                           if i == 0 or r.natureza == "característica")

    @property
    def flexao_atende(self) -> bool | None:
        return self._junta(r.flexao.flexao_atende if r.flexao is not None else False for r in self.elu)

    @property
    def cortante_atende(self) -> bool | None:
        vs = [r.flexao.cortante_atende for r in self.elu if r.flexao is not None]
        if any(v is False for v in vs):
            return False
        return True if vs and all(v is True for v in vs) else None

    @property
    def puncao_atende(self) -> bool | None:
        return self._junta(r.puncao.atende if r.puncao is not None else False for r in self.elu)


def materiais(edificio, sapata) -> tuple[fx.Materiais, float]:
    from estructo.modelo.blocos import cobrimento_do_bloco
    fck = float(sapata.fck) if sapata.fck is not None else float(edificio.fck_fundacoes)
    fyk = float(sapata.fyk) if sapata.fyk is not None else 500.0
    return fx.Materiais(fck, fyk), cobrimento_do_bloco(edificio, sapata)


def calcular_sapata(edificio, pavimento_id: str, sapata, combinacoes, gama_c: float, gama_reaterro: float,
                    phi_mm: float = PHI_PADRAO) -> ResultadoSapata:
    """`combinacoes`: `cargas.CombinacaoSapata` (esforços globais por pilar). `gama_c` e `gama_reaterro` (kN/m³) dos
    critérios. Erro de geometria ou associada: `ResultadoSapata.erro`, sem exceção."""
    try:
        forma, caixa = fx.forma_e_pilar(edificio, pavimento_id, sapata)
        solo = sc.verificar_sapata(edificio, pavimento_id, sapata, combinacoes, gama_c, gama_reaterro)
    except ValueError as erro:
        return ResultadoSapata(erro=str(erro))
    mat, cob = materiais(edificio, sapata)
    elus = []
    melhor = {"x": (None, ""), "y": (None, "")}
    for r in solo:
        if r.combinacao.finalidade != "ELU":
            continue
        nome = r.combinacao.nome
        if r.contato is None:
            elus.append(ResultadoELU(nome, None, None, r.motivo or "sem contato"))
            continue
        flex = fx.dimensionar(forma, caixa, r.contato, r.resultante.peso_proprio, mat, cob, phi_mm)
        acoes = sc.acoes_da_sapata(edificio, pavimento_id, sapata, r.combinacao.esforcos)
        e = acoes[0].esforcos if acoes else None
        taxas = []
        for s in flex.secoes:
            b = forma.L if s.eixo == "x" else forma.B
            taxas.append(s.arranjo.As / (b * s.d) if s.arranjo is not None and s.d > 0 else 0.0)
        rho = math.sqrt(max(taxas[0], 0.0) * max(taxas[1], 0.0))
        pun = (pc.verificar(forma, caixa, r.contato, r.resultante.peso_proprio, e.N, e.Mx, e.My, mat, cob, phi_mm,
                            rho, flex.rigida) if e is not None else None)
        elus.append(ResultadoELU(nome, flex, pun))
        for s in flex.secoes:
            atual = melhor[s.eixo][0]
            if s.arranjo is not None and (atual is None or s.arranjo.As > atual.As + 1e-12):
                melhor[s.eixo] = (s.arranjo, nome)
    return ResultadoSapata(tuple(solo), tuple(elus), melhor)


@dataclass(frozen=True)
class Linha:
    """P.6i3d5b: uma linha do resumo do cálculo (a tela converte `valor` e `limite` pela `grandeza`; None = sem
    número). `atende` None: não verificado."""
    grupo: str
    combinacao: str
    item: str
    valor: float | None
    limite: float | None
    grandeza: str
    atende: bool | None
    fonte: str = ""


def linhas_do_resultado(r: ResultadoSapata) -> list[Linha]:
    """Resumo para a tela: solo por combinação (área comprimida, pressão), flexão por direção (M, As requerida e
    adotada), cortante (a pior seção) e punção (C e C′) por combinação ELU. Unidades internas."""
    saida = []
    for s in r.solo:
        for v in (s.verificacoes if s.natureza == "característica" else s.verificacoes[:1]):
            area = v.nome.lower().startswith("área")
            saida.append(Linha("Solo", s.combinacao.nome, v.nome, v.valor, v.limite,
                               "adimensional" if area else "pressao", v.atende, v.fonte or s.motivo))
    for e in r.elu:
        f = e.flexao
        if f is None:
            saida.append(Linha("ELU", e.combinacao, "sem flexão nem punção", None, None, "", False, e.motivo))
            continue
        for s in f.secoes:
            saida.append(Linha("Flexão", e.combinacao, f"M em S1 ({s.eixo})", s.M, None, "momento", None,
                               "CEB-70"))
            ok = s.valida and s.armadura.ok and s.arranjo is not None and s.arranjo.ok
            saida.append(Linha("Flexão", e.combinacao, f"As ({s.eixo}): requerida × adotada", s.requerida,
                               s.arranjo.As if s.arranjo is not None else None, "area_secao",
                               ok if s.valida else None, "CEB-70; As,mín pela NBR 6118:2023, 17.3.5.2.1"))
        if f.cortes:
            c = max(f.cortes, key=lambda c: c.V / c.VRd1)
            saida.append(Linha("Cortante", e.combinacao, f"VSd × VRd1 ({c.eixo})", c.V, c.VRd1, "forca", c.atende,
                               "NBR 6118:2023, 19.4.1"))
        if e.puncao is not None:
            for k in (e.puncao.c, e.puncao.c1):
                if k is not None:
                    saida.append(Linha("Punção", e.combinacao, f"τSd × τRd (contorno {k.nome})", k.tau_sd, k.tau_rd,
                                       "pressao", k.atende, k.motivo or "NBR 6118:2023, 19.5"))
    return saida
