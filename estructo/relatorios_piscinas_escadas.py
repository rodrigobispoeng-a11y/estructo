"""Páginas dos Relatórios de piscinas e de escadas (frente «Apresentação dos resultados», R.9). Sem Qt.

Mesmo padrão das lajes, muros e cortinas (`relatorios_lajes_contencoes`): o grupo com uma linha por elemento e a barra
do aproveitamento, e a página do elemento com cada verificação e as armaduras. Os valores vêm dos resumos que o
detalhamento guardou (`resumos_piscinas_escadas`); nada é recalculado.

Endereços: `grupo/piscinas`, `piscina/<id>`, `grupo/escadas`, `escada/<id>`.
"""
from __future__ import annotations

import re
from dataclasses import replace
from html import escape

from estructo import relatorios_lajes_contencoes as rc
from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp

COR, barra, selo, _tabela, _pagina, _notas = rr.COR, rr.barra, rr.selo, rr._tabela, rr._pagina, rr._notas
_n, _g, _u, _pct = rr._n, rr._g, rr._u, rr._pct


_KN_M2 = re.compile(r"(-?\d+(?:,\d+)?) kN/m²")
_DUVIDA = re.compile(r" ?\(D-\d+(?: item \d+)?(?:, CONSERVADOR)?\)")


def _tela(t: str) -> str:
    """O texto na unidade da tela, também as cargas por área, e sem as referências internas (`rr._texto_de_tela`)."""
    t = _KN_M2.sub(lambda m: f"{_g(float(m.group(1).replace(',', '.')), 'pressao')} {_u('pressao')}", t)
    return rr._texto_de_tela(_DUVIDA.sub("", t))


def _resumo(ctx, campo: str, ident: str):
    return (getattr(ctx.resultado, campo, None) or {}).get(ident)


def _eta(v) -> str:
    """A barra do η da verificação; sem η, só o estado."""
    if v is None:
        return "—"
    return barra(v.eta, _pct(v.eta, 0)) if v.eta is not None else rc._estado_motor(v.estado)


def _celula_armadura(a) -> str:
    if a is None:
        return "—"
    if a.razao is None:
        return escape(a.texto)
    return barra(a.razao, escape(a.texto), largura_texto=rc.LARGURA_TEXTO_ARMADURA)


def _grupo(ctx, chave: str, cabecalho: list, alinhar: list, celulas, notas: tuple) -> str:
    """A página do grupo: `celulas(resumo)` são as colunas entre o nome e a situação; sem cálculo, traços."""
    g = ctx.grupo(chave)
    if g is None:
        return rr.pagina_grupo(ctx, chave)
    prefixo = rr.PAGINA_DO_ELEMENTO[chave]
    linhas: list = []
    for local, elementos in rc._por_pavimento(ctx, g):
        linhas.append(escape(local))
        for el in elementos:
            r = _resumo(ctx, chave, el.elemento_id)
            meio = celulas(r) if r is not None else ["—"] * len(cabecalho)
            linhas.append([f'<a href="estructo:{prefixo}/{el.elemento_id}">{escape(el.nome)}</a>', *meio,
                           selo(el.situacao), rc._ver(el.elemento_id)])
    corpo = [rr._cabecalho_grupo(ctx, g), "<h2>Elementos</h2>",
             _tabela([prefixo.capitalize(), *cabecalho, "Situação", "3D"], linhas,
                     ["center", *alinhar, "center", "center"]), _notas(*notas),
             rr._lista_de_avisos([f"{e.nome}: {_tela(m)}" for e in g.elementos for m in e.motivos])]
    return _pagina("".join(corpo))


def _abertura(ctx, chave: str, ident: str):
    """(elemento do grupo, resumo) ou (None, None) fora do último processamento."""
    g = ctx.grupo(chave)
    el = next((x for x in (g.elementos if g else ()) if x.elemento_id == ident), None)
    r = _resumo(ctx, chave, ident)
    return (el, r) if el is not None and r is not None else (None, None)


