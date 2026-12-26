"""P.6c9a: esforços do muro integrado (modelo global, S.7e) no formato do motor do MuroCalc. Sem Qt; kN, m.

O muro integrado entra no pórtico em cascas (S.7b) e os esforços por metro saem por casca, combinação e fileira
(`analitico.esforcos_muro`: fuste com a seção horizontal na altura y, do fundo da base; base com a seção vertical na
abscissa x, da ponta; M > 0 traciona a face do aterro no fuste e a face inferior na base). O dimensionamento do motor
(`motor.dimensionamento.dimensionar_trecho`) aceita os esforços de fora; aqui eles tomam o lugar dos do cálculo
isolado (console engastado na base sob o empuxo), com as mesmas chaves:

- combinações do motor pela finalidade das do modelo (`MOTOR`): ELU, RARA (característica), FREQUENTE e
  QUASE_PERMANENTE; cada uma é a envoltória das combinações da análise com essa finalidade;
- fuste: nas cotas das amostras do motor (`geometria`), M e V por interpolação linear entre os centros das fileiras
  (além do primeiro e do último centro, o valor dele: a seção do engaste, y = h, cai entre o plano médio da base, onde
  o fuste do modelo começa, e o centro da primeira fileira acima dela; o topo, meia fileira acima do último centro). A envoltória é a das faixas do
  muro (todas as cascas da fileira, em todos os trechos da ocorrência): o maior M, o menor M e o maior |V|. Ela
  inclui o efeito de borda da placa perto das pontas livres do muro (a cortante concentrada junto à borda livre da
  placa de Mindlin, a camada limite de Reissner, medida no S.7e: até uns 15 % acima do valor da faixa interna), a
  favor da segurança.
  As amostras: primeiro uma com o M máximo em cada cota (face do aterro; a primeira é a do engaste) e depois, onde o
  M mínimo é negativo, uma com ele (face livre, a do topo preso pela laje), com a FREQUENTE do mesmo lado;
- ponta e talão (D-380, hipótese conservadora): a envoltória do modelo global e do console isolado do motor, que
  separa o empuxo da sobrecarga do peso dela sobre o talão (D-34; no modelo é um caso só). Do modelo global:
  M máximo, M mínimo e V de maior módulo nas faces do fuste (x = a e x = a + t_base), interpolados só
  com as fileiras do mesmo lado da superfície média do fuste (onde a carga dele quebra o diagrama); a malha da base
  tem corte nas duas faces (`muro_casca.malha_do_muro`), então cada face fica entre dois centros do seu lado;
- V entre fileiras de sinais opostos: o de maior módulo das duas (sem interpolar para perto de zero);
- limite conhecido: com malha grossa, o M pequeno do talão sem aterro (só o peso, ponta curta) sai abaixo do real
  (interpolação de um M convexo); com o aterro, o caso que governa, o M do talão sai certo (revisão do P.6c9a);
- corte de barras do fuste: o M(y) e o V(y) do modelo global (`fuste['esforcos_em']`, lido pelo motor em
  `esforcos.esforcos_fuste_combinacao`), sem o diagrama de cargas do console.

d, geometria, avisos e hipóteses da base vêm do cálculo isolado do mesmo trecho (`esforcos_trecho`), que só depende
da seção, dos materiais e do arranjo; os esforços dele são trocados pelos do modelo.

Interpolação linear entre pontos de uma função contínua (o esforço da placa varia suavemente ao longo da altura e da
base): o erro é O(Δ²) da malha (S.7e: menos de 1 % com 0,125 m).
"""
from __future__ import annotations

import copy
import itertools
from dataclasses import dataclass, replace

from estructo.analitico import combinacoes as cm
from estructo.analitico import esforcos_muro as esm
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.muros.motor import esforcos as _ES

MOTOR = {cb.ELU: "ELU", cb.CARACTERISTICA: "RARA", cb.FREQUENTE: "FREQUENTE", cb.QUASE_PERMANENTE: "QUASE_PERMANENTE"}
TOL = 1e-9
HIPOTESE = ("Esforços do modelo global (muro integrado ao pórtico em cascas, S.7b e S.7e): envoltória das combinações "
            "de cada finalidade e das faixas do muro, interpolada nas seções do motor; o empuxo, a sobrecarga e as "
            "peças apoiadas no muro já estão no modelo")


