"""Fatia de blocos (21/11/2026): processamento dos blocos sobre estacas do edifício, do pórtico ao detalhe. Sem Qt;
kN, m, kPa.

Ordem do Eng. Rodrigo (17/11/2026, a mesma das fatias de vigas, pilares e sapatas): bloco lançado no modelador → ações
do pórtico na fundação → dimensionamento → armação → detalhe (editável) → verificado → prancha → emissão. O cálculo é
o da frente de blocos (Q.2b6, `blocos.calculo.calcular_bloco`), com os testes de oráculo dele; aqui só se ligam as
pontas e se guarda o resultado, como o `sapatas.processamento`.

Cadeia:
1. `pilares_do_modelo.portico_resolvido`: pórtico com as cargas, casos resolvidos e combinações dos critérios;
2. `analitico.combinacoes.acoes_na_fundacao`: a ação de cada pilar no apoio da base, por combinação (N > 0 de
   compressão, eixos globais, D-215 item 3);
3. `combinacoes_do_bloco`: as combinações ELU e características do bloco (só os pilares que nascem nele), com os
   vetores (Vx, Vy) e (Mx, My) girados para o sistema local do bloco, v_local = R(−θ)·v_global, e o γ do peso próprio
   igual ao das permanentes da combinação (1,4 desfavorável, 1,0 favorável; D-206);
4. `blocos.calculo.calcular_bloco` com os critérios efetivos do bloco: reações e geotecnia (G1, G3), treliça B3,
   nós, ancoragens e armaduras complementares;
5. Q.7 (D-650): bloco flexível pela D-211 (critério `blocos_flexivel`): o modelo sólido sobre as molas das estacas
   em todas as combinações ELU (`flexivel.calcular_varios`, uma montagem só); a armadura inferior (malha uniforme) é a
   maior entre a da treliça e a do sólido, a superior vem do momento negativo, e a treliça sem solução deixa de ser
   erro (o bloco flexível é dimensionado pelo sólido; vale a maior armadura na transição, ROADMAP Q.7);
6. `blocos.armacao.necessidades` + `armar` (dois ou mais estacas) ou `uma_estaca.armar` com a maior Nd (D-250): a
   armação do detalhe;
7. Q.6e: a abertura de fissuras dos tirantes com as barras adotadas nas combinações frequentes da análise
   (`fissuracao.verificar_armacao`, 17.3.3.2), com o wk,lim da Tabela 13.4 pela CAA do edifício (BLO-21); no bloco
   flexível, pela flexão do modelo sólido com a malha uniforme (`fissuracao.verificar_flexivel`, Q.6e3).

Nada é recusado em silêncio: o bloco que não fecha fica com o motivo (`erro`), sai no detalhe com a armação de partida
e o aviso diz por quê.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.avisos import ERRO
from estructo.desenho.montagem import chave_natural
from estructo.modelo.barras_de_aco import de_aco
from estructo.modelo.conjuntos_metalicos import banzos_por_pilar, pilares_da_fundacao


@dataclass
class BlocoProcessado:
    """Um bloco: id, nome, pavimento, as combinações do bloco, o `calculo.ResultadoBloco` e a armação."""
    bloco_id: str
    nome: str
    pavimento_id: str
    combinacoes: list = field(default_factory=list)
    resultado: object = None
    armacao: object = None                  # `armacao.ArmacaoBloco` dimensionada
    erro_armacao: str | None = None
    avisos: list = field(default_factory=list)
    altura_ajustada: float | None = None    # m; D-428: altura automática aumentada para a treliça fechar
    flexivel: object = None                 # Q.7: `flexivel.Envoltoria` do bloco flexível (D-650)
    erro_flexivel: str | None = None        # Q.7: o sólido não rodou (motivo)
    ancoragem_flexivel: list = field(default_factory=list)   # D-650 b): `ComparacaoAncoragem` sólido × treliça
    frequentes: list = field(default_factory=list)          # Q.6e: as combinações frequentes do bloco (ELS-W)
    fissuracao: object = None               # Q.6e: `fissuracao.ConferenciaFissuracao` com a armação adotada
    necessidades: object = None             # `armacao.Necessidades` da armação (As,calc do painel do editor, D-723)
    pilares_de_aco: bool = False            # D-3146: todos os pilares do bloco são metálicos (chumbadores no lugar do arranque)

    @property
    def metodo(self) -> str:
        """«flexível (sólido)» quando o bloco foi dimensionado pelo modelo sólido; «bielas e tirantes» nos demais."""
        return "flexível (sólido)" if self.flexivel is not None else "bielas e tirantes"

    @property
    def erro(self) -> str | None:
        r = self.resultado
        if r is None:
            return "sem ações do pórtico"
        if r.erro_reacoes:
            return f"reações: {r.erro_reacoes}"
        falhas = [f"{c.combinacao}: {c.erro}" for c in r.combinacoes if c.erro]
        if falhas and self.flexivel is None:      # Q.7: no flexível a treliça é só comparação (D-650)
            return "; ".join(falhas)
        if self.erro_flexivel:
            return f"bloco flexível: {self.erro_flexivel}"
        return self.erro_armacao

    def avisos_central(self) -> list:
        """Os avisos do bloco pela regra da Central (`blocos.central.avisos_de_bloco`): ERRO quando o resultado não
        serve como está (estaca acima da admissível, treliça sem solução, nó ou ancoragem acima do limite)."""
        from estructo.fundacoes.blocos import central
        saida = central.avisos_de_bloco(self.nome, self.bloco_id, self.pavimento_id, None, self.resultado)
        saida = central.com_flexivel(saida, self.nome, self.bloco_id, self.pavimento_id, None, self.flexivel,
                                     self.erro_flexivel, self.ancoragem_flexivel)
        return central.com_fissuracao(saida, self.nome, self.bloco_id, self.pavimento_id, None, self.fissuracao)

    def _codigos(self, gravidade: str) -> set:
        return {a.codigo for a in self.avisos_central() if a.gravidade == gravidade}

    @property
    def estacas_atendem(self) -> bool | None:
        """G1 e G3 (NBR 6122:2022); None sem carga admissível informada em nenhuma estaca."""
        r = self.resultado
        if r is None or r.envoltoria is None:
            return None
        if self._codigos(ERRO) & {"BLO-02", "BLO-03"}:
            return False
        return True if any(e.taxa is not None for e in r.envoltoria.estacas) else None

    @property
    def nos_atendem(self) -> bool | None:
        """Bielas, nós, ancoragens e pressão de contato (NBR 6118:2023, 22.3, 9.4, 21.2)."""
        r = self.resultado
        if r is None or r.envoltoria is None or not r.combinacoes:
            return None
        return not (self._codigos(ERRO) & {"BLO-04", "BLO-05", "BLO-06", "BLO-07", "BLO-08", "BLO-16", "BLO-18"})

    @property
    def ok(self) -> bool:
        return self.erro is None and self.armacao is not None and not self._codigos(ERRO)


@dataclass
class ProcessamentoBlocos:
    blocos: dict[str, BlocoProcessado]
    avisos: list[str] = field(default_factory=list)
    bases: dict = field(default_factory=dict)   # PRE.14: `calices_do_modelo.bases_dos_pilares`

    def ordenados(self) -> list[BlocoProcessado]:
        return sorted(self.blocos.values(), key=lambda b: chave_natural(b.nome))

    def armacao(self, bloco_id: str):
        b = self.blocos.get(bloco_id)
        return b.armacao if b is not None else None


def tipos_dos_casos(snap) -> dict:
    from estructo.analitico import combinacoes as cm
    return {**cm.TIPO_DO_CASO, **{c.id: getattr(c, "tipo", None) for c in snap.casos if getattr(c, "tipo", None)}}


def combinacoes_do_bloco(bloco, combs, acoes: dict, tipos: dict, finalidades: tuple | None = None,
                         sem_momento: frozenset = frozenset(), so_normal: frozenset = frozenset()) -> list:
    """`blocos.cargas.Combinacao` do bloco do modelo para as combinações ELU e características da análise
    (`CombinacaoAnalise`, com `parcelas` = [(caso, fator)]) e as ações na fundação {combinação: {pilar: Esforcos}}.
    Os esforços vão ao sistema local do bloco (rotação θ do bloco); a ação horizontal (vento ou desaprumo) marca a
    combinação para a geotecnia (D-201). `finalidades`: as que entram (padrão: ELU e característica; a frequente vai
    à parte, para a abertura de fissuras, Q.6e, sem entrar na envoltória das reações)."""
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.fundacoes.blocos.contrato import Carregamento
    from estructo.fundacoes.sapatas.cargas import para_local
    ids = set(bloco.pilares)
    saida = []
    for c in combs:
        if c.finalidade not in (finalidades or (cb.ELU, cb.CARACTERISTICA)):
            continue
        esf = {p: para_local(e, float(bloco.angulo)) for p, e in (acoes.get(c.nome) or {}).items() if p in ids}
        for p in sem_momento & set(esf):
            esf[p] = replace(esf[p], Mx=0.0, My=0.0)        # D-1780: só N e as forças horizontais
        for p in so_normal & set(esf):
            esf[p] = replace(esf[p], Vx=0.0, Vy=0.0, Mx=0.0, My=0.0, T=0.0)     # D-1861: só N
        if not esf:
            continue
        perm = [f for n, f in c.parcelas if tipos.get(n) in (cb.PERMANENTE, cb.MISTO)]
        horizontal = any(tipos.get(n) in cb.HORIZONTAIS for n, _f in c.parcelas)
        parcelas = tuple(cb.Parcela(str(n), float(f)) for n, f in c.parcelas)
        car = Carregamento(c.nome, esf, True, max(perm) if perm else 1.0)
        saida.append(cb.Combinacao(c.nome, c.finalidade, parcelas, car, horizontal))
    return saida


def _pilares_no_eixo_da_estaca(item, contrato, pilares: frozenset, nomes: dict):
    """D-1861 (decisão do Eng. Rodrigo, cartão de 11/12/2026, «como o TQS: só N no bloco»; OBRA-4 BE1, P901 a 22,5 cm do
    eixo da estaca ø40): no bloco de uma estaca com o momento indo às vigas de travamento, o momento da excentricidade
    do pilar sobre a estaca, N·e, também vai a elas; o bloco é calculado com a normal no eixo da estaca, como o TQS
    (BLOCO.LST do BE1: armado com FN, «Momento(s) não considerado(s)»). Só no cálculo: o desenho usa o pilar no lugar."""
    from dataclasses import replace
    e0 = contrato.estacas[0]
    novos, maior = [], 0.0
    for p in contrato.pilares:
        if p.id in pilares:
            maior = max(maior, math.hypot(p.x - e0.x, p.y - e0.y))
            p = replace(p, x=e0.x, y=e0.y)
        novos.append(p)
    if maior > 1e-3:
        item.avisos.append(f"bloco de uma estaca: pilar a {maior * 100:.1f} cm do eixo da estaca; o momento N·e vai às "
                           "vigas de travamento e o bloco é calculado com a normal no eixo da estaca, como o TQS "
                           "(D-1861)")
    return replace(contrato, pilares=type(contrato.pilares)(novos))


def _momento_maximo(bloco, combs, acoes: dict, pilares: frozenset) -> float:
    """Maior |M| (kN·m, resultante de Mx e My) dos `pilares` do bloco nas combinações de ELU (D-1861, para o aviso)."""
    from estructo.fundacoes.blocos import cargas as cb
    m = 0.0
    for c in combs:
        if c.finalidade != cb.ELU:
            continue
        for p, e in (acoes.get(c.nome) or {}).items():
            if p in pilares:
                m = max(m, math.hypot(e.Mx, e.My))
    return m


def materiais_kgf_tqs(projeto, edificio, bloco=None) -> bool:
    """D-2430: critério `fundacoes_materiais_kgf_tqs` do bloco (fck e fyk do cálculo em kgf/cm², como o TQS)."""
    from estructo.criterios import valor_efetivo
    crit = getattr(projeto, "criterios", ()) or ()
    return bool(valor_efetivo("fundacoes_materiais_kgf_tqs", crit, getattr(edificio, "norma", "NBR 6118:2023"),
                              edificio=edificio.id, elemento=getattr(bloco, "id", None)).valor)


def contrato_do_calculo(contrato):
    """D-2430 (VI.11c2v): o `contrato.Bloco` com fck e fyk de classe como o TQS os usa, lidos em kgf/cm² e convertidos
    com g = 9,80665 (C30 = 29,42 MPa, CA-50 = 490,3 MPa; `normas.materiais_6118`). O Prin. do BLOCO.LST do TQS fica
    2,1–2,7 % acima do Estructo com 30/500 nos blocos da obra-padrão (o As = Rs/fyd do MBT)."""
    from estructo.normas import materiais_6118 as pm6118
    return replace(contrato, fck=pm6118.fck_kgf_tqs(contrato.fck), fyk=pm6118.fyk_kgf_tqs(contrato.fyk))


def _armar(item: BlocoProcessado, contrato, crit, calc=None) -> None:
    """`calc`: o contrato do cálculo (D-2430: as necessidades, o MBT e a estaca única); `contrato`, o do detalhe."""
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos import uma_estaca as ue
    from estructo.fundacoes.blocos.cargas import ELU
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    calc = calc if calc is not None else contrato
    try:
        if len(contrato.estacas) == 1:
            nd = max((sum(e.N for e in c.carregamento.esforcos.values()) for c in item.combinacoes
                      if c.finalidade == ELU), default=0.0)
            item.armacao, _f = ue.armar(calc, float(nd))
            return
        if item.flexivel is not None:
            nec = necessidades_flexivel(item.resultado, calc, crit, item.flexivel, item.pilares_de_aco)
        else:
            nec = crit.mbt_tqs(calc, ar.necessidades(item.resultado, mult_malha=crit.mult_malha, pilares_de_aco=item.pilares_de_aco),
                               item.combinacoes)
        item.avisos += list(nec.avisos)
        item.necessidades = nec
        # 2 estacas: arranjo da prancha 007 (D-429); folgas do detalhe pelo critério (D-384)
        item.armacao = ar.armar_bloco(contrato, nec, crit.armacao())
        item.resultado = ancoragem_detalhada(item.resultado, contrato, item.armacao, nec, crit)
        if item.flexivel is not None:
            item.ancoragem_flexivel = comparar_ancoragem(item.flexivel, item.resultado, contrato, item.armacao)
    except (ForaDoDominio, ValueError, RuntimeError) as erro:
        item.erro_armacao = f"armação: {erro}"


def com_rigidez_das_estacas(contrato, crit):
    """D-650 (hipótese): estaca sem rigidez axial nem comprimento e módulo informados recebe k = E·A/L, com E = Ecs do
    concreto do bloco (NBR 6118:2023, 8.2.8) e L = critério `estacas_comprimento` (D-255), fuste com a ponta presa
    (D-207): mais rígida que a estaca real de atrito, concentra mais carga sob o pilar. Estaca com a rigidez informada
    fica como está; sem nenhuma informada o sólido usaria apoio rígido (D-438), que exagera a concentração."""
    from dataclasses import replace

    from estructo.fundacoes.blocos.bielas import modulo_ecs
    if any(e.k_axial() is not None for e in contrato.estacas):
        return contrato
    E = modulo_ecs(contrato.fck)
    L = float(crit.estacas_comprimento)
    return replace(contrato, estacas=tuple(replace(e, comprimento=e.comprimento or L, modulo=e.modulo or E)
                                           for e in contrato.estacas))


def calcular_flexivel(item: BlocoProcessado, contrato, crit) -> None:
    """Q.7: o bloco flexível pelo modelo sólido em todas as combinações ELU (D-650). Fora do domínio do sólido (1 ou 2
    estacas, estacas numa linha ou inclinadas): fica a treliça, com o motivo em `erro_flexivel` só se o critério pede
    «sempre pelo sólido»; no automático vira aviso."""
    from estructo.fundacoes.blocos import flexivel as fl
    from estructo.fundacoes.blocos.calculo import com_gama_n
    from estructo.fundacoes.blocos.cargas import ELU
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    # D-704: o sólido do bloco flexível também dimensiona com γn (critério blocos_gama_n), como a treliça
    cargas = [com_gama_n(c.carregamento, crit.gama_n) for c in item.combinacoes if c.finalidade == ELU]
    if not cargas:
        return
    try:
        item.flexivel = fl.calcular_varios(com_rigidez_das_estacas(contrato, crit), cargas,
                                           d_linha=crit.d_linha(contrato)).compactar()
    except (ForaDoDominio, ValueError, RuntimeError) as erro:
        if crit.flexivel.startswith("sempre"):
            item.erro_flexivel = str(erro)
        else:
            item.avisos.append(f"bloco flexível pela D-211, mas fora do modelo sólido ({erro}): dimensionado por "
                               "bielas e tirantes")


def necessidades_flexivel(resultado, contrato, crit, env, pilares_de_aco: bool = False):
    """`armacao.Necessidades` do bloco flexível (D-650): malha uniforme no fundo com a maior entre a armadura do sólido
    (flexão, `flexivel`) e a da treliça (quando ela tem solução), armadura superior pelo momento negativo e a pele de
    Araújo (Q.6b) nas faces. Na transição treliça/flexível vale a maior armadura (ROADMAP Q.7, padrão provisório)."""
    from dataclasses import replace

    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    try:
        base = ar.necessidades(resultado, mult_malha=crit.mult_malha, pilares_de_aco=pilares_de_aco)
    except ForaDoDominio:
        base = ar.Necessidades(as_face=_pele_sem_trelica(contrato, crit))
    ux = max(base.as_uniforme_x, base.as_dist_x, 1e4 * env.as_inferior("x")[0])
    uy = max(base.as_uniforme_y, base.as_dist_y, 1e4 * env.as_inferior("y")[0])
    avisos = tuple(a for a in base.avisos)
    return replace(base, as_uniforme_x=ux, as_uniforme_y=uy, as_superior_x=1e4 * env.as_superior("x")[0],
                   as_superior_y=1e4 * env.as_superior("y")[0], faixas=(), lados=(), flexivel=True, avisos=avisos)


def _pele_sem_trelica(contrato, crit) -> float:
    """cm²/m da armadura das faces (Araújo, 2012; Q.6b) sem a treliça: a mesma conta de `complementares.calcular`."""
    from estructo.fundacoes.blocos import pele as pl
    from estructo.fundacoes.blocos.complementares import GAMA_S
    from estructo.fundacoes.blocos.contrato import area_centroide
    a = crit.complementares()
    fyd = contrato.fyk / GAMA_S * 1000.0
    p = pl.calcular(area_centroide(contrato.contorno)[0], contrato.altura, contrato.fck, a["consumo_cimento"], fyd,
                    a["phi_pele"], contrato.cobrimento, a["wk_pele"])
    return 1e4 * p.as_face


def com_nomes_dos_pilares(edificio, contrato):
    """O contrato com o nome do pilar (P1…) como id, para as mensagens do cálculo e os nós da treliça falarem a língua
    da planta (como o «Calcular bloco», Q.8b1). Nomes repetidos: ficam os ids."""
    from dataclasses import replace
    nomes = {p.id: p.nome for p in pilares_da_fundacao(edificio)}
    rot = [nomes.get(p.id, p.id) for p in contrato.pilares]
    if len(set(rot)) != len(rot):
        return contrato
    return replace(contrato, pilares=tuple(replace(p, id=r) for p, r in zip(contrato.pilares, rot)))


def _renomear(c, nomes: dict):
    from dataclasses import replace
    esf = {nomes.get(p, p): e for p, e in c.carregamento.esforcos.items()}
    if len(esf) != len(c.carregamento.esforcos):
        return c
    return replace(c, carregamento=replace(c.carregamento, esforcos=esf))


def ancoragem_detalhada(resultado, contrato, arm, nec, crit):
    """Os nós e as ancoragens de novo com a armadura detalhada: a ancoragem do tirante inferior (NBR 6118:2023, 9.4.2.5)
    usa a bitola das barras da faixa sobre as estacas e As,calc/As,ef da faixa, no lugar da bitola provisória do
    critério `blocos_phi_tirante` (que só vale antes do detalhe). α = 1,0 (barra sem gancho): a perna do U não entra
    como gancho, hipótese conservadora. Sem faixa (tirante fora das direções x e y), fica o cálculo do critério.
    O tirante superior (Q.9c1, D-668) usa a bitola da malha superior e α = 0,7 quando a ponta dela é gancho."""
    import math
    from dataclasses import replace

    from estructo.fundacoes.blocos import nos as vn
    faixas = [p for p in arm.pecas if p.familia.startswith("faixa")]
    superiores = [p for p in arm.pecas if p.familia.startswith("superior")]
    if (not faixas or not nec.faixas) and not (superiores and nec.superiores):
        return resultado
    from estructo.fundacoes.blocos.armacao import Parametros
    crit_aco = Parametros().aco                 # aço das dobras do detalhe (Tabela 9.1)
    args = dict(crit.ancoragem())
    if faixas and nec.faixas:
        razao = 0.0
        for f in nec.faixas:
            ef = sum(p.quantidade * p.grupos * math.pi * (p.bitola / 10.0) ** 2 / 4 for p in faixas
                     if p.familia == f"faixa {f.direcao}" and p.posicao is not None
                     and abs(p.posicao - f.posicao) < 1e-6)
            razao = max(razao, 1.0 if ef <= 0 else min(1.0, f.as_cm2 / ef))
        args.update(phi_tirante=max(p.bitola for p in faixas), as_calc_sobre_as_ef=razao)
    if superiores and nec.superiores:      # Q.9c1 (D-668): o tirante superior com a bitola da malha superior detalhada
        from estructo.aplicacoes.sapata import perna_minima_gancho
        phi_s = max(p.bitola for p in superiores)
        args["phi_superior"] = phi_s
        # D-668 (Eng. Rodrigo, 27/11/2026): a ponta conta como gancho (α = 0,7) se toda peça superior tem a perna do
        # gancho a 90° (8ø + D/2 + ø, 9.4.2.3, ao cm mais próximo) e o cobrimento é ≥ 3ø (9.4.2.5)
        def _gancho(p):
            pmin = perna_minima_gancho(p.bitola, crit_aco)
            # perna ao cm mais próximo, como o gancho do bloco de 2 estacas do modelo do escritório (prancha 007:
            # ø6.3 com perna 7 para 8ø + D/2 + ø = 7,25), até 0,5 cm abaixo da conta (D-668)
            return (len(p.trechos) == 3 and pmin is not None
                    and min(p.trechos[0], p.trechos[2]) >= math.floor(pmin + 0.5 + 1e-9)
                    and 100 * contrato.cobrimento >= 3 * p.bitola / 10.0 - 1e-9)
        args["gancho_superior"] = all(_gancho(p) for p in superiores)
    combs = []
    for c in resultado.combinacoes:
        if c.trelica is None:
            combs.append(c)
            continue
        combs.append(replace(c, nos=vn.verificar(c.trelica, contrato, **args)))
    return replace(resultado, combinacoes=tuple(combs))


@dataclass(frozen=True)
class ComparacaoAncoragem:
    """D-650 b) (Eng. Rodrigo, 27/11/2026: «compare os dois»): a ancoragem da armadura inferior numa estaca de ponta
    pela força do sólido e pela do tirante da treliça; vale a mais exigente (a maior taxa ℓb,nec/ℓb,disp)."""
    estaca: str
    eixo: str
    Fs_solido: float            # kN
    combinacao_solido: str
    lb_nec_solido: float        # m
    lb_disp: float              # m
    F_trelica: float | None     # kN, None quando a treliça não tem solução
    combinacao_trelica: str | None
    lb_nec_trelica: float | None
    lb_disp_trelica: float | None

    @property
    def taxa_solido(self) -> float:
        return self.lb_nec_solido / self.lb_disp if self.lb_disp > 0 else math.inf

    @property
    def taxa_trelica(self) -> float | None:
        if self.lb_nec_trelica is None:
            return None
        return self.lb_nec_trelica / self.lb_disp_trelica if self.lb_disp_trelica > 0 else math.inf

    @property
    def taxa(self) -> float:
        return max(self.taxa_solido, self.taxa_trelica or 0.0)


def comparar_ancoragem(env, resultado, contrato, arm) -> list:
    """A ancoragem de cada estaca de ponta pelas duas forças (D-650 b). Sólido: ℓb,nec da 9.4.2.5 com a bitola da
    malha da direção e As,calc/As,ef = As,calc da seção decalada (`flexivel.AncoragemSolido`) / As da malha inteira
    (≤ 1), α = 1,0 (sem gancho, como a treliça em `ancoragem_detalhada`). Treliça: a maior taxa dos tirantes
    ancorados no nó da estaca naquela direção, entre as combinações com solução, com a mesma barra (a malha, no lugar
    da bitola provisória `blocos_phi_tirante`) e As,calc/As,ef = F/(As,ef·fyd)."""
    from estructo.concreto import ancoragem as an
    from estructo.unidades import mm_para_m
    malhas = {p.familia.split()[-1]: p for p in arm.pecas if p.familia.startswith("malha ")}
    aco = next((k for k, v in an.FYK.items() if abs(v - contrato.fyk) < 1e-6), "CA-50")
    trel: dict = {}
    for c in resultado.combinacoes:
        if c.trelica is None or c.nos is None:
            continue
        donos = {n.id: n.dono for n in c.trelica.modelo.nos if n.tipo == "estaca"}
        xy = {n.id: n.xyz for n in c.trelica.modelo.nos}
        for a in c.nos.ancoragens:
            if not a.barra.startswith("tirante") or a.no not in donos:
                continue
            ids = a.barra.split(" ", 1)[1].split("–")
            outro = ids[1] if ids[0] == a.no else ids[0]
            if outro not in xy:
                continue
            dx, dy = (abs(xy[a.no][k] - xy[outro][k]) for k in (0, 1))
            eixo = "x" if dx >= dy else "y"
            k = (donos[a.no], eixo)
            if k not in trel or a.taxa > trel[k][0].taxa:
                trel[k] = (a, c.combinacao)
    saida = []
    for a, comb in env.ancoragens():
        m = malhas.get(a.eixo)
        if m is None:
            continue
        as_ef = m.quantidade * math.pi * (m.bitola / 1000.0) ** 2 / 4
        razao = 1.0 if as_ef <= 0 else min(1.0, a.as_calc / as_ef)
        lbn = mm_para_m(an.lb_nec(contrato.fck, m.bitola, razao, 1.0, aco))
        t = trel.get((a.estaca, a.eixo))
        lbt = None
        if t is not None:           # a mesma barra (a malha): As,calc/As,ef = F/(As,ef·fyd)
            fyd = contrato.fyk * 1000.0 / 1.15
            lbt = mm_para_m(an.lb_nec(contrato.fck, m.bitola, 1.0 if as_ef <= 0 else min(1.0, t[0].forca / (as_ef * fyd)),
                                      1.0, aco))
        saida.append(ComparacaoAncoragem(a.estaca, a.eixo, a.Fs, comb, lbn, a.lb_disp,
                                         None if t is None else t[0].forca, None if t is None else t[1],
                                         lbt, None if t is None else float(t[0].lb_disp)))
    return saida


def acoes_do_portico(projeto, edificio, portico):
    """O que os blocos leem do pórtico (`pilares_do_modelo.AcoesNasFundacoes`): ELU e características, depois as
    frequentes (abertura de fissuras, Q.6e)."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    return pm.acoes_nas_fundacoes(projeto, edificio, portico, (("ELU", "característica"), ("frequente",)))


