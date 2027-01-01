"""PRE.17: a lista das peças pré-moldadas em planilha do Excel, para a fábrica, o transporte e a montagem. Sem Qt.

Três folhas: o resumo por etapa, pavimento e tipo; as peças, cada uma com o nome na obra, o piso e a etapa em que é montada; e as fôrmas. Os
painéis e as vigotas não têm letra: saem por posição, laje e piso, com a quantidade.
"""
from __future__ import annotations

from pathlib import Path

from estructo import relatorio_pecas as rp
from estructo.aplicacoes import montagem_pecas_desenho as mpd
from estructo.aplicacoes import planilha as pl
from estructo.aplicacoes.planilha import DUAS, INTEIRO, Coluna, Folha
from estructo.lajes import paineis_pi as lpi
from estructo.lajes import vigota_montagem as vm
from estructo.modelo import montagem_pecas as mp
from estructo.modelo import pecas_alveolares as pa
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.unidades import KN_POR_TF

TITULO = "Peças pré-moldadas"
ALVEOLAR, PI, VIGOTA = "Painel alveolar", "Painel π", "Vigota treliçada"


def folhas(ctx) -> list[Folha]:
    """As da planilha do edifício de `ctx` (`relatorios_resultados.Contexto`); vazia, o edifício não tem peça pré-moldada."""
    e = ctx.edificio
    criterios = tuple(getattr(getattr(ctx, "projeto", None), "criterios", ()) or ())
    lista, provisorias = rp._das_formas(ctx, pc.pecas(e, criterios))
    etapas, armacoes = mp.Etapas(e), rp._armacoes(e)
    # cada linha: nome, fôrma, tipo, no modelo, piso, etapa, região, quantidade, seção, comprimento, volume, peso de uma (tf), armação
    linhas = [(x.nome, x.marca, x.peca.elemento.capitalize(), x.peca.nome, x.piso, x.etapa, x.regiao, 1, mpd._secao(x.peca), x.peca.comprimento, x.peca.volume,
               x.peca.peso / KN_POR_TF, armacoes.get(rp._chave(x.peca), "")) for x in mp.pecas_montadas(e, lista)]
    lajes = getattr(ctx.resultado, "lajes", None) or {}
    linhas += _dos_paineis(e, criterios, etapas) + _das_vigotas(e, lajes, etapas)
    if not linhas:
        return []
    aviso = " ".join(t for t, sim in (("As marcas dos pilares ainda podem mudar: rode o processamento global.", provisorias),
                                      (f"Lista sem as vigotas. {rp.VIGOTAS_SEM_CALCULO}", rp.vigotas_sem_calculo(e, lajes))) if sim)
    saida = [_resumo(linhas, etapas), _das_pecas(linhas, etapas), _das_formas(linhas)]
    for x in saida:
        x.alerta = aviso
    return saida


def _dos_paineis(edificio, criterios, etapas: mp.Etapas) -> list[tuple]:
    saida = []
    nomes = {x.id: x.nome for p in edificio.pavimentos for x in p.lajes}
    for tipo, posicoes in ((ALVEOLAR, pa.posicoes(edificio)), (PI, [x.posicao for x in lpi.pecas(edificio, criterios)])):
        for p in posicoes:
            quantos: dict[tuple, int] = {}
            for pav, vez, laje, _i in p.ocorrencias:
                quantos[pav, vez, laje] = quantos.get((pav, vez, laje), 0) + 1
            secao = f"{p.secao.nome} {p.secao.fabricante}".strip() + f", largura {pc._numero(p.largura * 100, 0)}"
            for (pav, vez, laje), n in quantos.items():
                piso = etapas.pisos[pav, vez]
                saida.append((p.nome, p.nome, tipo, nomes.get(laje, ""), piso, etapas.do_piso(laje, piso.numero), etapas.regiao(laje), n, secao,
                              p.comprimento, p.volume, p.peso / KN_POR_TF, p.armacao))
    return saida