def _inicio(titulo: str, el, r, dados: list, ident: str) -> list[str]:
    corpo = [f"<h1>{titulo} {escape(r.nome)}</h1>",
             f"<p class='sub'>{' · '.join([escape(el.local or '—'), *dados, selo(el.situacao)])}</p>",
             rr.barra_de_acoes(("3d", ident, "Ver em 3D"))]
    if r.erro:
        corpo.append(f"<p style='color:{COR['erro']}'>Sem cálculo: {escape(r.erro)}</p>")
    elif r.reprovadas:
        corpo.append(rc._faixa_vermelha("Não atende: " + ", ".join(dict.fromkeys(
            f"{v.nome.lower()} ({v.parte})" for v in r.reprovadas)) + "."))
    return corpo


# --------------------------------------------------------------------------------------------- piscinas
def pagina_piscinas(ctx) -> str:
    def celulas(r) -> list[str]:
        if r.erro:
            return ["—"] * 7
        flexao, fissura = r.pior_armadura("razao"), r.pior_armadura("fissura")
        return ["Elevada" if r.elevada else "No solo", _eta(r.verificacao("Tensão máxima")),
                _eta(r.verificacao("Flutuação")), _celula_armadura(flexao),
                barra(fissura.fissura, f"{_n(fissura.wk, 3)} mm") if fissura else "—", _eta(r.verificacao("Cortante")),
                escape(flexao.posicao) if flexao else "—"]
    return _grupo(
        ctx, rgp.PISCINAS,
        ["Tipo", "σmáx/σadm", "Flutuação", "Flexão, pior face", "Fissuras, pior face", "VSd/VRd1", "Face da flexão"],
        ["center", "left", "left", "left", "left", "left", "left"], celulas,
        ("Tensão no solo com as ações características (NBR 6122:2022, 6.2). Flutuação com a piscina vazia e o lençol "
         "máximo: FS mínimo/FS obtido.",
         "Flexão: As,nec/As,ef da face mais aproveitada, com As,nec o maior entre o ELU, o mínimo e a retração "
         "(NBR 6118:2023, 17.3.5.2). Fissuras: wk sobre o limite da estanqueidade (EN 1992-3). Cortante sem estribos: "
         "19.4.1.",
         "Clique na piscina para ver todas as faces, as verificações e, na elevada, as reações nos apoios."))


def pagina_piscina(ctx, piscina_id: str) -> str:
    el, r = _abertura(ctx, rgp.PISCINAS, piscina_id)
    if r is None:
        return _pagina("<h1>Piscina</h1><p class='sub'>Piscina fora do último processamento.</p>")
    corpo = _inicio("Piscina", el, r, ["elevada" if r.elevada else "apoiada no solo"], piscina_id)
    if r.erro:
        return _pagina("".join(corpo))
    # a flexão e as fissuras de cada face estão na tabela das armaduras
    gerais = [replace(v, detalhe=v.detalhe + (f" ({v.etapa})" if v.etapa else "")) for v in r.verificacoes
              if v.nome not in ("Flexão", "Abertura de fissuras")]
    corpo += ["<h2>Verificações</h2>", rc._verificacoes(gerais)]
    linhas = [[escape(a.posicao), f"<b>{escape(a.texto)}</b>", _n(a.as_nec), _n(a.as_ef),
               barra(a.razao, _pct(a.razao, 0)) if a.razao is not None else "—",
               barra(a.fissura, f"{_n(a.wk, 3)} / {_n(a.wk_limite, 3)}", largura_texto=96) if a.fissura is not None
               else "—", rc._estado_motor("Atende" if a.ok else "Não atende")] for a in r.armaduras]
    corpo += ["<h2>Armaduras por face</h2>",
              _tabela(["Face", "Armadura", "As,nec (cm²/m)", "As,ef (cm²/m)", "As,nec/As,ef", "wk / limite (mm)",
                       "Estado"], linhas, ["left", "center", "right", "right", "left", "left", "left"])]
    if r.reacoes:
        por_apoio: dict = {}
        for comb, apoio, kn in r.reacoes:
            por_apoio.setdefault(apoio, {})[comb] = kn
        uf = _u("forca")
        corpo += ["<h2>Reações nos apoios</h2>",
                  _tabela(["Apoio", f"Vazia ({uf})", f"Cheia ({uf})"],
                          [[escape(k), _g(v.get("Vazia"), "forca"), _g(v.get("Cheia"), "forca")]
                           for k, v in por_apoio.items()], ["center", "right", "right"])]
    corpo += [rc._hipoteses([_tela(h) for h in r.hipoteses]),
              rr._lista_de_avisos([_tela(m) for m in el.motivos])]
    return _pagina("".join(corpo))


