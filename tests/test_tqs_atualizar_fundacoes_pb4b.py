"""PB.4b (T.13): a volta do TQS atualiza também as fundações e a viga alavanca do edifício original (D-1170).

Edifício do `test_tqs_ponte_fundacoes_pb2._edificio` (oráculos da ida no cabeçalho de lá): S1 sob o P1 (base 150 × 120,
topo no local (−0,10; 0), excentricidade do topo (+10; 0) cm, altura 50, rodapé 25, DFS 10); B1 sob o P2 girado 90°
(caixa local 160 × 60, 2 estacas ø30 em x = ±0,45, altura 60); VA1 da S1 ao P2, 20/60, DFS 10.

O «edifício lido do TQS» é uma cópia com ids novos; o bloco vem como o importador do LDF o monta (`importar_ldf._blocos`):
no giro do arranjo do catálogo, aqui 0° com a caixa 60 × 160 na planta e as estacas em y = ±0,45, a mesma peça.

Oráculos à mão (m no Estructo, cm no pacote):
- S1, base 150 × 120 → 160 × 130 e altura 50 → 60 no TQS: centro novo = topo + excentricidade = (−0,10 + 0,10; 0) =
  (0; 0) → contorno ±0,80 × ±0,65; altura 0,60; h0 e DFS ficam.
- S1, excentricidade (10; 0) → (20; 0): centro novo (−0,10 + 0,20; 0) = (0,10; 0) → x de −0,65 a 0,85, y ±0,60.
- B1 no TQS (planta): caixa 70 × 180 (era 60 × 160), altura 70, estacas ø35 a 105 cm. No sistema local do original (90°)
  isso é 180 × 70: contorno ±0,90 × ±0,35; estacas em x = ±0,525, ø0,35; comprimento 8 m da original mantido.
- B1 com 4 estacas no TQS: arranjo do catálogo levado ao sistema do original; 4 estacas, comprimento 8 m mantido.
- VA1 h 60 → 70 no TQS (volta como viga V<n> da planta): VA1.h = 0,70.
"""
from __future__ import annotations

import copy
import math

import pytest

from estructo.fundacoes.blocos.contrato import Estaca
from estructo.modelo import Projeto
from estructo.modelo import comandos as cmd
from estructo.modelo.elementos import BlocoEstacas, Viga, _novo_id
from estructo.tqs import atualizar_original as ao
from estructo.tqs import ida
from tests.test_tqs_ponte_fundacoes_pb2 import _edificio


def _executar(e, dif):
    proj = Projeto()
    proj.edificios.append(e)
    h = cmd.Historico(proj)
    h.executar(dif)
    return h


def _montado(e):
    """Cópia com ids novos; VA1 como viga comum (o TQS não tem viga alavanca); B1 no giro do arranjo do importador."""
    m = copy.deepcopy(e)
    m.id = _novo_id()
    mapa = {}
    for p in m.pilares:
        mapa[p.id] = p.id = _novo_id()
    fund = m.pavimentos[0]
    for p in m.pavimentos:
        for x in (*p.vigas, *p.lajes, *p.sapatas, *p.blocos):
            x.id = _novo_id()
        for x in (*p.sapatas, *p.blocos):
            x.pilares = [mapa[i] for i in x.pilares]
    pontos = next(v for v in ida.pacote(e)["plantas"][0]["vigas"] if v["nome"] == "VA1")["pontos"]
    va = fund.vigas_alavanca.pop()
    fund.vigas.append(Viga("V9", b=va.b, h=va.h, dfs=va.desnivel_topo,
                           pontos=[(x / 100, y / 100) for x, y in pontos]))
    b1 = fund.blocos[0]
    b1.angulo = 0.0
    b1.contorno = [(-0.30, -0.80), (0.30, -0.80), (0.30, 0.80), (-0.30, 0.80)]
    b1.estacas = [Estaca("E1", 0.0, -0.45, 0.30), Estaca("E2", 0.0, 0.45, 0.30)]
    b1.embutimento = 0.05
    return m


def _plano(e, montado):
    return ao.planejar(e, ida.pacote(e), ida.pacote(montado), montado)


def _so(e, tipo):
    return getattr(e.pavimentos[0], tipo)[0]


def test_sem_mudanca_no_tqs_fundacoes_intactas_mesmo_com_o_giro_do_importador():
    e = _edificio()
    plano = _plano(e, _montado(e))
    assert plano.diferenca.vazia, plano.linhas
    assert plano.conflitos == 0


