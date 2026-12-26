"""IU.F11 (05/12/2026, monitoramento contínuo de travamentos): as bibliotecas pesadas carregadas numa linha à parte
enquanto a janela principal se monta.

A vigia registrou, no notebook do Eng. Rodrigo, a interface parada 6 a 7 s no primeiro «Abrir» de cada sessão: era o
`import` do scipy (álgebra das grelhas e do recorte do 3D) e dos módulos do VTK que a vista 3D só pede ao mostrar o
edifício. Medido no notebook (Windows, cópia local): essas bibliotecas levam 1,3 a 2 s com o disco quente e até 10 s
frio; carregadas em paralelo à montagem da janela, o total da partida cai de 3,3 para 1,5 s e o primeiro «Abrir» não
as espera mais.

Só bibliotecas de terceiros, sem objetos do Qt e sem módulos do Estructo (que importam uns aos outros: carregar o
mesmo módulo em duas linhas ao mesmo tempo com importação circular devolveria o módulo pela metade). O carregamento
de DLL solta o GIL; a coleta de lixo automática já está desligada (`coleta_lixo.instalar`, chamado antes). Uma
biblioteca que falta (instalação sem o VTK, por exemplo) fica para quem a pedir, com o erro de sempre.
"""
from __future__ import annotations

import importlib
import threading

MODULOS = (
    "scipy.linalg",
    "scipy.sparse",
    "scipy.sparse.linalg",
    "scipy.spatial",
    "scipy.special",
    # JA.8f (19/12/2026): o 1º Calcular das calculadoras de pilar (ELU da seção) e de bloco (bielas) importava o
    # scipy.optimize na hora (~0,5 s na nuvem; calculadora de pilar 0,83 s na 1ª abertura com a obra aberta)
    "scipy.optimize",
    "vtkmodules.vtkRenderingOpenGL2",
    "vtkmodules.vtkFiltersGeometry",
    "vtkmodules.vtkFiltersHybrid",
    "vtkmodules.vtkInteractionStyle",
    "vtkmodules.qt.QVTKRenderWindowInteractor",
    # JA.21 (20/12/2026): os gráficos da Seção oblíqua, da calculadora de estaca e da análise dos pilares (~0,2 s na
    # nuvem na 1ª abertura da Seção oblíqua, 1,0 s no notebook com o resto). O import só define classes (nenhum objeto
    # do Qt nasce nele; a limpeza no fim do programa se liga no 1º gráfico, na linha da tela)
    "pyqtgraph",
)


def _carregar(modulos) -> list[str]:
    carregados = []
    for nome in modulos:
        try:
            importlib.import_module(nome)
            carregados.append(nome)
        except Exception:            # noqa: BLE001 (quem usar o módulo recebe o erro do import, como antes)
            continue
    return carregados


def iniciar(modulos=MODULOS) -> threading.Thread:
    """Começa a carga numa linha de fundo (daemon: não segura o fechamento do programa) e a devolve."""
    linha = threading.Thread(target=_carregar, args=(tuple(modulos),), name="pre-carga", daemon=True)
    linha.start()
    return linha