class ErroIntegrado(ValueError):
    """Esforços do modelo que não servem ao dimensionamento do muro."""


@dataclass(frozen=True)
class Fileira:
    """Envoltória numa fileira (fuste: centro em y; base: centro em x), por metro de muro."""
    centro: float
    m_max: float
    m_min: float
    v: float                             # o de maior módulo, com sinal


def _confere_superposicao(resultados, c) -> None:
    """As recusas de `combinacoes.combinar` (mesmo snapshot; mesmo conjunto de rigidez, salvo o Modelo IV, também no
    serviço, D-374), sem somar o modelo inteiro."""
    usados = [resultados[n] for n, _f in c.parcelas]
    if len({r.hash_snapshot for r in usados}) > 1:
        raise ValueError(f"{c.nome}: casos de snapshots diferentes não se superpõem")
    conjuntos = {r.conjunto for r in usados}
    if len(conjuntos) > 1 and conjuntos != cm.MODELO_IV:
        raise ValueError(f"{c.nome}: casos em conjuntos de rigidez diferentes ({', '.join(sorted(conjuntos))}) não "
                         "se superpõem (PLANEJAMENTO 6.4)")


def esforcos_combinados(snap, resultados, combinacoes, muro, ocorrencia: int | None = None) -> dict[str, list]:
    """{nome do motor: [lista de `EsforcoMuro` por combinação]} das combinações da análise (`combinacoes`), pela
    finalidade de cada uma; as recusas de superposição são as de `combinacoes.combinar`. Os esforços do muro saem uma
    vez por caso e as combinações superpõem só as listas do muro (a passagem das cascas para a direção do
    dimensionamento, `esforcos_muro._na_direcao`, é linear nos esforços: a soma das listas é a lista da soma)."""
    por_caso: dict[str, list] = {}
    saida: dict[str, list] = {}
    for c in combinacoes:
        nome = MOTOR.get(c.finalidade)
        if nome is None:
            continue
        _confere_superposicao(resultados, c)
        for caso, _f in c.parcelas:
            if caso not in por_caso:
                por_caso[caso] = esm.esforcos_do_muro(snap, resultados[caso].cascas, muro, ocorrencia)
        listas = [por_caso[caso] for caso, _f in c.parcelas]
        base = listas[0]
        if any(len(x) != len(base) or any(a.casca_id != b.casca_id for a, b in zip(x, base)) for x in listas):
            raise ValueError(f"{c.nome}: casos com cascas do muro diferentes")
        comb = []
        for k, e in enumerate(base):
            n = sum(f * x[k].n for (_c, f), x in zip(c.parcelas, listas))
            m = sum(f * x[k].m for (_c, f), x in zip(c.parcelas, listas))
            v = sum(f * x[k].v for (_c, f), x in zip(c.parcelas, listas))
            comb.append(esm.EsforcoMuro(e.casca_id, e.ocorrencia, e.parte, e.trecho, e.s, e.intervalo, n, m, v))
        saida.setdefault(nome, []).append(comb)
    return saida


def juntar(*porcomb: dict[str, list]) -> dict[str, list]:
    """Junta os esforços de modelos diferentes (o global e os das etapas construtivas, S.7g) para a envoltória."""
    saida: dict[str, list] = {}
    for d in porcomb:
        for nome, listas in d.items():
            saida.setdefault(nome, []).extend(listas)
    return saida


def fileiras(listas, parte: str, ocorrencia: int | None = None) -> list[Fileira]:
    """Envoltória por fileira da `parte` ("fuste" ou "base") sobre as listas (combinações) e as faixas (cascas)."""
    grupos: dict[float, list] = {}
    for lista in listas:
        for e in lista:
            if e.parte != parte or (ocorrencia is not None and e.ocorrencia != ocorrencia):
                continue
            grupos.setdefault(round(sum(e.intervalo) / 2.0, 9), []).append(e)
    return [Fileira(c, max(e.m for e in es), min(e.m for e in es), max((e.v for e in es), key=abs))
            for c, es in sorted(grupos.items())]


