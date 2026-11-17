"""P.6c8d1: cálculo do muro lançado no modelo (estabilidade, P.6c8a, e dimensionamento, P.6c8b) e os avisos MUR para a
Central de avisos e erros (P.13, `estructo.avisos`; contrato em `docs/interface/CENTRAL-AVISOS.md`). Sem Qt.

`calcular_muro(projeto, edificio, muro)` junta as duas partes num `ResultadoMuro`; `avisos_de_muros(projeto, edificio,
resultados)`, com {id do muro: ResultadoMuro}, dá uma linha por código e por muro, com a pior etapa na mensagem.
Gravidade pela regra do Eng. Rodrigo (13/11/2026): erro quando o resultado não serve como está; aviso quando serve
mas pede atenção ou falta dado.

Códigos (estáveis):
- MUR-01 erro: FS ao tombamento abaixo do mínimo dos critérios (NBR 11682).
- MUR-02 erro: FS ao deslizamento abaixo do mínimo dos critérios (NBR 11682).
- MUR-03 erro: excentricidade na base acima do limite (e/B máximo dos critérios; NBR 6122:2022), área comprimida abaixo
  de 2/3·B (regra conservadora do motor, D-32) ou resultante fora da base.
- MUR-04 erro: tensão máxima na base acima da σadm (NBR 6122:2022).
- MUR-05 aviso: verificação não feita (falta dado para ela).
- MUR-06 erro: verificação estrutural do fuste ou da base que não atende (NBR 6118); a mensagem cita a primeira, na
  ordem do motor, e conta as demais.
- MUR-07 aviso: posição do arranjo sem bitola do escritório que atenda, ou Ø fora da lista do escritório.
- MUR-08 aviso: cálculo não disponível (dado do muro faltando ou fora das regras).
- MUR-09 aviso: muro sem resultado de cálculo.
- MUR-10 aviso: calculado sem drenagem eficaz, desmarcada no muro (aterro saturado), contra o padrão do escritório (D-279).
- MUR-11 erro: estaca do muro sobre estacas com a solicitação acima da capacidade admissível (compressão, tração ou
  horizontal; NBR 6122:2022) ou eixos das duas linhas a menos de 2,5·Ø (P.6c10, motor do MuroCalc).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo import avisos as av
from estructo.fundacoes.muros import dimensionamento as dm
from estructo.fundacoes.muros import estabilidade as es

# verificações de estabilidade do motor (prefixo de `verificacao`) → (código, rótulo, casas, unidade, fonte)
ESTABILIDADE = (("FS tombamento", "MUR-01", "FS ao tombamento", 2, "", "FS mínimo dos critérios, NBR 11682"),
                ("FS deslizamento", "MUR-02", "FS ao deslizamento", 2, "", "FS mínimo dos critérios, NBR 11682"),
                ("Excentricidade", "MUR-03", "e/B", 3, "", "e/B máximo dos critérios, NBR 6122:2022"),
                ("Tensão na base", "MUR-04", "σmáx na base", 1, " kPa", "σadm, NBR 6122:2022"))


ISOLADO, GLOBAL = "cálculo isolado (motor do MuroCalc)", "modelo global (muro integrado ao pórtico)"


@dataclass(frozen=True)
class ResultadoMuro:
    estabilidade: es.ResultadoEstabilidade
    dimensionamento: dm.ResultadoDimensionamento
    origem: str = ISOLADO              # P.6c9b: de onde vêm os esforços e as reações do solo

    @property
    def erro(self) -> str | None:
        return self.estabilidade.erro or self.dimensionamento.erro

    @property
    def estado(self) -> str:
        return es.me.pior_estado((self.estabilidade.estado, self.dimensionamento.estado))


def calcular_muro(projeto, edificio, muro, drenagem_eficaz: bool | None = None) -> ResultadoMuro:
    """Estabilidade e dimensionamento com a mesma hipótese de drenagem (D-279); erro de dado no resultado.

    P.6c9b (D-270): o muro integrado (`Muro.integrado`) é calculado pelo modelo global e pelos modelos das etapas
    (`integrado`): o dimensionamento com os esforços deles e a estabilidade pelas reações do solo (S.7f). A drenagem
    é a do muro (o modelo global segue o campo); `drenagem_eficaz` diferente dela vira erro do cálculo, sem trocar o
    modelo em silêncio. Modelo que não se monta ou não resolve: erro do cálculo (MUR-08), sem cair no isolado."""
    # P.6c10: o muro sobre estacas é calculado isolado (binário das estacas e bloco do MuroCalc); o modelo global tem a
    # base em molas, sem as estacas, e as peças apoiadas no topo do integrado estão nele: integrado com estacas é recusado
    if getattr(muro, "integrado", False) and getattr(muro, "estacas", None) is not None:
        msg = (f"{muro.nome}: muro sobre estacas integrado ao pórtico ainda sem cálculo (o modelo global não tem as "
               "estacas); marque «Integrado ao pórtico» como Não para calcular isolado")
        return ResultadoMuro(es.ResultadoEstabilidade(erro=msg), dm.ResultadoDimensionamento(erro=msg), GLOBAL)
    if getattr(muro, "integrado", False):
        from estructo.fundacoes.muros import integrado as ig
        if drenagem_eficaz is not None and bool(drenagem_eficaz) != bool(muro.drenagem_eficaz):
            msg = (f"{muro.nome}: o muro integrado segue a drenagem do muro no modelo global; troque o campo do muro "
                   "para calcular com outra drenagem")
            return ResultadoMuro(es.ResultadoEstabilidade(erro=msg), dm.ResultadoDimensionamento(erro=msg), GLOBAL)
        try:
            modelos = ig.modelos_do_muro(projeto, edificio, muro)
            porcomb = ig.esforcos_globais_do_muro(projeto, edificio, muro, modelos)
            est = ig.estabilidade_integrada(projeto, edificio, muro, modelos)
        except ig.ErroIntegrado as erro:
            return ResultadoMuro(es.ResultadoEstabilidade(erro=str(erro)), dm.ResultadoDimensionamento(erro=str(erro)),
                                 GLOBAL)
        return ResultadoMuro(est, dm.dimensionar_muro(edificio, muro, projeto, esforcos_globais=porcomb), GLOBAL)
    # P.6c9c (D-381): as peças apoiadas no topo do muro não integrado (pórtico e lajes) entram no cálculo isolado
    topo = None
    if projeto is not None:
        from estructo.fundacoes.muros import cargas_topo as ctp
        try:
            topo = ctp.para_o_motor(ctp.cargas_no_topo(projeto, edificio, muro)) or None
        except ValueError as erro:
            msg = f"{muro.nome}: as cargas das peças apoiadas no topo não saem do modelo ({erro})"
            return ResultadoMuro(es.ResultadoEstabilidade(erro=msg), dm.ResultadoDimensionamento(erro=msg))
    return ResultadoMuro(es.verificar_muro(edificio, muro, projeto, drenagem_eficaz, topo),
                         dm.dimensionar_muro(edificio, muro, projeto, drenagem_eficaz, cargas_topo=topo))


def calcular_muros(projeto, edificio) -> dict:
    """{id do muro: ResultadoMuro} de todos os muros do edifício (o resultado da frente para `avisos.montar_central`)."""
    return {m.id: calcular_muro(projeto, edificio, m) for pav in edificio.pavimentos for m in getattr(pav, "muros", ())}


def _n(v: float, casas: int) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _mais(n: int, singular: str, plural: str) -> str:
    return "" if n <= 0 else f" (e mais {n} {singular if n == 1 else plural})"


def avisos_de_muro(nome: str, ident: str, pavimento_id, ponto, r: ResultadoMuro | None) -> list[av.Aviso]:
    def aviso(codigo, gravidade, texto):
        return av.Aviso(codigo, gravidade, f"{nome}: {texto}", ident, av.MUROS, pavimento_id, ponto)

    if r is None:
        return [aviso("MUR-09", av.AVISO, "muro sem resultado de cálculo.")]
    if r.erro is not None:
        return [aviso("MUR-08", av.AVISO, f"cálculo não disponível ({r.erro}).")]
    saida, nao_verificadas = [], []
    for prefixo, codigo, rotulo, casas, unidade, fonte in ESTABILIDADE:
        ruins = []
        for et in r.estabilidade.etapas:
            for c in et.checks:
                if not str(c["verificacao"]).startswith(prefixo):
                    continue
                if c["estado"] == es.NAO_ATENDE and c["valor"] is not None and c["limite"]:
                    ruins.append((et.etapa, c))
                elif c["estado"] == es.NAO_VERIFICADO:
                    nao_verificadas.append((et.etapa, c))
        if not ruins:
            continue
        minimo = codigo in ("MUR-01", "MUR-02")
        # FS: o pior é o menor valor/limite; e/B e σ: o maior valor (o limite é o mesmo em todas as etapas), com a
        # resultante fora da base (valor infinito no motor) como o pior de todos
        etapa, c = (min(ruins, key=lambda t: t[1]["valor"] / t[1]["limite"]) if minimo
                    else max(ruins, key=lambda t: t[1]["valor"]))
        mais = _mais(len(ruins) - 1, "etapa", "etapas")
        if math.isinf(c["valor"]):
            texto = f"resultante fora da base (muro instável) na etapa {etapa}{mais}"
        elif not minimo and c["valor"] <= c["limite"]:
            # e/B dentro do limite, mas área comprimida abaixo de 2/3·B (regra conservadora do motor, D-32)
            texto = (f"área comprimida abaixo de 2/3·B (e/B {_n(c['valor'], casas)} ≤ {_n(c['limite'], casas)}, "
                     f"mas a regra conservadora da D-32 exige 2/3·B comprimidos) na etapa {etapa}{mais}")
        else:
            sinal = "<" if minimo else ">"
            texto = (f"{rotulo} {_n(c['valor'], casas)}{unidade} {sinal} {_n(c['limite'], casas)}{unidade} na etapa "
                     f"{etapa}{mais}")
        saida.append(aviso(codigo, av.ERRO, f"{texto} ({fonte})."))
    ruins_est = [(et.etapa, c) for et in r.estabilidade.etapas for c in et.checks
                 if str(c["verificacao"]).startswith(("Estacas", "Distância entre")) and c["estado"] == es.NAO_ATENDE]
    nao_verificadas += [(et.etapa, c) for et in r.estabilidade.etapas for c in et.checks
                        if str(c["verificacao"]).startswith("Estacas") and c["estado"] == es.NAO_VERIFICADO]
    if ruins_est:
        etapa, c = ruins_est[0]
        saida.append(aviso("MUR-11", av.ERRO, f"{c['verificacao']} não atende na etapa {etapa}: {c['detalhe']}"
                                              f"{_mais(len(ruins_est) - 1, 'verificação', 'verificações')} "
                                              "(NBR 6122:2022)."))
    estruturais, sem_dado = [], []
    for et in r.dimensionamento.etapas:
        for c in et.checks:
            if c.get("informativo"):
                continue
            if c["estado"] == dm.NAO_ATENDE:
                estruturais.append((et.etapa, c))
            elif c["estado"] == dm.NAO_VERIFICADO:
                sem_dado.append((et.etapa, c))
    nao_verificadas += sem_dado
    if nao_verificadas:
        etapa, c = nao_verificadas[0]
        saida.append(aviso("MUR-05", av.AVISO, f"{c['verificacao']} não verificada na etapa {etapa}: {c['detalhe']}"
                                               f"{_mais(len(nao_verificadas) - 1, 'verificação', 'verificações')}."))
    if estruturais:
        etapa, c = estruturais[0]
        onde = f"{c['elemento']}, " if c.get("elemento") else ""
        verif = c["verificacao"][:1].lower() + c["verificacao"][1:] if onde else c["verificacao"]
        saida.append(aviso("MUR-06", av.ERRO, f"{onde}{verif} não atende na etapa {etapa}: {c['detalhe']}"
                                              f"{_mais(len(estruturais) - 1, 'verificação', 'verificações')} (NBR 6118)."))
    if r.dimensionamento.avisos:
        saida.append(aviso("MUR-07", av.AVISO, "; ".join(r.dimensionamento.avisos) + "."))
    if es.SEM_DRENAGEM in r.estabilidade.hipoteses:
        saida.append(aviso("MUR-10", av.AVISO, "calculado sem drenagem eficaz, desmarcada no muro (aterro saturado, "
                                               "com empuxo da água); o padrão do escritório é com drenagem (D-279): "
                                               "confira se o muro não leva dreno no tardoz."))
    return saida


def situacao_do_muro(muro, r: ResultadoMuro) -> tuple[str, str]:
    """P.6c5: (estado, texto) do cálculo para quem mostra o detalhe: o estado (`Atende`, `Não atende`…) e o primeiro
    erro MUR (ou aviso), com a contagem dos demais; "atende" sem pendência quando não há nenhum."""
    lista = avisos_de_muro(muro.nome, muro.id, None, None, r)
    erros = [a for a in lista if a.gravidade == av.ERRO] or [a for a in lista if a.codigo in ("MUR-05", "MUR-08")]
    if not erros:
        return r.estado if r.erro is None else es.NAO_VERIFICADO, "Estabilidade e armadura atendem em todas as etapas."
    resto = f" (e mais {len(erros) - 1}; ver Geotecnia › Calcular muro)" if len(erros) > 1 else \
        " (ver Geotecnia › Calcular muro)"
    texto = erros[0].mensagem.split(": ", 1)[-1].rstrip(".")
    return (r.estado if r.erro is None else es.NAO_VERIFICADO), f"{erros[0].codigo}: {texto}{resto}."


def ponto_do_muro(muro) -> tuple[float, float]:
    """O marcador da Central: o meio da linha de referência (a média dos vértices, como a das sapatas)."""
    pts = list(muro.pontos) or [(0.0, 0.0)]
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def avisos_de_muros(projeto, edificio, resultados) -> list[av.Aviso]:
    """Todos os muros do edifício; muro fora de `resultados` vira MUR-09. `projeto` fica na assinatura comum."""
    saida = []
    for pav in edificio.pavimentos:
        for m in getattr(pav, "muros", ()):
            saida += avisos_de_muro(f"{m.nome} ({pav.nome})", m.id, pav.id, ponto_do_muro(m),
                                    (resultados or {}).get(m.id))
    return saida
