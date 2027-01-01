"""BIM › Montar edifício do IFC (IFC.1, pedido do Eng. Rodrigo de 01/01/2027): o IFC de concreto armado, pré-moldado ou aço vira um edifício do
projeto, com pilares, vigas, lajes e fundações do programa. MET.22d (25/12/2026): no de fabricação em aço, com o detalhamento exato das peças. AS.2d: o arquivo revisado atualiza o edifício da leitura anterior. Fora da janela principal, que só o chama."""
from __future__ import annotations

from datetime import date
from pathlib import Path

TITULO = "Montar edifício do IFC"

def escolher_arquivo(janela) -> str:
    """O .ifc (os testes trocam por uma função)."""
    from PySide6.QtWidgets import QFileDialog
    inicio = str(Path(janela.caminho_projeto).parent) if janela.caminho_projeto else ""
    return QFileDialog.getOpenFileName(janela, TITULO, inicio, "Modelo IFC (*.ifc)")[0]


def perguntar(janela, arquivo: str, revisao) -> str:
    """«atualizar», «criar» ou "" (os testes trocam por uma função)."""
    from estructo_ui.janelas.revisao_ifc import JanelaRevisaoIFC
    dialogo = JanelaRevisaoIFC(arquivo, revisao, janela)
    if not dialogo.exec():
        return ""
    return "criar" if dialogo.outro.isChecked() else "atualizar"


def atualizar(janela, revisao) -> bool:
    """Aplica a revisão num comando só, com os pavimentos que mudam; o Ctrl+Z desfaz."""
    from estructo.modelo.comandos import ComandoRecusado
    from estructo_ui.janelas import em_segundo_plano
    e = revisao.edificio
    if not janela._licenca_permite_edicao():
        return False
    try:
        dif = em_segundo_plano.executar(lambda: revisao.diferenca(janela.projeto.criterios), "Atualizando as peças do edifício…", janela, titulo=TITULO)
    except (ComandoRecusado, ValueError) as erro:
        janela.statusBar().showMessage(f"Atualizar {e.nome}: {erro}", 10000)
        return False
    if not janela._executar_dominio(dif):
        return False
    janela.statusBar().showMessage(f"{e.nome} atualizado pelo IFC. Confira as marcas em «Numerar peças» e gere de novo os desenhos com ⚠.", 10000)
    return True


def conferir(janela, arquivo: str, resultado, usados) -> str:
    """O nome do edifício a criar, ou "" se a pessoa cancelou (os testes trocam por uma função)."""
    from estructo_ui.janelas.montar_ifc import JanelaMontarIFC
    dialogo = JanelaMontarIFC(arquivo, resultado, usados, janela)
    return dialogo.nome.text().strip() if dialogo.exec() else ""


def _cargas_por_codigo(janela) -> dict[str, tuple[float, float]]:
    """{código: (permanente, variável) em kN/m²} do catálogo do escritório, se houver."""
    from estructo_ui import catalogos_tqs
    return {c.codigo: (c.permanente, c.variavel) for c in catalogos_tqs.cargas(janela).por_codigo if c.tipo == catalogos_tqs.ct.AREA}


def importar(janela, caminho: str = "") -> bool:
    """IFC.1: o arquivo de concreto armado, pré-moldado ou aço vira um edifício, com os elementos do programa."""
    from estructo.aplicacoes import revisar_ifc as ri
    from estructo.bim import edificio_ifc as ei
    from estructo.bim import edificio_ifc_aco as aco
    from estructo_ui.janelas import em_segundo_plano
    from estructo_ui.janelas.edificio import AdicionarEdificio
    if janela.projeto is None:
        janela.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
        return False
    caminho = caminho or escolher_arquivo(janela)
    if not caminho:
        return False
    ativo, criterios = janela._edificio_de_trabalho(), janela.projeto.criterios
    usados = {e.nome for e in janela.projeto.edificios}
    nome, n = Path(caminho).stem, 2
    while nome in usados:
        nome, n = f"{Path(caminho).stem} {n}", n + 1

    def ler():
        lido = ei.ler(caminho)
        if not lido.tem_aco:
            return lido, None, None
        crua = aco.ler(lido)
        achado = ri.candidato(janela.projeto.edificios, crua, ativo) if ei.tipo_de_estrutura(lido) == ei.METALICA else None
        return lido, crua, ri.revisar(achado[0], crua, achado[1], criterios) if achado else None
    try:
        lido, crua, revisao = em_segundo_plano.executar(ler, "Lendo as peças do modelo IFC…", janela, titulo=TITULO)
        if revisao is not None:
            escolha = perguntar(janela, Path(caminho).name, revisao)
            if escolha != "criar":
                return bool(escolha) and atualizar(janela, revisao)
        cargas = _cargas_por_codigo(janela)
        resultado = em_segundo_plano.executar(lambda: ei.montar(lido, nome, cargas, criterios, crua), "Montando o edifício…", janela, titulo=TITULO)
    except (OSError, RuntimeError, ValueError) as erro:
        janela.statusBar().showMessage(f"{TITULO}: {erro}", 10000)
        return False
    edificio = resultado.edificio
    edificio.nome = conferir(janela, Path(caminho).name, resultado, usados)
    if not edificio.nome:
        return False
    janela._configurar(AdicionarEdificio(janela.projeto, edificio, None, date.today().strftime("%d/%m/%Y")))
    conta = ((len(edificio.pilares), "pilares"), (sum(len(p.vigas) for p in edificio.pavimentos), "vigas"), (sum(len(p.lajes) for p in edificio.pavimentos), "lajes"),
             (sum(len(p.blocos) + len(p.sapatas) for p in edificio.pavimentos), "fundações"), (len(edificio.barras_metalicas), "barras"),
             (sum(len(p.lugares) for d in edificio.detalhamentos_metalicos for p in d.pecas if p.marca), "peças detalhadas"))
    texto = f"{edificio.nome}: {', '.join(f'{n} {rotulo}' for n, rotulo in conta if n)}, do IFC"
    janela.statusBar().showMessage(texto + ("; " + " ".join(resultado.avisos) if resultado.avisos else ""), 10000)
    return True
