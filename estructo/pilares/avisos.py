"""Avisos PIL- dos pilares para a Central de avisos e erros (P.13; contrato em docs/interface/CENTRAL-AVISOS.md).

Sem Qt. Regra do Eng. Rodrigo (13/11/2026 14h22): só a consistência do modelo é erro grave (pilar sem apoio já é o C-05).
O que sai do dimensionamento é erro (o resultado não serve como está) ou aviso (serve, mas pede atenção):

Erro
- PIL-01: seção abaixo do mínimo da 13.2.3 (menor dimensão < 14 cm ou área < 360 cm²);
- PIL-02: esbeltez acima do limite (λ > 200 com Nd ≥ 0,10·fcd·Ac, 15.8.1);
- PIL-03: nenhum arranjo de armadura longitudinal passa (17.3.5.3, 18.4.2 e Seção 17); é aqui que cai a taxa acima
  da máxima (As,máx da 17.3.5.3.2, com a sobreposição das emendas), porque o arranjo que passa já a respeita;
- PIL-04: o arranjo saiu, mas o lance não atende (biela da cortante, 17.4.2.2; estribo do lance; pendências de torção);
- PIL-09: outro motivo do dimensionamento (a mensagem da exceção vai junto).
Aviso
- PIL-06: menor dimensão entre 14 e 19 cm, com os esforços majorados por γn (13.2.3, Tabela 13.1).

`resultados`: {(id do pilar, lance): calculadora.ResultadoPilar ou a exceção do dimensionamento}, com o lance como no
`EsforcoPilar` (id da planta, ou "planta#n" na ocorrência n do pavimento tipo; `dimensionamento.dimensionar_pilares`).
Chave sem pilar ou sem lance no modelo é ignorada (resultado velho de pilar apagado).
"""
from __future__ import annotations

from estructo import avisos as av


def _num(v: float, casas: int) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _cm(v_m: float) -> str:
    t = _num(v_m * 100.0, 1)
    return t[:-2] if t.endswith(",0") else t


def _codigo_da_excecao(exc: BaseException) -> str:
    from estructo.pilares.arranjos import SemArranjo
    from estructo.pilares.dimensoes import DimensaoInsuficiente
    from estructo.pilares.secoes_lance import EsbeltezExcessiva
    if isinstance(exc, DimensaoInsuficiente):
        return "PIL-01"
    if isinstance(exc, EsbeltezExcessiva):
        return "PIL-02"
    if isinstance(exc, SemArranjo):
        return "PIL-03"
    return "PIL-09"


_TEXTO_EXCECAO = {
    "PIL-01": "seção abaixo do mínimo ({m}). Aumente a seção.",
    "PIL-02": "esbeltez acima do limite ({m}). Aumente a seção ou reduza o comprimento de flambagem.",
    "PIL-03": "nenhum arranjo de armadura longitudinal atende ({m}). Aumente a seção, o fck ou a lista de bitolas.",
    "PIL-09": "lance não dimensionado ({m}).",
}


def _motivos(r) -> list[str]:
    out = []
    if not r.cortante_x.ok_biela:
        out.append("biela da cortante em x (17.4.2.2)")
    if not r.cortante_y.ok_biela:
        out.append("biela da cortante em y (17.4.2.2)")
    if r.transversal is not None and not r.transversal.ok:
        out.append("estribo do lance sem bitola que atenda (18.4.3, 17.4 e 17.5)")
    out.extend(r.pendencias)
    return out


def avisos_de_pilares(projeto, edificio, resultados=None) -> list:
    """Lista da Central para os pilares (origem `av.PILARES`), um conjunto de linhas por lance dimensionado."""
    if not resultados:
        return []
    pilares = {p.id: p for p in edificio.pilares}
    pavs = {pav.id: pav for pav in edificio.pavimentos}
    saida: list = []
    for (pid, lance_id), r in resultados.items():
        pav_id, _, ocorrencia = lance_id.partition("#")          # pavimento tipo: "planta#n" (U.10b2i)
        p = pilares.get(pid)
        if p is None or pav_id not in {ln.pavimento_id for ln in p.lances}:
            continue
        pav = pavs.get(pav_id)
        onde = f"{p.nome} ({pav.nome if pav is not None else pav_id}{' #' + ocorrencia if ocorrencia else ''}): "

        def linha(codigo, gravidade, texto):
            saida.append(av.Aviso(codigo, gravidade, onde + texto, p.id, av.PILARES, pav_id, (p.x, p.y)))

        if isinstance(r, BaseException):
            codigo = _codigo_da_excecao(r)
            linha(codigo, av.ERRO, _TEXTO_EXCECAO[codigo].format(m=str(r)))
            continue
        if not r.ok:
            linha("PIL-04", av.ERRO, "o lance não atende: " + "; ".join(_motivos(r) or ["verificação do arranjo"])
                  + ".")
        dim = r.dimensoes
        if dim is not None and dim.gama_n > 1.0 + 1e-9:
            linha("PIL-06", av.AVISO, f"menor dimensão {_cm(dim.b_min)} cm < 19 cm; esforços majorados por "
                  f"γn = {_num(dim.gama_n, 2)} (13.2.3).")
    return saida