def processar(projeto, edificio, portico=None, pilares=None, processos: int = 1, acoes=None) -> ProcessamentoBlocos:
    """Dimensionamento › Fundações › Dimensionar (blocos): o pórtico do edifício e o cálculo de todos os blocos.
    `pilares`: o processamento dos pilares (`pilares.processamento.ProcessamentoPilares`), que dá a armadura dos
    arranques (Q.5d3, D-2070); sem ele, o arranque tracionado fica com a força provisória e o bloco não detalha.
    `processos` > 1 (PG.61, processamento global): a conta de cada bloco num processo de trabalho, a mesma chamada do
    serial. `acoes` (PG.64): o `acoes_do_portico` já calculado, no lugar do pórtico."""
    from estructo.fundacoes.blocos import arranque as arq
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.blocos import fissuracao as fs
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo.modelo.blocos import para_contrato
    # `portico`: a saída de `portico_resolvido` já pronta (processamento global, 22/11/2026)
    if acoes is None:
        portico = portico if portico is not None else pm.portico_resolvido(projeto, edificio, "blocos")
        acoes = acoes_do_portico(projeto, edificio, portico)
    todas, acoes, tipos, avisos = acoes
    avisos = list(avisos)
    uteis = [c for c in todas if c.finalidade != "frequente"]
    freq = [c for c in todas if c.finalidade == "frequente"]
    wk_lim = fs.wk_limite(getattr(edificio, "caa_projeto", None))
    crit_proj = getattr(projeto, "criterios", ()) or ()
    nomes = {p.id: p.nome for p in pilares_da_fundacao(edificio)}
    apoios = {p.id for p in edificio.pilares if getattr(p, "apoio_na_planta", False)}
    metalicos = {p.id for p in edificio.pilares if de_aco(p)} | set(banzos_por_pilar(edificio))
    blocos = {}
    tarefas = []                                     # PG.61: os argumentos de `calcular_item` de cada bloco
    for pav in edificio.pavimentos:
        for b in getattr(pav, "blocos", []) or []:
            # D-1780 (OBRA-4 BE2–BE4): o apoio na planta da viga apoiada direto no bloco de uma estaca (D-1674) passa
            # ao bloco só N e as forças horizontais. O momento do nó travado é o da continuidade da viga de equilíbrio,
            # que fica com ela; a estaca única não o absorve (o TQS: «Momento(s) não considerado(s)», BLOCO.LST)
            crit = parametros(crit_proj, getattr(edificio, "norma", "NBR 6118:2023"), edificio=edificio.id,
                              elemento=b.id)
            uma = len(b.estacas) == 1
            sem_momento = frozenset(i for i in b.pilares if i in apoios) if uma else frozenset()
            # D-1861 (OBRA-4 BE1, P901 «NAS AP8901» sobre uma estaca ø40): com o momento não absorvido indo às vigas
            # de travamento (D-210, critério `blocos_momento_nao_absorvido`), o pilar sobre UMA estaca passa ao bloco
            # só N e as forças horizontais, como o apoio da D-1780 e como o TQS («Momento(s) não considerado(s)»,
            # BLOCO.LST do BE1). Antes o momento saía da treliça (D-210) mas ficava nas barras de arranque do pilar
            # (Q.5d3): tirante sem comprimento para ancorar dentro do bloco (BLO-06 «inf») ou arranque tracionado sem
            # as barras do pilar. Com «recusar» o momento continua e o bloco é recusado (D-210)
            com_pilar = frozenset(b.pilares) - sem_momento if uma and crit.momento_nao_absorvido == "travamento" \
                else frozenset()
            item = BlocoProcessado(b.id, b.nome, pav.id, combinacoes_do_bloco(b, uteis, acoes, tipos,
                                                                              sem_momento=sem_momento,
                                                                              so_normal=com_pilar | sem_momento))
            if sem_momento:
                item.avisos.append("viga apoiada direto no bloco de uma estaca: o momento do apoio fica com a viga de "
                                   "equilíbrio; o bloco recebe só a normal (D-1780, D-1861)")
            if com_pilar and item.combinacoes:
                m = _momento_maximo(b, uteis, acoes, com_pilar)
                if m > 1e-6:
                    item.avisos.append(f"bloco de uma estaca: o momento e as forças horizontais do pilar na base (até "
                                       f"{m / 9.80665:.1f} tf·m) vão às vigas de travamento, fora do bloco (D-210); o "
                                       "bloco recebe só a normal, como o TQS (D-1861)")
            item.pilares_de_aco = bool(b.pilares) and metalicos.issuperset(b.pilares)
            blocos[b.id] = item
            if not item.combinacoes:
                avisos.append(f"{b.nome}: nenhum pilar com base neste bloco no pórtico")
                continue
            try:
                # Q.4d (D-700): o solo sobre o topo anda com o peso próprio (γ do critério × altura do modelo)
                contrato = para_contrato(edificio, pav.id, b, crit.gama_solo)
            except (ValueError, KeyError) as erro:
                item.erro_armacao = f"modelo: {erro}"
                continue
            if com_pilar and len(contrato.estacas) == 1:
                contrato = _pilares_no_eixo_da_estaca(item, contrato, com_pilar, nomes)
            contrato = com_nomes_dos_pilares(edificio, contrato)
            item.combinacoes = [_renomear(c, nomes) for c in item.combinacoes]
            item.frequentes = [_renomear(c, nomes) for c in combinacoes_do_bloco(b, freq, acoes, tipos, ("frequente",),
                                                                                  sem_momento, com_pilar | sem_momento)]
            arranques, av_arr = arq.do_processamento(edificio, pilares, pav.id, b, contrato, crit.gama_n)
            item.avisos += av_arr
            # D-2430 (critério `fundacoes_materiais_kgf_tqs`): o cálculo (treliça, sólido, MBT, uma estaca) com fck e
            # fyk de classe em kgf/cm² como o TQS; o detalhe (arranjo, ancoragem, fissuração) com os da classe
            calc = contrato_do_calculo(contrato) if materiais_kgf_tqs(projeto, edificio, b) else contrato
            tarefas.append((item, calc, contrato, crit, arranques, bool(getattr(b, "altura_automatica", False)), wk_lim))
    for item in _calcular_itens(tarefas, processos):
        blocos[item.bloco_id] = item                 # a mesma posição: a ordem dos blocos é a do modelo
    from estructo.aplicacoes.calices_do_modelo import bases_dos_pilares
    return ProcessamentoBlocos(blocos, list(avisos), bases_dos_pilares(edificio, uteis, acoes))


