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

import math
from dataclasses import dataclass, field

from estructo.desenho.montagem import chave_natural
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao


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
    # ID.2 (D-1291): verificação de ELU que não atende (o detalhe sai «IMPOSSÍVEL DIMENSIONAR»); as de serviço
    # (recalque, distorção angular) não recusam: vão em `avisos` e o detalhe sai armado (D-1290)
    recusa: str | None = None
    avisos: list = field(default_factory=list)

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
    pilar_nome: str = ""
    nk: float | None = None          # kN, maior ΣN característico do pilar-parede (a tabela)
    carga_paredes: float | None = None   # kN/m, a das paredes do pavimento de cima (sem carga informada)
    dados: object = None             # corrida.DadosCorrida que entrou no cálculo (memorial, U.15k)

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
    bases: dict = field(default_factory=dict)   # PRE.14: `calices_do_modelo.bases_dos_pilares`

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


def modelo_contato(projeto, edificio, sapata=None) -> str:
    """O critério `sapatas_modelo_contato` (`motor.MODELOS_CONTATO`) da sapata."""
    from estructo.criterios import valor_efetivo
    crit = getattr(projeto, "criterios", ()) or ()
    return str(valor_efetivo("sapatas_modelo_contato", crit, edificio.norma, edificio=edificio.id,
                             elemento=getattr(sapata, "id", None)).valor)


def flexao_tqs(projeto, edificio, sapata=None) -> tuple[bool, bool]:
    """D-2366: (critério `sapatas_s1_recua_colar`, critério `sapatas_flexao_pressao_bruta`) da sapata."""
    from estructo.criterios import valor_efetivo
    crit = getattr(projeto, "criterios", ()) or ()

    def v(chave):
        return bool(valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id,
                                  elemento=getattr(sapata, "id", None)).valor)
    return v("sapatas_s1_recua_colar"), v("sapatas_flexao_pressao_bruta")


def escolhas_tqs(projeto, edificio, sapata=None) -> tuple[bool | float, ...]:
    """`flexao_tqs` (D-2366), os critérios `fundacoes_materiais_kgf_tqs` (D-2430), `sapatas_ceb70_so_calculo` (D-2439),
    `sapatas_momento_10kn_tf_tqs` (D-2499), `sapatas_minima_md_min` (D-3688), `sapatas_plataforma_y_nas_duas_tqs` (D-3689), o γn
    `sapatas_gama_n` (D-2366) e `sapatas_associada_envolvente_tqs` (D-3863): o `flexao_tqs` do cálculo."""
    from estructo.criterios import valor_efetivo
    crit = getattr(projeto, "criterios", ()) or ()

    def v(chave):
        return bool(valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id,
                                  elemento=getattr(sapata, "id", None)).valor)
    return (*flexao_tqs(projeto, edificio, sapata), v("fundacoes_materiais_kgf_tqs"), v("sapatas_ceb70_so_calculo"),
            v("sapatas_momento_10kn_tf_tqs"), v("sapatas_minima_md_min"), v("sapatas_plataforma_y_nas_duas_tqs"),
            float(valor_efetivo("sapatas_gama_n", crit, edificio.norma, edificio=edificio.id,
                                elemento=getattr(sapata, "id", None)).valor), v("sapatas_associada_envolvente_tqs"))


