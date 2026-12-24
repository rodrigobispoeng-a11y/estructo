"""SE.5g (D-2852): as estacas do radier vão ao TQS pelo comando do Modelador e a grelha processada é conferida.

Oráculos à mão: 9,80665 kN = 1 tf; estaca em (−2,17; −1,57) m vai em (−217; −157) cm; mola de 49 033,25 kN/m = 5000 tf/m."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from estructo.tqs import ida
from estructo.tqs.ida_roteiro import roteiro
from estructo.unidades import KN_POR_TF
from tests.test_radier_estaqueado_se5 import _com_sondagem, _projeto
from tests.test_tqs_ponte_fundacoes_pb2 import mt

PASTA = Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"
_esp = importlib.util.spec_from_file_location("estacas_radier_se5g", PASTA / "estacas_radier.py")
er = importlib.util.module_from_spec(_esp)
_esp.loader.exec_module(er)

MOLA = {"mola_vertical": 5000.0 * KN_POR_TF, "mola_horizontal": 120.0 * KN_POR_TF, "comprimento": 12.0, "embutimento": 0.05, "diametro": 0.40}


def _pacote(estacas, **kw):
    proj, ed = _projeto(estacas, **kw)
    return ida.pacote(ed, proj), proj, ed


def _estacas(pac):
    return [lj["estacas"] for p in pac["plantas"] for lj in p["lajes"] if "estacas" in lj]


def test_estaca_digitada_no_pacote_e_no_plano():
    pac, _, ed = _pacote([(-2.17, -1.57, MOLA), (1.33, 0.0, MOLA)])
    (ests,) = _estacas(pac)
    e = ests[0]
    assert (e["nome"], e["ponto"]) == ("E1", pytest.approx([-217.0, -157.0]))
    assert (e["diametro"], e["comprimento"], e["embutimento"]) == pytest.approx((40.0, 1200.0, 5.0))
    assert e["molas"] == pytest.approx([5000.0, 120.0, 120.0])
    ops, avisos = mt.plano(pac)
    tipos = [op[0] for op in ops]
    assert tipos.count("estacas_radier") == 1 and tipos.index("estacas_radier") > tipos.index("laje_base_elastica")
    op = ops[tipos.index("estacas_radier")]
    assert op[1:3] == (ed.pavimentos[0].nome, ed.pavimentos[0].lajes[0].nome) and [x["nome"] for x in op[3]] == ["E1", "E2"]
    assert "2 estacas" in mt.texto_do_plano(ops, avisos)
    assert "estaca E1 (Lajes, Radier): ponto (-217; -157), diâmetro 40, comprimento 1200, 5 dentro da laje; molas Z, X e Y 5000; 120; 120 tf/m" in roteiro(pac)
    assert not any("não vão ao TQS" in a for a in pac["avisos"])


def test_molas_pela_sondagem_sao_as_da_analise():
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes import radier_estacas as re
    proj, ed = _com_sondagem([(-2.17, -1.57), (1.33, 0.0)], comprimento=10.0)
    pac = ida.pacote(ed, proj)
    pav, laje = ed.pavimentos[0], ed.pavimentos[0].lajes[0]
    snap = pm.portico_resolvido(proj, ed, "radier")[0]
    molas = re.do_radier(proj, ed, pav, laje, pav.cota, re.cargas_usadas(snap))
    (ests,) = _estacas(pac)
    for e, m in zip(ests, molas):
        assert m.kv > 0.0 and e["molas"] == pytest.approx([m.kv / 9.80665, m.kh / 9.80665, m.kh / 9.80665], rel=1e-4)
    assert any("D-2851" in a for a in pac["avisos"])
    # sem o projeto (conferência da volta) o pórtico não é resolvido só para isto
    (ests,) = _estacas(ida.pacote(ed))
    assert [e["molas"] for e in ests] == [None, None]
    with pytest.raises(ValueError):
        er.grupos(ests)


def test_sem_sondagem_nem_mola_avisa_e_nao_envia():
    pac, _, _ = _pacote([(-2.17, -1.57, {"mola_vertical": 0.0})])
    assert not _estacas(pac)
    assert any("não vão ao TQS" in a and "D-2852" in a for a in pac["avisos"])


def test_engastada_e_sem_base_elastica_avisam():
    pac, proj, ed = _pacote([(-2.17, -1.57, {**MOLA, "engastada": True})])
    assert len(_estacas(pac)) == 1 and any("sem a rigidez ao giro" in a for a in pac["avisos"])
    ed.pavimentos[0].lajes[0].base_elastica_kv = 0.0
    pac = ida.pacote(ed, proj)
    assert not _estacas(pac) and any("não está sobre base elástica" in a for a in pac["avisos"])


def _e(nome, x, y, kz=5000.0, d=40.0):
    return {"nome": nome, "ponto": [x, y], "diametro": d, "comprimento": 1200.0, "embutimento": 5.0, "molas": [kz, 0.0, 0.0]}


def test_grupos_mantem_a_ordem():
    g = er.grupos([_e("E1", 0, 0), _e("E2", 100, 0), _e("E3", 200, 0, d=50.0), _e("E4", 300, 0)])
    assert [pontos for _, pontos in g] == [[(0, 0), (100, 0)], [(200, 0)], [(300, 0)]]


class _Janela:
    titulo = er.TITULO

    def __init__(self):
        self.feito = []

    def controles(self):
        return []

    def clicar(self, chave):
        self.feito.append(chave)

    def escrever(self, numero, valor):
        self.feito.append((numero, valor))


def test_preenche_a_janela():
    d = _Janela()
    er.preencher(d, {"diametro": 40.0, "comprimento": 1200.0, "embutimento": 5.0, "molas": [5000.0, 0.0, 120.5]})
    assert d.feito == [13534, (14169, "40.00"), (14176, "1200.00"), (14177, "5.00"), 14184, (14187, "5000.00"), 14179, 14182, (14186, "120.50"), "OK"]
    d.titulo = "Outra"
    with pytest.raises(RuntimeError):
        er.preencher(d, {})


class _Modelador:
    """Modelador falso: guarda o que foi pedido e conta as estacas."""
    ja = 0
    perde = 0
    pedidos: list = []

    def __init__(self, pasta, planta, pacote=None):
        self.n = self.ja
        self.pedidos.append(("abrir", Path(pasta).name, planta))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def exec(self, _codigo):
        return self.n

    def inserir(self, _dados, pontos):
        self.n += len(pontos) - self.perde
        self.pedidos.append(("inserir", len(pontos)))

    def confirmar(self, ident):
        self.pedidos.append(ident)


@pytest.mark.parametrize("ja, perde, erro", [(0, 0, None), (3, 0, "já tem estacas"), (0, 1, "ficou com 1")])
def test_lanca_confere_a_contagem_e_so_entao_salva(monkeypatch, ja, perde, erro):
    pedidos = []
    monkeypatch.setattr(er, "Modelador", type("M", (_Modelador,), {"ja": ja, "perde": perde, "pedidos": pedidos}))
    ests = [("Fundação", "L1", [_e("E1", 0, 0), _e("E2", 100, 0)])]
    if erro:
        with pytest.raises(RuntimeError, match=erro):
            er.lancar(Path("EST-X"), ests, {"Fundação": 2})
        assert "ID_ARQUIVO_SALVAREDIFICIO" not in pedidos
    else:
        er.lancar(Path("EST-X"), ests, {"Fundação": 2})
        assert pedidos == [("abrir", "Fundação", 2), ("inserir", 2), "ID_ARQUIVO_SALVAREDIFICIO"]


def test_recusa_edificio_que_nao_e_de_teste():
    with pytest.raises(ValueError):
        er.lancar(Path(r"C:\TQS\OBRA"), [("Tipo", "L1", [_e("E1", 0, 0)])], {"Tipo": 1})


GRE = """TITULO
NOS 4
    1   0.0000   0.0000   0.0000
    2   1.0000   0.0000   0.0000
    3   1.3300   0.0000   0.0000
    4   2.0000   0.0000   0.0000
