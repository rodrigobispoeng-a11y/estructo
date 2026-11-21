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
5. `blocos.armacao.necessidades` + `armar` (dois ou mais estacas) ou `uma_estaca.armar` com a maior Nd (D-250): a
   armação do detalhe.

Nada é recusado em silêncio: o bloco que não fecha fica com o motivo (`erro`), sai no detalhe com a armação de partida
e o aviso diz por quê.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.avisos import ERRO
from estructo.desenho.montagem import chave_natural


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

    @property
    def erro(self) -> str | None:
        r = self.resultado
        if r is None:
            return "sem ações do pórtico"
        if r.erro_reacoes:
            return f"reações: {r.erro_reacoes}"
        falhas = [f"{c.combinacao}: {c.erro}" for c in r.combinacoes if c.erro]
        if falhas:
            return "; ".join(falhas)
        return self.erro_armacao

    def avisos_central(self) -> list:
        """Os avisos do bloco pela regra da Central (`blocos.central.avisos_de_bloco`): ERRO quando o resultado não
        serve como está (estaca acima da admissível, treliça sem solução, nó ou ancoragem acima do limite)."""
        from estructo.fundacoes.blocos import central
        return central.avisos_de_bloco(self.nome, self.bloco_id, self.pavimento_id, None, self.resultado)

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
        return not (self._codigos(ERRO) & {"BLO-04", "BLO-05", "BLO-06", "BLO-07", "BLO-08"})

    @property
    def ok(self) -> bool:
        return self.erro is None and self.armacao is not None and not self._codigos(ERRO)


@dataclass
class ProcessamentoBlocos:
    blocos: dict[str, BlocoProcessado]
    avisos: list[str] = field(default_factory=list)

    def ordenados(self) -> list[BlocoProcessado]:
        return sorted(self.blocos.values(), key=lambda b: chave_natural(b.nome))

    def armacao(self, bloco_id: str):
        b = self.blocos.get(bloco_id)
        return b.armacao if b is not None else None


def tipos_dos_casos(snap) -> dict:
    from estructo.analitico import combinacoes as cm
    return {**cm.TIPO_DO_CASO, **{c.id: getattr(c, "tipo", None) for c in snap.casos if getattr(c, "tipo", None)}}


def combinacoes_do_bloco(bloco, combs, acoes: dict, tipos: dict) -> list:
    """`blocos.cargas.Combinacao` do bloco do modelo para as combinações ELU e características da análise
    (`CombinacaoAnalise`, com `parcelas` = [(caso, fator)]) e as ações na fundação {combinação: {pilar: Esforcos}}.
    Os esforços vão ao sistema local do bloco (rotação θ do bloco); a ação horizontal (vento ou desaprumo) marca a
    combinação para a geotecnia (D-201)."""
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.fundacoes.blocos.contrato import Carregamento
    from estructo.fundacoes.sapatas.cargas import para_local
    ids = set(bloco.pilares)
    saida = []
    for c in combs:
        if c.finalidade not in (cb.ELU, cb.CARACTERISTICA):
            continue
        esf = {p: para_local(e, float(bloco.angulo)) for p, e in (acoes.get(c.nome) or {}).items() if p in ids}
        if not esf:
            continue
        perm = [f for n, f in c.parcelas if tipos.get(n) in (cb.PERMANENTE, cb.MISTO)]
        horizontal = any(tipos.get(n) in cb.HORIZONTAIS for n, _f in c.parcelas)
        parcelas = tuple(cb.Parcela(str(n), float(f)) for n, f in c.parcelas)
        car = Carregamento(c.nome, esf, True, max(perm) if perm else 1.0)
        saida.append(cb.Combinacao(c.nome, c.finalidade, parcelas, car, horizontal))
    return saida


def _armar(item: BlocoProcessado, contrato, crit) -> None:
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos import uma_estaca as ue
    from estructo.fundacoes.blocos.cargas import ELU
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    try:
        if len(contrato.estacas) == 1:
            nd = max((sum(e.N for e in c.carregamento.esforcos.values()) for c in item.combinacoes
                      if c.finalidade == ELU), default=0.0)
            item.armacao, _f = ue.armar(contrato, float(nd))
            return
        nec = ar.necessidades(item.resultado)
        item.avisos += list(nec.avisos)
        item.armacao = ar.armar(contrato, nec)
        item.resultado = ancoragem_detalhada(item.resultado, contrato, item.armacao, nec, crit)
    except (ForaDoDominio, ValueError, RuntimeError) as erro:
        item.erro_armacao = f"armação: {erro}"