def test_sapata_base_e_altura_mudadas_no_tqs():
    e = _edificio()
    m = _montado(e)
    s = _so(m, "sapatas")
    s.contorno = [(-0.80, -0.65), (0.80, -0.65), (0.80, 0.65), (-0.80, 0.65)]
    s.altura = 0.60
    plano = _plano(e, m)
    _executar(e, plano.diferenca)
    s1 = _so(e, "sapatas")
    assert sorted(s1.contorno) == sorted([(-0.80, -0.65), (0.80, -0.65), (0.80, 0.65), (-0.80, 0.65)])
    assert s1.altura == pytest.approx(0.60)
    assert (s1.altura_borda, s1.desnivel_topo, s1.origem) == (pytest.approx(0.25), pytest.approx(0.10), (1.20, 2.20))
    textos = [t for r, t in plano.linhas if r == "Muda"]
    assert any("sapata S1: base (cm) 150 × 120 → 160 × 130" in t for t in textos)


def test_sapata_excentricidade_mudada_no_tqs():
    e = _edificio()
    m = _montado(e)
    s = _so(m, "sapatas")
    s.contorno = [(x + 0.10, y) for x, y in s.contorno]          # base deslocada 10 cm em x em relação ao topo
    plano = _plano(e, m)
    _executar(e, plano.diferenca)
    xs = sorted({round(x, 6) for x, _ in _so(e, "sapatas").contorno})
    assert xs == [pytest.approx(-0.65), pytest.approx(0.85)]


def test_bloco_caixa_altura_diametro_e_espacamento_no_sistema_do_original():
    e = _edificio()
    m = _montado(e)
    b = _so(m, "blocos")
    b.contorno = [(-0.35, -0.90), (0.35, -0.90), (0.35, 0.90), (-0.35, 0.90)]
    b.altura = 0.70
    b.estacas = [Estaca("E1", 0.0, -0.525, 0.35), Estaca("E2", 0.0, 0.525, 0.35)]
    plano = _plano(e, m)
    assert plano.conflitos == 0
    _executar(e, plano.diferenca)
    b1 = _so(e, "blocos")
    assert sorted(b1.contorno) == sorted([(-0.90, -0.35), (0.90, -0.35), (0.90, 0.35), (-0.90, 0.35)])
    assert b1.altura == pytest.approx(0.70) and b1.angulo == pytest.approx(math.pi / 2)
    assert sorted((e_.x, e_.y) for e_ in b1.estacas) == [(pytest.approx(-0.525), 0.0), (pytest.approx(0.525), 0.0)]
    assert all(e_.diametro == pytest.approx(0.35) and e_.comprimento == 8.0 for e_ in b1.estacas)
    assert b1.embutimento == pytest.approx(0.05)                 # não vem no LDF: fica o do Estructo


def test_bloco_com_outro_numero_de_estacas():
    e = _edificio()
    m = _montado(e)
    b = _so(m, "blocos")
    b.contorno = [(-0.80, -0.80), (0.80, -0.80), (0.80, 0.80), (-0.80, 0.80)]
    b.estacas = [Estaca(f"E{k}", x, y, 0.30) for k, (x, y) in enumerate(
        ((-0.45, -0.45), (0.45, -0.45), (0.45, 0.45), (-0.45, 0.45)), 1)]
    b.arranjo = "4"
    plano = _plano(e, m)
    _executar(e, plano.diferenca)
    b1 = _so(e, "blocos")
    assert len(b1.estacas) == 4 and all(e_.comprimento == 8.0 for e_ in b1.estacas)
    assert sorted((round(e_.x, 6), round(e_.y, 6)) for e_ in b1.estacas) == [
        (-0.45, -0.45), (-0.45, 0.45), (0.45, -0.45), (0.45, 0.45)]
    assert any(r == "Aviso" and "confira as posições" in t for r, t in plano.linhas)


def test_bloco_tres_vias_conflito_fica_o_do_estructo():
    e = _edificio()
    base = ida.pacote(e)
    m = _montado(e)
    _so(m, "blocos").altura = 0.70
    _so(e, "blocos").altura = 0.65                             # o usuário mexeu depois do envio
    plano = ao.planejar(e, base, ida.pacote(m), m)
    assert plano.conflitos == 1
    _executar(e, plano.diferenca)
    assert _so(e, "blocos").altura == pytest.approx(0.65)


