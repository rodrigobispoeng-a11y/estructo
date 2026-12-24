"""D-2942: catálogo de enchimentos das treliçadas (ENCHTRE.DAT) do edifício montado pela ponte. Medido no TQS V26: com
«H12/40/100» fora do fabricante «EPS Unidirecional», a laje sai com HN 0 e a extração de fôrmas para."""
from tools.tqs_ponte.montar_no_tqs import completar_enchimentos, familias_do_catalogo

FABRICA = """[EPS Unidirecional]
"H12/30/100",   12.00,   26.00,   30.00,  100.00,    0.00,   18.00

[EPS LEV Unidirecional]
"H12/33/120",   12.00,   29.00,   33.00,  120.00,    0.00,   18.00
"""
OBRA = """[EPS Unidirecional        \0]
"H12/40/100\0\0      ",   12.00,   36.00,   40.00,  100.00,    0.00,   18.00
"""


def _laje(fabricante, enchimento):
    nervura = {"trelicada": True, "catalogo_tqs": [fabricante, enchimento]}
    return ("laje", "P", "L1", 1, "", (0, 0), 16.0, 0.0, 0.0, 0.0, nervura, ())


def test_familia_que_nao_tem_o_enchimento_vem_da_obra(tmp_path):
    (tmp_path / "ENCHTRE.DAT").write_text(FABRICA, encoding="latin-1")
    obra = tmp_path / "obra.dat"
    obra.write_text(OBRA, encoding="latin-1")
    ops = [_laje("EPS Unidirecional", "H12/40/100"), _laje("EPS LEV Unidirecional", "H12/33/120"),
           ("laje", "P", "L2", 2, "", (0, 0), 10.0, 0.0, 0.0, 0.0, None, ())]
    assert completar_enchimentos(tmp_path, ops, obra) == []
    familias = familias_do_catalogo((tmp_path / "ENCHTRE.DAT").read_text(encoding="latin-1"))
    assert familias["EPS Unidirecional"][1] == {"H12/40/100"}
    assert familias["EPS LEV Unidirecional"][1] == {"H12/33/120"}


def test_sem_o_catalogo_da_obra_avisa_e_nao_mexe(tmp_path):
    (tmp_path / "ENCHTRE.DAT").write_text(FABRICA, encoding="latin-1")
    ops = [_laje("EPS Unidirecional", "H12/40/100")]
    assert completar_enchimentos(tmp_path, ops, None) == ["H12/40/100 (EPS Unidirecional)"]
    assert (tmp_path / "ENCHTRE.DAT").read_text(encoding="latin-1") == FABRICA
