"""T.5N3c — as posições do Ferro Inteligente das plantas de armação de lajes do TQS (ARP/ARN) viram os ferros das
plantas de armação de lajes do Estructo (`tqs.armadura_lajes`).

Arquivos sintéticos (nenhum desenho do TQS no repositório), com a disposição conferida no Mod-Padrão (Tipo, 24/11/2026):
coordenadas da planta em cm, as mesmas do LDF (L2 de x = −617 a −302; N3 da ARP0003H de −622 a −297). Oráculo à mão:
- positiva horizontal N1 16 ø6,3 c/20 em (−622; 100), reto 325, sem dobras → de (−6,22; 1,00) a (−2,97; 1,00) m, C=325;
- positiva vertical (ARP…V) N1 10 ø8 c/15 em (−500; 0) a 90°, reto 300, dobra 10 no início → numerada N2 na planta
  (D-526: depois do maior N da horizontal); dobra para a esquerda: (−5,10; 0,00), (−5,00; 0,00), (−5,00; 3,00), C=310;
- negativa horizontal N1 5 ø10 c/15 em (−400; 50), reto 200, dobras 8 e 8 → dobras para baixo: y = 0,50 − 0,08 = 0,42;
  C = 200 + 16 = 216; ø10 < 12,5 → cantos vivos;
- C=VAR: comprimentos 144, 120 e 96 → o maior, 144, e a marca «variável».
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from test_tqs_dwg_ferros import _dwg, _ferro

from estructo.tqs import armadura_lajes as al


def _pasta(tmp_path):
    (tmp_path / "ARP0001H.DWG").write_bytes(_dwg([
        _ferro(1, 0, 16, 1, 6.3, reto=325.0, esp=20.0, linhas=((-622.0, 100.0),),
               faixas_xy=((-600.0, 10.0, -600.0, 330.0, 0.0),))]))
    (tmp_path / "ARP0001V.DWG").write_bytes(_dwg([
        _ferro(1, 0, 10, 1, 8.0, reto=300.0, dobras=(10.0, 0.0), esp=15.0, angulo=90.0, linhas=((-500.0, 0.0),))]))
    (tmp_path / "ARN0001H.DWG").write_bytes(_dwg([
        _ferro(1, 0, 5, 1, 10.0, reto=200.0, dobras=(8.0, 8.0), esp=15.0, linhas=((-400.0, 50.0),)),
        _ferro(2, 0, 5, 1, 6.3, reto=144.0, variaveis=(144.0, 120.0, 96.0), desl=15, linhas=((0.0, 0.0),))]))
    (tmp_path / "LIXO.DWG").write_bytes(b"nao e dwg do tqs")
    return tmp_path


def test_ler_planta_numera_a_vertical_depois_da_horizontal(tmp_path):
    dados = al.ler_planta(_pasta(tmp_path))
    pos = dados[al.INFERIOR]
    assert pos["arquivos"] == ["ARP0001H.DWG", "ARP0001V.DWG"]
    assert [(f["n"], f["n_tqs"]) for f in pos["ferros"]] == [(1, 1), (2, 1)]
    assert any("N1 a N1 do TQS numeradas a partir de N2" in a and "D-526" in a for a in pos["avisos"])
    assert [f["n"] for f in dados[al.SUPERIOR]["ferros"]] == [1, 2]
    assert dados[al.SUPERIOR]["ferros"][1]["variaveis"] == [144.0, 120.0, 96.0]


def test_ferros_da_planta_contra_a_conta_a_mao(tmp_path):
    dados = al.ler_planta(_pasta(tmp_path))
    n1, n2 = al.ferros_da_planta(dados[al.INFERIOR], al.INFERIOR)
    assert n1.pontos == [pytest.approx((-6.22, 1.0)), pytest.approx((-2.97, 1.0))]
    assert (n1.marca, n1.quantidade, n1.bitola, n1.comprimento_cm) == (1, 16, 6.3, 325)
    assert n1.faixa[0] == pytest.approx((-6.0, 0.1)) and n1.faixa[1] == pytest.approx((-6.0, 3.3))
    assert n1.faixa[2:] == [pytest.approx(0.20), 16]
    assert n2.marca == 2 and n2.comprimento_cm == 310
    assert [pytest.approx(p, abs=1e-9) for p in n2.pontos] == [(-5.10, 0.0), (-5.0, 0.0), (-5.0, 3.0)]
    neg, var = al.ferros_da_planta(dados[al.SUPERIOR], al.SUPERIOR)
    assert neg.pontos[0] == pytest.approx((-4.0, 0.42)) and neg.pontos[-1] == pytest.approx((-2.0, 0.42))
    assert neg.comprimento_cm == 216 and neg.arcos == []
    assert var.comprimento_variavel and var.comprimento_cm == 144


def test_planta_do_estructo_desenha_os_ferros_do_tqs_so_na_face_importada(tmp_path):
    from test_fatia_laje import caso

    from estructo.aplicacoes import laje_desenho as ld
    proj, ed, ter, _laje = caso(carga=2.0)
    ter.armadura_lajes_tqs = {al.INFERIOR: al.ler_planta(_pasta(tmp_path))[al.INFERIOR]}
    docs, _avisos = ld.documentos(proj, ed)
    pos, neg = docs
    assert sorted((f.marca, f.quantidade) for o in pos.objetos if (f := o.ferro) is not None) == [(1, 16), (2, 10)]
    assert any(o.ferro is not None for o in neg.objetos)             # a negativa continua a do Estructo


def test_armacao_das_lajes_fica_gravada_no_arquivo(tmp_path):
    from test_fatia_laje import caso

    from estructo.modelo import arquivo as arq
    proj, _ed, ter, _laje = caso(carga=2.0)
    ter.armadura_lajes_tqs = al.ler_planta(_pasta(tmp_path))
    lido = arq.abrir(arq.salvar(proj, tmp_path / ("obra" + arq.EXTENSAO)))
    pav = next(p for p in lido.edificios[0].pavimentos if p.id == ter.id)
    assert pav.armadura_lajes_tqs == ter.armadura_lajes_tqs


def test_importacao_grava_a_armacao_na_planta(tmp_path):
    from estructo.modelo import Edificio, Pavimento
    from estructo.tqs.edificio_pasta import armaduras_das_lajes
    _pasta(tmp_path)
    ed = SimpleNamespace(plantas=[SimpleNamespace(nome="Tipo", ldf=tmp_path / "TIPO.LDF")])
    edificio = Edificio(nome="x", pavimentos=[Pavimento(nome="Tipo")])
    avisos = armaduras_das_lajes(ed, edificio)
    assert set(edificio.pavimentos[0].armadura_lajes_tqs) == {al.INFERIOR, al.SUPERIOR}
    assert any("ARP0001H.DWG, ARP0001V.DWG" in a for a in avisos)


def test_desenho_sem_sufixo_com_as_duas_direcoes(tmp_path):
    """T.10d (aceite do G11T: OBRA-1, OBRA-2 e OBRA-3 têm ``ARP0004.DWG`` e ``ARN0004.DWG``, sem H/V): o desenho
    traz as duas direções e fica com a numeração do TQS (N1 horizontal e N2 vertical, sem soma da D-526); ``ART…`` e
    ``ARP0004X`` não são desenhos de armação de lajes."""
    (tmp_path / "ARP0004.DWG").write_bytes(_dwg([
        _ferro(1, 0, 16, 1, 6.3, reto=325.0, esp=20.0, linhas=((-622.0, 100.0),)),
        _ferro(2, 0, 10, 1, 8.0, reto=300.0, esp=15.0, angulo=90.0, linhas=((-500.0, 0.0),))]))
    (tmp_path / "ARN0004.DWG").write_bytes(_dwg([
        _ferro(1, 0, 5, 1, 10.0, reto=200.0, dobras=(8.0, 8.0), esp=15.0, linhas=((-400.0, 50.0),))]))
    (tmp_path / "ART0004.DWG").write_bytes(b"trelica")
    (tmp_path / "ARP0004X.DWG").write_bytes(b"outro")
    dados = al.ler_planta(tmp_path)
    assert dados[al.INFERIOR]["arquivos"] == ["ARP0004.DWG"]
    assert [(f["n"], f["angulo"]) for f in dados[al.INFERIOR]["ferros"]] == [(1, 0.0), (2, 90.0)]
    assert not any("D-526" in a for a in dados[al.INFERIOR]["avisos"])
    assert [f["n"] for f in dados[al.SUPERIOR]["ferros"]] == [1]


def test_posicao_sem_espacamento_tira_o_espacamento_da_faixa(tmp_path):
    """T.10 (OBRA-1, 02-SUPERIOR): ferro do TQS sem espaçamento gravado quebrava o detalhe da laje («espaçamento deve
    ser positivo»). Oráculo à mão: faixa de (−3718; −583) a (−3743,5; −583) = 25,5 cm com 2 ferros → c/ 25,5 cm;
    1 ferro só → sem faixa."""
    (tmp_path / "ARN0001H.DWG").write_bytes(_dwg([
        _ferro(1, 0, 2, 1, 8.0, reto=50.0, esp=0.0, linhas=((-3750.0, -600.0),),
               faixas_xy=((-3718.0, -583.0, -3743.5, -583.0, 0.0),)),
        _ferro(2, 0, 1, 1, 8.0, reto=50.0, esp=0.0, linhas=((-3750.0, -700.0),),
               faixas_xy=((-3718.0, -683.0, -3743.5, -683.0, 0.0),))]))
    dois, um = al.ferros_da_planta(al.ler_planta(tmp_path)[al.SUPERIOR], al.SUPERIOR)
    assert dois.faixa[2:] == [pytest.approx(0.255), 2]
    assert um.faixa is None


def test_segunda_dobra_na_ponta_do_negativo():
    """T.10f (OBRA-3, 02-SUPERIOR, ARN N3 ø8: reto 267,8, dobra no fim 12 e 2ª dobra 20 → C=300 na tabela do TQS):
    a 2ª dobra (D-1012) entra no C e no desenho, paralela ao reto, na ponta da dobra. Oráculo à mão: 267,8 + 12 + 20 =
    299,8 → 300; pontos (0; 0) → (2,678; 0) → (2,678; −0,12) → (2,878; −0,12)."""
    f = {"n": 3, "qtd": 1, "mult": 1, "phi": 8.0, "reto": 267.8, "dobra_ini": 0.0, "dobra_fim": 12.0,
         "ponta_ini": 0.0, "ponta_fim": 20.0, "x": 0.0, "y": 0.0, "angulo": 0.0, "esp": None, "faixas": []}
    (ferro,) = al.ferros_da_planta({"ferros": [f]}, al.SUPERIOR)
    assert ferro.comprimento_cm == 300
    assert [tuple(round(v, 4) for v in p) for p in ferro.pontos] == [(0.0, 0.0), (2.678, 0.0), (2.678, -0.12),
                                                                    (2.878, -0.12)]


def test_bitola_sem_solucao_do_tqs_sai_da_armacao_d1690(tmp_path):
    """D-1690 (OBRA-9, Superior): o TQS desenha ø50 c/5 nas posições de laje sem solução (N99, N100 do ARN). A posição
    sai da armação importada com aviso, as outras ficam; antes a ø50 derrubava as plantas de lajes do pavimento."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.tqs.edificio_pasta import armaduras_das_lajes
    (tmp_path / "ARN0004.DWG").write_bytes(_dwg([
        _ferro(1, 0, 5, 1, 10.0, reto=200.0, dobras=(8.0, 8.0), esp=15.0, linhas=((-400.0, 50.0),)),
        _ferro(2, 0, 5, 1, 50.0, reto=334.0, esp=5.0, linhas=((-300.0, 50.0),))]))
    ed = SimpleNamespace(plantas=[SimpleNamespace(nome="Superior", ldf=tmp_path / "SUPERIOR.LDF")])
    edificio = Edificio(nome="x", pavimentos=[Pavimento(nome="Superior")])
    avisos = armaduras_das_lajes(ed, edificio)
    ferros = edificio.pavimentos[0].armadura_lajes_tqs[al.SUPERIOR]["ferros"]
    assert [f["n"] for f in ferros] == [1]
    assert any("N2 ø50" in a and "não achou solução" in a for a in avisos)
