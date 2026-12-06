"""PB.5 (T.13): na volta do TQS, seção/DFS por trecho, carga em trecho e aberturas atualizam o original
(`estructo.tqs.atualizar_original`), e o BURACO do LDF vira abertura (`estructo.tqs.ldf`, `importar_ldf`).

A pasta do TQS é inventada no formato dos arquivos reais (como em `test_tqs_conferir_ida`); oráculos à mão, cm e tf
no pacote, m e kN no Estructo (1 tf = 9,80665 kN, D-17):
- VC1 do Estructo em dois trechos (0; 0) → (2,5; 0) → (5; 0), 20/50. No TQS o S2 passou a 20/60 com DFS 10: o original
  fica com 20/50 e o trecho 2 (índice 1) com b 0,20, h 0,60 e DFS 0,10 m.
- Carga de 1,00 tf/m no caso 3 (permanente) da VC1 entre os nós 1 (0; 0) e 5 (250; 0): carga em trecho de 0 a 2,5 m
  do eixo, 1,00 × 9,80665 = 9,80665 kN/m, no caso padrão permanente.
- BURACO 100,100; 160,100; 160,180; 100,180 (cm) dentro da LC1: abertura A1 hospedada na LC1, contorno em m.
  Movida no TQS 20 cm em x: o contorno da A1 do original vai para x = 1,20 e 1,80 m.
"""
from __future__ import annotations

import copy

import pytest

from estructo.modelo import Projeto
from estructo.modelo import comandos as cmd
from estructo.modelo.elementos import Abertura, CargaAplicada, Viga
from estructo.tqs import atualizar_original as ao
from estructo.tqs import ida
from estructo.tqs.edificio_pasta import importar, ler_pasta
from estructo.tqs.ldf import ler_ldf
from tests.test_tqs_conferir_ida import LDF_COB, origem, pasta_montada

FATOR = 9.80665
NO_5 = " 4 0.0, 400.0\n 5 250.0, 0.0\n"
BURACO = ("BURACO  100.000000,100.000000; 160.000000,100.000000; 160.000000,180.000000; -\n"
          "         100.000000,180.000000; 100.000000,100.000000;  NVD 206\n")


def _executar(e, dif):
    proj = Projeto()
    proj.edificios.append(e)
    return cmd.Historico(proj).executar(dif)


def _origem_dois_trechos():
    e = origem()
    cob = e.pavimentos[1]
    cob.vigas[0].pontos = [(0.0, 0.0), (2.5, 0.0), (5.0, 0.0)]
    return e


def _ldf(dims_vc1="VC1 S1 20.0/50.0 S2 20.0/50.0", cargas="", buraco=""):
    t = (LDF_COB.replace(" 4 0.0, 400.0\n", NO_5).replace("VC1 EIXO 1PA 2PB", "VC1 EIXO 1PA 5N 2PB")
         .replace("VC1 S1 20.0/50.0", dims_vc1))
    if buraco:
        t = t.replace("  LC1 GRE AREA", buraco + "  LC1 GRE AREA")
    return t + cargas


def _volta(tmp_path, e, ldf):
    base = ida.pacote(e)
    montado, _ = importar(ler_pasta(pasta_montada(tmp_path, ldf_cob=ldf)), 30.0)
    return base, ao.planejar(e, base, ida.pacote(montado), montado)


def test_buraco_do_ldf_e_lido_e_importado_como_abertura_na_laje(tmp_path):
    planta = ler_ldf(_ldf(buraco=BURACO), FATOR)
    assert planta.buracos == [[(1.0, 1.0), (1.6, 1.0), (1.6, 1.8), (1.0, 1.8)]]
    montado, _ = importar(ler_pasta(pasta_montada(tmp_path, ldf_cob=_ldf(buraco=BURACO))), 30.0)
    cob = montado.pavimentos[1]
    (a,) = cob.aberturas
    assert a.laje_id == cob.lajes[0].id and a.contorno == [(1.0, 1.0), (1.6, 1.0), (1.6, 1.8), (1.0, 1.8)]