def combinacoes_das_sapatas(edificio, snap, resultados, combs, segunda_ordem: dict | None = None, vtn=None,
                            avisos: list | None = None, enrijecido=None, projeto=None, cache_favt=None) -> dict[str, list]:
    """{id da sapata: [CombinacaoSapata]} com as reações das bases dos pilares que nascem em cada sapata, nas
    combinações ELU e característica (as que o motor verifica). `segunda_ordem`: o mapa da 2ª ordem global (S.11e4,
    D-374), as de ELU com γz ou P-Δ; `resultados` com os casos do P-Δ. `vtn` (S.11e3g2, D-1054): (snapshot, resultados)
    do VTN, cujas combinações entram também, marcadas «(VTN)», para a envoltória como o TQS. `enrijecido` (D-2022):
    (snapshot, resultados) do pórtico com a transição enrijecida, que entra marcado «(transição enrijecida)» e, com o
    critério `fundacoes_envoltoria_elastico_com_transicao` desligado (`projeto` dá os critérios), tira do elástico as
    combinações que ele monta (`pilares_do_modelo.acoes_das_fundacoes`). `cache_favt` (D-2623): as contas do FAVt já
    guardadas no pórtico resolvido (`estabilidade.CACHE_FAVT`)."""
    from types import SimpleNamespace

    from estructo.analitico import combinacoes as cm
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.sapatas import cargas as sc
    uteis = [c for c in combs if c.finalidade in sc.NATUREZA]
    extras = SimpleNamespace(vtn=vtn, enrijecido=enrijecido if projeto is not None else None,
                             favt_dos_porticos=cache_favt)
    uteis, acoes = pm.acoes_das_fundacoes(projeto, edificio, extras, snap, resultados, uteis, segunda_ordem, avisos)
    tipos = {**cm.TIPO_DO_CASO, **{c.id: getattr(c, "tipo", None) for c in snap.casos if getattr(c, "tipo", None)}}
    if projeto is not None:                                      # a carga concentrada do piso, como no dimensionamento (D-4129)
        from estructo.analitico import carga_concentrada_piso as ccp
        coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
        novas, mais, dos_casos = ccp.na_fundacao(edificio, snap, uteis, acoes, tipos, coef.gama_q, psi[1], ccp.dos_outros(extras))
        uteis, acoes, tipos = [*uteis, *novas], {**acoes, **mais}, {**tipos, **dos_casos}
    return _por_sapata(edificio, uteis, acoes, tipos)


def _por_sapata(edificio, uteis, acoes, tipos) -> dict[str, list]:
    from estructo.fundacoes.sapatas import cargas as sc
    saida = {}
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sapatas", []) or []:
            ids = set(s.pilares)
            por_comb = {nome: {p: e for p, e in d.items() if p in ids} for nome, d in acoes.items()}
            if not any(por_comb.values()):
                continue
            # não é da sapata a da etapa de montagem em que o pilar ainda não está de pé (PRE.10) nem a da carga concentrada que pede de outra fundação
            saida[s.id] = sc.combinacoes_da_analise([c for c in uteis if por_comb.get(c.nome)], por_comb, tipos)
    return saida


def cargas_por_metro(edificio, pavimento_id: str, sapata, combinacoes) -> tuple[tuple, tuple]:
    """Corrida sob pilar-parede: ([(q, m)] característicos, [(qd, md)] de cálculo) por metro de base, das ações do
    pilar no sistema local (`cargas.acoes_da_sapata`). Momento transversal no centro da base, positivo comprimindo
    +x: M = My + N·cx + Vx·h (convenção de `blocos.contrato`). Ao longo do comprimento ℓ, a excentricidade
    ey = |−Mx + N·cy + Vy·h|/N vira o metro mais carregado da sapata rígida, e m na mesma proporção:
    q = N/ℓ·(1 + 6·ey/ℓ) até ey = ℓ/6; daí em diante a ponta levanta e a borda recebe o triângulo de comprimento
    3·(ℓ/2 − ey), q = 2·N/[3·(ℓ/2 − ey)] (contato só de compressão, como em `contato.resolver`). O peso da sapata e do
    reaterro, que ajudaria, fica fora (hipótese conservadora D-622). ValueError com o pilar tracionado ou com a
    resultante fora do comprimento: a combinação não some da envoltória."""
    from estructo.fundacoes.sapatas import cargas as sc
    ys = [y for _x, y in sapata.contorno]
    ell = max(ys) - min(ys)
    h = float(sapata.altura)
    k, d = [], []
    for c in combinacoes:
        N = M = Mlong = 0.0
        acoes = sc.acoes_da_sapata(edificio, pavimento_id, sapata, c.esforcos)
        if not acoes:
            continue
        for a in acoes:
            e = a.esforcos
            N += e.N
            M += e.My + e.N * a.x + e.Vx * h
            Mlong += -e.Mx + e.N * a.y + e.Vy * h
        if N <= 0:
            raise ValueError(f"combinação {c.nome}: tração no pilar-parede (N = {N:.0f} kN), que a corrida não trata")
        ey = abs(Mlong) / N
        if ey >= ell / 2 - 1e-9:
            raise ValueError(f"combinação {c.nome}: resultante fora da base no comprimento "
                             f"(e = {ey:.2f} m ≥ ℓ/2 = {ell / 2:.2f} m)")
        fator = (1 + 6 * ey / ell) / ell if ey <= ell / 6 else 2 / (3 * (ell / 2 - ey))
        alvo = k if c.finalidade == "característica" else d if c.finalidade == "ELU" else None
        if alvo is not None:
            alvo.append((N * fator, M * fator))
    return tuple(k), tuple(d)


