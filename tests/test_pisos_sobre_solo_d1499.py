"""D-1499 (10/12/2026, OBRA-7 Térreo): painel sem laje que é piso sobre o solo não leva o X de vazio na fôrma.

O TQS desenha o X em todo painel fechado por vigas e sem laje; o escritório apaga à mão os dos pisos sobre o solo e
deixa os da rampa e dos poços. Na importação, o painel sem nenhuma linha de X da fôrma editada (`FOR<nnnn>-EDITADO`)
vira piso sobre o solo.

Oráculo à mão: dois painéis pelos eixos das vigas, A de (0; 0) a (4; 3) e B de (4; 0) a (8; 3), nenhum com laje. A
fôrma editada tem o X só em B (as duas diagonais de B; meios em (6; 1,5)). Logo A é piso sobre o solo: o ponto
interno de A entra em `pisos_sobre_solo` e só B continua com o X."""
from pathlib import Path

import pytest

from estructo import planta as pl
from estructo.tqs import formas_dxf as fd
from estructo.tqs import pisos_solo as ps


def _viga(nome, a, b):
    x0, y0 = min(a[0], b[0]) - 0.07, min(a[1], b[1]) - 0.07
    x1, y1 = max(a[0], b[0]) + 0.07, max(a[1], b[1]) + 0.07
    return pl.Figura(nome, "Viga", nome, (((x0, y0), (x1, y0), (x1, y1), (x0, y1)),), eixo=(a, b))


def _figuras():
    return [_viga("V1", (0, 0), (8, 0)), _viga("V2", (0, 3), (8, 3)), _viga("V3", (0, 0), (0, 3)),
            _viga("V4", (4, 0), (4, 3)), _viga("V5", (8, 0), (8, 3))]


def _caixa(c):
    return (min(p[0] for p in c), min(p[1] for p in c), max(p[0] for p in c), max(p[1] for p in c))


def test_painel_sem_x_na_forma_editada_vira_piso_sobre_o_solo():
    figs = _figuras()
    vazios = pl.vazios(figs)
    assert sorted(_caixa(c) for c in vazios) == [(0, 0, 4, 3), (4, 0, 8, 3)]
    x_de_b = [((4.07, 0.07), (7.93, 2.93)), ((4.07, 2.93), (7.93, 0.07))]
    pontos = ps.pontos_de_piso_sobre_solo(vazios, x_de_b)
    assert len(pontos) == 1
    x, y = pontos[0]
    assert 0 < x < 4 and 0 < y < 3
    com_x = pl.vazios_com_x(figs, pontos)
    assert [_caixa(c) for c in com_x] == [(4, 0, 8, 3)]
    assert len(pl.vazios(figs)) == 2          # o painel continua vazio (o clique nele ainda lança a laje)


def test_sem_pisos_sobre_solo_todo_painel_sem_laje_tem_x():
    assert len(pl.vazios_com_x(_figuras(), ())) == 2


def test_linhas_do_x_no_nivel_241_sao_lidas_em_metros():
    entidades = [fd.EntidadeForma("VAZIOS", "LINE", ((407.0, 7.0), (793.0, 293.0))),
                 fd.EntidadeForma("241", "LINE", ((407.0, 293.0), (793.0, 7.0)))]
    formas = fd.formas_das_entidades(entidades)
    lidas = [tuple(c for q in seg for c in q) for seg in formas.vazios]
    assert lidas == [pytest.approx((4.07, 0.07, 7.93, 2.93)), pytest.approx((4.07, 2.93, 7.93, 0.07))]
    assert formas.secoes_superiores == ()


def test_forma_editada_prefere_o_editado_e_ignora_a_locacao(tmp_path: Path):
    for nome in ("FOR0004.DWG", "101-X-PLA-FOR-LOC-R00.DXF"):
        (tmp_path / nome).write_bytes(b"")
    assert ps.forma_editada(tmp_path) is None
    (tmp_path / "101-X-PLA-FOR-TER-R00.DXF").write_bytes(b"")
    assert ps.forma_editada(tmp_path).name == "101-X-PLA-FOR-TER-R00.DXF"
    (tmp_path / "FOR0004-EDITADO.DWG").write_bytes(b"")
    assert ps.forma_editada(tmp_path).name == "FOR0004-EDITADO.DWG"
