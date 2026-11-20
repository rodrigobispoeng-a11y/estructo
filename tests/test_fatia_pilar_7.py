"""Fatia 7 de pilares (20/11/2026): pilar tracionado (tirante), pedido do Eng. Rodrigo com a figura de Sussekind
(CEB-78): barras até o topo da viga de cima com dobra em má aderência, até o fundo da viga sustentada com dobra,
sem emenda no pé, traspasse de tração (α0t = 2,0) entre lances e a fissuração da 17.3.3.3 (D-426).

Oráculos à mão (sem o código), C30, CA-50, φ16:
- fctd = 0,7·0,3·30^(2/3)/1,4 = 1,4482 MPa; fbd boa = 2,25·1·1·1,4482 = 3,2585 MPa; má (η2 = 0,7) = 2,2810 MPa
  (9.3.2.1); fyd = 500/1,15 = 434,78 MPa;
- ℓb boa = 16/4·434,78/3,2585 = 533,7 mm (≥ 25φ = 400) → perna do pé 55 cm (de 5 em 5 cm);
- ℓb má = 16/4·434,78/2,2810 = 762,4 mm → perna do topo 80 cm;
- ℓ0t = 2,0·533,7 = 1067 mm ≥ máx(0,3·2·533,7; 15φ; 200; 40φ = 640) → 110 cm (9.5.2.2, Tabela 9.4); os 40φ do
  escritório (65 cm) não valem no tirante;
- tirante 20 × 30, 4 φ16, c = 2,5 cm, estribo φ5, lance de 3,00 m, viga sustentada h = 0,60 (cobrimento 2,5 cm):
  embutimento 57,5 → 58 cm (para cima); reto no lance 300 − 2,5 = 297,5 → 297 cm (para baixo, D-309);
  C = 55 + 58 + 297 + 80 = 490 cm.
- fissuração: 4 φ16 = 4·π·1,6²/4 = 8,0425 cm²; Nk = 160 kN → σs = 160/8,0425·10 = 198,9 MPa → linha de 200 MPa
  da Tabela 17.2: φmáx 25 mm, smáx 25 cm; espaçamento entre eixos na face de 30: 30 − 2·(2,5 + 0,5 + 0,8) = 22,4 cm
  ≤ 25 cm e ≤ 15φ = 24 cm: passa. Com Nk = 200 kN: σs = 248,7 MPa → linha de 280 MPa: φmáx 16,
  smáx 15 cm → 22,4 > 15 não passa.
"""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.pilares import armacao as ar
from estructo.pilares import tirante as tr

FCK, PHI, COB = 30.0, 16.0, 0.025
FCTD = 0.7 * 0.3 * FCK ** (2 / 3) / 1.4
FYD = 500 / 1.15
LB_BOA = PHI / 4 * FYD / (2.25 * FCTD)
LB_MA = PHI / 4 * FYD / (2.25 * 0.7 * FCTD)


def _cinco(mm: float) -> int:
    return math.ceil(mm / 50.0 - 1e-9) * 5


def _lance(nivel="Cobertura", base=3.0, topo=6.0):
    return ar.LanceArmacao(nivel, base, topo, 0.20, 0.30, 4, PHI, 5.0, 0.19, arranjo=(2, 2))


def _tirante(emb=0.60 - COB):
    return ar.TiranteArmacao(emb, tr.ancoragem_cm(FCK, PHI, boa_aderencia=True),
                             tr.ancoragem_cm(FCK, PHI, boa_aderencia=False))


def test_pernas_das_dobras_boa_e_ma_aderencia():
    assert LB_BOA == pytest.approx(533.7, abs=0.1) and LB_MA == pytest.approx(762.4, abs=0.1)
    assert tr.ancoragem_cm(FCK, PHI, boa_aderencia=True) == _cinco(LB_BOA) == 55
    assert tr.ancoragem_cm(FCK, PHI, boa_aderencia=False) == _cinco(LB_MA) == 80


def test_identificacao_pelo_trabalho_ou_pela_tracao():
    assert tr.eh_tirante("Só tração (tirante)")
    assert not tr.eh_tirante("Compressão")
    assert tr.eh_tirante("Compressão", [-10.0, -5.0, 0.0])        # tração predominante em todas as estações
    assert not tr.eh_tirante("Compressão", [-10.0, 3.0])          # alguma compressão: pilar
    assert not tr.eh_tirante("Compressão", [0.0, 0.0])            # sem esforço


