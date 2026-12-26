"""Fatia 2 de pilares (19/11/2026): pilar de dois lances sobre sapata, com arranque, do pórtico ao detalhe.

Caso: «Fundação» (cota 0), «Térreo» (3,00) e «Cobertura» (6,00), pé-direito 3,00 m; P1 em (0; 0) e P2 em (5; 0),
50 × 20 (50 cm em x, a da viga), nascem na fundação e morrem no Térreo (dois lances: «Térreo» de 0 a 3 e «Cobertura»
de 3 a 6); cada um sobre uma sapata 1,20 × 1,20, reta, h = 0,60 m; V1 20 × 50 de (0; 0) a (5; 0) no Térreo e na
Cobertura, sem peso próprio, com 30 kN/m permanentes lançados. C30, CA-50, CAA II, critérios padrão.

Oráculos à mão (sem o código):
- N na ELU1 = 1,4·G (NBR 8681): cada viga entrega 1,4·qL/2 = 105 kN a cada pilar (simetria); peso próprio de um
  lance 1,4·25·0,50·0,20·3,00 = 10,5 kN. Lance de cima: 105 no topo e 115,5 na base; lance de baixo: 220,5 no topo e
  231 na base;
- arranque (D-311, prancha-modelo; separado por padrão, Eng. Rodrigo 19/11/2026): barra curta que entra na sapata até a altura dela menos o cobrimento
  (tabela 7.2 da NBR 6118, CAA II, elemento em contato com o solo: 30 mm → 0,60 − 0,03 = 0,57 m) e terminam com o
  gancho de 20 cm do escritório;
- traspasse no pé do lance de cima (9.5.2.2.1): no topo da Cobertura e = M/N = 91/105 ≈ 0,87 m, muito além do núcleo
  central (h/6 = 0,083 m): há barra tracionada, então vale ℓ0t = α0t·ℓb,nec com α0t = 2 (tabela 9.4, todas as barras
  emendadas na mesma seção), As,calc/As,ef = 1 (a favor da segurança):
  fctd = 0,7·0,3·30^(2/3)/1,4 = 1,4482 MPa; fbd = 2,25·1·1·fctd = 3,2585 MPa (9.3.2.1, nervurada, boa aderência,
  φ < 32); ℓb = φ/4·fyd/fbd = 10/4·434,78/3,2585 = 333,6 mm (≥ 25φ); ℓ0t = máx(2·333,6; 0,3·2·333,6; 15φ; 200 mm;
  40φ do escritório) = 667 mm → 70 cm (de 5 em 5); em compressão (9.5.2.3) ℓ0c = máx(333,6; 0,6·333,6; 15φ; 200; 40φ)
  = 400 mm → 40 cm;
- prolongamento acima da Cobertura (D-353): ℓb,nec = 333,6 mm → 35 cm.
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo.modelo import elementos as el

from test_grelha_pavimento import _pilar

# D-2238: oráculos à mão com a carga da viga também no trecho rígido (comportamento anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")

Q, L, LP = 30.0, 5.0, 3.0
B, H = 0.50, 0.20
H_SAPATA, C_SOLO = 0.60, 0.030           # m; tabela 7.2, CAA II, contato com o solo
GANCHO = 20                              # cm, critério do escritório (D-311)
PHI = 10.0                               # mm, a bitola que o dimensionamento escolheu (conferida abaixo)
FCTD = 0.7 * 0.3 * 30.0 ** (2 / 3) / 1.4
FBD = 2.25 * FCTD
LB = PHI / 4 * (500 / 1.15) / FBD        # mm


def _cinco(mm: float) -> int:
    return math.ceil(mm / 50.0 - 1e-9) * 5


L0T = _cinco(max(2 * LB, 0.3 * 2 * LB, 15 * PHI, 200.0, 40 * PHI))
L0C = _cinco(max(LB, 0.6 * LB, 15 * PHI, 200.0, 40 * PHI))
L0_ESCRITORIO = _cinco(40 * PHI)        # tabela «Transpasse (fck ≥ 30 MPa)» do escritório: 40φ (D-422) → 40 cm
PROLONGAMENTO = _cinco(LB)              # só com o critério do fim no topo desligado
C_PILAR = 3                              # cm, tabela 7.2, CAA II, pilar
TOPO = math.floor(300 - C_PILAR)         # D-309 (Eng. Rodrigo, 19/11/2026): sem lance acima, morre no nível − c
EMBUTIMENTO = round((H_SAPATA - C_SOLO) * 100)


def caso(criterios=()):
    ed = Edificio("Fatia pilar 2", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo"),
        Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    proj.obra = Obra("Fatia pilar 2", autores=["A"])
    fund, ter, cob = ed.pavimentos
    for i, x in enumerate((0.0, L), start=1):
        p = _pilar(ed, f"P{i}", x, 0.0, fund, ter, b=B, h=H)
        fund.sapatas.append(el.Sapata(f"S{i}", origem=(x, 0.0), contorno=[(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6),
                                                                           (-0.6, 0.6)],
                                      altura=H_SAPATA, altura_borda=H_SAPATA, pilares=[p.id]))
    for pav in (ter, cob):
        v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (L, 0.0)], sem_peso_proprio=True)
        v.cargas.append(el.CargaAplicada(valor=Q, descricao="parede"))
        pav.vigas.append(v)
    # D-368: o vento e o desaprumo vêm ligados no padrão desde 29/11/2026; os oráculos à mão deste caso são só com as
    # cargas verticais (ELU1 = 1,4·G), então o caso desliga as ações horizontais
    if "analise_acoes_horizontais" not in dict(criterios):
        proj.criterios.append(Criterio("analise_acoes_horizontais", 0.0, "edifício", ed.id))
    # D-1081: as barras tracionadas do 1º lance que os testes tomam como dado saíram com o M1d,mín também na seção
    # intermediária, então o caso fixa esse critério
    if "pilares_minimo_so_envoltoria" not in dict(criterios):
        proj.criterios.append(Criterio("pilares_minimo_so_envoltoria", False, "edifício", ed.id))
    for nome, valor in criterios:
        proj.criterios.append(Criterio(nome, valor, "edifício", ed.id))
    return proj, ed


@pytest.fixture(scope="module")
def processado():
    from estructo.pilares import processamento as pp
    proj, ed = caso()
    return proj, ed, pp.processar(proj, ed)


def _elu1(la, estacao):
    return next(e for e in la.esforcos if e.combinacao == "ELU1" and e.estacao == estacao)


def _posicoes(arm, tipo):
    return [p for p in arm.posicoes if p.tipo == tipo]


def test_esforcos_dos_dois_lances(processado):
    _proj, _ed, proc = processado
    for p in proc.ordenados():
        baixo, cima = p.lances
        assert (baixo.nivel, cima.nivel) == ("Térreo", "Cobertura")
        assert _elu1(cima, "topo").N == pytest.approx(105.0, rel=1e-9)
        assert _elu1(cima, "base").N == pytest.approx(115.5, rel=1e-9)
        assert _elu1(baixo, "topo").N == pytest.approx(220.5, rel=1e-9)
        assert _elu1(baixo, "base").N == pytest.approx(231.0, rel=1e-9)
        # o oráculo do traspasse: grande excentricidade no topo da Cobertura (barra tracionada)
        assert abs(_elu1(cima, "topo").My) / 105.0 > B / 6
        assert baixo.ok and cima.ok


def test_regra_do_escritorio_entre_lances(processado):
    """D-228 (Eng. Rodrigo): o lance de cima nunca com bitola maior nem mais barras que o de baixo."""
    _proj, _ed, proc = processado
    for p in proc.ordenados():
        a, b = (la.resultado.escolha.arranjo for la in p.lances)
        assert b.bitola_mm <= a.bitola_mm and b.n_barras <= a.n_barras


def test_mesma_distribuicao_entre_lances(processado):
    """D-419 (critério `pilares_mesma_distribuicao_lances`, ligado por padrão): com as mesmas 10 φ10 nos dois lances,
    a distribuição nas faces é a mesma, para as barras de baixo encontrarem as de cima no traspasse."""
    _proj, _ed, proc = processado
    for p in proc.ordenados():
        a, b = (la.resultado.escolha.arranjo for la in p.lances)
        assert (a.nx, a.ny) == (b.nx, b.ny)
        assert all(la.ok for la in p.lances)


def _armacao(proc, ed, arranque=None):
    from estructo.aplicacoes import pilares_do_modelo as pm
    return pm.armar_dimensionado(ed, ed.pilares[0], proc.resultados, proc.esforcos, "Faixa constante no lance",
                                 arranque)


def test_arranque_separado_na_sapata_contra_a_conta_a_mao(processado):
    """Padrão (Eng. Rodrigo, 19/11/2026 13h48 Cuiabá): o arranque é uma barra curta que sai da fundação e o traspasse
    com as barras do primeiro lance começa no nível da fundação, para a barra do lance não ficar longa (447 cm juntos)."""
    _proj, ed, proc = processado
    lances, _arr, _base, cob, arm = _armacao(proc, ed)
    assert lances[0].bitola_mm == PHI and lances[1].bitola_mm == PHI
    assert lances[0].tracionadas            # o 1º lance também tem barra tracionada (M/N no topo fora do núcleo)
    assert arm.embutimento_arranque == pytest.approx(H_SAPATA - C_SOLO)
    (arranque,) = _posicoes(arm, "arranque")
    longit = {tuple(p.lances): p for p in _posicoes(arm, "longitudinal")}
    assert arranque.numero == 1 and arranque.quantidade == lances[0].n_barras
    # arranque: gancho + embutimento + traspasse acima do nível da fundação
    # traspasse pela tabela do escritório (D-422, padrão): 40φ = 40 cm, tracionada ou não
    assert arranque.comprimento_cm == GANCHO + EMBUTIMENTO + L0_ESCRITORIO == 117
    # primeiro lance: do nível da fundação, pé-direito + traspasse no pé do de cima
    assert longit[("Térreo",)].comprimento_cm == 300 + L0_ESCRITORIO == 340
    # lance de cima, o último: morre no nível da Cobertura menos o cobrimento (D-309)
    assert longit[("Cobertura",)].comprimento_cm == TOPO == 297
    # estribos (D-420, modelo P26): ⌈300/12⌉ = 25 no lance de baixo mais ⌊57/12⌋ = 4 ao longo do arranque, na
    # fundação; ⌈300/12⌉ = 25 no de cima (faixa constante no lance, D-356)
    (est,) = _posicoes(arm, "estribo")
    assert arm.estribos_fundacao == math.floor(EMBUTIMENTO / 12) == 4
    assert est.quantidades == [math.ceil(300 / 12) + 4, math.ceil(300 / 12)] == [29, 25]


def test_arranque_junto_pelo_criterio(processado):
    from estructo.pilares.armacao import ARRANQUE_SEMPRE_JUNTO
    _proj, ed, proc = processado
    lances, _arr, _base, _cob, arm = _armacao(proc, ed, {"criterio": ARRANQUE_SEMPRE_JUNTO})
    (arranque,) = _posicoes(arm, "arranque")
    (longit,) = _posicoes(arm, "longitudinal")
    # junto: gancho + embutimento + o primeiro lance inteiro + traspasse no pé do de cima
    assert arranque.comprimento_cm == GANCHO + EMBUTIMENTO + 300 + L0_ESCRITORIO == 417
    assert longit.lances == ["Cobertura"] and longit.comprimento_cm == TOPO


def test_traspasse_da_norma_sem_o_criterio_do_escritorio(processado):
    """Com `pilares_traspasse_escritorio` desligado vale a norma: barras tracionadas, ℓ0t = 70 cm (9.5.2.2.1)."""
    from estructo.pilares.armacao import ARRANQUE_SEPARADO
    _proj, ed, proc = processado
    lances, _arr, _base, _cob, arm = _armacao(proc, ed, {"criterio": ARRANQUE_SEPARADO,
                                                         "traspasse_escritorio": False})
    (arranque,) = _posicoes(arm, "arranque")
    longit = {tuple(p.lances): p for p in _posicoes(arm, "longitudinal")}
    assert lances[0].tracionadas
    assert arranque.comprimento_cm == GANCHO + EMBUTIMENTO + L0T == 147
    assert longit[("Térreo",)].comprimento_cm == 300 + L0T == 370


def test_tabela_de_traspasse_do_escritorio():
    """A tabela da «Convenção armadura longitudinal» do escritório (fck ≥ 30 MPa): φ12,5 ≥ 50, φ16 ≥ 65, φ20 ≥ 80,
    φ25 ≥ 100 cm."""
    from estructo.pilares.armacao import traspasse_do_escritorio_cm
    assert [traspasse_do_escritorio_cm(p) for p in (12.5, 16.0, 20.0, 25.0)] == [50, 65, 80, 100]


def test_criterio_de_juntar_o_arranque_chega_ao_detalhe():
    """O critério `pilares_juntar_arranque` (U.13e3f, D-317) chega ao detalhar e ao armar (armação de partida, sem o
    processamento); o padrão junta só até o pé-direito de 2,00 m (D-421), e aqui o lance tem 3,00 m."""
    from estructo.aplicacoes import detalhar as dt
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed = caso([("pilares_juntar_arranque", "Sempre junto ao primeiro lance")])
    assert pm.opcoes_de_arranque(proj, ed)["criterio"] == "Sempre junto ao primeiro lance"
    proj0, ed0 = caso()
    assert pm.opcoes_de_arranque(proj0, ed0) == {"criterio": "Pela bitola e pelo pé-direito", "bitola_min_mm": 5.0,
                                                 "pe_direito_max": 2.0, "traspasse_escritorio": True,
                                                 "fim_no_topo": True,
                                                 "variacao_secao": "Seguem as que cabem; as demais morrem",
                                                 "estribo_parede": "Aberto: 2 estribos em U",
                                                 "grampos": "Envolvendo o estribo: pela 18.2.4 (20φt)",
                                                 "tirante_gama_f": 1.4, "tirante_alfa_0t": 2.0,
                                                 "sem_fundacao": "Pela bitola (ℓb,nec)", "sem_fundacao_m": 0.6,
                                                 "acrescimo_sapata": 0.0, "traspasse_reservatorio": 1.0,   # FR.2a
                                                 "emenda_alternada": "Pelo procedimento França",
                                                 "emenda_alternada_pe_direito": 6.5, "emenda_alternada_folga": 0.05,
                                                 "traspasse_balanco": "Pelo procedimento França",
                                                 "arranque_viga": "Pelo procedimento França",
                                                 "arranque_bloco_alto": "Pelo procedimento França",
                                                 "arranque_bloco_alto_altura": 2.0,
                                                 "unir_lances": True}   # D-1360; FR.2c2; D-581; D-421, D-422, D-309: 3,00 m > 2,00 m, separado; fatia 5
    _l, _a, _b, _c, jun = pm.armar(ed, ed.pilares[0], "Faixa constante no lance", pm.opcoes_de_arranque(proj, ed))
    _l, _a, _b, _c, sep = pm.armar(ed0, ed0.pilares[0], "Faixa constante no lance", pm.opcoes_de_arranque(proj0, ed0))
    assert _posicoes(sep, "arranque")[0].comprimento_cm < _posicoes(jun, "arranque")[0].comprimento_cm
    assert len(_posicoes(sep, "longitudinal")) == len(_posicoes(jun, "longitudinal")) + 1
    docs, _ = dt._pilares(proj, ed)
    docs0, _ = dt._pilares(proj0, ed0)
    assert [d.nome for d in docs] == [d.nome for d in docs0] == ["P1", "P2"]


def test_prumada_numera_o_pilar_e_lance_isolado_numera_cada_lance(processado):
    """D-418 (Eng. Rodrigo, 19/11/2026): prumada única numera por pilar (N1 o arranque, D-311); detalhado por lance,
    cada lance tem a sua numeração, começando em N1."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, proc = processado
    detalhe = pm.opcoes_de_detalhamento(proj, ed)
    docs, avisos = pm.documentos(ed, proc.resultados, proc.esforcos, "Faixa constante no lance", detalhe=dict(detalhe))
    assert not avisos and [d.aplicacao["titulo"] for d in docs] == ["P1 Lances 1 - 2", "P2 Lances 1 - 2"]
    pos = docs[0].aplicacao["dados"]["armacao"]["posicoes"]
    assert pos[0]["tipo"] == "arranque" and [p["numero"] for p in pos] == list(range(1, len(pos) + 1))
    detalhe["modelo"] = "Lance isolado"
    docs, _ = pm.documentos(ed, proc.resultados, proc.esforcos, "Faixa constante no lance", detalhe=detalhe)
    p1 = [d for d in docs if d.aplicacao["titulo"].startswith("P1")]
    assert len(p1) == 2
    marcas = [sorted({o.ferro.marca for o in d.objetos if o.ferro is not None}) for d in p1]
    assert all(m[0] == 1 and m == list(range(1, len(m) + 1)) for m in marcas), marcas


