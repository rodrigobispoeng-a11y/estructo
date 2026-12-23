"""MF.3: memorial em PDF da calculadora de elementos finitos: modelo, casos, combinações, figuras e resultados da
combinação à vista, no padrão de papel dos memoriais (`exportar_calculadora.gravar_pdf`)."""
from __future__ import annotations

import html

from estructo import unidades as un
from estructo.mef import modelo as mo
from estructo_ui.mef.paineis import numero


def tabela(cab, linhas) -> str:
    c = "".join(f"<th>{html.escape(str(x))}</th>" for x in cab)
    return ("<table class='t' cellspacing='0' width='100%'><thead><tr>" + c + "</tr></thead>" + "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(x))}</td>" for x in linha) + "</tr>" for linha in linhas) + "</table>")


def _g(v: float, grandeza: str, casas: int = 2) -> str:
    return un.formatar_grandeza(v, grandeza, casas, com_unidade=True)


def _entrada(m: mo.Modelo, figura: str) -> str:
    p = [f"<h1>{html.escape(m.nome)}</h1><p>Análise linear pelo método dos elementos finitos, fora do modelo do edifício. "
         f"Tipo: {html.escape(mo.TIPOS[m.tipo])}{', estado plano de deformação' if m.deformacao_plana else ''}.</p>",
         "<p>Barras de pórtico com " + ("" if m.cortante_barras else "a deformação por cortante desprezada" if m.barras else "")
         + ("deformação por cortante (Timoshenko)" if m.cortante_barras else "")
         + "; cascas planas de quatro nós, com membrana de rotação no plano (Wilson, 2002, cap. 9) e placa de "
         "Kirchhoff-Mindlin discreto (Batoz e Ben Tahar, 1982; Katili, 1993), as formulações do SAP2000.</p>",
         "<h2>1 Modelo</h2>", figura, "<h3>Materiais</h3>",
         tabela(("Material", "E (MPa)", "ν", "γ", "fck (MPa)"),
                [(x.nome, numero(x.e, 0), numero(x.nu, 2), _g(x.gama, "peso_especifico"), numero(x.fck, 0) if x.fck else "")
                 for x in m.materiais])]
    if m.barras:
        usadas = {b.secao for b in m.barras}
        p += ["<h3>Seções das barras</h3>", tabela(
            ("Seção", "Material", "Forma", "Medidas", "Barras"),
            [(s.nome, s.material, s.forma, ", ".join(f"{k} = {_g(v, 'dimensao_secao', 1)}" for k, v in s.medidas.items()),
              sum(b.secao == s.nome for b in m.barras)) for s in m.secoes if s.nome in usadas])]
    if any(not a.abertura for a in m.areas):
        usadas = {a.espessura for a in m.areas}
        p += ["<h3>Espessuras das áreas</h3>", tabela(
            ("Espessura", "Material", "t", "Placa"), [(e.nome, e.material, _g(e.t, "dimensao_secao", 1),
                                                      "espessa" if e.espessa else "fina") for e in m.espessuras
                                                     if e.nome in usadas])]
    p += ["<h2>2 Ações e combinações</h2>", tabela(
        ("Caso", "Tipo", "Peso próprio", "ψ0", "ψ1", "ψ2"),
        [(c.nome, c.tipo, numero(c.peso_proprio, 2), *((numero(v, 2) for v in c.psi) if c.tipo == mo.VARIAVEL else ("",) * 3))
         for c in m.casos])]
    if m.combinacoes:
        p.append(tabela(("Combinação", "Tipo", *(c.nome for c in m.casos)),
                        [(c.nome, c.tipo, *(numero(c.fatores.get(k.nome, 0.0), 2) for k in m.casos)) for c in m.combinacoes]))
    return "".join(p)


def gravar(janela, caminho: str) -> str:
    from estructo_ui.exportar_calculadora import gravar_pdf
    m, r = janela.resultado.modelo, janela.resultado
    imagens = {}

    def figura(chave: str, img) -> str:
        imagens[chave] = img
        return f"<p align='center'><img src='{chave}' width='600'></p>"

    pg = janela.pg_resultados
    vista = janela.vista_livre if m.tipo == mo.ESPACIAL else janela.vista_plano
    atual = janela.resultado_a_vista
    vista.mostrar_modelo(m, None, {"vinculos"}, janela.texto_valor)
    fig_modelo = figura("figura:modelo", vista.imagem())
    janela.redesenhar_resultado(forcar=True)
    fig_res = figura("figura:resultado", vista.imagem())
    if not atual:
        janela.redesenhar()
    nome = pg.nome.currentText()
    p = [f"<h2>3 Resultados: {html.escape(nome)}</h2>", f"<p>Malha com {len(r.malha.nos)} nós, {len(r.quads)} elementos de "
         f"área e {len(r.malha.trechos)} trechos de barra.</p>", fig_res]
    legenda = []
    if pg.grandeza.currentData() and len(r.quads):
        legenda.append(pg.grandeza.currentText())
    if pg.diagrama.currentData():
        legenda.append(pg.diagrama.currentText())
    if legenda:
        p.append(f"<p align='center'>{html.escape(' e '.join(legenda))}, {html.escape(nome)}</p>")
    for titulo, cab, linhas in janela.tabelas(nome):
        if linhas:
            p += [f"<h3>{html.escape(titulo)}</h3>", tabela(cab, linhas[:400])]
            if len(linhas) > 400:
                p.append(f"<p>Mostradas 400 de {len(linhas)} linhas.</p>")
    for a in r.avisos:
        p.append(f"<p><b>Aviso:</b> {html.escape(a)}</p>")
    pags = [("Modelo", f"<html><body>{_entrada(m, fig_modelo)}</body></html>"),
            ("Resultados", f"<html><body>{''.join(p)}</body></html>")]
    return gravar_pdf(pags, imagens, caminho, "Análise por elementos finitos", m.nome)