def test_viga_alavanca_com_outra_altura_no_tqs_e_um_desfazer():
    e = _edificio()
    m = _montado(e)
    next(v for v in m.pavimentos[0].vigas if v.nome == "V9").h = 0.70
    plano = _plano(e, m)
    assert not plano.diferenca.criados and not plano.diferenca.apagados
    h = _executar(e, plano.diferenca)
    assert _so(e, "vigas_alavanca").h == pytest.approx(0.70)
    h.desfazer()
    assert _so(e, "vigas_alavanca").h == pytest.approx(0.60)


def test_fundacao_apagada_e_nova_no_tqs():
    e = _edificio()
    m = _montado(e)
    fund = m.pavimentos[0]
    fund.sapatas.clear()
    fund.blocos.clear()
    p1 = next(p for p in m.pilares if p.nome == "P1")
    fund.blocos.append(BlocoEstacas("B2", origem=(1.10, 2.20), contorno=[(-0.30, -0.30), (0.30, -0.30), (0.30, 0.30),
                                                                         (-0.30, 0.30)], altura=0.50,
                                    estacas=[Estaca("E1", 0.0, 0.0, 0.30)], pilares=[p1.id], arranjo="1"))
    plano = _plano(e, m)
    # B1 apagado; S1 também saiu do TQS, mas a VA1 depende dela: fica, com a linha (revisão PB.4b)
    assert [x.objeto.nome for x in plano.diferenca.apagados] == ["B1"]
    assert any(r == "Fica" and "sapata S1" in t and "VA1" in t for r, t in plano.linhas)
    criado = [x for x in plano.diferenca.criados if x.tipo == "BlocoEstacas"]
    assert [x.objeto.nome for x in criado] == ["B2"]
    assert criado[0].objeto.pilares == [next(p.id for p in e.pilares if p.nome == "P1")]
    assert plano.sem_apagar().apagados == ()


def test_sapata_que_andou_com_o_pilar_no_tqs():
    e = _edificio()
    m = _montado(e)
    p1 = next(p for p in m.pilares if p.nome == "P1")
    p1.x += 0.10
    _so(m, "sapatas").origem = (1.30, 2.20)
    plano = _plano(e, m)
    _executar(e, plano.diferenca)
    assert _so(e, "sapatas").origem == (pytest.approx(1.30), pytest.approx(2.20))


def test_bloco_pelo_ldf_do_tqs():
    """Pelo importador do LDF (dados do Mod-Padrão de `test_tqs_blocos_ldf`): no TQS, B1 passou de R 135/60, H 50,
    estacas a 75 cm para R 150/60, H 60, estacas a 90 cm. Original = o edifício importado antes da mudança. Oráculo:
    contorno ±0,75 × ±0,30, altura 0,60, estacas em x = ±0,45; o B4 (triângulo, polígono do TQS) não mudou."""
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    from tests import test_tqs_blocos_ldf as tb

    def edificio(texto):
        plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(texto, 9.80665)),
                   PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(tb.TOPO, 9.80665))]
        return edificio_de_ldf("T", plantas, 25.0)[0]
    e = edificio(tb.BASE)
    novo = tb.DADOS_B1.replace("135.00 60.00 50.00 2 0 25.00 5.00 75.00", "150.00 60.00 60.00 2 0 25.00 5.00 90.00")
    texto = tb.BASE.replace(tb.DADOS_B1, novo).replace("P9001 R 135.000/60.000 BASE 67.500000",
                                                         "P9001 R 150.000/60.000 BASE 75.000000")
    m = edificio(texto)
    plano = _plano(e, m)
    assert plano.conflitos == 0 and not plano.diferenca.criados and not plano.diferenca.apagados, plano.linhas
    _executar(e, plano.diferenca)
    b1 = next(b for b in e.pavimentos[0].blocos if b.nome == "B1")
    assert sorted(b1.contorno) == sorted([(-0.75, -0.30), (0.75, -0.30), (0.75, 0.30), (-0.75, 0.30)])
    assert b1.altura == pytest.approx(0.60)
    assert sorted(round(s.x, 6) for s in b1.estacas) == [-0.45, 0.45]
    assert len([x for x in plano.diferenca.alterados if x.objeto is None and x.depois.nome == "B4"]) == 0


