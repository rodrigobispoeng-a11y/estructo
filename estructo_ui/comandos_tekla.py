"""BIM › Tekla (TK.1, pedido do Eng. Rodrigo em 25/12/2026: «um modelo feito nele seja lido no estructo e vice versa»): os comandos da
ponte com o Tekla aberto neste computador. O trabalho corre em segundo plano; a tela responde enquanto o Tekla cria as peças.
"""
from __future__ import annotations

from estructo.tekla import ponte_windows
from estructo.tekla.pedido_ia import criterios_do_edificio
from estructo.tekla.ponte_windows import ErroDoTekla
from estructo_ui.janelas.em_segundo_plano import executar
from estructo_ui.janelas.tekla import DialogoTekla, nome_do_modelo

NOTA_ATUALIZAR = ("Aplicar muda este edifício num passo só; Ctrl+Z desfaz. Depois, confira as cargas dos elementos novos e processe de novo.")
NOTA_APAGADOS = "O que foi apagado no Tekla continua aqui: marque na lista os elementos que devem ser apagados neste edifício também."


def pedir(j, modo: str, ponte, edificio=None, ia=None):
    """A janela: (nome da obra, apagar as que saíram, substituir as mudadas no Tekla, enviar as armaduras) ou None. Gancho dos testes.
    `ia` (TK.6): o `PedidoIA` que a janela mostra marcado e que guarda o modelo confirmado."""
    dialogo = DialogoTekla(modo, ponte, edificio, j)
    if ia is not None:
        dialogo.pedido_da_ia(ia)
    dialogo.verificar()
    try:
        if ia is not None and modo == "enviar":
            try:
                ia.conferir_gravacao(dialogo.estado)
            except ErroDoTekla as erro:
                ia.erro = str(erro)
                return None
        if not dialogo.exec():
            return None
        if ia is not None:
            ia.confirmado = dict(dialogo.estado)
        return dialogo.nome.text().strip(), dialogo.apagar.isChecked(), dialogo.substituir.isChecked(), dialogo.armaduras.isChecked()
    finally:
        dialogo.deleteLater()


def _relatar(j, ia, titulo: str, linhas, nota: str = "", erro: str = "") -> None:
    """O relatório na tela. No pedido da IA (TK.6) ele vai também para ela, e a janela fica solta, para a resposta não esperar o «Fechar»."""
    if ia is None:
        j.comandos_modelador.mostrar_consulta(titulo, linhas, nota)
        return
    ia.relatorio, ia.erro = [tuple(q) for q in linhas], erro
    mostrar_solta(j, titulo, linhas, nota)


def mostrar_solta(j, titulo: str, linhas, nota: str) -> None:
    """Gancho dos testes."""
    from PySide6.QtCore import Qt

    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    janela = JanelaResultadoConsulta(titulo, linhas, nota, j)
    janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    janela.show()


def confirmar(j, titulo: str, plano) -> set[str] | None:
    """A lista do que vem do Tekla, com «Aplicar» e «Cancelar»: os elementos marcados para apagar aqui também, ou None. Gancho dos testes."""
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    nota = f"{NOTA_APAGADOS}\n{NOTA_ATUALIZAR}" if plano.apagados else NOTA_ATUALIZAR
    janela = JanelaResultadoConsulta(titulo, plano.linhas, nota, j, confirmar="Aplicar", marcar=plano.apagados,
                                     sem_marcas=not plano.diferenca.vazia)
    return janela.marcados() if janela.exec() else None


def _guardar_pecas(j, e, registro: dict) -> None:
    """TK.2b: as peças do edifício no Tekla ficam no projeto, para a próxima comparação; salvas com ele."""
    if registro != e.ponte_tekla:
        e.ponte_tekla = registro
        j.projeto.registrar_alteracao()
        j._alteracoes_fora_das_pilhas = True


def _aplicar(j, e, diferenca, registro: dict) -> bool:
    """A alteração e o registro das peças num Ctrl+Z só."""
    from estructo_ui.desfazer import AlterarValor

    def escrever(valor, e=e):
        e.ponte_tekla = valor
        if j.projeto is not None:
            j.projeto.registrar_alteracao()
    pilha = j.pilha_desfazer
    pilha.beginMacro(diferenca.descricao)
    feito = j._executar_dominio(diferenca)
    if feito:
        pilha.push(AlterarValor("Peças no Tekla", f"ponte_tekla:{e.id}", lambda: e.ponte_tekla, escrever, registro))
    pilha.endMacro()
    if not feito:                                            # recusada: a macro vazia não fica no Desfazer
        pilha.undo()
    return feito