def calcular_item(*args) -> BlocoProcessado:
    """`_calcular_item` com um fio de álgebra: mais rápido nos sistemas pequenos da treliça e com o mesmo resultado em
    qualquer máquina (`processos_trabalho.um_fio_de_algebra`)."""
    from estructo.processos_trabalho import um_fio_de_algebra
    with um_fio_de_algebra():
        return _calcular_item(*args)


def _calcular_item(item: BlocoProcessado, calc, contrato, crit, arranques, altura_automatica: bool, wk_lim) -> BlocoProcessado:
    """A conta de um bloco com as combinações e o contrato prontos (`processar`): reações, treliça ou sólido, armação e
    fissuração. `calc`: o contrato do cálculo (D-2430); `contrato`, o do detalhe. Devolve o próprio `item`."""
    from estructo.fundacoes.blocos import calculo as ck
    from estructo.fundacoes.blocos import fissuracao as fs
    item.resultado = ck.calcular_bloco(calc, item.combinacoes, crit, arranques=arranques)
    if altura_automatica:
        calc = _subir_altura(item, calc, crit, ck, arranques)
        contrato = replace(contrato, altura=calc.altura)
    if item.resultado.erro_reacoes is None and crit.usa_flexivel(calc):
        calcular_flexivel(item, calc, crit)
    if item.resultado.erro_reacoes is None and (
            item.flexivel is not None or not any(c.erro for c in item.resultado.combinacoes)):
        _armar(item, contrato, crit, calc)
    if item.armacao is not None and len(contrato.estacas) >= 2:
        # Q.6e: abertura de fissuras dos tirantes com as barras adotadas (17.3.3.2), BLO-21 na Central; no
        # flexível (Q.6e3), pela flexão do sólido nas combinações frequentes com a malha uniforme
        if item.flexivel is not None:
            item.fissuracao = fs.verificar_flexivel(com_rigidez_das_estacas(contrato, crit), item.armacao,
                                                    item.frequentes, crit, wk_lim, crit.d_linha(contrato))
        else:
            item.fissuracao = fs.verificar_armacao(contrato, item.armacao, item.frequentes, crit, wk_lim)
    return item