def largura_da_corrida(sapata) -> float:
    """B (m): o lado no x local da reta; na corrida em L, a ponta reta do primeiro trecho (os dois vértices mais
    perto do início do eixo)."""
    eixo = getattr(sapata, "eixo_parede", None)
    if eixo:
        a, b = sorted(sapata.contorno, key=lambda q: math.dist(q, eixo[0]))[:2]
        return math.dist(a, b)
    xs = [x for x, _y in sapata.contorno]
    return max(xs) - min(xs)


def calcular_corrida(projeto, edificio, pavimento_id: str, sapata, combinacoes=None) -> CorridaProcessada:
    """A corrida pelo cálculo por metro (`fundacoes.sapatas.corrida`): B da base lançada (lado no x local), h1, a
    parede (largura) da sapata, σadm e Df dela (Df ausente = h, sem reaterro), fck e fyk dela ou do edifício, γ dos
    critérios e o cobrimento em contato com o solo. Sob parede, a carga linear da sapata (D-622); sob pilar-parede,
    as `combinacoes` do pórtico por metro (`cargas_por_metro`). A falha de pressão diz a largura mínima."""
    from estructo.fundacoes.sapatas import calculo as sk
    from estructo.fundacoes.sapatas import corrida as cr
    from estructo.modelo.blocos import cobrimento_do_bloco
    nomes = {p.id: p.nome for p in pilares_da_fundacao(edificio)}
    item = CorridaProcessada(sapata.id, sapata.nome, pavimento_id,
                             pilar_nome=", ".join(nomes.get(i, i) for i in sapata.pilares))
    try:
        if sapata.tensao_admissivel is None:
            raise ValueError("sem a tensão admissível do solo")
        cargas_k = cargas_d = None
        if sapata.pilares:
            cargas_k, cargas_d = cargas_por_metro(edificio, pavimento_id, sapata, combinacoes or [])
            if not cargas_k or not cargas_d:
                raise ValueError("sem ações do pórtico no pilar-parede")
            item.nk = max(sum(e.N for e in c.esforcos.values()) for c in combinacoes
                          if c.finalidade == "característica")
        q = sapata.carga_linear
        if not sapata.pilares and q is None:          # Eng. Rodrigo (27/11/2026): a das paredes de cima
            from estructo.modelo import sapatas as sm
            cargas = [sm.carga_das_paredes_acima(edificio, pavimento_id, a, b, sapata.largura_parede)
                      for a, b in sm.trechos_da_corrida(sapata)]
            if any(c is None for c in cargas):
                raise ValueError("sem parede no pavimento de cima sobre o eixo da corrida (informe a carga)")
            q = item.carga_paredes = max(cargas)
        B = largura_da_corrida(sapata)
        gc, gr = gamas(projeto, edificio, sapata)
        h = float(sapata.altura)
        dados = cr.DadosCorrida(
            q=float(q or 0.0), bw=float(sapata.largura_parede), h=h,
            sigma_adm=float(sapata.tensao_admissivel),
            profundidade=float(sapata.profundidade) if sapata.profundidade is not None else h,
            fck=float(sapata.fck) if sapata.fck is not None else float(edificio.fck_fundacoes),
            fyk=float(sapata.fyk) if sapata.fyk is not None else 500.0,
            cobrimento=cobrimento_do_bloco(edificio, sapata), phi=float(sk.PHI_PADRAO), gama_c=gc, gama_solo=gr,
            B=B, cargas_k=cargas_k, cargas_d=cargas_d)
        item.dados = dados
        item.resultado = cr.calcular(dados)
        if any("σadm" in f or "tração" in f for f in item.resultado.falhas):
            try:
                minima = max(cr.largura_minima(dados), dados.bw)
                item.resultado.falhas.append(f"largura mínima B = {minima * 100:.0f} cm")
            except ValueError:
                pass
    except (ValueError, ZeroDivisionError) as erro:
        item.erro_calculo = str(erro)
    return item


