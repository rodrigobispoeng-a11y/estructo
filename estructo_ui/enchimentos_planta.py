"""P.14: comandos de enchimentos da janela principal (catálogo, distribuir nas lajes, inserir cubeta, apagar todos).

Fica fora de `janela_principal.py` para não crescer o arquivo; a janela liga as ações do ribbon e os sinais da planta
a estas funções. Toda alteração passa pelos comandos de domínio (`estructo/modelo/enchimentos.py`) e pelo
`_executar_dominio` da janela (desfazer, refazer, invalidação)."""
from __future__ import annotations

import json

from estructo import criterios as cr
from estructo.modelo import enchimentos as en

CHAVE_ITENS_USUARIO = "enchimentos/itens_usuario"     # QSettings: os tamanhos próprios do usuário (JSON)


def _criterio(janela, chave: str, pavimento: str | None = None, elemento: str | None = None):
    ed = janela._edificio_de_trabalho()
    projeto = janela.projeto
    if projeto is None or ed is None:
        return cr.POR_CHAVE[chave].padrao
    return cr.valor_efetivo(chave, projeto.criterios, ed.norma, edificio=ed.id, pavimento=pavimento,
                            elemento=elemento).valor


def itens_do_usuario(janela) -> list[en.ItemEnchimento]:
    from estructo_ui.janela_principal import configuracoes_do_usuario as _configuracoes
    bruto = _configuracoes().value(CHAVE_ITENS_USUARIO, "[]")
    try:
        dados = json.loads(bruto) if isinstance(bruto, str) else []
    except ValueError:
        return []
    itens = []
    for d in dados if isinstance(dados, list) else []:
        try:
            itens.append(en.item_dos_dados(d))
        except (TypeError, ValueError, KeyError):
            continue
    return itens


def gravar_itens_do_usuario(itens) -> None:
    from estructo_ui.janela_principal import configuracoes_do_usuario as _configuracoes
    _configuracoes().setValue(CHAVE_ITENS_USUARIO, json.dumps([en.item_para_dados(i) for i in itens],
                                                              ensure_ascii=False))


def catalogo_tqs(janela) -> tuple[list[en.ItemEnchimento], list[str]]:
    from estructo.tqs.catalogos import ler_bytes
    pasta = str(_criterio(janela, "lajes_enchimento_pasta_tqs"))
    base = float(_criterio(janela, "lajes_enchimento_base_vigota"))

    itens, avisos = en.catalogo_tqs(lambda nome: ler_bytes(nome, pasta), base,
                                    _criterio(janela, "lajes_enchimento_fabricantes_meia"),
                                    bool(_criterio(janela, "lajes_enchimento_calha_no_comprimento")))
    avisos = [f"{a} em {pasta}" if a.endswith("não encontrado") else a for a in avisos]
    # o bloco padrão do escritório (40 × 100, D-449) vem primeiro: é o escolhido ao abrir a janela
    try:
        escritorio = en.itens_do_escritorio(float(_criterio(janela, "lajes_enchimento_bloco_largura")),
                                            float(_criterio(janela, "lajes_enchimento_bloco_comprimento")), base,
                                            float(_criterio(janela, "lajes_enchimento_nervura_vigota")))
    except ValueError as erro:
        escritorio, avisos = [], [*avisos, str(erro)]
    return escritorio + itens, avisos


def abrir_catalogo(janela) -> bool:
    """Ribbon › Lajes › Catálogo de enchimentos: escolhe o tamanho e já começa o comando escolhido na janela."""
    from PySide6.QtWidgets import QDialog
    from estructo_ui.janelas.enchimentos import JanelaEnchimentos
    itens, avisos = catalogo_tqs(janela)
    capas = {"Nervurada": float(_criterio(janela, "lajes_enchimento_capa_nervurada")),
             "Treliçada": float(_criterio(janela, "lajes_enchimento_capa_trelicada"))}
    dialogo = JanelaEnchimentos(itens, itens_do_usuario(janela), avisos, capas, getattr(janela, "_enchimento", None),
                                janela, float(_criterio(janela, "lajes_enchimento_altura_vigota")))
    janela._dialogo_enchimentos = dialogo                # para os testes e as capturas
    resposta = dialogo.exec()
    gravar_itens_do_usuario(dialogo.itens_usuario)
    if resposta != QDialog.DialogCode.Accepted or dialogo.escolha() is None:
        return False
    janela._enchimento = dialogo.escolha()
    return iniciar_distribuir(janela) if dialogo.acao == "distribuir" else iniciar_cubeta(janela)


def _rotulo(janela) -> str:
    item, capa, _ang = janela._enchimento
    return f"{item.nome} ({item.descricao}, capa {capa * 100:g} cm)"


def iniciar_distribuir(janela) -> bool:
    if getattr(janela, "_enchimento", None) is None:
        return abrir_catalogo(janela)
    planta = janela._planta_de_trabalho()
    if planta is None:
        janela.statusBar().showMessage("Abra o modelador na planta para distribuir os enchimentos", 4000)
        return False
    planta.iniciar_enchimento(sorted(getattr(janela, "_selecao_3d", ()) or ()))
    janela._ultimo_comando = "lajes.distribuir_nervuras"
    janela.statusBar().showMessage(f"Distribuir {_rotulo(janela)}: clique as lajes; Enter ou botão direito distribui, "
                                   "Esc cancela", 8000)
    return True


def iniciar_cubeta(janela) -> bool:
    if getattr(janela, "_enchimento", None) is None:
        return abrir_catalogo(janela)
    planta = janela._planta_de_trabalho()
    if planta is None:
        janela.statusBar().showMessage("Abra o modelador na planta para inserir a cubeta", 4000)
        return False
    planta.iniciar_cubeta()
    janela._ultimo_comando = "lajes.inserir_cubeta"
    janela.statusBar().showMessage(f"Inserir {_rotulo(janela)}: clique o centro dentro da laje; Enter ou botão direito "
                                   "conclui", 8000)
    return True


