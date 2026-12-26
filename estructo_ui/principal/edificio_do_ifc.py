"""BIM › Edifício metálico do IFC (MET.22d, pedido do Eng. Rodrigo de 25/12/2026): o IFC de fabricação vira um edifício do projeto, com os
pilares, as vigas e o detalhamento exato das peças. AS.2d: o arquivo revisado atualiza o edifício da leitura anterior. Fora da janela principal, que só o chama."""
from __future__ import annotations

from datetime import date
from pathlib import Path


def escolher_arquivo(janela) -> str:
    """O .ifc (os testes trocam por uma função)."""
    from PySide6.QtWidgets import QFileDialog
    inicio = str(Path(janela.caminho_projeto).parent) if janela.caminho_projeto else ""
    return QFileDialog.getOpenFileName(janela, "Edifício metálico do IFC", inicio, "Modelo IFC (*.ifc)")[0]


def perguntar(janela, arquivo: str, revisao) -> str:
    """«atualizar», «criar» ou "" (os testes trocam por uma função)."""
    from estructo_ui.janelas.revisao_ifc import JanelaRevisaoIFC
    dialogo = JanelaRevisaoIFC(arquivo, revisao, janela)
    if not dialogo.exec():
        return ""
    return "criar" if dialogo.outro.isChecked() else "atualizar"


def atualizar(janela, revisao) -> bool:
    """Aplica a revisão: os pavimentos que mudam, na configuração do edifício, e o resto num comando que o Ctrl+Z desfaz."""
    from estructo.modelo.comandos import ComandoRecusado
    from estructo_ui.janelas import em_segundo_plano
    from estructo_ui.janelas.edificio import SubstituirEdificio
    e = revisao.edificio
    if not janela._licenca_permite_edicao():
        return False
    if revisao.niveis_mudam:
        janela._configurar(SubstituirEdificio(janela.projeto, e, revisao.com_os_niveis()))
    try:
        dif = em_segundo_plano.executar(lambda: revisao.diferenca(janela.projeto.criterios), "Atualizando as peças do edifício…", janela, titulo="Edifício metálico do IFC")
    except (ComandoRecusado, ValueError) as erro:
        janela.statusBar().showMessage(f"Atualizar {e.nome}: {erro}", 10000)
        return False
    if not janela._executar_dominio(dif):
        return False
    janela.statusBar().showMessage(f"{e.nome} atualizado pelo IFC. Confira as marcas em «Numerar peças» e gere de novo os desenhos com ⚠.", 10000)
    return True


def importar(janela, caminho: str = "") -> bool:
    from estructo.aplicacoes import revisar_ifc as ri
    from estructo.bim import leitura_aco_ifc as la
    from estructo_ui.janelas import em_segundo_plano
    from estructo_ui.janelas.edificio import AdicionarEdificio
    if janela.projeto is None:
        janela.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
        return False
    caminho = caminho or escolher_arquivo(janela)
    if not caminho:
        return False
    ativo = janela._edificio_de_trabalho()

    def ler():
        crua = la.ler_sem_marcas(caminho)
        achado = ri.candidato(janela.projeto.edificios, crua, ativo)
        return crua, ri.revisar(achado[0], crua, achado[1]) if achado else None
    try:
        crua, revisao = em_segundo_plano.executar(ler, "Lendo as peças do modelo IFC…", janela, titulo="Edifício metálico do IFC")
        if revisao is not None:
            escolha = perguntar(janela, Path(caminho).name, revisao)
            if escolha != "criar":
                return bool(escolha) and atualizar(janela, revisao)
        base, usados = Path(caminho).stem, {e.nome for e in janela.projeto.edificios}
        nome, n = base, 2
        while nome in usados:
            nome, n = f"{base} {n}", n + 1
        edificio, avisos = em_segundo_plano.executar(lambda: la.montar(la.dar_marcas(crua), nome), "Montando o edifício…", janela, titulo="Edifício metálico do IFC")
    except (OSError, RuntimeError, ValueError) as erro:
        janela.statusBar().showMessage(f"Edifício metálico do IFC: {erro}", 10000)
        return False
    janela._configurar(AdicionarEdificio(janela.projeto, edificio, None, date.today().strftime("%d/%m/%Y")))
    pecas = sum(len(p.lugares) for d in edificio.detalhamentos_metalicos for p in d.pecas if p.marca)
    vigas = sum(len(p.vigas) for p in edificio.pavimentos)
    texto = f"{nome}: {len(edificio.pilares)} pilares, {vigas} vigas e {pecas} peças detalhadas lidas do IFC"
    janela.statusBar().showMessage(texto + ("; " + " ".join(avisos) if avisos else ""), 10000)
    return True
