"""EM.16 (14/12/2026, Eng. Rodrigo: «trabalhe nesses cortes de tempos até atingirmos as metas de desempenho avançada»):
a planta de fôrmas, o corte esquemático e as notas de uma folha refeitos pelo modelo atual, fora da janela principal.

São as contas de `JanelaPrincipal.planta_para_folha` e `corte_para_folha` (que agora chamam estas) como funções do
módulo, para que um processo de trabalho da emissão (`desenho.emitir`, `desenho_no_processo`) refaça a planta da folha
que ele grava: na OBRA-7, refazer as 14 plantas na linha da tela levava ~40 s com os processos parados esperando.
O processo de trabalho não tem janela: a planta sai da `VistaPlanta` fora da tela, com o `QApplication` criado aqui
quando falta (o mesmo desenho: a cena é a mesma, só não é mostrada).
"""
from __future__ import annotations

_APP = None             # o QApplication do processo de trabalho (guardado para não ser recolhido)


def _aplicacao():
    global _APP
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None:
        app = _APP = QApplication([])
    return app


_SOLTO = False


def _soltar_da_coleta() -> None:
    """GD.26: no processo de trabalho, o projeto recebido fora da coleta de lixo (`gc.freeze`): a coleta de depois de cada
    planta, que solta a vista, percorria o modelo inteiro (OBRA-7: ~0,2 s por planta)."""
    global _SOLTO
    if not _SOLTO:
        import gc
        gc.collect()
        gc.freeze()
        _SOLTO = True


def escala_da_vista() -> int:
    """O N da escala 1:N com que a `planta` sai sem `escala`, sem desenhá-la (GD.26)."""
    from estructo import planta as pl
    return int(pl.ESCALA_VISTA_PADRAO)


def planta(projeto, edificio, pavimento_id: str, escala: int | None = None, locacao: str = "", tabela=None):
    """A planta de fôrmas do pavimento como desenho da folha: (DXF em mm do modelo, N da escala 1:N da vista).
    `tabela`: a tabela de camadas das fôrmas das Configurações (`preferencias.ler_tabelas_camadas`)."""
    from estructo.desenho import config_dwg as cd
    from estructo.desenho import esquema_plotagem as ep
    from estructo.desenho import locacao_estacas as le
    _aplicacao()
    from estructo_ui.planta import exportar_dxf as ex
    from estructo_ui.planta.vista import VistaPlanta
    if _APP is not None:
        _soltar_da_coleta()             # antes da vista: congelada, ela não sairia da memória
    vista = VistaPlanta()
    if projeto is not None and getattr(projeto, "estilo_planta", None) is not None:
        # EM.21 (14/12/2026): o estilo da planta do projeto (eixos, cotas). Na janela a classe já o tem
        # (`_aplicar_estilo_planta`); no processo de trabalho da emissão a classe ficava no padrão, e a planta refeita lá
        # saía com o nome dos eixos em 4 mm em vez dos 3,2 mm da OBRA-7
        import copy
        vista.estilo_projeto = copy.deepcopy(projeto.estilo_planta)
    # EO.3: na folha, a planta de locação leva a bolha dos eixos só de um lado, como na entrega
    vista.eixos_de_um_lado = True
    vista.locacao = locacao
    vista.locacao_conjunta = True       # D-1494: a planta de locação leva as outras fundações (só a da Fundação)
    vista.forma_sem_locacao = not locacao   # D-1691: a fôrma do pavimento com sapatas e vigas leva só as vigas
    if locacao == le.LOCACAO_ESTACAS:
        vista.estilo_plotagem_escolhido = le.ESTILO_FOLHA
    vista.na_emissao = True             # D-2391: o vazio «Não é vazio» sai sem o X só na emissão
    vista.arranjar_fundacao = True      # D-1549: títulos dos pilares sob o rótulo do bloco ou da sapata (Ctrl+P)
    try:
        if escala:
            vista.escala_vista = int(escala)          # antes de carregar: a cena se monta nessa escala
        # GD.26 (24/12/2026): já no estado fôrmas, em que o DXF é lido: a exportação trocava e destrocava o estado da
        # vista, e a planta era desenhada três vezes para uma
        vista.definir_estado_plotagem("formas")
        vista.carregar(edificio, pavimento_id)
        try:
            config = cd.do_edificio(edificio.config_dwg, ep.do_edificio(edificio.esquema_plotagem))
        except (ep.EsquemaInvalido, cd.ConfigDwgInvalida):
            config = cd.padrao()
        crit = projeto.criterios_pranchas if projeto is not None else None
        titulo = bool(getattr(crit, "titulo_planta_formas", True))
        ambientes = bool(getattr(crit, "ambientes_formas", True))
        arquitetura = bool(getattr(crit, "arquitetura_formas", True))      # GD.1 (11/12/2026)
        dxf, _rel = ex.exportar_planta_formas(vista, None, config, tabela, unidade="mm", titulo=titulo,
                                              ambientes=ambientes, arquitetura=arquitetura)
        return dxf, vista.escala_vista
    finally:
        if _APP is not None:            # processo de trabalho: sem laço de eventos, o deleteLater nunca chegaria
            import gc

            import shiboken6
            shiboken6.delete(vista)
            del vista
            gc.collect()
        else:
            vista.deleteLater()