def interpolar(xs, ys, x: float) -> float:
    """Linear entre os pontos (xs crescentes); fora deles, o valor do ponto da ponta (a reta extrapolada troca o
    sinal do esforço quase nulo do topo livre e inventaria uma face tracionada)."""
    if len(xs) == 1 or x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = 0
    while i < len(xs) - 2 and x > xs[i + 1]:
        i += 1
    x0, x1, y0, y1 = xs[i], xs[i + 1], ys[i], ys[i + 1]
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def _cortante(fs: list[Fileira], x: float) -> float:
    """V em x: linear entre as fileiras vizinhas com o mesmo sinal; com sinais opostos (o V de cada fileira é o de
    maior módulo, com sinal), o de maior módulo das duas, para a interpolação não zerar a cortante."""
    xs = [f.centro for f in fs]
    if len(fs) > 1 and xs[0] < x < xs[-1]:
        i = max(k for k in range(len(xs) - 1) if xs[k] <= x)
        v0, v1 = fs[i].v, fs[i + 1].v
        if v0 * v1 < 0.0:
            return max(v0, v1, key=abs)
    return interpolar(xs, [f.v for f in fs], x)


def _no_ponto(fs: list[Fileira], x: float) -> tuple[float, float, float]:
    xs = [f.centro for f in fs]
    return interpolar(xs, [f.m_max for f in fs], x), interpolar(xs, [f.m_min for f in fs], x), _cortante(fs, x)


def _base(fs: list[Fileira] | None, x: float | None):
    if not fs or x is None:
        return None
    m_max, m_min, v = _no_ponto(fs, x)
    return dict(M_max=m_max, caso_M_max=0, M_min=m_min, caso_M_min=0, V=v, caso_V=0)


def _envolver(a: dict | None, b: dict | None) -> dict | None:
    """Envoltória de dois esforços de console (M_max, M_min, V de maior módulo)."""
    if a is None or b is None:
        return a or b
    return dict(M_max=max(a["M_max"], b["M_max"]), caso_M_max=0, M_min=min(a["M_min"], b["M_min"]), caso_M_min=0,
                V=max(a["V"], b["V"], key=abs), caso_V=0)