def test_secao_e_dfs_de_trecho_mudados_no_tqs_vao_ao_original(tmp_path):
    e = _origem_dois_trechos()
    _base, plano = _volta(tmp_path, e, _ldf("VC1 S1 20.0/50.0 S2 20.0/60.0 DFS 10.00"))
    assert plano.conflitos == 0
    _executar(e, plano.diferenca)
    v = e.pavimentos[1].vigas[0]
    assert (v.b, v.h, v.dfs) == (pytest.approx(0.20), pytest.approx(0.50), pytest.approx(0.0))
    assert v.secoes_trecho == [{"trecho": 1, "b": pytest.approx(0.20), "h": pytest.approx(0.60),
                                "dfs": pytest.approx(0.10)}]
    assert any(r == "Muda" and "seção/DFS por trecho" in t for r, t in plano.linhas)


def test_trecho_enviado_que_volta_igual_nao_e_mudanca_mesmo_com_a_predominante_trocada(tmp_path):
    """Estructo: 20/50 com o trecho 2 em 20/60. O LDF traz S1 20/50 e S2 20/60 (empate: a importação faz do S1 a
    seção da viga). E com o trecho 1 mais curto (o TQS faria do S2 a predominante), o perfil é o mesmo: nada muda."""
    e = _origem_dois_trechos()
    e.pavimentos[1].vigas[0].secoes_trecho = [{"trecho": 1, "b": 0.20, "h": 0.60}]
    _base, plano = _volta(tmp_path, e, _ldf("VC1 S1 20.0/50.0 S2 20.0/60.0"))
    assert plano.diferenca.vazia and plano.conflitos == 0
    e2 = _origem_dois_trechos()
    e2.pavimentos[1].vigas[0].pontos = [(0.0, 0.0), (2.0, 0.0), (5.0, 0.0)]
    e2.pavimentos[1].vigas[0].secoes_trecho = [{"trecho": 1, "b": 0.20, "h": 0.60}]
    ldf = _ldf("VC1 S1 20.0/50.0 S2 20.0/60.0").replace(" 5 250.0, 0.0", " 5 200.0, 0.0")
    _base, plano = _volta(tmp_path / "b", e2, ldf)
    assert plano.diferenca.vazia, plano.linhas


def test_carga_em_trecho_nova_no_tqs_vai_ao_original(tmp_path):
    e = _origem_dois_trechos()
    _base, plano = _volta(tmp_path, e, _ldf(cargas="CARGAS CASO 3\n   VC1     DIP 1 5   1.00\nFIM\n"))
    _executar(e, plano.diferenca)
    (c,) = [c for c in e.pavimentos[1].vigas[0].cargas if c.trecho is not None]
    assert c.valor == pytest.approx(9.80665) and c.trecho == (pytest.approx(0.0), pytest.approx(2.5))
    assert c.natureza == "Permanente" and not c.caso


def test_carga_em_trecho_partida_nos_vertices_volta_igual(tmp_path):
    """A ida parte a carga de 0 a 5 m (dois trechos do eixo) em duas retas; o TQS as devolve como duas DIP; juntas são
    a carga do Estructo: nada muda."""
    e = _origem_dois_trechos()
    e.pavimentos[1].vigas[0].cargas.append(CargaAplicada(valor=9.80665, trecho=(0.0, 2.5)))
    e.pavimentos[1].vigas[0].cargas.append(CargaAplicada(valor=9.80665, trecho=(2.5, 5.0)))
    _base, plano = _volta(tmp_path, e, _ldf(cargas="CARGAS CASO 3\n   VC1     DIP 1 5   1.00\n"
                                                    "   VC1     DIP 5 2   1.00\nFIM\n"))
    assert plano.diferenca.vazia, plano.linhas