def test_bloco_que_andou_e_mudou_o_numero_de_estacas_nao_desloca_duas_vezes():
    """Revisão PB.4b: P2 e B1 andam 10 cm em x no TQS e o bloco passa a 4 estacas em ±0,45 (planta, centradas no
    bloco). Oráculo: origem (5,10; 0); estacas na planta em x = 5,10 ± 0,45 = 4,65 e 5,55 (e não 4,75 e 5,65)."""
    e = _edificio()
    m = _montado(e)
    next(p for p in m.pilares if p.nome == "P2").x += 0.10
    b = _so(m, "blocos")
    b.origem = (5.10, 0.0)
    b.contorno = [(-0.80, -0.80), (0.80, -0.80), (0.80, 0.80), (-0.80, 0.80)]
    b.estacas = [Estaca(f"E{k}", x, y, 0.30) for k, (x, y) in enumerate(
        ((-0.45, -0.45), (0.45, -0.45), (0.45, 0.45), (-0.45, 0.45)), 1)]
    plano = _plano(e, m)
    _executar(e, plano.diferenca)
    b1 = _so(e, "blocos")
    assert b1.origem == (pytest.approx(5.10), pytest.approx(0.0, abs=1e-9))
    xs = sorted({round(ida._planta_de((s.x, s.y), b1.origem, b1.angulo)[0], 6) for s in b1.estacas})
    assert xs == [pytest.approx(4.65), pytest.approx(5.55)]


def test_sapata_girada_no_tqs_fica_com_a_linha():
    e = _edificio()
    m = _montado(e)
    _so(m, "sapatas").angulo = math.radians(30.0)
    plano = _plano(e, m)
    assert not any(x.objeto is None and x.id == _so(e, "sapatas").id for x in plano.diferenca.alterados)
    assert any(r == "Fica" and "girada 30°" in t for r, t in plano.linhas)


def test_bloco_triangular_do_tqs_nao_acusa_caixa_nem_espacamento():
    """Rodada PB.4b (EST-PB4B, D-1171): o B2 de 3 estacas em triângulo (150 × 137,94 no Estructo, estacas a 90 cm) voltou
    com o polígono chanfrado do TQS (caixa 159,28 × 137,94) e SX 80,72 / SY 90. Oráculo: nenhuma mudança no B2; com o
    comprimento 10 → 12 m no TQS, só o comprimento muda (1200 cm)."""
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    from tools.edificio_teste_tqs import projeto_teste
    e = projeto_teste(sem_perda=True).edificios[0]
    fund = e.pavimentos[0]
    fund.sapatas.clear()
    fund.vigas_alavanca.clear()
    fund.blocos[:] = [b for b in fund.blocos if b.nome == "B2"]
    p13 = next(p for p in e.pilares if p.nome == "P13")
    assert (p13.x, p13.y) == (10.0, 10.0)

    def ldf(comp):
        return f"""GEOMETRIA
 1 1000.0, 1000.0
  P13 1 NAS AP8004
  P8004 'B2' 1 FUNDACAO RP13
FIM
DIMENSOES
  P13 R 30.000/30.000 BASE 15.000000,15.000000 HFUN 60.000
  P8004 G 937.68,944.02; 1062.32,944.02; 1079.64,974.02; 1017.32,1081.96; 982.68,1081.96; 920.36,974.02; BASE 1000.0,1000.0 FUNDACAO 1 0 0.0 0.0 1 150.00 129.90 60.00 3 1 30.00 5.00 80.72 90.00 30.00 {comp} 0.000 2.700 0.792
FIM
"""
    topo = "GEOMETRIA\n 1 1000.0, 1000.0\n  P13 1 MOR\nFIM\nDIMENSOES\n  P13 R 30.000/30.000 BASE 15.000000,15.000000\nFIM\n"

    def montado(comp):
        plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(ldf(comp), 9.80665)),
                   PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(topo, 9.80665))]
        return edificio_de_ldf("T", plantas, 30.0)[0]
    base = ida.pacote(e)
    m = montado("1000.00")
    plano = ao.planejar(e, base, ida.pacote(m), m)
    b2 = [t for r, t in plano.linhas if "bloco B2" in t]
    assert not [t for r, t in plano.linhas if r == "Muda" and "bloco B2" in t], b2
    assert any("contorno poligonal do TQS" in t for t in b2)
    m = montado("1200.00")
    plano = ao.planejar(e, base, ida.pacote(m), m)
    assert [t for r, t in plano.linhas if r == "Muda" and "bloco B2" in t] == [
        "Fundação, bloco B2: comprimento das estacas (cm) 1000 → 1200"]
    _executar(e, plano.diferenca)
    assert all(s.comprimento == pytest.approx(12.0) for s in fund.blocos[0].estacas)