def test_um_lance_sem_emenda_com_as_duas_dobras():
    arm = ar.armar_pilar([_lance()], fck=FCK, cobrimento=COB, prolongamento_topo=0.0, tirante=_tirante())
    (barra,) = [p for p in arm.posicoes if p.tipo in ("arranque", "longitudinal")]
    assert barra.tipo == "arranque" and barra.quantidade == 4
    assert barra.comprimento_cm == 55 + 58 + 297 + 80 == 490
    assert arm.gancho_arranque_cm == 55 and arm.gancho_topo_cm == 80 and arm.tirante
    assert arm.emendas == () and arm.estribos_fundacao == 0         # sem estribo do pilar dentro da viga
    (est,) = [p for p in arm.posicoes if p.tipo == "estribo"]
    assert est.quantidade == math.ceil(300 / 19)                    # só ao longo do lance
    assert arm.pendencias == ()


def test_traspasse_majorado_entre_lances_mesmo_com_o_criterio_do_escritorio():
    ls = [_lance("Térreo", 0.0, 3.0), _lance("Cobertura", 3.0, 6.0)]
    arm = ar.armar_pilar(ls, fck=FCK, cobrimento=COB, prolongamento_topo=0.0, tirante=_tirante(),
                         traspasse_escritorio=True, estribos_traspasse=ar.TRASPASSE_CONSTANTE)
    l0t = _cinco(max(2.0 * LB_BOA, 0.3 * 2.0 * LB_BOA, 15 * PHI, 200.0, 40 * PHI))
    assert l0t == 110
    (e,) = arm.emendas
    assert e.comprimento_cm == l0t and e.tracionadas and e.estribos > 0    # costura da 9.5.2.4 (não a faixa constante)
    arr = next(p for p in arm.posicoes if p.tipo == "arranque")
    assert arr.comprimento_cm == 55 + 58 + 300 + l0t
    (lg,) = [p for p in arm.posicoes if p.tipo == "longitudinal"]
    assert lg.comprimento_cm == 297 + 80                       # só a de cima dobra no topo


def test_sem_viga_embaixo_vira_pendencia():
    arm = ar.armar_pilar([_lance()], fck=FCK, cobrimento=COB, prolongamento_topo=0.0, tirante=_tirante(None))
    assert arm.embutimento_arranque is None and arm.gancho_arranque_cm == 0
    (lg,) = [p for p in arm.posicoes if p.tipo == "longitudinal"]
    assert lg.comprimento_cm == 297 + 80
    assert any("sem viga sustentada" in x for x in arm.pendencias)


def test_tabela_17_2_pela_linha_de_cima():
    assert tr.linha_tabela_17_2(160.0) == (160.0, 32.0, 30.0)
    assert tr.linha_tabela_17_2(198.9) == (200.0, 25.0, 25.0)
    assert tr.linha_tabela_17_2(248.7) == (280.0, 16.0, 15.0)
    assert tr.linha_tabela_17_2(400.0) == (400.0, 8.0, None)
    assert tr.linha_tabela_17_2(401.0) is None


def test_fissuracao_do_tirante_contra_a_conta_a_mao():
    s = tr.espacamento_entre_eixos_cm(0.20, 0.30, 2, 2, COB, 5.0, PHI)
    assert s == pytest.approx(30 - 2 * (2.5 + 0.5 + 0.8))            # 22,4 cm
    ok = tr.fissuracao_tirante(160.0, 4, PHI, s)
    assert ok.area_cm2 == pytest.approx(8.0425, abs=1e-4) and ok.sigma_s == pytest.approx(198.9, abs=0.1)
    assert (ok.phi_max, ok.s_max, ok.s_15phi) == (25.0, 25.0, 24.0) and ok.ok and ok.pendencias("Cob") == []
    ruim = tr.fissuracao_tirante(200.0, 4, PHI, s)
    assert ruim.sigma_s == pytest.approx(248.7, abs=0.1)
    assert ruim.bitola_ok and not ruim.espacamento_ok and ruim.quinze_phi_ok
    (txt,) = ruim.pendencias("Cob")
    assert "smáx = 15 cm" in txt
    # 15φ: φ10 a 22,4 cm passa a Tabela com σs baixo, mas não os 15φ = 15 cm
    largo = tr.fissuracao_tirante(10.0, 4, 10.0, s)
    assert largo.bitola_ok and largo.espacamento_ok and not largo.quinze_phi_ok
    assert tr.fissuracao_tirante(400.0, 4, PHI, s).pendencias("Cob")[0].endswith("aumentar a armadura")


def test_tracao_de_servico_frequente_ou_elu_sobre_1_4():
    from estructo.pilares.contrato import EsforcoPilar
    elu = [EsforcoPilar("P3", "L", "base", 3.0, "ELU1", N=-140.0), EsforcoPilar("P3", "L", "topo", 6.0, "ELU1",
                                                                               N=-154.0)]
    assert tr.tracao_de_servico(elu, "P3", 3.0, 6.0) == (pytest.approx(110.0), "ELU / 1,4")
    freq = elu + [EsforcoPilar("P3", "L", "topo", 6.0, "F1", estado_limite="ELS-FREQ", N=-90.0)]
    assert tr.tracao_de_servico(freq, "P3", 3.0, 6.0) == (90.0, "ELS-FREQ")
    assert tr.tracao_de_servico(elu, "P3", 6.5, 9.0) is None


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


