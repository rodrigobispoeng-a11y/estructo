"""T.5N2 — as posições do Ferro Inteligente do TQS viram a armação da viga (`tqs.armadura_vigas`).

Caso: a viga biapoiada da fatia 1 (V1 20 × 50, P1 e P2 de 20 cm, eixos em s = 0 e 5 m, c = 3 cm). O desenho do TQS
mede x em cm a partir do eixo do primeiro apoio (conferido no Mod-Padrão: faixa de estribos da V1 começa em x = 25 na
face do P1 de 50 cm). Oráculo à mão:
- N1 2 ø10 x = −7, reto 514, dobras 15 e 15, embaixo → s0 = −0,07, s1 = 5,07 m, C = 514 + 30 = 544;
- N2 2 ø12,5 x = 300, reto 207 com dobra 20 no fim, em cima → s0 = 3,00, s1 = 5,07 m;
- N3 estribo ø5 de 20/50, faixas 10→250 c/18 e 250→490 c/12 → ⌈240/18⌉ = ⌈13,33⌉ = 14 e ⌈240/12⌉ = 20, 34 no total;
  medidas externas 20 − 6 = 14 e 50 − 6 = 44; ponta 135° = máx(5·0,5; 5) + 2,5·0,5 = 6,25 cm (9.4.6.1);
- N4 grampo 2x1 ø8, reto 63 e dobra 9 em x = −7 → perna 63, largura 9, C = 2·63 + 9 = 135 (como o N12 da V8).
"""
from __future__ import annotations

import pytest
from test_fatia_viga_grelha import caso

from estructo.modelo import arquivo as arq
from estructo.vigas import armacao as am
from estructo.vigas import processamento as pr


def _f(n, tipo, qtd, phi, **k):
    base = {"n": n, "tipo": tipo, "codigo": {"reto": 0, "estribo": 2, "grampo": 3}.get(tipo, 9), "qtd": qtd,
            "mult": 1, "phi": phi, "reto": 0.0, "dobra_ini": 0.0, "dobra_fim": 0.0, "superior": False, "b": None,
            "h": None, "grampo_reto": None, "grampo_dobra": None, "faixas": [], "x": 0.0}
    base.update(k)
    return base


DADOS = {"origem": "TQS", "arquivo": "00010001.DWG", "avisos": [], "ferros": [
    _f(1, "reto", 2, 10.0, reto=514.0, dobra_ini=15.0, dobra_fim=15.0, x=-7.0),
    _f(2, "reto", 2, 12.5, reto=207.0, dobra_fim=20.0, superior=True, x=300.0),
    _f(3, "estribo", 34, 5.0, b=20.0, h=50.0, cobrimento=None, faixas=[[10.0, 250.0, 18.0], [250.0, 490.0, 12.0]]),
    _f(4, "grampo", 1, 8.0, mult=2, grampo_reto=63.0, grampo_dobra=9.0, x=-7.0),
]}


def _processado(dados=DADOS):
    proj, ed, ter, v = caso(q=20.0)
    v.armadura_tqs = dados
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    assert vp.ok, vp.erro
    return proj, vp


def test_barras_estribos_e_grampo_contra_a_conta_a_mao():
    _proj, vp = _processado()
    arm = vp.armacao
    n1 = next(b for b in arm.barras if arm.marca(b) == 1)
    assert (n1.face, n1.qtd, n1.phi) == (am.INFERIOR, 2, 10.0)
    assert n1.s0 == pytest.approx(-0.07) and n1.s1 == pytest.approx(5.07)
    assert n1.comprimento == 544
    n2 = next(b for b in arm.barras if arm.marca(b) == 2)
    assert n2.face == am.SUPERIOR and n2.s0 == pytest.approx(3.0) and n2.gancho_d == 20
    est = sorted((e for e in arm.estribos if arm.marca(e) == 3), key=lambda e: e.s0)
    assert [e.qtd for e in est] == [14, 20]
    assert (est[0].b, est[0].h, est[0].gancho) == (14.0, 44.0, pytest.approx(6.25))
    (g,) = arm.grampos_ancoragem
    assert (arm.marca(g), g.qtd, g.perna, g.largura, g.comprimento, g.apoio) == (4, 2, 63, 9, 135, "P1")
    assert not any("estribos pelas faixas" in a for a in arm.avisos)
    assert any("importada do TQS" in a for a in arm.avisos)


def test_tabela_de_ferros_com_os_numeros_do_tqs():
    _proj, vp = _processado()
    pos = {p.marca: p for p in vp.armacao.posicoes()}
    assert sorted(pos) == [1, 2, 3, 4]
    assert (pos[1].quantidade, pos[1].comprimento_cm) == (2, 544)
    assert (pos[3].quantidade, pos[4].quantidade, pos[4].comprimento_cm) == (34, 2, 135)