# --------------------------------------------------------------------------------------------- escadas
def pagina_escadas(ctx) -> str:
    def celulas(r) -> list[str]:
        medidas = [escape(r.tipo or "—"), _n(r.vao) if r.vao else "—", _n(r.h * 100, 0) if r.h else "—"]
        if r.erro or not r.armaduras:
            return medidas + ["—"] * 4
        negativos = [a for a in r.armaduras if a.posicao.startswith("Negativo") and a.razao is not None]
        cima = r.armadura("Superior") if r.viga else max(negativos, key=lambda a: a.razao, default=None)
        return medidas + [_celula_armadura(r.armadura("Inferior" if r.viga else "Principal")), _celula_armadura(cima),
                          _eta(r.verificacao("Cortante")), _eta(r.verificacao("Flecha"))]
    return _grupo(
        ctx, rgp.ESCADAS, ["Tipo", "Vão (m)", "h (cm)", "Armadura inferior", "Armadura superior", "Cortante", "Flecha"],
        ["center", "center", "center", "left", "left", "left", "left"], celulas,
        ("Escada lisa: a laje do lance por metro de largura. Em L, em U e helicoidal: a laje de cada trecho, "
         "a de maior aproveitamento. Espinha de peixe e balanço: a viga da escada. h é a altura da "
         "peça verificada.",
         "Armadura: As,nec/As,ef com a barra do detalhe (NBR 6118:2023, 17.2.2, 17.3.5.2 e 19.3.3.2). Cortante: VSd/VRd1 "
         "na laje (19.4.1); na viga, o maior entre a biela e a interação com a torção (17.4.2.2 e 17.7.2.2). Flecha sobre "
         "o limite da Tabela 13.3.",
         "«Sem dimensionamento»: escada armada por arranjo, cujo tipo ainda não tem cálculo de esforços."))


def pagina_escada(ctx, escada_id: str) -> str:
    el, r = _abertura(ctx, rgp.ESCADAS, escada_id)
    if r is None:
        return _pagina("<h1>Escada</h1><p class='sub'>Escada fora do último processamento.</p>")
    dados = [escape(r.tipo)] if r.tipo else []
    if r.vao:
        dados.append(f"vão {_n(r.vao)} m")
    if r.largura:
        dados.append(f"largura {_n(r.largura)} m")
    if r.h:
        dados.append(f"{'viga h' if r.viga else 'h'} = {_n(r.h * 100, 0)} cm")
    if r.md is not None:
        dados.append(f"Md = {_g(r.md, 'momento')} {_u('momento')}{'' if r.viga else '/m'}")
    corpo = _inicio("Escada", el, r, dados, escada_id)
    if r.verificacoes:
        corpo += ["<h2>Verificações</h2>", rc._verificacoes(r.verificacoes)]
    if r.armaduras:
        un = "cm²" if r.viga else "cm²/m"
        linhas = [[escape(a.posicao), f"<b>{escape(a.texto)}</b>", _n(a.as_nec), _n(a.as_ef) if a.as_ef else "—",
                   barra(a.razao, _pct(a.razao, 0)) if a.razao is not None else "—"] for a in r.armaduras]
        corpo += ["<h2>Armaduras do detalhe</h2>",
                  _tabela(["Posição", "Armadura", f"As,nec ({un})", f"As,ef ({un})", "As,nec/As,ef"], linhas,
                          ["left", "center", "right", "right", "left"])]
    corpo += [rc._hipoteses([_tela(h) for h in r.hipoteses]),
              rr._lista_de_avisos([_tela(m) for m in el.motivos])]
    return _pagina("".join(corpo))