def test_abertura_movida_no_tqs_e_abertura_nova(tmp_path):
    e = origem()
    cob = e.pavimentos[1]
    cob.aberturas.append(Abertura("A1", laje_id=cob.lajes[0].id,
                                  contorno=[(1.0, 1.0), (1.6, 1.0), (1.6, 1.8), (1.0, 1.8)]))
    movido = BURACO.replace("100.000000,", "120.000000,").replace("160.000000,", "180.000000,")
    novo = ("BURACO  300.000000,300.000000; 350.000000,300.000000; 350.000000,350.000000; -\n"
            "         300.000000,350.000000; 300.000000,300.000000;  NVD 206\n")
    _base, plano = _volta(tmp_path, e, LDF_COB.replace("  LC1 GRE AREA", movido + novo + "  LC1 GRE AREA"))
    assert plano.conflitos == 0
    _executar(e, plano.diferenca)
    a1 = next(a for a in cob.aberturas if a.nome == "A1")
    assert a1.contorno == [(1.2, 1.0), (1.8, 1.0), (1.8, 1.8), (1.2, 1.8)]
    (a2,) = [a for a in cob.aberturas if a.nome != "A1"]
    assert a2.nome == "A2" and a2.laje_id == cob.lajes[0].id and a2.contorno[0] == (3.0, 3.0)


def test_abertura_apagada_no_tqs_e_furo_de_laje_nao_vira_abertura(tmp_path):
    """A A1 sumiu no TQS: é apagada. O furo do contorno da LC1 vai e volta como BURACO: casado com o furo, não cria
    abertura."""
    e = origem()
    cob = e.pavimentos[1]
    cob.lajes[0].furos = [[(3.0, 3.0), (3.5, 3.0), (3.5, 3.5), (3.0, 3.5)]]
    cob.aberturas.append(Abertura("A1", laje_id=cob.lajes[0].id,
                                  contorno=[(1.0, 1.0), (1.6, 1.0), (1.6, 1.8), (1.0, 1.8)]))
    furo = ("BURACO  300.000000,300.000000; 350.000000,300.000000; 350.000000,350.000000; -\n"
            "         300.000000,350.000000; 300.000000,300.000000;  NVD 206\n")
    _base, plano = _volta(tmp_path, e, LDF_COB.replace("  LC1 GRE AREA", furo + "  LC1 GRE AREA"))
    assert [x.objeto.nome for x in plano.diferenca.apagados] == ["A1"]
    assert not plano.diferenca.criados


def test_rampa_que_o_tqs_nao_guarda_nao_e_apagada(tmp_path):
    """A ida manda a rampa horizontal (a API não cria viga inclinada, D-1172): sem DFS por nó no LDF, o dfs_fim do
    Estructo fica."""
    e = origem()
    e.pavimentos[1].vigas[0].dfs_fim = 0.30
    _base, plano = _volta(tmp_path, e, LDF_COB)
    assert plano.diferenca.vazia


def test_rampa_criada_no_tqs_volta_ao_original(tmp_path):
    """DFS por nó no LDF (T.1b): 0 no início e 30 cm no fim → o original ganha dfs_fim 0,30 m (sem conflito)."""
    e = origem()
    ldf = LDF_COB.replace("VC1 EIXO 1PA 2PB", "VC1 EIXO 1PA DFS 0.00 2PB DFS 30.00")
    _base, plano = _volta(tmp_path, e, ldf)
    assert plano.conflitos == 0, plano.linhas
    _executar(e, plano.diferenca)
    assert e.pavimentos[1].vigas[0].dfs_fim == pytest.approx(0.30)


def test_viga_guardada_ao_contrario_no_tqs_casa_trechos_e_cargas(tmp_path):
    """O TQS guarda a VC1 de PB para PA: o S1 do LDF é o trecho de 5 a 2,5 m do Estructo. Trecho 2 do Estructo em
    20/60 e carga de 0 a 2,5 m voltam iguais: nada muda."""
    e = _origem_dois_trechos()
    v = e.pavimentos[1].vigas[0]
    v.secoes_trecho = [{"trecho": 1, "b": 0.20, "h": 0.60}]
    v.cargas.append(CargaAplicada(valor=9.80665, trecho=(0.0, 2.5)))
    ldf = (_ldf("VC1 S1 20.0/60.0 S2 20.0/50.0", cargas="CARGAS CASO 3\n   VC1     DIP 1 5   1.00\nFIM\n")
           .replace("VC1 EIXO 1PA 5N 2PB", "VC1 EIXO 2PB 5N 1PA"))
    _base, plano = _volta(tmp_path, e, ldf)
    assert plano.diferenca.vazia and plano.conflitos == 0, plano.linhas