def test_estribo_com_o_cobrimento_do_desenho_do_tqs():
    """Estribo 14/35 com cobrimento 2,5 no DWG (V1 do Mod-Padrão): 14 − 5 = 9 e 35 − 5 = 30, como no desenho do TQS."""
    dados = {**DADOS, "ferros": [_f(3, "estribo", 14, 5.0, b=14.0, h=35.0, cobrimento=2.5,
                                    faixas=[[10.0, 250.0, 18.0]])]}
    _proj, vp = _processado(dados)
    (e,) = vp.armacao.estribos
    assert (e.b, e.h) == (9.0, 30.0)


def test_contagem_que_nao_bate_vira_aviso():
    dados = {**DADOS, "ferros": [_f(3, "estribo", 30, 5.0, b=20.0, h=50.0, faixas=[[10.0, 250.0, 18.0]])]}
    _proj, vp = _processado(dados)
    assert any("N3: 14 estribos pelas faixas e 30 no TQS" in a for a in vp.armacao.avisos)


def test_sem_armadura_do_tqs_continua_a_armacao_calculada():
    proj, ed, ter, v = caso(q=20.0)
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    assert not any("importada do TQS" in a for a in vp.armacao.avisos)


def test_armadura_do_tqs_fica_gravada_no_arquivo(tmp_path):
    proj, _ed, _ter, v = caso(q=20.0)
    v.armadura_tqs = DADOS
    lido = arq.abrir(arq.salvar(proj, tmp_path / ("obra" + arq.EXTENSAO)))
    viga = next(x for p in lido.edificios[0].pavimentos for x in p.vigas if x.id == v.id)
    assert viga.armadura_tqs == DADOS


def test_importar_pasta_le_a_armadura_das_vigas_pelo_nomvig(tmp_path):
    """Pasta do teste do T.1 com Cobertura\\VIGAS: NOMVIG.DAT lista VT1 e VT2 (desenhos 00020001 e 00020002, como o
    «@AAB V1 @AAC V2» do Mod-Padrão); só o da VT1 existe e tem N1 2 ø10 reto 500."""
    from test_tqs_dwg_ferros import _dwg, _ferro
    from test_tqs_edificio_pasta import pasta as _pasta_fixture

    from estructo.tqs.edificio_pasta import importar, ler_pasta
    raiz = _pasta_fixture.__wrapped__(tmp_path) if hasattr(_pasta_fixture, "__wrapped__") else None
    if raiz is None:
        pytest.skip("fixture da pasta indisponível")
    vigas = raiz / "Cobertura" / "VIGAS"
    vigas.mkdir()
    (vigas / "NOMVIG.DAT").write_bytes(b"0      Versao\r\n@AAB\r\nVT1\r\n@AAC\r\nVT2\r\n")
    (vigas / "00020001.DWG").write_bytes(_dwg([_ferro(1, 0, 2, 1, 10.0, reto=500.0)]))
    e, avisos = importar(ler_pasta(raiz), 30.0)
    cob = next(p for p in e.pavimentos if p.nome == "Cobertura")
    vt1 = next(v for v in cob.vigas if v.nome == "VT1")
    assert vt1.armadura_tqs["arquivo"] == "00020001.DWG"
    assert [(f["n"], f["qtd"], f["phi"], f["reto"]) for f in vt1.armadura_tqs["ferros"]] == [(1, 2, 10.0, 500.0)]
    assert all(not v.armadura_tqs for v in cob.vigas if v.nome != "VT1")
    assert any("armadura de 1 viga(s) importada" in a for a in avisos)
    ed = ler_pasta(raiz)
    ed.armaduras = False
    e2, _ = importar(ed, 30.0)
    assert all(not v.armadura_tqs for p in e2.pavimentos for v in p.vigas)


def test_bitola_fora_da_norma_nao_entra():
    """LP.9: o TQS desenha ø50 nas posições sem solução (ESTRIB.LST com «(*)»); ø50 não é bitola nominal de nenhum aço
    (NBR 7480: CA-50 vai até ø40, CA-60 até ø10), então a viga fica sem a armadura do TQS em vez de derrubar o
    Detalhar. ø5 (CA-60) e ø25 (CA-50) são nominais."""
    from estructo.tqs.armadura_vigas import bitolas_fora_da_norma
    dados = {"ferros": [_f(1, "reto", 13, 25.0), _f(5, "reto", 2, 50.0), _f(11, "estribo", 60, 50.0),
                        _f(12, "estribo", 10, 5.0)]}
    assert bitolas_fora_da_norma(dados) == [50.0]
    assert bitolas_fora_da_norma({"ferros": [_f(1, "reto", 2, 10.0)]}) == []