def bitola_do_arranque(pilares, ids) -> float | None:
    """U.15j (28/11/2026): Ø (mm) das barras longitudinais que nascem na sapata, do processamento dos pilares
    (`pilares.processamento.ProcessamentoPilares`): o maior Ø do lance mais baixo de cada pilar `ids` (com as barras
    de canto, U.10b2b), o maior entre os pilares (a favor da segurança: ℓb cresce com Ø). None sem o processamento
    ou sem lance dimensionado de algum pilar (o arranque fica NÃO VERIFICADO, como antes)."""
    if pilares is None or not ids:
        return None
    maior = None
    for pid in ids:
        pp = (getattr(pilares, "pilares", None) or {}).get(pid)
        lances = [la for la in (pp.lances if pp is not None else []) if la.resultado is not None]
        if not lances:
            return None
        # o lance recusado guarda a exceção no resultado (DimensaoInsuficiente, obra OBRA-13 da emissão real,
        # 07/12/2026: a falta da `escolha` parava as sapatas da obra inteira): sem armadura, NÃO VERIFICADO
        escolha = getattr(min(lances, key=lambda la: la.cota_base).resultado, "escolha", None)
        if escolha is None:
            return None
        arr = escolha.arranjo
        # o arranjo circular (U.10b2l) não tem barras de canto (OBRA-9, 11/12/2026: o pilar circular sobre sapata
        # parava as sapatas da obra inteira)
        phi = max(float(arr.bitola_mm), float(getattr(arr, "bitola_canto_mm", None) or 0.0))
        maior = phi if maior is None else max(maior, phi)
    return maior


_PROJETO_DO_PROCESSO = None


def _iniciar_processo(projeto) -> None:
    global _PROJETO_DO_PROCESSO
    from estructo.processos_trabalho import preparar_processo_de_trabalho
    preparar_processo_de_trabalho()               # prioridade ociosa (D-980), um fio de álgebra (D-560)
    _PROJETO_DO_PROCESSO = projeto


def _sapata_no_processo(edificio_id, pavimento_id, sapata_id, combinacoes, gc, gr, bitolas, modelo_contato=None,
                        phi_pilar_mm=None, flexao_tqs=(False, False)):
    """PG.4: uma sapata isolada num processo de trabalho, a mesma chamada do serial."""
    from estructo.fundacoes.sapatas import calculo as sk
    edificio = next(e for e in _PROJETO_DO_PROCESSO.edificios if e.id == edificio_id)
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    s = next(x for x in pav.sapatas if x.id == sapata_id)
    return sk.calcular_sapata(edificio, pavimento_id, s, combinacoes, gc, gr, pelo_motor=True, bitolas=bitolas,
                              modelo_contato=modelo_contato, phi_pilar_mm=phi_pilar_mm, flexao_tqs=flexao_tqs)


