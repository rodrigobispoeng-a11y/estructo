"""BIM › Edifício metálico do IFC (MET.22d, pedido do Eng. Rodrigo de 25/12/2026): o IFC de fabricação vira um edifício do projeto, com os
pilares, as vigas e o detalhamento exato das peças. Fora da janela principal, que só o chama."""
from __future__ import annotations

from datetime import date
from pathlib import Path


def escolher_arquivo(janela) -> str:
    """O .ifc (os testes trocam por uma função)."""
    from PySide6.QtWidgets import QFileDialog
    inicio = str(Path(janela.caminho_projeto).parent) if janela.caminho_projeto else ""
    return QFileDialog.getOpenFileName(janela, "Edifício metálico do IFC", inicio, "Modelo IFC (*.ifc)")[0]


def importar(janela, caminho: str = "") -> bool:
    from estructo.bim import leitura_aco_ifc as la
    from estructo_ui.janelas import em_segundo_plano
    from estructo_ui.janelas.edificio import AdicionarEdificio
    if janela.projeto is None:
        janela.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
        return False
    caminho = caminho or escolher_arquivo(janela)
    if not caminho:
        return False
    base, usados = Path(caminho).stem, {e.nome for e in janela.projeto.edificios}
    nome, n = base, 2
    while nome in usados:
        nome, n = f"{base} {n}", n + 1
    try:
        edificio, avisos = em_segundo_plano.executar(lambda: la.edificio(caminho, nome), "Lendo as peças do modelo IFC…", janela, titulo="Edifício metálico do IFC")
    except (OSError, RuntimeError, ValueError) as erro:
        janela.statusBar().showMessage(f"Edifício metálico do IFC: {erro}", 10000)
        return False
    janela._configurar(AdicionarEdificio(janela.projeto, edificio, None, date.today().strftime("%d/%m/%Y")))
    pecas = sum(len(p.lugares) for d in edificio.detalhamentos_metalicos for p in d.pecas if p.marca)
    vigas = sum(len(p.vigas) for p in edificio.pavimentos)
    texto = f"{nome}: {len(edificio.pilares)} pilares, {vigas} vigas e {pecas} peças detalhadas lidas do IFC"
    janela.statusBar().showMessage(texto + ("; " + " ".join(avisos) if avisos else ""), 10000)
    return True