def _calcular_itens(tarefas: list, processos: int) -> list[BlocoProcessado]:
    """PG.61 (24/12/2026): os blocos em processos de trabalho, um por vez em cada um, os de mais trabalho primeiro. Uma
    exceção de um bloco sobe como no serial; o cancelamento encerra os processos sem esperar a fila (ES.6)."""
    if processos <= 1 or len(tarefas) <= 1:
        return [calcular_item(*t) for t in tarefas]
    from concurrent.futures import ProcessPoolExecutor

    from estructo import processos_trabalho as pt
    pt.limitar_fios_de_algebra()
    ex = ProcessPoolExecutor(min(processos, len(tarefas)), initializer=pt.preparar_processo_de_trabalho)
    completo = False
    try:
        # estacas × pilares × combinações: a conta do sólido e a da treliça crescem com os três
        ordem = sorted(range(len(tarefas)), key=lambda k: -len(tarefas[k][1].estacas) * len(tarefas[k][1].pilares)
                       * len(tarefas[k][0].combinacoes))
        futuros = {k: ex.submit(calcular_item, *tarefas[k]) for k in ordem}
        saida = [futuros[k].result() for k in range(len(tarefas))]
        completo = True
        return saida
    finally:
        if completo:
            ex.shutdown(wait=True)
        else:
            pt.encerrar_processos(ex)