def importar(j, ponte=ponte_windows, ia=None) -> bool:
    """O modelo aberto no Tekla vira uma OBRA NOVA, como na importação do TQS; antes, pergunta pelas alterações não salvas da aberta."""
    from datetime import date

    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.tekla.receber import tekla_para_edificio
    from estructo_ui.comandos_modelador import resumo_importacao
    c = j.comandos_modelador
    pedido = pedir(j, "importar", ponte, ia=ia)
    if pedido is None:
        return False
    nome = pedido[0]

    def ler():
        dados = ponte.ler()
        if ia is not None:
            ia.conferir_modelo(dados.get("tekla") or {})
        return dados, *tekla_para_edificio(dados, nome)
    try:
        dados, edificio, avisos = executar(ler, "Lendo o modelo do Tekla…", j, "Importar do Tekla")
    except (OSError, ValueError, RuntimeError) as erro:
        _relatar(j, ia, "Importar do Tekla", [("Não foi importado", str(erro))], "A obra aberta não mudou.", str(erro))
        return False
    if j.projeto is not None and not j.pode_descartar_alteracoes():
        return False
    projeto = Projeto(obra=Obra(nome=nome), perfil_unidades=j.preferencias.perfil_unidades)
    adicionar_edificio(projeto, edificio, date.today().strftime("%d/%m/%Y"))
    novo = c.abrir_obra_importada(projeto)
    c.avisar(f"Obra nova {nome} importada do Tekla ({len(novo.pavimentos)} plantas)")
    _relatar(j, ia, f"Importar do Tekla: {novo.nome}", resumo_importacao(novo, avisos),
             f"Modelo lido: {nome_do_modelo(dados.get('tekla', {}))}. Nada mudou no Tekla. O edifício entrou numa obra nova; "
             "salve-a com Ctrl+S.")
    return True