def _das_vigotas(edificio, lajes: dict, etapas: mp.Etapas) -> list[tuple]:
    saida = []
    for v in vm.pecas(edificio, lajes):
        vezes = max(len(edificio.instancias_de(v.pavimento_id)), 1)
        for k in range(1, vezes + 1):
            piso = etapas.pisos[v.pavimento_id, k]
            # a vigota de cada laje tem a numeração dela: a laje entra na fôrma para duas «VT1» não se somarem
            saida.append((v.nome, f"{v.nome} da {v.laje} ({v.pavimento})", VIGOTA, v.laje, piso, etapas.do_piso(v.laje_id, piso.numero),
                          etapas.regiao(v.laje_id), v.quantidade // vezes, v.trelica, v.comprimento, v.volume, v.peso / KN_POR_TF, ""))
    return saida


def _resumo(linhas, etapas: mp.Etapas) -> Folha:
    grupos: dict[tuple, list[tuple]] = {}
    for x in linhas:
        grupos.setdefault((-1 if x[5] is None else x[5], x[4].numero, x[2]), []).append(x)
    com_etapa = bool(etapas.tabela)
    tipos = list(dict.fromkeys(x[2] for x in linhas))
    return Folha("Resumo", (*((Coluna("Etapa", largura=24),) if com_etapa else ()), Coluna("Pavimento", largura=24), Coluna("Tipo", largura=18),
                            Coluna("Peças", INTEIRO, 10, True), Coluna("Volume (m³)", DUAS, 14, True), Coluna("Peso (tf)", DUAS, 14, True),
                            Coluna("A mais pesada (tf)", DUAS, 18), Coluna("Qual é", largura=14)),
                 [(*((etapas.nome(xs[0][5]),) if com_etapa else ()), xs[0][4].nome, tipo, sum(x[7] for x in xs), sum(x[7] * x[10] for x in xs),
                   sum(x[7] * x[11] for x in xs), *max(((x[11], x[0]) for x in xs), key=lambda i: round(i[0], 6)))
                  for (_e, _n, tipo), xs in sorted(grupos.items(), key=lambda i: (*i[0][:2], tipos.index(i[0][2])))],
                 "Peso com 25 kN/m³, sem a capa. O pilar conta no pavimento em que nasce.")


def _das_pecas(linhas, etapas: mp.Etapas) -> Folha:
    com_etapa = bool(etapas.tabela)
    return Folha("Peças", (Coluna("Nome", largura=12), Coluna("Tipo", largura=18), Coluna("No modelo", largura=22), Coluna("Pavimento", largura=24),
                           *((Coluna("Etapa", largura=24), Coluna("Região", largura=16)) if com_etapa else ()), Coluna("Quant.", INTEIRO, 9, True),
                           Coluna("Seção (cm)", largura=26), Coluna("Comprimento (m)", DUAS, 17), Coluna("Volume un. (m³)", DUAS, 16),
                           Coluna("Peso un. (tf)", DUAS, 14), Coluna("Volume (m³)", DUAS, 13, True), Coluna("Peso (tf)", DUAS, 12, True),
                           Coluna("Armação", largura=14)),
                 [(nome, tipo, modelo, piso.nome, *((etapas.nome(etapa), regiao) if com_etapa else ()), n, secao, comp, volume, peso, n * volume,
                   n * peso, armacao) for nome, _f, tipo, modelo, piso, etapa, regiao, n, secao, comp, volume, peso, armacao in linhas],
                 "Cada viga e cada pilar com o nome dele na obra; os painéis e as vigotas, por posição, laje e piso.")


def _das_formas(linhas) -> Folha:
    grupos: dict[tuple, list[tuple]] = {}
    for x in linhas:
        grupos.setdefault((x[2], x[1]), []).append(x)
    return Folha("Fôrmas", (Coluna("Fôrma", largura=26), Coluna("Tipo", largura=18), Coluna("Peças", INTEIRO, 9, True), Coluna("Seção (cm)", largura=26),
                            Coluna("Comprimento (m)", DUAS, 17), Coluna("Volume un. (m³)", DUAS, 16), Coluna("Peso un. (tf)", DUAS, 14),
                            Coluna("Volume (m³)", DUAS, 13, True), Coluna("Peso (tf)", DUAS, 12, True)),
                 [(forma, tipo, n, *xs[0][8:12], n * xs[0][10], n * xs[0][11]) for (tipo, forma), xs in grupos.items() for n in [sum(x[7] for x in xs)]])


def gravar(ctx, caminho, obra: str = "") -> Path | None:
    """Grava a planilha; `None`, sem peça para listar."""
    das_pecas = folhas(ctx)
    if not das_pecas:
        return None
    nome = ctx.edificio.nome
    return pl.gravar(caminho, TITULO, " · ".join(t for t in (obra, nome) if t), nome, das_pecas, f"{TITULO}: {nome}")
