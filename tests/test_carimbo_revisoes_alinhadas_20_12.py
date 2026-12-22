"""20/12/2026 (Eng. Rodrigo, com o PDF da folha 001: «verifique os alinhamentos de texto no carimbo; a data da revisão
está desalinhada»): com o template do escritório, a data «19/12/2026» começava em 153,5 mm (a coluna DATA da
referência 004, linha em 151) e a linha da coluna do template fica à direita disso: a data passava por cima dela.

Oráculo à mão, num template sintético com as colunas das revisões em x = 0 / 15 / 30 / 154,6 / 175 mm (a do
escritório medida no PDF: coluna DATA de ~20,2 mm, 170 px a 8,4 px/mm):
- a data fica entre 154,6 + 1,2 e 175 − 1,2 (a data de 18,5 mm na altura 2 passa de 20,4 − 2,4 = 18,0: encolhe um pouco) e centrada: (154,6 + 175)/2 = 164,8 mm é o meio dela;
- REV «00» centrado em 0…15 (meio 7,5) e o desenhista centrado em 15…30 (meio 22,5);
- a descrição começa 3 mm depois da linha da coluna (30 + 3 = 33).
As colunas do template vêm das linhas verticais da faixa das revisões, inteiras ou em pedaços."""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import carimbo as cb
from estructo.desenho import fonte_romans as fr
from estructo.desenho import folha as fl
from estructo.desenho import template_escritorio as te
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_carimbo_p7b import _projeto

COLUNAS = (0.0, 15.0, 30.0, 154.6, 175.0)


def _template(caminho, em_pedacos=False):
    dxf = ezdxf.new("R2018")
    msp = dxf.modelspace()
    msp.add_lwpolyline([(0, 0), (175, 0), (175, 163.3), (0, 163.3)], close=True)
    base, topo_cab, passo, n = te.REVISOES
    msp.add_lwpolyline([(0, base), (175, base), (175, topo_cab + passo * n), (0, topo_cab + passo * n)], close=True)
    for x in COLUNAS[1:-1]:
        if em_pedacos:
            for k in range(n):
                msp.add_line((x, topo_cab + passo * k), (x, topo_cab + passo * (k + 1)))
            msp.add_line((x, base), (x, topo_cab))
        else:
            msp.add_line((x, base), (x, topo_cab + passo * n))
    msp.add_line((60, topo_cab + 1), (60, topo_cab + 3))            # um traço curto não é coluna
    dxf.saveas(caminho)
    return caminho


@pytest.mark.parametrize("em_pedacos", [False, True])
def test_colunas_lidas_do_template(tmp_path, monkeypatch, em_pedacos):
    monkeypatch.setenv(te.VARIAVEL, str(_template(tmp_path / te.NOME_ARQUIVO, em_pedacos)))
    assert te.colunas_das_revisoes() == pytest.approx(COLUNAS)


def test_data_e_rev_centradas_nas_colunas_do_template(tmp_path, monkeypatch):
    monkeypatch.setenv(te.VARIAVEL, str(_template(tmp_path / te.NOME_ARQUIVO)))
    projeto, ed, _ = _projeto()
    f = next(x for x in ed.folhas if x.conteudo == "Armação de fundações")
    f.data_emissao = "19/12/2026"
    c = CriteriosPranchas()
    c.modelo_carimbo = "Escritório"
    c.desenhista = "RB"
    p = fl.papel_da_folha(f, c)
    dados = cb.dados_do_carimbo(projeto, ed, f, c)
    dados["revisoes"] = [("R00", "19/12/2026", "Emissão inicial da prancha")]
    textos = [e for e in cb.desenhar(p, dados, c) if e.tipo == "texto" and e.campo in ("revisoes", "desenhista")]
    x0 = p.carimbo[0]

    def meio(e):
        return e.pontos[0][0] - x0 + fr.largura_do_texto(e.texto, e.altura) / 2
    (data,) = [e for e in textos if e.texto == "19/12/2026"]
    assert data.pontos[0][0] - x0 >= 154.6 + 1.2 - 1e-9
    assert data.pontos[0][0] - x0 + fr.largura_do_texto(data.texto, data.altura) <= 175.0 - 1.2 + 1e-9
    assert meio(data) == pytest.approx(164.8)
    (rev,) = [e for e in textos if e.texto == "00"]
    assert meio(rev) == pytest.approx(7.5)
    (des,) = [e for e in textos if e.texto == "RB"]
    assert meio(des) == pytest.approx(22.5)
    (descricao,) = [e for e in textos if e.texto.startswith("EMISSÃO")]
    assert descricao.pontos[0][0] - x0 == pytest.approx(33.0)


def test_sem_template_fica_como_a_referencia_004():
    assert te.colunas_das_revisoes() == ()
