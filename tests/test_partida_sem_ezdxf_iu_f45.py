"""IU.F45 (fluidez, 11/12/2026): a janela principal nasce sem importar o ezdxf. O registro das ferramentas da aba
«Protensão» lia os nomes no editor de cabos, que levava junto o ezdxf; os nomes passaram a `protensao.ferramentas_cabos`
e o editor de cabos (com o ezdxf) só carrega no primeiro uso. As ferramentas registradas continuam as mesmas."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

_SCRIPT = """
import sys
from PySide6.QtWidgets import QApplication
app = QApplication([])
from estructo_ui.janela_principal import JanelaPrincipal
j = JanelaPrincipal()
print("EZDXF" if "ezdxf" in sys.modules else "SEM")
print("EDITOR" if "estructo.protensao.editor" in sys.modules else "SEM")
"""


def test_janela_principal_nasce_sem_ezdxf():
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(RAIZ))
    r = subprocess.run([sys.executable, "-c", _SCRIPT], cwd=RAIZ, env=env, capture_output=True, text=True,
                       timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.split()[-2:] == ["SEM", "SEM"]


def test_ferramentas_da_protensao_as_mesmas_do_editor_de_cabos():
    from estructo.desenho import ferramentas_protensao as fp
    from estructo.protensao import editor
    # os nomes do editor de cabos são os mesmos objetos do módulo leve
    assert editor.FERRAMENTAS is fp.ped.FERRAMENTAS and editor.PEDIDOS is fp.ped.PEDIDOS
    # oráculo escrito à mão: as 12 ferramentas da W.7 e o número de cliques de cada uma
    esperado = {"Eixo": 1, "Seção": 1, "Cota": 2, "Ancoragem": 1, "Encontro": 1, "Mover eixo": 2, "Mover seção": 2,
                "Mover camada": 2, "Curva": 2, "Apagar": 1, "Elevação do cabo": 2, "Trecho reto do cabo": 3}
    assert editor.FERRAMENTAS == esperado
    assert {n: len(p) for n, p in editor.PEDIDOS.items()} == esperado
    assert set(fp.FERRAMENTAS_PROTENSAO) == {fp.PREFIXO + n for n in esperado}
    for nome, classe in fp.FERRAMENTAS_PROTENSAO.items():
        assert classe.pedidos == editor.PEDIDOS[nome.removeprefix(fp.PREFIXO)]