QUANTIDADE_JUSTAPOSTAS = "enchimentos/vigotas_justapostas"   # QSettings: a última quantidade escolhida


def iniciar_justapostas(janela, quantidade: int | None = None) -> bool:
    """Ribbon › Lajes › Vigotas justapostas (P.14e): escolhe 2, 3 ou 4 e começa a linha na planta."""
    from estructo_ui.janela_principal import configuracoes_do_usuario as _configuracoes
    planta = janela._planta_de_trabalho()
    if planta is None:
        janela.statusBar().showMessage("Abra o modelador na planta para definir vigotas justapostas", 4000)
        return False
    if quantidade is None:
        from PySide6.QtWidgets import QInputDialog
        atual = str(_configuracoes().value(QUANTIDADE_JUSTAPOSTAS, "2"))
        opcoes = ["2", "3", "4"]
        texto, ok = QInputDialog.getItem(janela, "Vigotas justapostas", "Quantidade de vigotas lado a lado", opcoes,
                                         opcoes.index(atual) if atual in opcoes else 0, False)
        if not ok:
            return False
        quantidade = int(texto)
    _configuracoes().setValue(QUANTIDADE_JUSTAPOSTAS, str(quantidade))
    janela._quantidade_justapostas = int(quantidade)
    planta.iniciar_justapostas()
    janela._ultimo_comando = "lajes.vigotas_justapostas"
    janela.statusBar().showMessage(f"{quantidade} vigotas justapostas: clique dois pontos na linha da alvenaria "
                                   "(paralela às vigotas); Enter ou botão direito conclui", 8000)
    return True


def justapostas(janela, planta, inicio, fim) -> bool:
    """A linha dos dois cliques: o grupo entra na laje sob o meio da linha e os blocos se redistribuem."""
    from estructo.modelo import comandos as cm
    e = planta.edificio
    if e is None:
        return False
    meio = ((inicio[0] + fim[0]) / 2, (inicio[1] + fim[1]) / 2)
    laje_id = planta.laje_no_ponto(meio)
    if not laje_id:
        janela.statusBar().showMessage("Vigotas justapostas: a linha precisa passar dentro de uma laje treliçada", 5000)
        return False
    try:
        dif = en.definir_justapostas(e, laje_id, inicio, fim, getattr(janela, "_quantidade_justapostas", 2))
    except (cm.ComandoRecusado, ValueError) as recusa:
        janela.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
        return False
    ok = janela._executar_dominio(dif)
    if ok:
        janela.statusBar().showMessage(f"{dif.descricao}; blocos redistribuídos (Ctrl+Z desfaz)", 6000)
    return ok


def distribuir(janela, planta, lajes) -> bool:
    """Fim do comando (Enter ou botão direito): distribui nas lajes escolhidas, com os critérios de cada laje."""
    from estructo.modelo import comandos as cm
    e = planta.edificio
    if e is None or not lajes or getattr(janela, "_enchimento", None) is None:
        return False
    item, capa, angulo = janela._enchimento
    pav = planta.pavimento_ativo

    def criterios(laje_id: str) -> en.CriteriosDistribuicao:
        return en.criterios_do_tipo(item.tipo_laje, lambda chave: _criterio(janela, chave, pav, laje_id))

    try:
        dif = en.distribuir_nas_lajes(e, lajes, item, capa, angulo, criterios)
    except (cm.ComandoRecusado, ValueError) as recusa:
        janela.statusBar().showMessage(f"Não foi possível distribuir: {recusa}", 6000)
        return False
    ok = janela._executar_dominio(dif)
    janela._selecionar_do_3d(frozenset())
    if ok:
        total = sum(len(x.depois.nervura.vazios) for x in dif.alterados)
        janela.statusBar().showMessage(f"{total} enchimento(s) distribuído(s); Ctrl+Z desfaz", 6000)
    return ok


def inserir(janela, planta, x: float, y: float) -> bool:
    from estructo.modelo import comandos as cm
    e = planta.edificio
    if e is None or getattr(janela, "_enchimento", None) is None:
        return False
    laje_id = planta.laje_no_ponto((x, y))
    if not laje_id:
        janela.statusBar().showMessage("Inserir cubeta: clique dentro de uma laje", 4000)
        return False
    item, capa, angulo = janela._enchimento
    try:
        dif = en.inserir_cubeta(e, laje_id, (x, y), item, capa, angulo)
    except cm.ComandoRecusado as recusa:
        janela.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
        return False
    return janela._executar_dominio(dif)


def apagar_todos(janela) -> bool:
    """Ribbon › Lajes › Apagar enchimentos da laje: tira todos os vazios das lajes selecionadas (ou das cubetas)."""
    planta = janela._planta_de_trabalho()
    e = planta.edificio if planta is not None else None
    lajes = []
    for ident in getattr(janela, "_selecao_3d", ()) or ():
        c = en.objeto_da_laje(ident)
        laje_id = c[0] if c is not None else ident
        if planta is not None and planta._figura_da_laje(laje_id) is not None and laje_id not in lajes:
            lajes.append(laje_id)
    if e is None or not lajes:
        janela.statusBar().showMessage("Selecione as lajes (ou uma cubeta delas) para apagar os enchimentos", 4000)
        return False
    dif = en.apagar_todas(e, lajes)
    if dif.vazia:
        return False
    ok = janela._executar_dominio(dif)
    janela._selecionar_do_3d(frozenset())
    return ok