def test_fluxo_detalhar_verificar_emitir(processado, tmp_path):
    import ezdxf

    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, proc = processado
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("pilares",), pilares=proc)
    assert sorted(res.novos) == ["P1", "P2"], res.resumo()
    hist.executar(res.diferenca)
    docs = [d for d in ed.documentos if d.tipo == "armadura_pilar"]
    for d in docs:
        hist.executar(vf.verificar(ed, d.id))
    folha = em.Folha("Det. arm. pilares", "Armação de pilares", "A1", "")
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [d.id for d in docs], max_folhas=2)
    assert not r.nao_couberam
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "19/11/2026")
    assert saida.folhas[0].status == em.EMITIDA
    dxf = next(p for p in saida.arquivos if p.lower().endswith(".dxf"))
    camadas = {e.dxf.layer for b in ezdxf.readfile(dxf).blocks if "P1" in b.name for e in b}
    assert {"FERRO", "TEXTARM", "TITULOS"} <= camadas


def test_simbolos_continua_e_morre(processado):
    """Regra do Eng. Rodrigo (19/11/2026 18h35 Cuiabá): barra com continuidade na de cima (traspasse no mesmo
    alinhamento) continua (○); barra que termina sem outra acima morre (●). O arranque separado faz traspasse com a N
    do primeiro lance, logo continua; a do primeiro lance continua na do segundo; a do último lance morre."""
    from estructo.aplicacoes import pilar_detalhe as pdt
    _proj, ed, proc = processado
    lances, _arr, _base, _cob, arm = _armacao(proc, ed)
    emb = arm.embutimento_arranque
    b0, _e0 = pdt._barras_do_lance(arm, lances, 0, 35, emb)
    b1, _e1 = pdt._barras_do_lance(arm, lances, 1, 35, emb)
    assert [(b.pos.tipo, b.simbolo) for b in b0] == [("arranque", "aberta"), ("longitudinal", "aberta")]
    assert [b.simbolo for b in b1] == ["cheia"]
