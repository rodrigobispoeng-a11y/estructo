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
- ponta e talão: M máximo, M mínimo e V de maior módulo nas faces do fuste (x = a e x = a + t_base), interpolados só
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
from dataclasses import dataclass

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


def esforcos_combinados(snap, resultados, combinacoes, muro, ocorrencia: int | None = None) -> dict[str, list]:
    """{nome do motor: [lista de `EsforcoMuro` por combinação]} das combinações da análise (`combinacoes`), pela
    finalidade de cada uma; as recusas de superposição são as de `combinacoes.combinar`."""
    saida: dict[str, list] = {}
    for c in combinacoes:
        nome = MOTOR.get(c.finalidade)
        if nome is None:
            continue
        rc = cm.combinar(resultados, c)
        saida.setdefault(nome, []).append(esm.esforcos_do_muro(snap, rc.cascas, muro, ocorrencia))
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


def esforcos_do_trecho(segment, porcomb: dict[str, list], ocorrencia: int | None = None, n: int = 21) -> dict:
    """Esforços do motor (`esforcos_trecho`) com os do modelo global no lugar dos do console isolado (ver o
    cabeçalho). `porcomb`: {nome do motor: listas}, de `esforcos_combinados` (ou de `juntar`)."""
    faltam = [k for k in ("ELU", "FREQUENTE") if not porcomb.get(k)]
    if faltam:
        raise ErroIntegrado(f"muro integrado sem as combinações {', '.join(faltam)} do modelo global")
    es = copy.deepcopy(_ES.esforcos_trecho(segment, n))
    if not es["base"].get("direta", True):
        raise ErroIntegrado("muro integrado sobre estacas: os esforços do bloco não vêm do modelo global")
    sec = segment["section"]
    hb, a, tb, B = sec["base_height"], sec["a"], sec["t_base"], sec["B"]
    fu = es["fuste"]
    geo = list(fu["geometria"])
    fuste = {k: fileiras(listas, "fuste", ocorrencia) for k, listas in porcomb.items()}
    base = {k: fileiras(listas, "base", ocorrencia) for k, listas in porcomb.items()}
    if not fuste["ELU"]:
        raise ErroIntegrado("o modelo global não tem cascas do fuste deste muro")
    # só as combinações que a análise deu (o motor lê ELU e FREQUENTE); os fatores do console não se aplicam
    fu["combinacoes"] = {nome: dict(fatores={}, amostras=[]) for nome in fuste}
    elu, frq = fuste["ELU"], fuste["FREQUENTE"]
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
    for nome in fuste:
        fb = base.get(nome) or []
        combs[nome] = dict(casos=[], ponta=_base([f for f in fb if f.centro < x_m], x_ponta),
                           talao=_base([f for f in fb if f.centro > x_m], x_talao))
    if not base["ELU"]:
        raise ErroIntegrado("o modelo global não tem cascas da base deste muro (base engastada): ponta e talão "
                            "não se dimensionam pelo modelo")
    es["base"]["combinacoes"] = combs
    es["base"]["hipoteses"] = [h for h in es["base"]["hipoteses"] if "M > 0" in h] + [
        "Ponta e talão: M e V do modelo global nas faces do fuste (base sobre molas de Winkler, S.7b2)"]
    es["hipoteses"] = fu["hipoteses"] + es["base"]["hipoteses"]
    es["avisos"] = []
    es["origem"] = "modelo global"
    return es


__all__ = ["MOTOR", "HIPOTESE", "ErroIntegrado", "Fileira", "esforcos_combinados", "juntar", "fileiras",
           "interpolar", "esforcos_do_trecho"]