@pytest.mark.parametrize("modelo", (pdt.MODELO_LANCE, pdt.MODELO_PRUMADA))
@pytest.mark.parametrize("posicao", pdt.POSICOES_ESTRIBO)
def test_detalhe_com_as_duas_dobras(modelo, posicao):
    ls = [_lance()]
    arm = ar.armar_pilar(ls, fck=FCK, cobrimento=COB, prolongamento_topo=0.0, tirante=_tirante())
    docs = pdt.documentos("P3", ls, arm, nivel_base="Térreo", cobrimento=COB, embutimento_arranque=0.60 - COB,
                          modelo=modelo, posicao_estribo=posicao)
    t = _textos(docs[0])
    assert "55" in t and "80" in t and "C=490" in t and str(490 - 55 - 80) in t
    ferros = [o.ferro for o in docs[0].objetos if o.ferro is not None and o.ferro.comprimento_cm == 490]
    assert ferros and len(ferros[0].pontos) == 4          # pé, embutimento + lance, topo
    (a, b, c, d_) = ferros[0].pontos
    assert a[0] > b[0] and d_[0] > c[0] and b[0] == c[0]  # as duas pernas para o mesmo lado
    assert all(pdt.sobreposicoes(x) == [] for x in docs)


# ------------------------------------------------------------------------------------------- tirante no modelo
def _caso(trabalho="Só tração (tirante)", viga_de_baixo=True):
    """P1 e P2 30 × 30 em x = 0 e 10 (Fundação → Cobertura); P3 20 × 20 em x = 5, um lance do Térreo (3,00) à
    Cobertura (6,00), pendurado em V1 30 × 100 (Cobertura) e sustentando V2 20 × 40 (Térreo). C30, CAA II."""
    from test_grelha_pavimento import _pilar

    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import elementos as el
    ed = Edificio("Tirante", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo"),
        Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    proj.obra = Obra("Tirante", autores=["A"])
    fund, ter, cob = ed.pavimentos
    for i, x in enumerate((0.0, 10.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, ter, b=0.30, h=0.30)
    p3 = _pilar(ed, "P3", 5.0, 0.0, ter, ter, b=0.20, h=0.20, trabalho=trabalho, nasce_em="Viga")
    if viga_de_baixo:
        ter.vigas.append(el.Viga("V2", b=0.20, h=0.40, pontos=[(0.0, 0.0), (10.0, 0.0)]))
    cob.vigas.append(el.Viga("V1", b=0.30, h=1.00, pontos=[(0.0, 0.0), (10.0, 0.0)]))
    return ed, p3


def test_tirante_do_modelo_pela_armacao_de_partida():
    """Partida (sem esforços): 20 × 20 com As ≥ 0,4 % → 4 φ10 (cabeçalho de `pilares_do_modelo`). φ10, C30:
    ℓb boa = 10/4·434,78/3,2585 = 333,6 mm → 35 cm; má = 333,6/0,7 = 476,6 mm → 50 cm. Embutimento na V2: 40 − 3
    (cobrimento da viga, Tabela 7.2, CAA II) = 37 cm; lance 300 − 3 = 297 cm. C = 35 + 37 + 297 + 50 = 419."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed, p3 = _caso()
    lances, _arr, base, _cob, arm = pm.armar(ed, p3)
    assert (len(lances), lances[0].bitola_mm, lances[0].n_barras, base) == (1, 10.0, 4, "Térreo")
    assert arm.tirante and arm.embutimento_arranque == pytest.approx(0.37)
    assert (arm.gancho_arranque_cm, arm.gancho_topo_cm) == (_cinco(10 / 4 * FYD / (2.25 * FCTD)),
                                                            _cinco(10 / 4 * FYD / (2.25 * 0.7 * FCTD))) == (35, 50)
    (barra,) = [p for p in arm.posicoes if p.tipo == "arranque"]
    assert barra.comprimento_cm == 35 + 37 + 297 + 50 == 419
    assert any("fissuração" in x for x in arm.pendencias)        # partida: sem esforços


def test_pilar_comum_nao_vira_tirante_e_sem_viga_embaixo_fica_pendencia():
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed, p3 = _caso("Compressão")
    assert pm.tirante_do_pilar(ed, p3, pm.lances_do_pilar(ed, p3)[0], 30.0) == (None, [])
    ed, p3 = _caso(viga_de_baixo=False)
    *_, arm = pm.armar(ed, p3)
    assert arm.embutimento_arranque is None and any("sem viga sustentada" in x for x in arm.pendencias)


def test_tirante_pelos_esforcos_e_fissuracao_por_lance():
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.pilares.contrato import EsforcoPilar
    ed, p3 = _caso("Compressão")
    lances = pm.lances_do_pilar(ed, p3)[0]
    tracao = [EsforcoPilar(p3.id, "L", "base", 3.0, "ELU1", N=-92.2), EsforcoPilar(p3.id, "L", "topo", 6.0, "ELU1",
                                                                                  N=-92.2)]
    tir, _pend = pm.tirante_do_pilar(ed, p3, lances, 30.0, tracao)
    assert tir is not None
    # 4 φ10 (3,1416 cm²), Nk = 92,2/1,4 = 65,86 kN → σs = 209,6 MPa → linha de 240: φmáx 20, smáx 20 cm; entre eixos
    # 20 − 2·(3 + 0,5 + 0,5) = 12 cm ≤ 15φ = 15 cm: passa
    assert pm.fissuracao_do_tirante(p3, lances, 0.03, tracao) == []
    forte = [EsforcoPilar(p3.id, "L", "topo", 6.0, "ELU1", N=-180.0)]       # σs = 409 MPa: fora da tabela
    (txt,) = pm.fissuracao_do_tirante(p3, lances, 0.03, forte)
    assert "fora da Tabela 17.2" in txt


def test_criterios_do_tirante():
    """D-426 (Eng. Rodrigo, 20/11/2026: «pode manter, mas deixe como critério de pilar»): γf da tração de serviço sem
    a combinação frequente (padrão 1,4) e o α0t do traspasse do tirante (padrão 2,0, Tabela 9.4)."""
    from estructo import criterios as cr
    from estructo.pilares.contrato import EsforcoPilar
    g, a = cr.POR_CHAVE["pilares_tirante_gama_f"], cr.POR_CHAVE["pilares_tirante_alfa_0t"]
    assert (g.padrao, a.padrao) == (1.4, 2.0) and "Pilares" in g.elementos and "Pilares" in a.elementos
    assert not a.valido(1.5)                                   # abaixo da Tabela 9.4 não vale
    # α0t = 2,5: ℓ0t = 2,5·533,7 = 1334 mm → 135 cm
    ls = [_lance("Térreo", 0.0, 3.0), _lance("Cobertura", 3.0, 6.0)]
    t = ar.TiranteArmacao(0.60 - COB, 55, 80, alfa_0t=2.5)
    arm = ar.armar_pilar(ls, fck=FCK, cobrimento=COB, prolongamento_topo=0.0, tirante=t)
    assert arm.emendas[0].comprimento_cm == _cinco(2.5 * LB_BOA) == 135
    # γf = 1,0: Nk = Nd
    elu = [EsforcoPilar("P3", "L", "topo", 6.0, "ELU1", N=-154.0)]
    assert tr.tracao_de_servico(elu, "P3", 3.0, 6.0, gama_f=1.0) == (154.0, "ELU / 1")


def test_criterios_do_tirante_chegam_a_armacao_do_modelo():
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed, p3 = _caso()
    lances = pm.lances_do_pilar(ed, p3)[0]
    tir, _ = pm.tirante_do_pilar(ed, p3, lances, 30.0, alfa_0t=pm.tirante_alfa_0t({"tirante_alfa_0t": 3.0}))
    assert tir.alfa_0t == 3.0 and pm.tirante_alfa_0t(None) == 2.0 and pm.tirante_gama_f(None) == 1.4


def test_barra_espelhada_tracejada():
    """Pedido do Eng. Rodrigo (20/11/2026): uma segunda barra com as dobras para o outro lado, preta e tracejada
    (nível da indicação tracejada), à direita da barra, sem chamada."""
    ls = [_lance()]
    arm = ar.armar_pilar(ls, fck=FCK, cobrimento=COB, prolongamento_topo=0.0, tirante=_tirante())
    (doc,) = pdt.documentos("P3", ls, arm, nivel_base="Térreo", cobrimento=COB, embutimento_arranque=0.60 - COB)
    ferro = next(o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.comprimento_cm == 490)
    xb = ferro.pontos[1][0]
    esp = [o.primitiva for o in doc.objetos if o.nivel == pdt.N_SECAO_ACIMA and o.primitiva is not None
           and o.primitiva.tipo == "Polilinha" and len(o.primitiva.pontos) == 4]
    assert len(esp) == 1
    (a, b, c, d_) = esp[0].pontos
    assert b[0] == c[0] > xb                       # à direita da barra
    assert a[0] < b[0] and d_[0] < c[0]            # as duas pernas para a esquerda (o outro lado)
