"""BIM › Tekla (TK.1, pedido do Eng. Rodrigo em 25/12/2026: «um modelo feito nele seja lido no estructo e vice versa»): os comandos da
ponte com o Tekla aberto neste computador. O trabalho corre em segundo plano; a tela responde enquanto o Tekla cria as peças.
"""
from __future__ import annotations

from estructo.tekla import ponte_windows
from estructo_ui.janelas.em_segundo_plano import executar
from estructo_ui.janelas.tekla import DialogoTekla, nome_do_modelo

NOTA_ATUALIZAR = ("Aplicar muda este edifício num passo só; Ctrl+Z desfaz. Depois, confira as cargas dos elementos novos e processe de novo.")


def pedir(j, modo: str, ponte, edificio=None):
    """A janela: (nome da obra, apagar as que saíram, substituir as mudadas no Tekla) ou None. Gancho dos testes."""
    dialogo = DialogoTekla(modo, ponte, edificio, j)
    dialogo.verificar()
    try:
        return (dialogo.nome.text().strip(), dialogo.apagar.isChecked(), dialogo.substituir.isChecked()) if dialogo.exec() else None
    finally:
        dialogo.deleteLater()


def confirmar(j, titulo: str, linhas) -> bool:
    """A lista do que vem do Tekla, com «Aplicar» e «Cancelar». Gancho dos testes."""
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    return bool(JanelaResultadoConsulta(titulo, linhas, NOTA_ATUALIZAR, j, confirmar="Aplicar").exec())


def importar(j, ponte=ponte_windows) -> bool:
    """O modelo aberto no Tekla vira uma OBRA NOVA, como na importação do TQS; antes, pergunta pelas alterações não salvas da aberta."""
    from datetime import date

    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.tekla.receber import tekla_para_edificio
    from estructo_ui.comandos_modelador import resumo_importacao
    c = j.comandos_modelador
    pedido = pedir(j, "importar", ponte)
    if pedido is None:
        return False
    nome = pedido[0]

    def ler():
        dados = ponte.ler()
        return dados, *tekla_para_edificio(dados, nome)
    try:
        dados, edificio, avisos = executar(ler, "Lendo o modelo do Tekla…", j, "Importar do Tekla")
    except (OSError, ValueError, RuntimeError) as erro:
        c.mostrar_consulta("Importar do Tekla", [("Não foi importado", str(erro))], "A obra aberta não mudou.")
        return False
    if j.projeto is not None and not j.pode_descartar_alteracoes():
        return False
    projeto = Projeto(obra=Obra(nome=nome), perfil_unidades=j.preferencias.perfil_unidades)
    adicionar_edificio(projeto, edificio, date.today().strftime("%d/%m/%Y"))
    novo = c.abrir_obra_importada(projeto)
    c.avisar(f"Obra nova {nome} importada do Tekla ({len(novo.pavimentos)} plantas)")
    c.mostrar_consulta(f"Importar do Tekla: {novo.nome}", resumo_importacao(novo, avisos),
                       f"Modelo lido: {nome_do_modelo(dados.get('tekla', {}))}. Nada mudou no Tekla. O edifício entrou numa obra nova; "
                       "salve-a com Ctrl+S.")
    return True


def _criterios(j, e):
    from estructo import criterios as cr
    sobrescritas = j.projeto.criterios
    return lambda chave: cr.valor_efetivo(chave, sobrescritas, e.norma, edificio=e.id).valor


def _edificio(j, titulo: str):
    e = j._edificio_de_trabalho() if j.projeto is not None else None
    if e is None:
        j.comandos_modelador.avisar(f"{titulo}: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
    return e


def atualizar(j, ponte=ponte_windows) -> bool:
    """TK.2: o que mudou no modelo do Tekla entra neste edifício por um comando só (um Ctrl+Z), depois de mostrar a lista."""
    from estructo.tekla.atualizar import planejar
    titulo, c = "Atualizar pelo Tekla", j.comandos_modelador
    e = _edificio(j, titulo)
    if e is None or pedir(j, "atualizar", ponte, e) is None:
        return False
    try:
        plano = executar(lambda: planejar(e, ponte.ler(), ponte.catalogo(), _criterios(j, e)), "Comparando com o modelo do Tekla…", j, titulo)
    except (OSError, ValueError, RuntimeError) as erro:
        c.mostrar_consulta(titulo, [("Não foi comparado", str(erro))], "O edifício não mudou.")
        return False
    if plano.diferenca.vazia:
        c.mostrar_consulta(f"{titulo}: {e.nome}", plano.linhas, "O edifício não mudou.")
        return True
    if not confirmar(j, f"{titulo}: {e.nome}", plano.linhas) or not j._executar_dominio(plano.diferenca):
        return False
    c.avisar(f"{titulo}: {plano.linhas[0][1]}. Ctrl+Z desfaz", 8000)
    return True


def enviar(j, ponte=ponte_windows) -> bool:
    """O edifício de trabalho no modelo aberto no Tekla: cria as peças ou atualiza as que o Estructo já tinha criado."""
    from estructo.tekla.casar import casar
    from estructo.tekla.enviar import edificio_para_tekla
    c = j.comandos_modelador
    e = _edificio(j, "Enviar ao Tekla")
    if e is None:
        return False
    pedido = pedir(j, "enviar", ponte, e)
    if pedido is None:
        return False
    def criar(aviso):
        aviso(0, 0, "Preparando as peças…")
        dados = edificio_para_tekla(e, ponte.catalogo(), _criterios(j, e))
        if not dados["pecas"]:
            raise ValueError("O edifício ainda não tem peças para enviar.")
        aviso(0, 0, "Vendo o que já está no modelo…")
        dados = casar(dados, edificio_para_tekla(e), ponte.ler(), substituir=pedido[2])
        aviso(0, 0, f"O Tekla está gravando {len(dados['pecas'])} peças…")
        return dados, ponte.gravar({**dados, "apagar_sobras": pedido[1]})
    try:
        dados, feito = executar(criar, "Preparando as peças…", j, "Enviar ao Tekla", com_aviso=True)
    except (OSError, ValueError, RuntimeError) as erro:
        c.mostrar_consulta("Enviar ao Tekla", [("O envio não terminou", str(erro))],
                           "Confira o modelo no Tekla antes de salvá-lo.")
        return False
    c.mostrar_consulta(f"Enviar ao Tekla: {e.nome}", resumo_envio(dados, feito),
                       "O modelo ainda não está salvo: salve-o no Tekla (Ctrl+S). Para desfazer, feche o modelo sem salvar.")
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
    if feito.get("apagadas"):
        linhas.append(("Peças apagadas", str(feito["apagadas"])))
    sobras = len(feito.get("fora_do_estructo", ())) - int(feito.get("apagadas") or 0)
    linhas += [(t, str(n)) for t, n in tipos.items()]
    avisos = [*dados["avisos"], *feito.get("avisos", ())]
    if dados.get("mudadas_no_tekla"):
        nomes = dados["mudadas_no_tekla"]
        avisos.insert(0, f"Mudaram no Tekla depois do último envio e ficaram como estão lá: {', '.join(nomes[:20])}"
                         f"{f' e mais {len(nomes) - 20}' if len(nomes) > 20 else ''}. Traga as mudanças com «Atualizar pelo Tekla».")
    if sobras > 0:
        avisos.append(f"{sobras} peça(s) enviadas antes pelo Estructo não estão neste edifício e continuam no Tekla.")
    return linhas + [(f"Aviso {k}", a) for k, a in enumerate(avisos, start=1)]
