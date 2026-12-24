"""PB.5 (T.13, ponte completa e sem perda): seção e DFS por trecho, rampa, carga em trecho, furo em viga, abertura em
laje e pilar inclinado na ida (`estructo.tqs.ida`) e no plano da montagem (`tools/tqs_ponte/montar_no_tqs.py`).

Oráculos à mão, nas unidades do Modelador (cm, tf; 1 tf = 9,80665 kN, D-17):
- Viga em L pelo eixo (0; 0) → (4; 0) → (4; 3) m, 20/50; o trecho 2 com 20/60 e DFS 10 cm. No TQS, a interseção com
  outra viga em (400; 150) parte o trecho 2 em dois: nós (0; 0), (400; 0), (400; 150), (400; 300) → os trechos 2 e 3
  do TQS (índices 1 e 2) ficam com 20/60 DFS 10; o 1 (índice 0) fica com a seção geral.
- Carga de 9,80665 kN/m = 1 tf/m no trecho de 3,0 a 5,0 m do eixo: o eixo dobra em 4,0 m, então são duas retas,
  (300; 0) → (400; 0) e (400; 0) → (400; 100).
- Furo retangular 20 × 15 cm na posição 1,0 m, referência Base a 10 cm numa viga de h = 50: topo do furo a
  50 − 10 − 15 = 25 cm do topo da viga. Furo circular Ø10 na referência Eixo a 5 cm (centro acima do meio da
  altura): 50/2 − 5 − 10/2 = 15 cm. Viga alinhada pela face inferior com b = 20 (centroide 10 cm acima da linha
  lançada (0; 0) → (5; 0)): centro do furo em planta (100; 10), sobre o eixo do TQS.
- Pilar 20 × 20 inclinado, da Fundação (z = 0) à Cobertura (z = 6 m), topo deslocado 60 cm em x: no Tipo (z = 3)
  o ponto de inserção anda 60 × 3/6 = 30 cm. Seções: Fundação (0; 0), Tipo (30; 0), Cobertura (60; 0).
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo.elementos import Abertura, CargaAplicada, FuroViga, LancePilar, Laje, Pilar, Viga
from estructo.tqs import ida

_ARQ = Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte" / "montar_no_tqs.py"
_spec = importlib.util.spec_from_file_location("montar_no_tqs_pb5", _ARQ)
mt = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = mt
_spec.loader.exec_module(mt)


def _edificio(*vigas, furos=(), aberturas=(), lajes=()):
    fund = Pavimento("Fundação", cota=0.0, pe_direito=0.0, tipo="Fundação")
    tipo = Pavimento("Tipo", cota=3.0, pe_direito=3.0, tipo="Tipo")
    tipo.vigas.extend(vigas)
    tipo.furos_viga.extend(furos)
    tipo.aberturas.extend(aberturas)
    tipo.lajes.extend(lajes)
    return Edificio("PB5", pavimentos=[fund, tipo])


def _pacote(e):
    return json.loads(json.dumps(ida.pacote(e)))


def _viga_l():
    return Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)],
                secoes_trecho=[{"trecho": 1, "b": 0.20, "h": 0.60, "dfs": 0.10}])


def test_secao_e_dfs_por_trecho_vao_pela_api_sem_aviso_de_mao():
    pac = _pacote(_edificio(_viga_l()))
    v = pac["plantas"][1]["vigas"][0]
    assert v["trechos"] == [{"trecho": 0, "b": 20.0, "h": 50.0, "dfs": 0.0},
                            {"trecho": 1, "b": 20.0, "h": 60.0, "dfs": 10.0}]
    ops, avisos = mt.plano(pac)
    assert ("viga_trechos", "Tipo", "V1", ((0.0, 0.0), (400.0, 0.0), (400.0, 300.0)), ((1, 20.0, 60.0, 10.0, 0.0),)) in ops
    assert not any("à mão" in a and "V1" in a for a in [*avisos, *pac["avisos"]])


def test_trechos_do_tqs_casados_pelo_meio_com_os_nos_das_intersecoes():
    pontos = ((0.0, 0.0), (400.0, 0.0), (400.0, 300.0))
    nos = [(0.0, 0.0), (400.0, 0.0), (400.0, 150.0), (400.0, 300.0)]
    assert mt.geometria_por_no(pontos, ((1, 20.0, 60.0, 10.0, 0.0),), nos) == [(1, 20.0, 60.0, 10.0, 0.0), (2, 20.0, 60.0, 10.0, 0.0)]
    # guardada no outro sentido pelo TQS: os mesmos trechos físicos
    assert mt.geometria_por_no(pontos, ((1, 20.0, 60.0, 10.0, 0.0),), nos[::-1]) == [(0, 20.0, 60.0, 10.0, 0.0),
                                                                                (1, 20.0, 60.0, 10.0, 0.0)]


def test_carga_em_trecho_vira_carga_linear_partida_no_vertice():
    v = _viga_l()
    v.secoes_trecho = []
    v.cargas.append(CargaAplicada(valor=9.80665, trecho=(3.0, 5.0)))
    pac = _pacote(_edificio(v))
    ops, avisos = mt.plano(pac)
    lin = [op for op in ops if op[0] == "carga_linear"]
    assert [(op[2], op[3]) for op in lin] == [((300.0, 0.0), (400.0, 0.0)), ((400.0, 0.0), (400.0, 100.0))]
    assert all(op[4] == pytest.approx(1.0) and op[5] == 0.0 for op in lin)
    viga = next(op for op in ops if op[0] == "viga")
    assert (viga[9], viga[10]) == (0.0, 0.0)                     # a carga do trecho não entra na viga inteira
    assert not any("carga em trecho" in a for a in avisos)


def test_rampa_vai_horizontal_com_o_dfs_do_fim_na_secao_variavel_e_aviso():
    v = Viga("V2", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)], dfs=0.0, dfs_fim=0.30)
    ops, avisos = mt.plano(_pacote(_edificio(v)))
    assert ("viga_rampa", "Tipo", "V2", 20.0, 50.0, 0.0, 30.0) in ops
    viga = next(op for op in ops if op[0] == "viga")
    assert viga[8] == 0.0                                         # DFS do início na viga
    assert any("V2: viga inclinada" in a and "D-1172" in a for a in avisos)


def test_furos_de_viga_com_o_topo_do_furo_e_o_centro_no_eixo_do_tqs():
    v = Viga("V3", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)], alinhamento="Face inferior")
    f1 = FuroViga("F1", viga_id=v.id, posicao=1.0, largura=0.20, altura=0.15, referencia="Base", distancia=0.10)
    f2 = FuroViga("F2", viga_id=v.id, posicao=2.0, formato="Circular", largura=0.10, referencia="Eixo",
                  distancia=0.05)
    pac = _pacote(_edificio(v, furos=[f1, f2]))
    a, b = pac["plantas"][1]["furos_viga"]
    assert (a["centro"], a["largura"], a["altura"], a["topo"]) == ([100.0, 10.0], 20.0, 15.0, 25.0)
    assert (b["centro"], b["altura"], b["topo"]) == ([200.0, 10.0], 10.0, 15.0)
    ops, _ = mt.plano(pac)
    assert ("furo_viga", "Tipo", "V3", "F1", (100.0, 10.0), 20.0, 15.0, 25.0, 0) in ops
    assert ("furo_viga", "Tipo", "V3", "F2", (200.0, 10.0), 10.0, 10.0, 15.0, 1) in ops
    assert not any("furos viga" in x for x in pac["avisos"])


def test_abertura_da_laje_vai_como_furo_de_laje():
    laje = Laje("L1", contorno=[(0, 0), (5, 0), (5, 4), (0, 4)], espessura=0.12)
    ab = Abertura("A1", laje_id=laje.id, contorno=[(1.0, 1.0), (1.6, 1.0), (1.6, 1.8), (1.0, 1.8)])
    pac = _pacote(_edificio(lajes=[laje], aberturas=[ab]))
    assert pac["plantas"][1]["aberturas"] == [{"id": ab.id, "nome": "A1", "laje": "L1", "tipo": "Shaft",
                                               "contorno": [[100.0, 100.0], [160.0, 100.0], [160.0, 180.0],
                                                            [100.0, 180.0]]}]
    ops, _ = mt.plano(pac)
    assert ("furo", "Tipo", "L1 (abertura A1)",
            ((100.0, 100.0), (160.0, 100.0), (160.0, 180.0), (100.0, 180.0))) in ops
    assert not any("aberturas fora" in x for x in pac["avisos"])


def test_pilar_inclinado_uma_secao_por_planta_no_ponto_do_nivel():
    from estructo.modelo import pilar_inclinado
    fund = Pavimento("Fundação", cota=0.0, pe_direito=0.0, tipo="Fundação")
    tipo = Pavimento("Tipo", cota=3.0, pe_direito=3.0, tipo="Tipo")
    cob = Pavimento("Cobertura", cota=6.0, pe_direito=3.0, tipo="Cobertura")
    e = Edificio("PB5", pavimentos=[fund, tipo, cob])
    p = Pilar("P1", x=0.0, y=0.0, insercao="Centro", nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id,
              lances=[LancePilar(tipo.id, 0.20, 0.20), LancePilar(cob.id, 0.20, 0.20)], inclinado=True,
              topo_dx=0.60)
    e.pilares.append(p)
    pilar_inclinado.atualizar(e, p)
    pac = _pacote(e)
    pil = pac["pilares"][0]
    assert [lc["centro"] for lc in pil["lances"]] == [[30.0, 0.0], [60.0, 0.0]]
    assert pil["inclinado"] == {"topo_dx": 60.0, "topo_dy": 0.0, "base": [0.0, 0.0]}
    assert [lc["b"] for lc in pil["lances"]] == [20.0, 20.0]       # seção transversal, sem o esticamento
    ops, avisos = mt.plano(pac)
    secoes = [(op[10], op[11], op[9], op[13], op[17]) for op in ops if op[0] == "pilar"]
    assert secoes == [("Fundação", "Fundação", (0.0, 0.0), 0, True), ("Tipo", "Tipo", (30.0, 0.0), 1, True),
                      ("Cobertura", "Cobertura", (60.0, 0.0), 2, True)]
    assert any("P1: pilar inclinado" in a and "D-1172" in a for a in avisos)
    assert not any("sai vertical" in a for a in pac["avisos"])


def test_pilar_vertical_continua_num_trecho_so():
    fund = Pavimento("Fundação", cota=0.0, pe_direito=0.0, tipo="Fundação")
    tipo = Pavimento("Tipo", cota=3.0, pe_direito=3.0, tipo="Tipo")
    e = Edificio("PB5", pavimentos=[fund, tipo])
    e.pilares.append(Pilar("P1", insercao="Centro", nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                           lances=[LancePilar(tipo.id, 0.20, 0.20)]))
    ops, _ = mt.plano(_pacote(e))
    (op,) = [op for op in ops if op[0] == "pilar"]
    assert (op[10], op[11], op[17]) == ("Fundação", "Tipo", False)


def test_conserto_da_classe_beamopening_do_pacote():
    """Classe sintética com o defeito descrito na D-1172 (sem base, repassa argumentos ao `object.__init__`)."""
    class BeamOpening:
        def __init__(self, *args):
            super().__init__(*args)

    class M:
        pass
    M.BeamOpening = BeamOpening
    with pytest.raises(TypeError):
        BeamOpening(1, 2)
    mt._corrigir_beam_opening(M)
    b = BeamOpening("modelo", 123)
    assert (b.m_model, b.m_furovig, b.m_objme) == ("modelo", 123, 123)
    mt._corrigir_beam_opening(M)                       # segunda vez não mexe


def test_texto_do_plano_mostra_trechos_rampa_e_furo():
    v = _viga_l()
    v.dfs_fim = 0.20
    f = FuroViga("F1", viga_id=v.id, posicao=1.0, largura=0.20, altura=0.15, referencia="Topo", distancia=0.10)
    ops, avisos = mt.plano(_pacote(_edificio(v, furos=[f])))
    texto = mt.texto_do_plano(ops, avisos)
    assert "viga V1, trecho 2 20/60 DFS 10" in texto
    assert "viga V1 inclinada, DFS 0 → 20 cm" in texto
    assert "furo F1 na viga V1, centro (100; 0), 20 × 15 cm, a 10 cm do topo" in texto