def test_cargas_em_trecho_que_nao_voltam_na_viga_ficam(tmp_path):
    e = _origem_dois_trechos()
    e.pavimentos[1].vigas[0].cargas.append(CargaAplicada(valor=9.80665, trecho=(0.0, 2.5)))
    _base, plano = _volta(tmp_path, e, _ldf())
    assert plano.diferenca.vazia
    assert any(r == "Fica" and "cargas em trecho não vieram" in t for r, t in plano.linhas)


def test_secao_do_tqs_fora_dos_vertices_fica_para_a_mao(tmp_path):
    """Estructo: VC1 reta (0; 0) → (5; 0) sem vértice no meio; o TQS a parte em 2,5 m com S2 20/60: o original não
    tem vértice ali, a linha é «Fica»."""
    e = origem()
    _base, plano = _volta(tmp_path, e, _ldf("VC1 S1 20.0/50.0 S2 20.0/60.0"))
    assert not plano.diferenca.alterados
    assert any(r == "Fica" and "fora dos vértices" in t for r, t in plano.linhas)


def test_pilar_inclinado_nao_anda_na_volta(tmp_path):
    """Revisão da PB.5: a ida manda cada lance no ponto do nível, a importação do LDF os põe no eixo do primeiro;
    sem a PB.5b o pilar inclinado fica como está (linha «Fica»), sem mover."""
    from estructo.modelo import pilar_inclinado
    e = origem()
    pa = next(p for p in e.pilares if p.nome == "PA")
    pa.inclinado, pa.topo_dx = True, 0.30
    pilar_inclinado.atualizar(e, pa)
    _base, plano = _volta(tmp_path, e, LDF_COB)
    assert not any(x.id == pa.id for x in plano.diferenca.alterados)
    assert any(r == "Fica" and "pilar PA: inclinado" in t for r, t in plano.linhas)


# PB.5b (rodada PB.5, 06/12/2026): o TQS tira da carga linear o pedaço sobre o pilar. Oráculo à mão: viga de (0; 0) a
# (1000; 0) cm, P12 30 × 30 em (500; 0) → apoio de 485 a 515 cm; 1 tf/m de 200 a 485 e de 515 a 800 = a carga de
# 200 a 800 do Estructo.
_V2 = {"pontos": [(0.0, 0.0), (1000.0, 0.0)],
       "cargas": [{"caso": "G", "valor": 1.0, "trecho": (200.0, 485.0)},
                  {"caso": "G", "valor": 1.0, "trecho": (515.0, 800.0)}]}
_P12 = {"nome": "P12", "lances": [{"planta": "Piso 3", "secao": "R", "b": 30.0, "h": 30.0, "centro": (500.0, 0.0)}]}


def test_apoio_do_pilar_no_eixo_da_viga():
    assert ao._apoios_na_viga(_V2, [_P12], "Piso 3") == [(pytest.approx(485.0), pytest.approx(515.0))]
    assert ao._apoios_na_viga(_V2, [_P12], "Piso 2") == []
    longe = {"nome": "P1", "lances": [{**_P12["lances"][0], "centro": (500.0, 40.0)}]}
    assert ao._apoios_na_viga(_V2, [longe], "Piso 3") == []


def test_carga_cortada_no_pilar_volta_inteira():
    apoios = ao._apoios_na_viga(_V2, [_P12], "Piso 3")
    assert ao._cargas_trecho(_V2, {"G"}, apoios=apoios) == [("G", 1.0, 200.0, 800.0)]
    # sem o pilar no vão, os dois pedaços são duas cargas
    assert len(ao._cargas_trecho(_V2, {"G"})) == 2
    # viga guardada ao contrário no TQS: 1000 − s
    assert ao._cargas_trecho(_V2, {"G"}, True, apoios) == [("G", 1.0, 200.0, 800.0)]
    # valor diferente dos dois lados não junta
    outra = {**_V2, "cargas": [_V2["cargas"][0], {**_V2["cargas"][1], "valor": 2.0}]}
    assert len(ao._cargas_trecho(outra, {"G"}, apoios=apoios)) == 2