PASSO_ALTURA = 0.05          # m; D-428 (Eng. Rodrigo, 21/11/2026): a altura automática sobe de 5 em 5 cm


def _subir_altura(item: BlocoProcessado, contrato, crit, ck, arranques=None):
    """D-428 (aprovada pelo Eng. Rodrigo em 21/11/2026): a altura automática (D-247) usa só a carga centrada; com o
    momento do pórtico a treliça pode não fechar (BLO-04, tg θ < mínima). No bloco com a altura automática ligada, a
    altura sobe de 5 em 5 cm até a treliça fechar, no máximo até o dobro da inicial; sem fechar, fica a recusa."""
    from dataclasses import replace
    h0 = contrato.altura
    atual, res = contrato, item.resultado
    while "BLO-04" in item._codigos(ERRO) and atual.altura + PASSO_ALTURA <= 2 * h0 + 1e-9:
        atual = replace(atual, altura=round(atual.altura + PASSO_ALTURA, 4))
        item.resultado = ck.calcular_bloco(atual, item.combinacoes, crit, arranques=arranques)
    if "BLO-04" in item._codigos(ERRO):
        item.resultado = res                    # não fechou nem no dobro: fica a recusa com a altura do modelo
        return contrato
    if atual.altura > h0 + 1e-9:
        item.altura_ajustada = atual.altura
        item.avisos.append(f"altura aumentada de {h0 * 100:.0f} para {atual.altura * 100:.0f} cm para a treliça "
                           "fechar com o momento (D-428)")
    return atual