def esforcos_do_trecho(segment, porcomb: dict[str, list], ocorrencia: int | None = None, n: int = 21,
                       com_isolado: bool = True) -> dict:
    """Esforços do motor (`esforcos_trecho`) com os do modelo global no lugar dos do console isolado (ver o
    cabeçalho). `porcomb`: {nome do motor: listas}, de `esforcos_combinados` (ou de `juntar`). `com_isolado` False:
    a ponta e o talão só do modelo global (sem a envoltória da D-380)."""
    faltam = [k for k in ("ELU", "FREQUENTE") if not porcomb.get(k)]
    if faltam:
        raise ErroIntegrado(f"muro integrado sem as combinações {', '.join(faltam)} do modelo global")
    es = copy.deepcopy(_ES.esforcos_trecho(segment, n))
    if not es["base"].get("direta", True):
        raise ErroIntegrado("muro integrado sobre estacas: os esforços do bloco não vêm do modelo global")
    sec = segment["section"]
    a, tb, B = sec["a"], sec["t_base"], sec["B"]
    fu = es["fuste"]
    geo = list(fu["geometria"])
    fuste = {k: fileiras(listas, "fuste", ocorrencia) for k, listas in porcomb.items()}
    base = {k: fileiras(listas, "base", ocorrencia) for k, listas in porcomb.items()}
    if not fuste["ELU"]:
        raise ErroIntegrado("o modelo global não tem cascas do fuste deste muro")
    # só as combinações que a análise deu (o motor lê ELU e FREQUENTE); os fatores do console não se aplicam
    fu["combinacoes"] = {nome: dict(fatores={}, amostras=[]) for nome in fuste}
    elu = fuste["ELU"]
    amostras = {nome: [] for nome in fuste}
    geometria = []
    lados = [("max", g) for g in geo]
    for g in geo:
        mx, mn, _v = _no_ponto(elu, g["y"])
        if mn < -TOL and mn < mx - TOL:
            lados.append(("min", g))
    for lado, g in lados:
        geometria.append(dict(g))
        for nome, fs in fuste.items():
            mx, mn, v = _no_ponto(fs, g["y"])
            amostras[nome].append(dict(y=g["y"], V=v, M=mx if lado == "max" else mn))
    for nome in fuste:
        fu["combinacoes"][nome]["amostras"] = amostras[nome]
        fu["combinacoes"][nome]["M_base"] = amostras[nome][0]["M"]
        fu["combinacoes"][nome]["V_base"] = amostras[nome][0]["V"]
    fu["geometria"] = geometria
    fu["cargas"], fu["cargas_travado"], fu["travamento"] = None, None, None

    def esforcos_em(y, nome):
        mx, mn, v = _no_ponto(fuste[nome], y)
        return [(v, mx), (v, mn)]
    fu["esforcos_em"] = esforcos_em
    fu["hipoteses"] = [HIPOTESE] + [h for h in fu["hipoteses"] if h.startswith("M > 0")]
    x_ponta = a if a > TOL else None
    x_talao = a + tb if B - a - tb > TOL else None
    # separa as fileiras da ponta e do talão: no fuste trapezoidal a superfície média do modelo fica em
    # a + (tb + tt)/4 (`muro_casca.x_media`), entre a e a + tb/2 (tt ≤ tb), e nenhuma fileira cai entre as duas
    x_m = a + tb / 2.0
    combs = {}
    isolado = es["base"]["combinacoes"]
    for nome in fuste:
        fb = base.get(nome) or []
        combs[nome] = dict(casos=[], ponta=_base([f for f in fb if f.centro < x_m], x_ponta),
                           talao=_base([f for f in fb if f.centro > x_m], x_talao))
        # D-380 (hipótese conservadora): a ponta e o talão também com o console isolado do motor (cada grupo de ações
        # com o seu γ, o empuxo da sobrecarga separado do peso dela, D-34), e a envoltória dos dois
        for lado in ("ponta", "talao") if com_isolado else ():
            combs[nome][lado] = _envolver(combs[nome][lado], (isolado.get(nome) or {}).get(lado))
    if not base["ELU"]:
        raise ErroIntegrado("o modelo global não tem cascas da base deste muro (base engastada): ponta e talão "
                            "não se dimensionam pelo modelo")
    es["base"]["combinacoes"] = combs
    es["base"]["hipoteses"] = [h for h in es["base"]["hipoteses"] if "M > 0" in h] + [
        "Ponta e talão: envoltória do M e do V do modelo global nas faces do fuste (base sobre molas de Winkler, "
        "S.7b2) e do console isolado do motor (γ por grupo de ações; hipótese conservadora D-380, enquanto a "
        "sobrecarga no aterro for um caso só no modelo)"]
    es["hipoteses"] = fu["hipoteses"] + es["base"]["hipoteses"]
    # os avisos da base do console isolado (base parcialmente comprimida…) seguem quando ele entra na envoltória (D-380)
    es["avisos"] = [f"Console isolado (D-380): {a_}" for a_ in es["avisos"]] if com_isolado else []
    es["origem"] = "modelo global"
    return es


