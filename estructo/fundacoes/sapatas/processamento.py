"""Fatia de sapatas (19/11/2026): processamento das sapatas do edifício, do pórtico ao detalhe. Sem Qt; kN, m, kPa.

Ordem do Eng. Rodrigo (17/11/2026, a mesma das fatias de vigas e pilares): sapata lançada no modelador → ações do
pórtico na fundação → dimensionamento → armação → detalhe (editável) → verificado → prancha → emissão. A sapata usa o
motor do SapataCalc (ordem de 15/11/2026; a isolada também, Q.9g4b), não um cálculo novo.

Cadeia (cada passo já existe, com os testes de oráculo dele; aqui só se ligam as pontas e se guarda o resultado):
1. `pilares_do_modelo.portico_resolvido`: pórtico com as cargas, casos resolvidos e combinações dos critérios;
2. `analitico.combinacoes.acoes_na_fundacao`: a reação de cada apoio de base de pilar, por combinação (N > 0 de
   compressão, eixos globais, D-215);
3. `sapatas.cargas.combinacoes_da_analise`: as combinações de cada sapata (só os pilares que nascem nela);
4. `sapatas.calculo.calcular_sapata(..., pelo_motor=True)`: solo, flexão, cortante, punção e a envoltória das armaduras
   no formato do detalhe (`motor["envoltoria"]`).

O formato de dados segue `docs/fatias/FORMATO-DADOS-ELEMENTO.md` (seção «Sapatas»).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.desenho.montagem import chave_natural


@dataclass
class SapataProcessada:
    """Uma sapata: o id e o nome, o pavimento, as combinações que entraram e o `calculo.ResultadoSapata`."""
    sapata_id: str
    nome: str
    pavimento_id: str
    combinacoes: list = field(default_factory=list)
    resultado: object = None

    @property
    def erro(self) -> str | None:
        r = self.resultado
        if r is None:
            return "sem ações do pórtico"
        if getattr(r, "erro", None):
            return r.erro
        env = (r.motor or {}).get("envoltoria") or {}
        if env.get("falhas"):
            return "; ".join(env["falhas"])
        return None

    @property
    def armadura(self) -> dict | None:
        """A envoltória do motor (`motor.envoltoria`) para `do_modelo.dados_da_sapata(..., armadura=)`."""
        r = self.resultado
        if r is None or getattr(r, "erro", None) or r.motor is None:
            return None
        return r.motor["envoltoria"]

    @property
    def ok(self) -> bool:
        r = self.resultado
        return (self.erro is None and r.solo_atende is not False and r.flexao_atende is not False
                and r.cortante_atende is not False and r.puncao_atende is not False)


@dataclass
class AlavancaProcessada:
    """Q.9g4b: uma viga alavanca pelo motor do SapataCalc (`motor_alavanca.calcular`); `erro` com o motivo de não
    haver detalhe calculado (o detalhe sai com a armação de partida, avisado)."""
    alavanca_id: str
    nome: str
    pavimento_id: str
    calculo: dict | None = None
    erro: str | None = None
    dados: object = None           # AlavancaDados com o arranjo do dimensionamento
    dados_s2: object = None        # SapataDados da sapata do equilíbrio com a envoltória do motor

    @property
    def ok(self) -> bool:
        return self.erro is None and self.dados is not None


@dataclass
class CorridaProcessada:
    """Sapata corrida sob parede (fatia 3 das sapatas especiais, 27/11/2026): `corrida.ResultadoCorrida` por metro,
    com a carga linear da própria sapata (D-622); `erro` quando o cálculo não fecha."""
    sapata_id: str
    nome: str
    pavimento_id: str
    resultado: object = None
    erro_calculo: str | None = None

    @property
    def erro(self) -> str | None:
        if self.erro_calculo:
            return self.erro_calculo
        if self.resultado is not None and self.resultado.falhas:
            return "; ".join(self.resultado.falhas)
        return None

    @property
    def ok(self) -> bool:
        return self.resultado is not None and self.erro is None


@dataclass
class ProcessamentoSapatas:
    sapatas: dict[str, SapataProcessada]
    avisos: list[str] = field(default_factory=list)
    alavancas: dict[str, AlavancaProcessada] = field(default_factory=dict)
    corridas: dict[str, CorridaProcessada] = field(default_factory=dict)

    def ordenadas(self) -> list[SapataProcessada]:
        return sorted(self.sapatas.values(), key=lambda s: chave_natural(s.nome))

    def armadura(self, sapata_id: str) -> dict | None:
        s = self.sapatas.get(sapata_id)
        return s.armadura if s is not None else None


def gamas(projeto, edificio, sapata=None) -> tuple[float, float]:
    """(γ do concreto armado, γ do reaterro) dos critérios, kN/m³ (os mesmos da janela «Calcular sapata»)."""
    from estructo.criterios import valor_efetivo
    crit = getattr(projeto, "criterios", ()) or ()
    el = getattr(sapata, "id", None)

    def v(chave):
        return float(valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id, elemento=el).valor)
    return v("peso_especifico_concreto_armado"), v("sapatas_gama_reaterro")


def combinacoes_das_sapatas(edificio, snap, resultados, combs) -> dict[str, list]:
    """{id da sapata: [CombinacaoSapata]} com as reações das bases dos pilares que nascem em cada sapata, nas
    combinações ELU e característica (as que o motor verifica)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.sapatas import cargas as sc
    uteis = [c for c in combs if c.finalidade in sc.NATUREZA]
    acoes = cm.acoes_na_fundacao(snap, resultados, uteis)
    tipos = {**cm.TIPO_DO_CASO, **{c.id: getattr(c, "tipo", None) for c in snap.casos if getattr(c, "tipo", None)}}
    saida = {}
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sapatas", []) or []:
            ids = set(s.pilares)
            por_comb = {nome: {p: e for p, e in d.items() if p in ids} for nome, d in acoes.items()}
            if not any(por_comb.values()):
                continue
            saida[s.id] = sc.combinacoes_da_analise(uteis, por_comb, tipos)
    return saida