def _edificio(j, titulo: str):
    e = j._edificio_de_trabalho() if j.projeto is not None else None
    if e is None:
        j.comandos_modelador.avisar(f"{titulo}: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
    return e


def atualizar(j, ponte=ponte_windows, ia=None, edificio=None) -> bool:
    """TK.2: o que mudou no modelo do Tekla entra neste edifício por um comando só (um Ctrl+Z), depois de mostrar a lista."""
    from estructo.tekla.atualizar import planejar
    titulo, c = "Atualizar pelo Tekla", j.comandos_modelador
    e = edificio or _edificio(j, titulo)
    if e is None or pedir(j, "atualizar", ponte, e, ia) is None:
        return False

    def comparar():
        lido = ponte.ler()
        if ia is not None:
            ia.conferir_modelo(lido.get("tekla") or {})
        return planejar(e, lido, ponte.catalogo(), criterios_do_edificio(j.projeto, e))
    try:
        plano = executar(comparar, "Comparando com o modelo do Tekla…", j, titulo)
    except (OSError, ValueError, RuntimeError) as erro:
        _relatar(j, ia, titulo, [("Não foi comparado", str(erro))], "O edifício não mudou.", str(erro))
        return False
    if plano.diferenca.vazia and not plano.apagados:
        _guardar_pecas(j, e, plano.registro())
        _relatar(j, ia, f"{titulo}: {e.nome}", plano.linhas, "O edifício não mudou.")
        return True
    marcados = confirmar(j, f"{titulo}: {e.nome}", plano)
    if marcados is None or not _aplicar(j, e, plano.com_apagados(marcados), plano.registro(marcados)):
        return False
    if ia is not None:
        ia.relatorio = [tuple(q) for q in plano.linhas] + [("Apagados aqui", str(len(marcados)))]
    apagados = f", {len(marcados)} apagado(s)" if marcados else ""
    c.avisar(f"{titulo}: {plano.resumo}{apagados}. Ctrl+Z desfaz", 8000)
    return True


def enviar(j, ponte=ponte_windows, ia=None, edificio=None) -> bool:
    """O edifício de trabalho no modelo aberto no Tekla: cria as peças ou atualiza as que o Estructo já tinha criado."""
    from estructo.tekla import armaduras as arm
    from estructo.tekla import armaduras_novas, enviar_componentes
    from estructo.tekla.casar import casar
    from estructo.tekla.enviar import edificio_para_tekla
    from estructo.tekla.receber_armaduras import sem_as_mudadas
    from estructo.tekla.vinculo import depois_do_envio, nova_marca, pecas_do_modelo
    e = edificio or _edificio(j, "Enviar ao Tekla")
    if e is None:
        return False
    pedido = pedir(j, "enviar", ponte, e, ia)
    if pedido is None:
        return False
    def criar(aviso):
        aviso(0, 0, "Preparando as peças…")
        catalogo = ponte.catalogo()
        dados = edificio_para_tekla(e, catalogo, criterios_do_edificio(j.projeto, e))
        if not dados["pecas"]:
            raise ValueError("O edifício ainda não tem peças para enviar.")
        aviso(0, 0, "Vendo o que já está no modelo…")
        lido, envio = ponte.ler(), nova_marca()
        if ia is not None:
            ia.conferir_gravacao(lido.get("tekla") or {})
        sem_catalogo = edificio_para_tekla(e)
        conhecidas = pecas_do_modelo(e.ponte_tekla, lido)
        comp = enviar_componentes.preparar(e, dados, sem_catalogo, lido, catalogo, criterios_do_edificio(j.projeto, e), pedido[2])
        dados = comp.anotar(casar(comp.dados, comp.sem_catalogo, lido, pedido[2], conhecidas))
        if pedido[3]:
            aviso(0, 0, "Preparando as armaduras…")
            donos: list = []
            barras, avisos = arm.armaduras_do_edificio(e, donos)
            barras, de_la = armaduras_novas.do_envio(e, barras, donos, lido, conhecidas, pedido[2])
            armaduras, mais = arm.armaduras_para_tekla(barras, sem_catalogo, catalogo)
            armaduras, mudadas = sem_as_mudadas(armaduras, lido, conhecidas, pedido[2])
            armaduras, ficam = arm.nas_pecas_do_envio(armaduras, dados)
            dados = {**dados, "armaduras": armaduras, "avisos": [*dados["avisos"], *avisos, *de_la, *mais, *mudadas, *ficam]}
        com = f" e {arm.quantas(dados['armaduras'])} barras" if dados.get("armaduras") else ""
        aviso(0, 0, f"O Tekla está gravando {len(dados['pecas'])} peças{com}…")
        esperado = {"esperado": ia.esperado} if ia is not None else {}
        feito = ponte.gravar({**dados, "apagar_sobras": pedido[1], "envio": envio, **esperado})
        registro = depois_do_envio(e.ponte_tekla, lido, dados, feito, envio)
        if comp.mudancas:
            aviso(0, 0, f"Mudando {len(comp.mudancas)} componente(s) do Tekla e conferindo…")
        return dados, feito, comp.concluir(ponte, registro, feito)
    try:
        dados, feito, registro = executar(criar, "Preparando as peças…", j, "Enviar ao Tekla", com_aviso=True)
    except (OSError, ValueError, RuntimeError) as erro:
        _relatar(j, ia, "Enviar ao Tekla", [("O envio não terminou", str(erro))],
                 "Confira o modelo no Tekla antes de salvá-lo.", str(erro))
        return False
    _guardar_pecas(j, e, registro)
    _relatar(j, ia, f"Enviar ao Tekla: {e.nome}", resumo_envio(dados, feito),
             "O modelo ainda não está salvo: salve-o no Tekla (Ctrl+S), e o projeto aqui também. Para desfazer, feche o modelo sem salvar.")
    return True


def resumo_envio(dados: dict, feito: dict) -> list[tuple[str, str]]:
    tipos: dict[str, int] = {}
    for p in dados["pecas"]:
        tipo = p["tipo"].split(":")[0]
        tipos[tipo] = tipos.get(tipo, 0) + 1
    linhas = [("Modelo no Tekla", nome_do_modelo(feito.get("tekla", {}))),
              ("Peças criadas", str(feito["criadas"])), ("Peças atualizadas", str(feito["atualizadas"]))]
    if dados.get("reconhecidas"):
        linhas.append(("Já estavam no Tekla", f"{dados['reconhecidas']}, feitas lá; {feito.get('secoes', 0)} mudaram de seção"))
    armadas = feito.get("armaduras") or {}
    if armadas.get("barras") or armadas.get("iguais"):
        iguais = f"; {armadas['iguais']} peça(s) já estavam com as mesmas" if armadas.get("iguais") else ""
        linhas.append(("Armaduras", f"{armadas['barras']} barras em {armadas['grupos']} grupo(s){iguais}"))
    ligacoes = feito.get("ligacoes") or {}
    if any(ligacoes.get(k) for k in ("parafusos", "soldas", "iguais")):
        iguais = f"; {ligacoes['iguais']} grupo(s) e solda(s) já estavam iguais" if ligacoes.get("iguais") else ""
        linhas.append(("Ligações", f"{ligacoes['parafusos']} parafusos e {ligacoes['soldas']} soldas{iguais}"))
    if feito.get("componentes"):
        linhas.append(("Componentes do Tekla", f"{feito['componentes']} mudado(s) como a ligação daqui"))
    if feito.get("apagadas"):
        linhas.append(("Peças apagadas", str(feito["apagadas"])))
    sobras = len(feito.get("fora_do_estructo", ())) - int(feito.get("apagadas") or 0)
    linhas += [(t, str(n)) for t, n in tipos.items()]
    avisos = [*dados["avisos"], *feito.get("avisos", ())]
    if dados.get("mudadas_no_tekla"):
        nomes = dados["mudadas_no_tekla"]
        avisos.insert(0, f"Mudaram no Tekla depois do último envio e ficaram como estão lá: {', '.join(nomes[:20])}"
                         f"{f' e mais {len(nomes) - 20}' if len(nomes) > 20 else ''}. Traga as mudanças com «Atualizar pelo Tekla».")
    if dados.get("apagadas_no_tekla"):
        nomes = dados["apagadas_no_tekla"]
        avisos.insert(0, f"Foram apagados no Tekla e não foram criados de novo: {', '.join(nomes[:20])}"
                         f"{f' e mais {len(nomes) - 20}' if len(nomes) > 20 else ''}. Para apagá-los aqui também, use «Atualizar pelo Tekla».")
    if sobras > 0:
        avisos.append(f"{sobras} peça(s) enviadas antes pelo Estructo não estão neste edifício e continuam no Tekla.")
    return linhas + [(f"Aviso {k}", a) for k, a in enumerate(avisos, start=1)]