def combinacoes_por_grupo(casos, coef, psi_variavel) -> list:
    """P.6c9b (D-34 do MuroCalc): combinações de ELU com o γ de cada caso permanente escolhido à parte, favorável
    (γg,fav) ou desfavorável (γg), e as variáveis fora, ou uma principal com γq e as demais com γq·ψ0 ou fora (NBR
    8681:2003, 5.1.3 e 5.1.3.1; NBR 6118:2023, 11.7.1, tabela 11.1 e 11.8.2). Os casos de desaprumo ficam só nas
    combinações do gerador (o muro não depende deles). O caso do usuário entra com o tipo e o ψ0 dele (D-469). O gerador (`combinacoes.combinacoes`) dá o mesmo
    γ a todas as permanentes juntas; na base do muro o peso do aterro sobre o talão e o empuxo agem em sentidos
    contrários, e o motor isolado envolve cada grupo à parte (D-34: "permanentes agrupadas" no γ, mas favorável ou
    desfavorável por grupo). Estas somam-se às do gerador na envoltória; os casos sem tipo ficam de fora (o gerador
    já os recusa). `casos`: ids ou os `CasoAnalise` do snapshot; TR.2 (D-2742): com estes, a retração entra também à
    parte, com o γ desfavorável ou o favorável, e um caso de temperatura por vez, principal (γ) ou não (γ·ψ0), ou nenhum."""
    from estructo.analitico.temperatura import TIPO_RETRACAO, TIPO_TEMPERATURA
    indiretas = [c for c in casos if getattr(c, "tipo", "") in (TIPO_RETRACAO, TIPO_TEMPERATURA)]
    proprios = {c.id: c for c in casos if not isinstance(c, str) and getattr(c, "tipo", "")}
    casos = [c if isinstance(c, str) else c.id for c in casos]
    tipos = {**cm.TIPO_DO_CASO, **{k: c.tipo for k, c in proprios.items()}}
    perm = [c for c in casos if tipos.get(c) == cb.PERMANENTE]
    var = [c for c in casos if tipos.get(c) == cb.VARIAVEL]
    psi0 = {c: (getattr(proprios.get(c), "psi", None) or psi_variavel)[0] for c in var}
    opcoes_var = [()]
    for q1 in var:
        outras = [c for c in var if c != q1]
        for ligadas in itertools.product((False, True), repeat=len(outras)):
            opcoes_var.append(((q1, coef.gama_q),) + tuple((c, coef.gama_q * psi0[c])
                                                          for c, sim in zip(outras, ligadas) if sim))
    saida = []
    for gs in itertools.product((coef.gama_g, coef.gama_g_favoravel), repeat=len(perm)):
        for v in opcoes_var:
            parcelas = tuple(zip(perm, gs)) + v
            saida.append(cm.CombinacaoAnalise(f"ELU-G{len(saida) + 1}", cb.ELU, parcelas,
                                              "γ por caso permanente (D-34 do MuroCalc, P.6c9b)"))
    retracao = [()]
    termicas = [()]
    for c in indiretas:
        if c.tipo == TIPO_RETRACAO:
            retracao = [((c.id, g),) if g else () for g in (coef.gama_retracao_favoravel, coef.gama_retracao)]
        else:
            psi0_t = (c.psi or cm.PSI_TEMPERATURA)[0]
            termicas += [((c.id, coef.gama_temperatura),), ((c.id, coef.gama_temperatura * psi0_t),)]
    if not indiretas:
        return saida
    pares = [(b, r + t) for b in saida for r in retracao for t in termicas
             # as duas variáveis principais ao mesmo tempo não: com γ cheio na temperatura, a outra fica com ψ0 ou fora
             if not (t and _temperatura_principal(t, coef) and _variavel_principal(b, var, coef))]
    pares += [(_sem_principal(b, psi0, coef), r + t) for b in saida for r in retracao for t in termicas
              if t and _temperatura_principal(t, coef) and _variavel_principal(b, var, coef)]
    vistas, todas = set(), []
    for b, extra in pares:
        parcelas = b.parcelas + extra
        chave = tuple(sorted(parcelas))
        if chave not in vistas:
            vistas.add(chave)
            todas.append(cm.CombinacaoAnalise(f"ELU-G{len(todas) + 1}", cb.ELU, parcelas, b.regra))
    return todas


def _temperatura_principal(t, coef) -> bool:
    return abs(t[0][1] - coef.gama_temperatura) < 1e-9


def _variavel_principal(b, variaveis, coef) -> bool:
    return any(c in variaveis and abs(f - coef.gama_q) < 1e-9 for c, f in b.parcelas)


def _sem_principal(b, psi0: dict[str, float], coef):
    """A mesma combinação com a variável principal rebaixada a γq·ψ0 (a principal é a temperatura)."""
    principal = next(c for c, f in b.parcelas if c in psi0 and abs(f - coef.gama_q) < 1e-9)
    return replace(b, parcelas=tuple((c, f * psi0[c] if c == principal else f) for c, f in b.parcelas))


@dataclass(frozen=True)
class ModeloDoMuro:
    """Um modelo resolvido em que o muro integrado entra: o pórtico global (a obra pronta) ou o de uma etapa anterior
    (S.7g), com as combinações dos casos dele."""
    nome: str
    snap: object
    resultados: dict
    combinacoes: tuple
    etapa: object                       # `modelo.muros.EtapaMuro` resolvida
    travadas: frozenset                 # ocorrências com o topo travado pela laje neste modelo


