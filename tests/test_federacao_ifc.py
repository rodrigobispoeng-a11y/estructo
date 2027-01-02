"""Federação BIM (28/11/2026): origem da arquitetura na importação e interferências estrutura × instalações.

Oráculos à mão.
- Origem: arquitetura com IfcMapConversion E = 1000, N = 2000, rotação 0; projeto com origem compartilhada (1010,
  2005), rotação 0 → ponto (12, 7, 0) da arquitetura = (1012, 2007) no compartilhado = (2, 2, 0) no projeto. Com o
  projeto girado 90° na mesma origem (1000, 2000): (12, 7) → R(−90°)·(12, 7) = (7, −12).
- Interferência: viga 0,2 × 0,5 m de x = 0 a 4 (y de 0 a 0,2, z de 2,5 a 3,0). Tubo (caixa 0,1 × 0,1) de y = −1 a 1
  em x = 2, z = 2,7 a 2,8: atravessa a viga, ponto médio em (2, 0,1, 2,75), profundidade 0,1 (a meia largura menos 0;
  o centro da viga está a 0,1 das faces laterais). Tubo ao lado (x = 5) e tubo encostado por baixo (z de 2,4 a 2,5,
  toque na face) não interferem.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

ifcopenshell = pytest.importorskip("ifcopenshell")

from estructo.bim.exportar_ifc import Georreferencia, exportar_ifc  # noqa: E402
from estructo.bim.interferencias import interferencias  # noqa: E402
from estructo.bim.leitura_ifc import MalhaIFC, conversao_do_arquivo, ler_ifc, para_o_projeto  # noqa: E402
from estructo.geometria.solidos import Prisma  # noqa: E402


def _caixa(nome, x0, y0, z0, x1, y1, z1, classe="IfcPipeSegment"):
    v = np.array([(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], float)
    t = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6),
                  (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])
    return MalhaIFC(classe, nome, "g-" + nome, v, t)


def test_conversao_lida_e_aplicada(tmp_path):
    caminho = tmp_path / "arq.ifc"
    p = Prisma("P1:t:1", "P1", "Pilar", "t", 1, ((12, 7), (12.2, 7), (12.2, 7.2), (12, 7.2)), z0=0.0, z1=3.0)
    exportar_ifc([p], caminho, georreferencia=Georreferencia(1000.0, 2000.0, 0.0, 0.0))
    origem = conversao_do_arquivo(str(caminho))
    assert (origem.origem_x, origem.origem_y, origem.rotacao) == pytest.approx((1000.0, 2000.0, 0.0))
    m = ler_ifc(str(caminho), destino=Georreferencia(1010.0, 2005.0, 0.0, 0.0))[0]
    assert m.vertices.min(axis=0) == pytest.approx((2.0, 2.0, 0.0), abs=1e-6)
    sem = ler_ifc(str(caminho))[0]
    assert sem.vertices.min(axis=0) == pytest.approx((12.0, 7.0, 0.0), abs=1e-6)


def test_rotacao_do_projeto():
    m = MalhaIFC("IfcWall", "w", "g", np.array([(12.0, 7.0, 1.0)]), np.zeros((0, 3), int))
    r = para_o_projeto(m, Georreferencia(1000.0, 2000.0, 0.0, 0.0), Georreferencia(1000.0, 2000.0, math.pi / 2, 0.0))
    assert r.vertices[0] == pytest.approx((7.0, -12.0, 1.0))


def test_tubo_atravessando_a_viga():
    viga = Prisma("V1:t:1", "V1", "Viga", "t", 1, ((0, 0), (4, 0), (4, 0.2), (0, 0.2)), z0=2.5, z1=3.0)
    tubos = [_caixa("cruza", 1.95, -1, 2.7, 2.05, 1, 2.8), _caixa("lado", 4.95, -1, 2.7, 5.05, 1, 2.8),
             _caixa("encosta", 1.95, -1, 2.4, 2.05, 1, 2.5)]
    r = interferencias([viga], tubos)
    assert [i.ifc_nome for i in r] == ["cruza"]
    assert r[0].ponto[0] == pytest.approx(2.0, abs=0.01) and r[0].ponto[2] == pytest.approx(2.75, abs=0.01)
    assert r[0].ponto[1] == pytest.approx(0.1, abs=0.02) and r[0].profundidade == pytest.approx(0.1, abs=0.01)


def test_anotacoes_sem_repetir():
    """Uma anotação por par novo, na disciplina do IFC; rodar de novo com as existentes não repete."""
    from estructo.bim.interferencias import anotacoes
    viga = Prisma("V1:t:1", "V1", "Viga", "t", 1, ((0, 0), (4, 0), (4, 0.2), (0, 0.2)), z0=2.5, z1=3.0)
    achados = interferencias([viga], [_caixa("Tubo 50", 1.95, -1, 2.7, 2.05, 1, 2.8)])
    a = anotacoes(achados, "EST × HID", {"V1": "V1"})
    assert len(a) == 1 and a[0].disciplina == "EST × HID" and a[0].elemento == "V1"
    assert a[0].titulo == "Interferência V1 × Tubo 50" and a[0].marcacoes[0].pontos[0][0] == pytest.approx(2.0, abs=0.01)
    assert anotacoes(achados, "EST × HID", {"V1": "V1"}, existentes=a) == []


def test_botao_interferencias(qtbot, tmp_path):
    """O botão cria as anotações: tubo de hidráulica atravessando o 1º pilar do edifício-exemplo."""
    from estructo.cena3d import Cena3D
    from estructo.modelo import arquivo
    from estructo.modelo.modelos_ifc import novo_modelo
    from estructo_ui.dicas_botoes import DICAS_BOTOES
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    e = jp.projeto.edificios[0]
    assert jp.registro.implementado("bim.interferencias") and DICAS_BOTOES["bim.interferencias"]
    cena = Cena3D()
    cena.carregar(e)
    pilar = next(p for p in cena.exibidos.values() if p.tipo == "Pilar")
    c = np.asarray(pilar.contorno, float)
    cx, cy, zm = *(c.min(axis=0) + c.max(axis=0)) / 2, (pilar.z0 + pilar.z1) / 2
    tubo = tmp_path / "hid.ifc"
    tp = Prisma("T:t:1", "T", "Tubo", pilar.pavimento_id, 1,
                ((cx - 2, cy - 0.03), (cx + 2, cy - 0.03), (cx + 2, cy + 0.03), (cx - 2, cy + 0.03)),
                z0=zm - 0.03, z1=zm + 0.03)
    exportar_ifc([tp], tubo, nomes={"T": "Tubo 50"})
    e.modelos_ifc = [novo_modelo(str(tubo), "EST × HID", "hid")]
    antes = len(e.anotacoes)
    jp.perguntar_criar_furos = lambda _n: False
    assert jp.verificar_interferencias(e) >= 1
    assert any(a.disciplina == "EST × HID" and "Tubo 50" in a.titulo for a in e.anotacoes[antes:])


def test_furo_sugerido_na_viga():
    """D-932. Oráculo à mão: viga V1 com eixo de (0; 0,1) a (4; 0,1), sólido 0,2 × 0,5 (z de 2,5 a 3,0, meio 2,75).
    Tubo horizontal de seção 0,10 × 0,10 em x = 2 (cruzando em y), centro em z = 2,70. Furo: posição 2,0 m, circular,
    ø = 0,10 + 0,05 = 0,15 m, referência «Eixo», distância 2,70 − 2,75 = −0,05 m. Tubo vertical na mesma viga: aviso,
    sem furo."""
    from types import SimpleNamespace as NS

    from estructo.bim.interferencias import furos_sugeridos
    viga = Prisma("V1:t:1", "V1", "Viga", "t", 1, ((0, 0), (4, 0), (4, 0.2), (0, 0.2)), z0=2.5, z1=3.0)
    modelo_viga = NS(id="V1", nome="V1", pontos=[(0.0, 0.1), (4.0, 0.1)], b=0.2, excentricidade=0.0)
    edificio = NS(pavimentos=[NS(id="t", vigas=[modelo_viga], furos_viga=[])])
    tubo = _caixa("Tubo 100", 1.95, -1, 2.65, 2.05, 1, 2.75)
    vertical = _caixa("Prumada", 3.0, 0.05, 1.0, 3.1, 0.15, 4.0)
    achados = interferencias([viga], [tubo, vertical])
    pares, avisos = furos_sugeridos(achados, edificio, [tubo, vertical], [viga])
    assert len(pares) == 1 and len(avisos) == 1 and "vertical" in avisos[0]
    pav, f = pares[0]
    assert pav == "t" and (f.viga_id, f.formato, f.referencia, f.nome) == ("V1", "Circular", "Eixo", "F1")
    assert (f.posicao, f.largura, f.distancia) == pytest.approx((2.0, 0.15, -0.05))
    edificio.pavimentos[0].furos_viga.append(f)             # MA.4: rodar de novo não cria outro furo no mesmo lugar
    assert furos_sugeridos(achados, edificio, [tubo, vertical], [viga])[0] == []


def test_mesma_peca_em_dois_pavimentos_e_duas_interferencias():
    """MA.4: a prumada que atravessa a L1 do Superior e a L1 da Cobertura gera duas anotações; antes a segunda sumia."""
    from estructo.bim.interferencias import anotacoes
    q = ((0, 0), (4, 0), (4, 3), (0, 3))
    lajes = [Prisma("a:s:1", "a", "Laje", "s", 1, q, z0=2.88, z1=3.0), Prisma("b:c:1", "b", "Laje", "c", 1, q, z0=5.88, z1=6.0)]
    achados = interferencias(lajes, [_caixa("Prumada 100", 1.95, 0.95, 0, 2.05, 1.05, 6.5)])
    nomes, pavs = {"a": "L1", "b": "L1"}, {"a:s:1": "s", "b:c:1": "c"}
    a = anotacoes(achados, "EST × HID", nomes, pavimentos=pavs)
    assert [(x.elemento, x.pavimento_id) for x in a] == [("L1", "s"), ("L1", "c")]
    assert anotacoes(achados, "EST × HID", nomes, existentes=a, pavimentos=pavs) == []
    assert [x.pavimento_id for x in anotacoes(achados, "EST × HID", nomes, existentes=a[:1], pavimentos=pavs)] == ["c"]