def acoes_do_portico(projeto, edificio, portico):
    """O que as sapatas leem do pórtico (`pilares_do_modelo.AcoesNasFundacoes`): ELU e características."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.sapatas import cargas as sc
    return pm.acoes_nas_fundacoes(projeto, edificio, portico, (tuple(sc.NATUREZA),))


def processar(projeto, edificio, portico=None, pilares=None, processos: int = 1, acoes=None) -> ProcessamentoSapatas:
    """Dimensionamento › Sapatas › Dimensionar: o pórtico do edifício e o cálculo de todas as sapatas lançadas (as da
    viga alavanca ficam com a alavanca e não entram aqui). `processos` > 1 (PG.4, processamento global): as isoladas
    em paralelo, cada uma com a mesma chamada do serial (mesmo resultado); corridas e alavancas seguem no serial.
    `pilares`: o processamento dos pilares, que dá o Ø do arranque (`bitola_do_arranque`); sem ele, o arranque
    fica NÃO VERIFICADO. `acoes` (PG.64): o `acoes_do_portico` já calculado, no lugar do pórtico."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.sapatas import calculo as sk
    # `portico`: a saída de `portico_resolvido` já pronta (processamento global, 22/11/2026)
    if acoes is None:
        portico = portico if portico is not None else pm.portico_resolvido(projeto, edificio, "sapatas")
        acoes = acoes_do_portico(projeto, edificio, portico)
    avisos = list(acoes.avisos)
    por_sapata = _por_sapata(edificio, acoes.combinacoes, acoes.acoes, acoes.tipos)
    from estructo.desenho import ferros
    from estructo.fundacoes.sapatas import motor_alavanca as ma
    from estructo.fundacoes.sapatas.sapatacalc import rules
    disponiveis = ferros.bitolas_disponiveis(projeto, edificio.norma)   # otimização, item 6
    sapatas, alavancas_proc, corridas = {}, {}, {}
    tarefas: list = []                             # PG.4: (item, argumentos) das isoladas que vão aos processos
    for pav in edificio.pavimentos:
        alavancas = list(getattr(pav, "vigas_alavanca", []) or [])
        em_alavanca = {i for va in alavancas for i in (va.sapata_divisa, va.equilibrio)}
        for s in getattr(pav, "sapatas", []) or []:
            if s.id in em_alavanca:
                continue
            if s.tipo == "Corrida":
                corridas[s.id] = calcular_corrida(projeto, edificio, pav.id, s, por_sapata.get(s.id, []))
                continue
            item = SapataProcessada(s.id, s.nome, pav.id, por_sapata.get(s.id, []))
            if item.combinacoes:
                gc, gr = gamas(projeto, edificio, s)
                mc = modelo_contato(projeto, edificio, s)
                ft = escolhas_tqs(projeto, edificio, s)
                phi_p = bitola_do_arranque(pilares, s.pilares if isinstance(s.pilares, list) else [])
                if processos > 1:
                    tarefas.append((item, (edificio.id, pav.id, s.id, item.combinacoes, gc, gr, disponiveis, mc,
                                            phi_p, ft)))
                else:
                    item.resultado = sk.calcular_sapata(edificio, pav.id, s, item.combinacoes, gc, gr,
                                                        pelo_motor=True, bitolas=disponiveis, modelo_contato=mc,
                                                        phi_pilar_mm=phi_p, flexao_tqs=ft)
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
                                               por_sapata.get(va.equilibrio, []), gc, gr, sk.PHI_PADRAO,
                                               bitola_do_arranque(pilares, list(s1.pilares or [])))
                res = item.calculo["resultado"]
                elu = ma.falhas_elu(res)
                item.avisos = ma.falhas_servico(res)
                if elu:
                    item.recusa = "; ".join(elu)
                    raise ValueError(item.recusa)
                item.dados = ma.dados_calculados(item.calculo["dados"], res)
                try:
                    item.dados_s2 = ma.armadura_sapata2(res, item.calculo["dados_s2"])
                except ma.FalhaDaEnvoltoria as erro:          # a sapata do equilíbrio não fecha (ELU, solo)
                    item.recusa = f"sapata do equilíbrio: {erro}"
                    raise
            except (ValueError, KeyError, StopIteration, ZeroDivisionError) as erro:
                item.erro, item.dados, item.dados_s2 = str(erro), None, None
    if len(tarefas) > 1:
        _em_paralelo(projeto, tarefas, processos)
    else:
        for item, args in tarefas:
            item.resultado = _sapata_serial(edificio, args)
    from estructo.aplicacoes.calices_do_modelo import bases_dos_pilares
    return ProcessamentoSapatas(sapatas, list(avisos), alavancas_proc, corridas,
                                bases_dos_pilares(edificio, acoes.combinacoes, acoes.acoes))