def calcular_corrida(projeto, edificio, pavimento_id: str, sapata) -> CorridaProcessada:
    """A corrida sob parede pelo cálculo por metro (`fundacoes.sapatas.corrida`): B da base lançada (lado no x
    local), h1, a carga linear e a parede da sapata, σadm e Df dela (Df ausente = h, sem reaterro), fck e fyk dela ou
    do edifício, γ dos critérios e o cobrimento em contato com o solo."""
    from estructo.fundacoes.sapatas import calculo as sk
    from estructo.fundacoes.sapatas import corrida as cr
    from estructo.modelo.blocos import cobrimento_do_bloco
    item = CorridaProcessada(sapata.id, sapata.nome, pavimento_id)
    try:
        if sapata.tensao_admissivel is None:
            raise ValueError("sem a tensão admissível do solo")
        xs = [x for x, _y in sapata.contorno]
        gc, gr = gamas(projeto, edificio, sapata)
        h = float(sapata.altura)
        item.resultado = cr.calcular(cr.DadosCorrida(
            q=float(sapata.carga_linear or 0.0), bw=float(sapata.largura_parede), h=h,
            sigma_adm=float(sapata.tensao_admissivel),
            profundidade=float(sapata.profundidade) if sapata.profundidade is not None else h,
            fck=float(sapata.fck) if sapata.fck is not None else float(edificio.fck_fundacoes),
            fyk=float(sapata.fyk) if sapata.fyk is not None else 500.0,
            cobrimento=cobrimento_do_bloco(edificio, sapata), phi=float(sk.PHI_PADRAO), gama_c=gc, gama_solo=gr,
            B=max(xs) - min(xs)))
    except (ValueError, ZeroDivisionError) as erro:
        item.erro_calculo = str(erro)
    return item


