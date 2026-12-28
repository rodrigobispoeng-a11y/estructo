"""BP.1: a biblioteca de perfis e aços do escritório na janela principal: lida na partida e quando a pasta muda, e a central que a edita."""
from __future__ import annotations

from pathlib import Path

from estructo.aco import biblioteca as bb


def caminho_da_biblioteca(preferencias) -> Path:
    """Na pasta das bibliotecas (Configurações); sem pasta, na de recuperação do usuário."""
    return Path(preferencias.pasta_bibliotecas or preferencias.pasta_recuperacao_efetiva()) / bb.NOME_ARQUIVO


def carregar(janela) -> None:
    """O arquivo que não abre não impede a partida: valem só os perfis de fábrica e os que o projeto trouxer."""
    try:
        b = bb.abrir(caminho_da_biblioteca(janela.preferencias))
    except bb.ArquivoInvalido as erro:
        b = bb.Biblioteca()
        janela.lista_comandos.addItem(f"A biblioteca de perfis e materiais do escritório não abriu: {erro}")
    if b != bb.do_escritorio():
        bb.fixar()
        bb.usar(b)


def mudar(janela, fazer) -> None:
    """BP.3: a mudança que a IA propôs e o engenheiro aceitou. ValueError ou OSError: nada muda."""
    bb.mudar(caminho_da_biblioteca(janela.preferencias), fazer)
    janela._ao_selecionar()                                  # as listas de perfis do painel Propriedades


def trocar_no_edificio(janela, antigo: str, novo: str) -> bool:
    """Troca o perfil das peças do edifício de trabalho, num passo de desfazer."""
    from estructo.modelo import barras_de_aco as ba
    e = janela._edificio_de_trabalho()
    trocas = ba.trocas_de(e, antigo, novo) if e is not None else []
    return bool(trocas) and janela._trocar_perfis(e, trocas)


def abrir_central(janela) -> None:
    from estructo_ui.janelas.central_perfis import CentralDePerfis
    com_projeto = janela.projeto is not None
    central = CentralDePerfis(caminho_da_biblioteca(janela.preferencias),
                              (lambda antigo, novo: trocar_no_edificio(janela, antigo, novo)) if com_projeto else None,
                              janela.editar_materiais if com_projeto else None, janela)
    central.exec()
    if central.mudou:
        janela.pecas_exatas.modelo_mudou()                   # o peso das peças é o da biblioteca
        janela._ao_selecionar()                              # as listas de perfis do painel Propriedades
    central.deleteLater()