def _sapata_serial(edificio, args):
    from estructo.fundacoes.sapatas import calculo as sk
    _eid, pav_id, sid, combs, gc, gr, bitolas, mc, phi_p, ft = args
    pav = next(p for p in edificio.pavimentos if p.id == pav_id)
    s = next(x for x in pav.sapatas if x.id == sid)
    return sk.calcular_sapata(edificio, pav_id, s, combs, gc, gr, pelo_motor=True, bitolas=bitolas, modelo_contato=mc,
                              phi_pilar_mm=phi_p, flexao_tqs=ft)


def _em_paralelo(projeto, tarefas, processos: int) -> None:
    """As isoladas em `processos` processos de trabalho (prioridade ociosa, D-980). Uma exceção de uma
    sapata sobe como no serial; o cancelamento encerra os processos sem esperar a fila (ES.6)."""
    from concurrent.futures import ProcessPoolExecutor
    from estructo import processos_trabalho as pt
    pt.limitar_fios_de_algebra()
    ex = ProcessPoolExecutor(min(processos, len(tarefas)), initializer=_iniciar_processo, initargs=(projeto,))
    completo = False
    try:
        futuros = [(item, ex.submit(_sapata_no_processo, *args)) for item, args in tarefas]
        for item, f in futuros:
            item.resultado = f.result()
        completo = True
    finally:
        if completo:
            ex.shutdown(wait=True)
        else:
            pt.encerrar_processos(ex)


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
    from estructo.modelo import sapatas as sm
    comp = sum(math.dist(a, b) for a, b in sm.trechos_da_corrida(sap)) if not sap.pilares else None
    ys = [y for _x, y in sap.contorno]
    comp = comp if comp is not None else max(ys) - min(ys)
    dim = f"{largura_da_corrida(sap) * 100:g} × {comp * 100:g} × {float(sap.altura) * 100:g}"
    if getattr(sap, "eixo_parede", None):
        dim += " (L)"
    parede = f"parede {float(sap.largura_parede) * 100:g} cm"
    if sap.pilares:
        parede = f"pilar-parede {s.pilar_nome}" if getattr(s, "pilar_nome", "") else "pilar-parede"
    r = s.resultado
    if r is None:
        return (s.nome, parede, dim, sap.carga_linear if sap.carga_linear is not None else s.carga_paredes, "", "", "", "", "", "", "", f"Erro: {s.erro}")
    from estructo.fundacoes.sapatas import calculo as sk
    phi = f"{float(sk.PHI_PADRAO):g}"
    fmt = lambda v: f"{v * 100:.1f}".replace(".0", "").replace(".", ",")      # noqa: E731
    falhas = " ".join(r.falhas)
    situacao = "OK" if s.ok else "Não atende: " + s.erro
    carga = float(sap.carga_linear) if sap.carga_linear is not None else (s.nk if sap.pilares else s.carga_paredes)
    return (s.nome, parede, dim, carga, f"{r.sigma:.0f} / {float(sap.tensao_admissivel):.0f}",
            f"ø{phi} c/{fmt(r.s_principal)}", f"{r.n_dist} ø{phi} c/{fmt(r.s_dist)}",
            _estado("pressão" not in falhas), _estado("flexão" not in falhas), _estado("cortante" not in falhas),
            "Não se aplica", situacao)


def linha(edificio, s) -> tuple:
    """Uma linha da tabela: Nk em kN (número; a tela converte), o resto em texto. Na corrida, q em kN/m."""
    pav = next(p for p in edificio.pavimentos if p.id == s.pavimento_id)
    sap = next(x for x in pav.sapatas if x.id == s.sapata_id)
    if isinstance(s, CorridaProcessada):
        return _linha_corrida(sap, s)
    nomes = {p.id: p.nome for p in pilares_da_fundacao(edificio)}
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


__all__ = ["COLUNAS", "AlavancaProcessada", "CorridaProcessada", "calcular_corrida", "cargas_por_metro", "ProcessamentoSapatas", "SapataProcessada", "combinacoes_das_sapatas", "gamas", "linha",
           "linhas", "processar"]
