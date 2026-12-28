"""BP.3: captura do painel «Propostas da IA» com uma mudança na biblioteca do escritório. Nomes fictícios.

QT_QPA_PLATFORM=xcb QT_SCALE_FACTOR=2 xvfb-run -a python tools/bench/capturar_bp3.py <pasta>
"""
import sys
import tempfile
from pathlib import Path

from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from estructo.aco import biblioteca as bb  # noqa: E402
from estructo.mcp.sessao import Sessao  # noqa: E402
from estructo.modelo import Edificio, Obra, Pavimento, Projeto  # noqa: E402
from estructo_ui.mcp_sessao import PainelPropostasIA, SessaoIA  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402

app = QApplication(sys.argv)
aplicar_tema(app)
pasta = Path(sys.argv[1])
pasta.mkdir(parents=True, exist_ok=True)
arquivo = Path(tempfile.mkdtemp()) / bb.NOME_ARQUIVO
projeto = Projeto(obra=Obra("Obra"), edificios=[Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0)])])


class _Janela:
    def __init__(self) -> None:
        self.projeto, self.historico = projeto, None

    def mostrar_previa_ia(self, _previa) -> None:
        pass


ia = SessaoIA.__new__(SessaoIA)
super(SessaoIA, ia).__init__()
ia.janela, ia.nivel, ia.http, ia.ultimas_chamadas = _Janela(), "Proposta", None, []
ia.sessao = Sessao(projeto, biblioteca=lambda fazer: bb.mudar(arquivo, fazer))
ia._sessao_do_projeto = lambda: ia.sessao
ia.sessao.chamar("copiar_na_biblioteca", {"grupo": "telhas e painéis", "nome": "Trapezoidal 40/980", "novo_nome": "Telha 40 do fornecedor X",
                                          "mudancas": {"fonte": "Catálogo fictício, 2026"}})
ia.sessao.chamar("criar_na_biblioteca", {"grupo": "aços", "dados": {"nome": "Aço do fornecedor X", "fy": 500, "fu": 550}})
painel = PainelPropostasIA(ia)
painel.resize(420, 520)
painel.lista.setCurrentRow(1)
painel.show()
app.processEvents()
painel.grab().save(str(pasta / "bp-3-propostas-da-biblioteca.png"))