def com_nomes_dos_pilares(edificio, contrato):
    """O contrato com o nome do pilar (P1…) como id, para as mensagens do cálculo e os nós da treliça falarem a língua
    da planta (como o «Calcular bloco», Q.8b1). Nomes repetidos: ficam os ids."""
    from dataclasses import replace
    nomes = {p.id: p.nome for p in edificio.pilares}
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
    como gancho, hipótese conservadora. Sem faixa (tirante fora das direções x e y), fica o cálculo do critério."""
    import math
    from dataclasses import replace

    from estructo.fundacoes.blocos import nos as vn
    faixas = [p for p in arm.pecas if p.familia.startswith("faixa")]
    if not faixas or not nec.faixas:
        return resultado
    phi = max(p.bitola for p in faixas)
    razao = 0.0
    for f in nec.faixas:
        ef = sum(p.quantidade * p.grupos * math.pi * (p.bitola / 10.0) ** 2 / 4 for p in faixas
                 if p.familia == f"faixa {f.direcao}" and p.posicao is not None and abs(p.posicao - f.posicao) < 1e-6)
        razao = max(razao, 1.0 if ef <= 0 else min(1.0, f.as_cm2 / ef))
    args = {**crit.ancoragem(), "phi_tirante": phi, "as_calc_sobre_as_ef": razao}
    combs = []
    for c in resultado.combinacoes:
        if c.trelica is None:
            combs.append(c)
            continue
        combs.append(replace(c, nos=vn.verificar(c.trelica, contrato, **args)))
    return replace(resultado, combinacoes=tuple(combs))


def processar(projeto, edificio) -> ProcessamentoBlocos:
    """Dimensionamento › Fundações › Dimensionar (blocos): o pórtico do edifício e o cálculo de todos os blocos."""
    from estructo.analitico import combinacoes as cm
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.blocos import calculo as ck
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo.modelo.blocos import para_contrato
    snap, resultados, combs, avisos = pm.portico_resolvido(projeto, edificio, "blocos")
    uteis = [c for c in combs if c.finalidade in ("ELU", "característica")]
    acoes = cm.acoes_na_fundacao(snap, resultados, uteis)
    tipos = tipos_dos_casos(snap)
    crit_proj = getattr(projeto, "criterios", ()) or ()
    nomes = {p.id: p.nome for p in edificio.pilares}
    blocos = {}
    for pav in edificio.pavimentos:
        for b in getattr(pav, "blocos", []) or []:
            item = BlocoProcessado(b.id, b.nome, pav.id, combinacoes_do_bloco(b, uteis, acoes, tipos))
            blocos[b.id] = item
            if not item.combinacoes:
                avisos.append(f"{b.nome}: nenhum pilar com base neste bloco no pórtico")
                continue
            try:
                contrato = com_nomes_dos_pilares(edificio, para_contrato(edificio, pav.id, b))
            except (ValueError, KeyError) as erro:
                item.erro_armacao = f"modelo: {erro}"
                continue
            item.combinacoes = [_renomear(c, nomes) for c in item.combinacoes]
            crit = parametros(crit_proj, getattr(edificio, "norma", "NBR 6118:2023"), edificio=edificio.id,
                              elemento=b.id)
            item.resultado = ck.calcular_bloco(contrato, item.combinacoes, crit)
            if item.resultado.erro_reacoes is None and not any(c.erro for c in item.resultado.combinacoes):
                _armar(item, contrato, crit)
    return ProcessamentoBlocos(blocos, list(avisos))


# --- tabela de resultados (tela «Resultados de blocos») --------------------------------------------------------------
COLUNAS = ("Bloco", "Pilares", "Estacas", "Lx × Ly × h (cm)", "Nk máx", "R máx / adm", "Inferior x", "Inferior y",
           "Estacas (G1/G3)", "Bielas e nós", "Situação")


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
    nomes = {p.id: p.nome for p in edificio.pilares}
    pilares = ", ".join(nomes.get(i, i) for i in b.pilares)
    xs = [x for x, _y in b.contorno]
    ys = [y for _x, y in b.contorno]
    dim = f"{(max(xs) - min(xs)) * 100:.0f} × {(max(ys) - min(ys)) * 100:.0f} × {float(b.altura) * 100:.0f}"
    est = f"{len(b.estacas)} ø{b.estacas[0].diametro * 100:.0f}" if b.estacas else "—"
    car = [c for c in item.combinacoes if c.finalidade == "característica"]
    nk = max((sum(e.N for e in c.carregamento.esforcos.values()) for c in car), default=None)
    r = item.resultado
    if r is None or r.envoltoria is None:
        return (item.nome, pilares, est, dim, nk, "", "", "", "", "", f"Erro: {item.erro}")
    rk, adm = reacao_caracteristica_maxima(item)
    reac = "" if rk is None else (f"{rk:.0f} / {adm:.0f}" if adm else f"{rk:.0f} / —")
    situacao = "OK" if item.ok else ("Não atende: " + item.erro if item.erro else "Não atende")
    return (item.nome, pilares, est, dim, nk, reac, faixas_texto(item.armacao, "x"), faixas_texto(item.armacao, "y"),
            _estado(item.estacas_atendem), _estado(None if item.erro else item.nos_atendem), situacao)


def faixas_texto(arm, direcao: str) -> str:
    """As barras inferiores paralelas à direção (malha e faixas sobre as estacas), «7 ø10 + 3 ø6,3»."""
    if arm is None:
        return ""
    pecas = [p for p in arm.pecas if p.familia in (f"inferior {direcao}", f"faixa {direcao}")]
    return " + ".join(f"{p.quantidade * p.grupos} ø{p.bitola:g}".replace(".", ",") for p in pecas)


def linhas(edificio, proc: ProcessamentoBlocos) -> list[tuple]:
    return [linha(edificio, b) for b in proc.ordenados()]


__all__ = ["BlocoProcessado", "COLUNAS", "ProcessamentoBlocos", "combinacoes_do_bloco", "linha", "linhas",
           "processar", "tipos_dos_casos"]