def modelos_do_muro(projeto, edificio, muro) -> list[ModeloDoMuro]:
    """P.6c9b: o pórtico global (obra pronta) e os modelos das etapas anteriores do muro (S.7g, `etapas_muro`),
    resolvidos uma vez, cada um com as combinações do gerador (`combinacoes`, γ e ψ dos critérios) e as de γ por caso
    permanente (`combinacoes_por_grupo`, D-34). Caso sem tipo de ação (o vento antes do G06), modelo com erro ou
    mecanismo: ErroIntegrado. As etapas transitórias usam as combinações normais (γ maiores que os da combinação
    especial: a favor da segurança)."""
    from estructo.analitico import cargas, etapas_muro, portico
    from estructo.modelo import muros as mu
    if not getattr(muro, "integrado", False):
        raise ErroIntegrado(f"{muro.nome}: o muro não está integrado ao modelo global")
    efetivas = mu.etapas_efetivas(edificio, muro)
    try:
        snap = cargas.carregar_portico(projeto, edificio, portico.gerar(projeto, edificio))
    except ValueError as erro:
        raise ErroIntegrado(f"{muro.nome}: o modelo global não se monta ({erro})") from erro
    if snap.erros:
        raise ErroIntegrado(f"{muro.nome}: o modelo global tem erros ({snap.erros[0]})")
    travadas_global = etapas_muro.topos_travados(snap, muro.id)
    brutos = [("Obra pronta (modelo global)", snap, efetivas[-1], frozenset(travadas_global))]
    for k in etapas_muro.etapas_anteriores(muro):
        me_ = etapas_muro.modelo_da_etapa(projeto, edificio, muro, k, travadas_global)
        brutos.append((f"{me_.nome} (modelo da etapa)", me_.snap, efetivas[k], frozenset(me_.travadas)))
    coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    exc = cm.excepcionais_do_projeto(projeto, edificio)                 # D-471
    pares = cm.pares_do_projeto(projeto, edificio)                      # D-376
    saida = []
    for nome, sn, etapa, travadas in brutos:
        try:
            combs, _avisos = cm.combinacoes(sn.casos, coef, psi, excepcional=exc, pares_que_somam=pares)       # D-469: tipo e ψ do caso do usuário
            combs += combinacoes_por_grupo(sn.casos, coef, psi)
            res = cm.resolver_casos(sn)
        except Exception as erro:                       # Bloqueado, Mecanismo, caso sem tipo: vira mensagem do cálculo
            raise ErroIntegrado(f"{muro.nome}: o modelo global não resolve ({erro})") from erro
        saida.append(ModeloDoMuro(nome, sn, res, tuple(combs), etapa, travadas))
    return saida


def esforcos_globais_do_muro(projeto, edificio, muro, modelos: list[ModeloDoMuro] | None = None) -> dict[str, list]:
    """P.6c9b: {nome do motor: listas} do muro integrado, de todos os modelos (`modelos_do_muro`) juntos para a
    envoltória. A sobrecarga no aterro é um caso só no modelo (o empuxo dela e o peso dela sobre o talão juntos), onde
    o motor isolado separa os dois grupos: hipótese D-380."""
    modelos = modelos if modelos is not None else modelos_do_muro(projeto, edificio, muro)
    try:
        return juntar(*(esforcos_combinados(md_.snap, md_.resultados, md_.combinacoes, muro) for md_ in modelos))
    except ErroIntegrado:
        raise
    except ValueError as erro:
        raise ErroIntegrado(f"{muro.nome}: {erro}") from erro


ESTABILIDADE_INTEGRADO = ("estabilidade do muro integrado pelas reações do solo do modelo (S.7f), por trecho, nas "
                          "combinações características de cada modelo (o global e os das etapas), a pior de cada "
                          "verificação; tombamento: com o topo travado pela laje não se aplica, sem ele vale o do "
                          "cálculo isolado em balanço (D-362); sem travamento, o deslizamento, o e/B e a σmáx são o pior "
                          "do modelo e do cálculo isolado da mesma etapa (D-380, hipótese conservadora: o modelo tem a "
                          "sobrecarga no aterro num caso só e não a tira do lado favorável, como o isolado, D-34); com o topo "
                          "travado fica só o modelo, ainda sem o caso do empuxo de q sem o peso de q (D-380 aberta)")