def diferencas_das_alturas(edificio, proc: ProcessamentoBlocos) -> list:
    """Os comandos de domínio (`comandos.alterar`) que levam ao modelo as alturas aumentadas pela D-428; a tela
    executa-os no histórico (desfazer), nunca altera o modelo direto (PLANEJAMENTO 10.1)."""
    from estructo.modelo import comandos as cmd
    saida = []
    for item in proc.ordenados():
        if item.altura_ajustada is None:
            continue
        pav = next(p for p in edificio.pavimentos if p.id == item.pavimento_id)
        b = next(x for x in pav.blocos if x.id == item.bloco_id)
        if abs(float(b.altura) - item.altura_ajustada) > 1e-9:
            saida.append(cmd.alterar(edificio, b.id, altura=item.altura_ajustada))
    return saida


# --- tabela de resultados (tela «Resultados de blocos») --------------------------------------------------------------
COLUNAS = ("Bloco", "Pilares", "Estacas", "Lx × Ly × h (cm)", "Nk máx", "R máx / adm", "Inferior x", "Inferior y",
           "Estacas (G1/G3)", "Bielas e nós", "Método", "Situação")


def _estado(v) -> str:
    return "OK" if v is True else "Não atende" if v is False else "Não verificado"


def reacao_caracteristica_maxima(item: BlocoProcessado) -> tuple[float | None, float | None]:
    """(maior reação de compressão nas combinações características, kN; a admissível dessa estaca), NBR 6122:2022."""
    r = item.resultado
    car = {c.nome for c in item.combinacoes if c.finalidade == "característica"}
    melhor, adm = None, None
    for nome, reac in r.envoltoria.por_combinacao.items():
        if nome not in car:
            continue
        for e in r.bloco.estacas:
            n = reac.reacao(e.id).normal
            if melhor is None or n > melhor:
                melhor, adm = n, e.adm_compressao
    return melhor, adm