def processar(projeto, edificio, portico=None) -> ProcessamentoSapatas:
    """Dimensionamento › Sapatas › Dimensionar: o pórtico do edifício e o cálculo de todas as sapatas lançadas (as da
    viga alavanca ficam com a alavanca e não entram aqui)."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.sapatas import calculo as sk
    # `portico`: a saída de `portico_resolvido` já pronta (processamento global, 22/11/2026)
    snap, resultados, combs, avisos = portico if portico is not None else pm.portico_resolvido(projeto, edificio, "sapatas")
    avisos = list(avisos)
    por_sapata = combinacoes_das_sapatas(edificio, snap, resultados, combs)
    from estructo.desenho import ferros
    from estructo.fundacoes.sapatas import motor_alavanca as ma
    from estructo.fundacoes.sapatas.sapatacalc import rules
    disponiveis = ferros.bitolas_disponiveis(projeto, edificio.norma)   # otimização, item 6
    sapatas, alavancas_proc, corridas = {}, {}, {}
    for pav in edificio.pavimentos:
        alavancas = list(getattr(pav, "vigas_alavanca", []) or [])
        em_alavanca = {i for va in alavancas for i in (va.sapata_divisa, va.equilibrio)}
        for s in getattr(pav, "sapatas", []) or []:
            if s.id in em_alavanca:
                continue
            if s.tipo == "Corrida":
                corridas[s.id] = calcular_corrida(projeto, edificio, pav.id, s)
                continue
            item = SapataProcessada(s.id, s.nome, pav.id, por_sapata.get(s.id, []))
            if item.combinacoes:
                gc, gr = gamas(projeto, edificio, s)
                item.resultado = sk.calcular_sapata(edificio, pav.id, s, item.combinacoes, gc, gr, pelo_motor=True,
                                                    bitolas=disponiveis)
            else:
                avisos.append(f"{s.nome}: nenhum pilar com base nesta sapata no pórtico")
            sapatas[s.id] = item
        for va in alavancas:
            item = AlavancaProcessada(va.id, va.nome, pav.id)
            alavancas_proc[va.id] = item
            try:
                s1 = next(s for s in pav.sapatas if s.id == va.sapata_divisa)
                gc, gr = gamas(projeto, edificio, s1)
                with rules.bitolas_permitidas(disponiveis):
                    item.calculo = ma.calcular(edificio, pav, va, por_sapata.get(va.sapata_divisa, []),
                                               por_sapata.get(va.equilibrio, []), gc, gr, sk.PHI_PADRAO)
                res = item.calculo["resultado"]
                ruins = ma.falhas(res)
                if ruins:
                    raise ValueError("; ".join(ruins))
                item.dados = ma.dados_calculados(item.calculo["dados"], res)
                item.dados_s2 = ma.armadura_sapata2(res, item.calculo["dados_s2"])
            except (ValueError, KeyError, StopIteration, ZeroDivisionError) as erro:
                item.erro, item.dados, item.dados_s2 = str(erro), None, None
    return ProcessamentoSapatas(sapatas, list(avisos), alavancas_proc, corridas)


# --- tabela de resultados (tela «Resultados de sapatas») -------------------------------------------------------------
COLUNAS = ("Sapata", "Pilares", "B × L × h (cm)", "Nk máx", "σ máx / σadm", "Malha inferior x", "Malha inferior y",
           "Solo", "Flexão", "Cortante", "Punção", "Situação")


def _estado(v) -> str:
    return "OK" if v is True else "Não atende" if v is False else "Não verificado"


def _malha(env, chave) -> str:
    m = (env or {}).get("malhas", {}).get(chave)
    if m is None:
        return ""
    return f"{m.n} ø{m.phi:g} c/{m.s * 100:.1f}".replace(".0", "").replace(".", ",")


def _linha_corrida(sap, s: CorridaProcessada) -> tuple:
    """A corrida na tabela: «parede bw» no lugar dos pilares, q (kN/m) no lugar de Nk, a principal transversal em x
    e a distribuição em y; sem punção."""
    xs = [x for x, _y in sap.contorno]
    ys = [y for _x, y in sap.contorno]
    dim = f"{(max(xs) - min(xs)) * 100:g} × {(max(ys) - min(ys)) * 100:g} × {float(sap.altura) * 100:g}"
    parede = f"parede {float(sap.largura_parede) * 100:g} cm"
    r = s.resultado
    if r is None:
        return (s.nome, parede, dim, sap.carga_linear, "", "", "", "", "", "", "", f"Erro: {s.erro}")
    from estructo.fundacoes.sapatas import calculo as sk
    phi = f"{float(sk.PHI_PADRAO):g}"
    fmt = lambda v: f"{v * 100:.1f}".replace(".0", "").replace(".", ",")      # noqa: E731
    falhas = " ".join(r.falhas)
    situacao = "OK" if s.ok else "Não atende: " + s.erro
    return (s.nome, parede, dim, float(sap.carga_linear), f"{r.sigma:.0f} / {float(sap.tensao_admissivel):.0f}",
            f"ø{phi} c/{fmt(r.s_principal)}", f"{r.n_dist} ø{phi} c/{fmt(r.s_dist)}",
            _estado("pressão" not in falhas), _estado("flexão" not in falhas), _estado("cortante" not in falhas),
            "Não se aplica", situacao)


def linha(edificio, s) -> tuple:
    """Uma linha da tabela: Nk em kN (número; a tela converte), o resto em texto. Na corrida, q em kN/m."""
    pav = next(p for p in edificio.pavimentos if p.id == s.pavimento_id)
    sap = next(x for x in pav.sapatas if x.id == s.sapata_id)
    if isinstance(s, CorridaProcessada):
        return _linha_corrida(sap, s)
    nomes = {p.id: p.nome for p in edificio.pilares}
    pilares = ", ".join(nomes.get(i, i) for i in sap.pilares)
    xs = [x for x, _y in sap.contorno]
    ys = [y for _x, y in sap.contorno]
    dim = f"{(max(xs) - min(xs)) * 100:g} × {(max(ys) - min(ys)) * 100:g} × {float(sap.altura) * 100:g}"
    car = [c for c in s.combinacoes if c.finalidade == "característica"]
    nk = max((sum(e.N for e in c.esforcos.values()) for c in car), default=None)
    if s.erro is not None and (s.resultado is None or getattr(s.resultado, "erro", None)):
        return (s.nome, pilares, dim, nk, "", "", "", "", "", "", "", f"Erro: {s.erro}")
    r = s.resultado
    pressoes = [v for x in r.solo if x.natureza == "característica" for v in x.verificacoes[1:2] if v.valor is not None]
    tensao = ""
    if pressoes:
        v = max(pressoes, key=lambda v: v.valor)
        tensao = f"{v.valor:.0f} / {v.limite:.0f}" if v.limite else f"{v.valor:.0f} / —"
    env = s.armadura
    situacao = "OK" if s.ok else ("Não atende: " + s.erro if s.erro else "Não atende")
    return (s.nome, pilares, dim, nk, tensao, _malha(env, "inferior_x"), _malha(env, "inferior_y"),
            _estado(r.solo_atende), _estado(r.flexao_atende), _estado(r.cortante_atende), _estado(r.puncao_atende),
            situacao)


def linhas(edificio, proc: ProcessamentoSapatas) -> list[tuple]:
    itens = list(proc.sapatas.values()) + list(getattr(proc, "corridas", {}).values())
    return [linha(edificio, s) for s in sorted(itens, key=lambda s: chave_natural(s.nome))]


__all__ = ["COLUNAS", "AlavancaProcessada", "CorridaProcessada", "calcular_corrida", "ProcessamentoSapatas", "SapataProcessada", "combinacoes_das_sapatas", "gamas", "linha",
           "linhas", "processar"]