def corte(projeto, edificio, pavimento_id: str | None, escala: int | None = None, fator: float = 1.0):
    """O corte esquemático do edifício (o dos Dados do edifício) com o pavimento da folha destacado, em mm do modelo.
    Sem pavimento (None), o do memorial, sem destaque. Com `escala`, os textos saem com o texto impresso dos critérios
    de pranchas nessa escala."""
    from estructo.desenho import planta_folha as plf
    _aplicacao()                                    # as fontes do corte são do Qt
    from estructo_ui.corte_esquematico import AVANCO_BASE_FOLHA, BASE_MINIMA_FOLHA_M, exportar_dxf
    crit = projeto.criterios_pranchas
    texto = float(getattr(crit, "texto_minimo_corte", 2.0))
    nota = plf.nota_do_corte(crit) if pavimento_id else ()
    return plf.em_mm(exportar_dxf(edificio, None, pavimento_em_edicao=pavimento_id, escala=escala,
                                  texto_mm=texto, fator_largura=fator, nota=nota,
                                  nomes_no_andar=bool(pavimento_id) and bool(getattr(
                                      crit, "nomes_no_andar_corte", True)),
                                  base_minima_m=BASE_MINIMA_FOLHA_M if pavimento_id else 0.0,
                                  avanco_base=AVANCO_BASE_FOLHA if pavimento_id else 0.0,
                                  como_entrega=bool(pavimento_id)), 1000.0)


def extra_da_marca(tabela, fonte: str = "") -> tuple:
    """EM.25: o que muda os desenhos e não está no modelo, para a marca deles (`planta_folha.entrada_do_modelo`): a tabela
    de camadas das fôrmas e a fonte do aplicativo, com que o corte mede os textos (Configurações › Tamanho do texto)."""
    return tabela, fonte or _aplicacao().font().toString()


def entrada(projeto, edificio, extra=None):
    """EM.32: a marca do modelo (`planta_folha.entrada_do_modelo`) contada num processo de trabalho da emissão."""
    from estructo.desenho import planta_folha as plf
    return plf.entrada_do_modelo(projeto, edificio, extra)


def _com_a_fonte(app, fonte: str) -> None:
    """A fonte da janela (`QFont.toString`) no aplicativo do processo de trabalho."""
    if fonte and app.font().toString() != fonte:
        from PySide6.QtGui import QFont
        do_app = QFont()
        do_app.fromString(fonte)
        app.setFont(do_app)


def do_gerar(projeto, edificio, tabela=None, pasta_fontes="", fonte=""):
    """GD.23: (planta, corte) do «Gerar detalhamento» (`gerar_folhas.gerar`) num processo de trabalho, como os da
    janela; `tabela`: a tabela de camadas das fôrmas das Configurações; `pasta_fontes`: as fontes do usuário, que a
    janela registra ao abrir; `fonte`: a do aplicativo (`QFont.toString`), com que o corte mede os textos."""
    from estructo.desenho import planta_folha as plf
    app = _aplicacao()
    if pasta_fontes:
        from estructo_ui.tema.qt import registrar_fontes
        registrar_fontes(pasta_fontes)
    _com_a_fonte(app, fonte)
    extra = extra_da_marca(tabela, fonte)

    def da_planta(pavimento_id, escala=None, locacao=""):
        return planta(projeto, edificio, pavimento_id, escala, locacao, tabela)
    da_planta.escala_da_vista = escala_da_vista
    da_planta.marca = lambda: plf.entrada_do_modelo(projeto, edificio, extra)
    da_planta.marca_da_estrutura = lambda: plf.entrada_da_estrutura(projeto, edificio, extra)

    def do_corte(pavimento_id, escala=None):
        return corte(projeto, edificio, pavimento_id, escala)
    return da_planta, do_corte


def refeito(projeto, edificio, folha, vista, doc, tabela=None, fonte="", pasta_fontes=""):
    """O desenho do documento `doc` da `vista` da `folha` refeito pelo modelo atual (o que o refazer das folhas faz
    antes de emitir): as notas do template, a planta ou o corte; None se o documento não é refeito. ValueError ou
    KeyError quando não dá para refazer (o desenho guardado fica). `fonte` e `pasta_fontes`: como em `do_gerar`."""
    from estructo.desenho import planta_folha as plf
    if pasta_fontes:
        _aplicacao()
        from estructo_ui.tema.qt import registrar_fontes
        registrar_fontes(pasta_fontes)
    if fonte:
        _com_a_fonte(_aplicacao(), fonte)
    if doc.tipo == plf.TIPO_NOTAS:
        # 07/12/2026: as notas do template do escritório com os campos do projeto de agora (fck, cobrimentos)
        from estructo.desenho import template_escritorio as te
        return te.notas(edificio, vista.escala)
    if doc.tipo == plf.TIPO_CORTE_EDIFICIO:             # SF.3: ficava como no «Gerar detalhamento», mesmo ao emitir
        from estructo.desenho import cortes_edificio as ce
        return ce.refeito(edificio, doc, vista.escala, getattr(projeto, "criterios_pranchas", None))
    if doc.tipo == plf.TIPO_LOCACAO_GERAL:
        from estructo.desenho import gerar_folhas as gf
        pav = next((p for p in edificio.pavimentos if p.id == doc.pavimento_id), None)
        dxf = None if pav is None else gf.dxf_da_locacao_geral(edificio, pav)
        if dxf is None:
            raise ValueError("sem eixos ou terreno para a locação geral")
        return dxf
    if not (plf.e_planta(doc) or plf.e_corte(doc)) or not doc.pavimento_id:
        return None
    if plf.e_planta(doc):
        return planta(projeto, edificio, doc.pavimento_id, vista.escala, getattr(folha, "locacao", ""), tabela)[0]
    return corte(projeto, edificio, doc.pavimento_id, vista.escala, plf.fator_largura(doc))
