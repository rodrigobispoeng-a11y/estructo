"""EM.4 (11/12/2026): as perspectivas renderizadas vão gravadas no arquivo do projeto (tabela `imagens`) e, depois de
reabrir, a folha, a emissão e o «Gerar detalhamento» usam a imagem gravada enquanto o modelo for o mesmo.

Oráculos por contagem e por conteúdo: a folha de perspectivas da referência G.10 com o pavimento isolado tem 5
figuras (`test_gerar_detalhamento_render_gd4`): 5 renders antes de salvar, 0 depois de reabrir, os mesmos bytes de
PNG; um pilar movido muda os prismas e a figura é renderizada de novo; figura apagada não volta ao arquivo. A chave
tem de ser a mesma em outra execução do Python (outra semente do hash: o `repr` de um frozenset muda com ela).
"""
import os
import subprocess
import sys

from estructo.desenho import etapas_detalhamento as ed_
from estructo.desenho import perspectivas_folha as pf
from estructo.modelo import arquivo
from estructo.modelo import comandos as cm
from tests.test_gerar_detalhamento_render_gd4 import _criterios
from tests.test_perspectivas_folha import _gerar, _projeto, renderizador_falso  # noqa: F401


def _sessao_nova(monkeypatch):
    """O que um programa recém-aberto tem: nenhuma imagem na memória."""
    for nome in ("_IMAGENS", "_GUARDADAS", "_LIDAS"):
        monkeypatch.setattr(pf, nome, {})


def _pngs():
    return sorted(open(c, "rb").read() for c in pf._IMAGENS.values())


def test_reabrir_usa_as_perspectivas_gravadas(tmp_path, renderizador_falso, monkeypatch):  # noqa: F811
    _sessao_nova(monkeypatch)
    projeto, ed = _projeto()
    c = _criterios()
    _gerar(projeto, ed, c)
    assert ed_.renderizar_perspectivas(ed, c) == 5 and len(renderizador_falso) == 5
    antes = _pngs()
    caminho = arquivo.salvar(projeto, tmp_path / "p.estr")

    _sessao_nova(monkeypatch)
    reaberto = arquivo.abrir(caminho)
    assert len(pf._LIDAS) == 5
    assert ed_.renderizar_perspectivas(reaberto.edificios[0], c) == 5
    assert len(renderizador_falso) == 5                        # nenhum render novo
    assert _pngs() == antes

    # o modelo mudou (um pilar movido): os prismas mudam e as figuras com ele são renderizadas de novo
    e2 = reaberto.edificios[0]
    pf._IMAGENS.clear()
    cm.aplicar(e2, cm.mover(e2, [e2.pilares[0].id], 0.5, 0.0))
    ed_.renderizar_perspectivas(e2, c)
    assert len(renderizador_falso) > 5


def test_salvar_sem_perspectiva_nao_cria_tabela_e_figura_apagada_nao_volta(tmp_path, renderizador_falso,  # noqa: F811
                                                                             monkeypatch):
    import sqlite3
    _sessao_nova(monkeypatch)
    projeto, ed = _projeto()
    caminho = arquivo.salvar(projeto, tmp_path / "sem.estr")
    con = sqlite3.connect(caminho)
    assert not con.execute("SELECT name FROM sqlite_master WHERE name = 'imagens'").fetchall()
    con.close()
    assert arquivo.abrir(caminho).edificios                    # arquivo sem a tabela abre como antes

    c = _criterios()
    _gerar(projeto, ed, c)
    ed_.renderizar_perspectivas(ed, c)
    assert len(pf.imagens_para_gravar(projeto)) == 5
    ed.documentos = [d for d in ed.documentos if not pf.e_perspectiva(d)]
    assert pf.imagens_para_gravar(projeto) == []


_CHAVES = """
import sys
sys.path.insert(0, {raiz!r})
from tests.test_gerar_detalhamento_render_gd4 import _criterios
from estructo import perspectiva as pv
from estructo.desenho import etapas_detalhamento as ed_, perspectivas_folha as pf
from estructo.modelo import arquivo
pv.registrar_renderizador(lambda *a: b"png")
projeto = arquivo.abrir({caminho!r})
ed_.renderizar_perspectivas(projeto.edificios[0], _criterios())
print(sorted((v, k) for v, k, _ in pf.imagens_para_gravar(projeto)))
"""


def test_chave_igual_em_outra_execucao(tmp_path, monkeypatch):
    """O mesmo arquivo aberto em duas execuções com sementes de hash diferentes dá as mesmas chaves."""
    _sessao_nova(monkeypatch)
    projeto, ed = _projeto()
    _gerar(projeto, ed, _criterios())
    caminho = str(arquivo.salvar(projeto, tmp_path / "p.estr"))
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    saidas = []
    for semente in ("1", "2"):
        env = dict(os.environ, PYTHONHASHSEED=semente, QT_QPA_PLATFORM="offscreen")
        r = subprocess.run([sys.executable, "-c", _CHAVES.format(raiz=raiz, caminho=caminho)], cwd=raiz, env=env, check=False,
                           capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr[-2000:]
        saidas.append(r.stdout.strip().splitlines()[-1])
    assert saidas[0] == saidas[1] and len(eval(saidas[0])) == 5
