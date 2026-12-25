"""BIM › Tekla (TK.1, pedido do Eng. Rodrigo em 25/12/2026: «um modelo feito nele seja lido no estructo e vice versa»): os dois comandos da
ponte com o Tekla aberto neste computador. O trabalho corre em segundo plano; a tela responde enquanto o Tekla cria as peças.
"""
from __future__ import annotations

from estructo.tekla import ponte_windows
from estructo_ui.janelas.em_segundo_plano import executar
from estructo_ui.janelas.tekla import DialogoTekla, nome_do_modelo


def pedir(j, modo: str, ponte, edificio=None):
    """A janela: (nome da obra, apagar as que saíram) ou None. Gancho dos testes."""
    dialogo = DialogoTekla(modo, ponte, edificio, j)
    dialogo.verificar()
    try:
        return (dialogo.nome.text().strip(), dialogo.apagar.isChecked()) if dialogo.exec() else None
    finally:
        dialogo.deleteLater()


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


def enviar(j, ponte=ponte_windows) -> bool:
    """O edifício de trabalho no modelo aberto no Tekla: cria as peças ou atualiza as que o Estructo já tinha criado."""
    from estructo import criterios as cr
    from estructo.tekla.enviar import edificio_para_tekla
    c = j.comandos_modelador
    e = j._edificio_de_trabalho() if j.projeto is not None else None
    if e is None:
        c.avisar("Enviar ao Tekla: crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)")
        return False
    pedido = pedir(j, "enviar", ponte, e)
    if pedido is None:
        return False
    projeto = j.projeto

    def criar(aviso):
        aviso(0, 0, "Preparando as peças…")
        dados = edificio_para_tekla(e, ponte.catalogo(), lambda chave: cr.valor_efetivo(
            chave, projeto.criterios, e.norma, edificio=e.id).valor)
        if not dados["pecas"]:
            raise ValueError("O edifício ainda não tem peças para enviar.")
        aviso(0, 0, f"O Tekla está criando {len(dados['pecas'])} peças…")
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
    if feito.get("apagadas"):
        linhas.append(("Peças apagadas", str(feito["apagadas"])))
    sobras = len(feito.get("fora_do_estructo", ())) - int(feito.get("apagadas") or 0)
    linhas += [(t, str(n)) for t, n in tipos.items()]
    avisos = [*dados["avisos"], *feito.get("avisos", ())]
    if sobras > 0:
        avisos.append(f"{sobras} peça(s) enviadas antes pelo Estructo não estão neste edifício e continuam no Tekla.")
    return linhas + [(f"Aviso {k}", a) for k, a in enumerate(avisos, start=1)]