def _pior(checks: list[dict]) -> dict:
    """O pior de uma verificação entre combinações: FS pelo menor valor/limite; e/B e σ pelo maior valor."""
    com_valor = [c for c in checks if c.get("valor") is not None and c.get("limite")]
    if not com_valor:
        return checks[0]
    if str(checks[0]["verificacao"]).startswith("FS"):
        return min(com_valor, key=lambda c: c["valor"] / c["limite"])
    return max(com_valor, key=lambda c: c["valor"])


def estabilidade_integrada(projeto, edificio, muro, modelos: list[ModeloDoMuro]):
    """P.6c9b: `fundacoes.muros.estabilidade.ResultadoEstabilidade` do muro integrado: por modelo, ocorrência e trecho,
    o pior de cada verificação do S.7f (`analitico.estabilidade_muro.verificar`) nas combinações características; sem
    travamento, o tombamento é o do cálculo isolado da mesma etapa (D-362) e as demais, o pior das duas (D-380)."""
    from estructo.analitico import estabilidade_muro as em
    from estructo.fundacoes.muros import estabilidade as es
    try:
        isolado = es.verificar_muro(edificio, muro, projeto)
        if isolado.erro is not None:          # sem ele a envoltória (D-362, D-380) não fecha: não verificar pela metade
            return es.ResultadoEstabilidade(erro=f"cálculo isolado da envoltória: {isolado.erro}")
        do_isolado = {e.etapa: {c["verificacao"]: c for c in e.checks} for e in isolado.etapas}
        etapas = []
        for md_ in modelos:
            grupos: dict[tuple, list] = {}
            for c in md_.combinacoes:
                if c.finalidade != cb.CARACTERISTICA:
                    continue
                _confere_superposicao(md_.resultados, c)
                desl = cm.combinar(md_.resultados, c).deslocamentos
                for t in em.verificar(projeto, edificio, md_.snap, muro, c, desl, md_.etapa, md_.travadas):
                    grupos.setdefault((t.ocorrencia, t.trecho), []).append(t)
            varias = len({oc for oc, _k in grupos}) > 1
            for (oc, k), ts in sorted(grupos.items()):
                checks = []
                for i in range(len(ts[0].checks)):
                    checks.append(_pior([t.checks[i] for t in ts]))
                iso = do_isolado.get(md_.etapa.nome) if oc not in md_.travadas else None
                for i, ck in enumerate(checks if iso else ()):
                    ci = iso.get(ck["verificacao"])
                    if ci is None:
                        continue
                    if str(ck["verificacao"]).startswith("FS tombamento"):        # D-362: só o isolado em balanço
                        checks[i] = dict(ci, detalhe=f"{ci.get('detalhe', '')} (cálculo isolado em balanço, D-362)")
                    elif _pior([ck, ci]) is ci and ci is not ck:                  # D-380: o pior dos dois
                        checks[i] = dict(ci, detalhe=f"{ci.get('detalhe', '')} (cálculo isolado da etapa, pior que o "
                                                     "modelo; D-380)")
                rotulo = f"{md_.nome}, trecho {k + 1}" + (f", ocorrência {oc}" if varias else "")
                estado = es.me.pior_estado(c_["estado"] for c_ in checks)
                etapas.append(es.EtapaVerificada(rotulo, tuple(checks), estado))
    except ErroIntegrado:
        raise
    except ValueError as erro:
        return es.ResultadoEstabilidade(erro=str(erro))
    hip = es.hipoteses_do_integrado(muro) + (ESTABILIDADE_INTEGRADO,)
    return es.ResultadoEstabilidade(tuple(etapas), hipoteses=hip)


__all__ = ["MOTOR", "HIPOTESE", "ErroIntegrado", "Fileira", "esforcos_combinados", "juntar", "fileiras",
           "interpolar", "esforcos_do_trecho", "combinacoes_por_grupo", "esforcos_globais_do_muro",
           "ModeloDoMuro", "modelos_do_muro", "estabilidade_integrada", "ESTABILIDADE_INTEGRADO"]