def linha(edificio, item: BlocoProcessado) -> tuple:
    """Uma linha da tabela: Nk e R em kN (números; a tela converte), o resto em texto."""
    pav = next(p for p in edificio.pavimentos if p.id == item.pavimento_id)
    b = next(x for x in pav.blocos if x.id == item.bloco_id)
    nomes = {p.id: p.nome for p in pilares_da_fundacao(edificio)}
    pilares = ", ".join(nomes.get(i, i) for i in b.pilares)
    xs = [x for x, _y in b.contorno]
    ys = [y for _x, y in b.contorno]
    h = item.altura_ajustada if item.altura_ajustada is not None else float(b.altura)
    dim = f"{(max(xs) - min(xs)) * 100:.0f} × {(max(ys) - min(ys)) * 100:.0f} × {h * 100:.0f}"
    est = f"{len(b.estacas)} ø{b.estacas[0].diametro * 100:.0f}" if b.estacas else "—"
    car = [c for c in item.combinacoes if c.finalidade == "característica"]
    nk = max((sum(e.N for e in c.carregamento.esforcos.values()) for c in car), default=None)
    r = item.resultado
    if r is None or r.envoltoria is None:
        return (item.nome, pilares, est, dim, nk, "", "", "", "", "", item.metodo, f"Erro: {item.erro}")
    rk, adm = reacao_caracteristica_maxima(item)
    reac = "" if rk is None else (f"{rk:.0f} / {adm:.0f}" if adm else f"{rk:.0f} / —")
    situacao = "OK" if item.ok else ("Não atende: " + item.erro if item.erro else "Não atende")
    return (item.nome, pilares, est, dim, nk, reac, faixas_texto(item.armacao, "x"), faixas_texto(item.armacao, "y"),
            _estado(item.estacas_atendem), _estado(None if item.erro else item.nos_atendem), item.metodo, situacao)


def faixas_texto(arm, direcao: str) -> str:
    """As barras inferiores paralelas à direção (malha e faixas sobre as estacas), «7 ø10 + 3 ø6,3»."""
    if arm is None:
        return ""
    pecas = [p for p in arm.pecas if p.familia in (f"inferior {direcao}", f"faixa {direcao}", f"malha {direcao}")]
    return " + ".join(f"{p.quantidade * p.grupos} ø{p.bitola:g}".replace(".", ",") for p in pecas)


def linhas(edificio, proc: ProcessamentoBlocos) -> list[tuple]:
    return [linha(edificio, b) for b in proc.ordenados()]


__all__ = ["BlocoProcessado", "COLUNAS", "ProcessamentoBlocos", "combinacoes_do_bloco", "linha", "linhas",
           "processar", "tipos_dos_casos"]