RESTRICOES 5
    1RRE000   0    0 .0000E+00 .0000E+00 .2498E+03 .0000E+00 .0000E+00 .0000E+00
    2RRE000   0    0 .0000E+00 .0000E+00 .2498E+03 .0000E+00 .0000E+00 .0000E+00
    2RRE000   0    0 .0000E+00 .0000E+00 .5000E+04 .0000E+00 .0000E+00 .0000E+00
    3RRE000   0    0 .0000E+00 .0000E+00 .5000E+04 .0000E+00 .0000E+00 .0000E+00
    4RRE000   0    0 .0000E+00 .0000E+00 .2498E+03 .0000E+00 .0000E+00 .0000E+00
"""


def test_confere_as_molas_na_grelha(tmp_path):
    pasta = tmp_path / "Fundação"
    pasta.mkdir()
    (pasta / "FOR0002.GRE").write_text("")
    (pasta / "FOR0002M.GRE").write_text(GRE, encoding="cp1252")
    avisos = er.conferir(tmp_path, [("Fundação", "L1", [_e("E1", 133.0, 0.0), _e("E2", 100.0, 0.0), _e("E3", 200.0, 0.0), _e("E4", 500.0, 0.0)])])
    assert [a.split(":")[0] for a in avisos] == ["Fundação, E2", "Fundação, E3", "Fundação, E4"]
    assert "cruzamento" in avisos[0] and "não está na grelha" in avisos[1] and "não está na grelha" in avisos[2]


def test_falha_na_insercao_segura_o_processamento(monkeypatch):
    """Sem o editor do Windows a inserção falha: volta o texto do erro, que o roteiro trata como erro e não processa."""
    class B:
        __file__ = "/x/TQS/TQSBuild.py"

        class Building:
            def __init__(self):
                self.file = type("F", (), {"SuppressMessages": lambda s, n: None, "Open": lambda s, n: 1})()
    monkeypatch.syspath_prepend(str(PASTA))
    erro = mt.inserir_estacas(B, "EST-X", r"C:\TQS\EST-X", [("Tipo", "L1", [])])
    assert "não inseridas" in erro and "D-2852" in erro
    sys.modules.pop("estacas_radier", None)
