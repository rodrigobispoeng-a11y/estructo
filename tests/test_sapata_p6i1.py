"""P.6i1 (pedido de 13/11/2026 16h48; domínio combinado com a frente de Blocos): sapata e viga alavanca no modelo.

Caso à mão: Fundação na cota 0 (altura 3,00), Tipo na cota 3,00. Pilares 20 × 50 (b = 0,20 em x, h = 0,50 em y,
ângulo 0, inserção no centro), nascendo na Fundação: P1 em (5,00; 2,00), na divisa, e P2 em (10,00; 2,00).
- S1, sapata de divisa do P1: origem (5,00; 2,00), ângulo 90°, contorno local u ∈ [−0,80; 0,80], v ∈ [−0,60; 0,60]
  (1,60 × 1,20), h1 = 0,60, h0 = 0,25, topo 10 cm abaixo da Fundação (desnível 0,10).
  Local → planta com θ = 90°: (u, v) → (5 − v; 2 + u). Cantos: (−0,80; −0,60) → (5,60; 1,20); (0,80; −0,60) →
  (5,60; 2,80); (0,80; 0,60) → (4,40; 2,80); (−0,80; 0,60) → (4,40; 1,20). Topo na cota 0 − 0,10 = −0,10.
  Pilar P1 na planta x ∈ [4,90; 5,10], y ∈ [1,75; 2,25]: dentro de x ∈ [4,40; 5,60], y ∈ [1,20; 2,80].
- S2, sapata isolada do P2: origem (10,00; 2,00), ângulo 0, contorno ±0,90 (1,80 × 1,80).
- VA1: liga S1 (divisa) a S2 (equilíbrio), 25 × 60.
- Espelhar pela reta y = 2 (θ = 0): a origem fica; o ângulo vira 2·0 − 90° = 270°; o contorno local espelha em v e
  segue anti-horário. Ponto local (0,80; 0,60) da S1 → planta (4,40; 2,80) → espelhado (4,40; 1,20). Depois do comando,
  o mesmo canto é local (0,80; −0,60) com θ = 270°: (u, v) → (5 + v; 2 − u) = (4,40; 1,20).
- Girar 90° em volta de (10; 2): a S2 fica com ângulo 90° e a origem no lugar; o canto local (0,90; 0,90) vai para
  (10 − 0,90; 2 + 0,90) = (9,10; 2,90).
"""
import json
import math

import pytest

from estructo.fundacoes.blocos import contrato as ct
from estructo.geometria import poligonos as pg
from estructo.modelo import AVISO, ERRO, Edificio, Pavimento, Projeto, validar
from estructo.modelo import arquivo
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import sapatas as sp
from estructo.modelo.blocos import para_planta

RET_S1 = [(-0.80, -0.60), (0.80, -0.60), (0.80, 0.60), (-0.80, 0.60)]
RET_S2 = [(-0.90, -0.90), (0.90, -0.90), (0.90, 0.90), (-0.90, 0.90)]


def _pilar(ed, nome, x, y):
    fund, tipo = ed.pavimentos
    p = el.Pilar(nome, id=nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                 nasce_em="Pilar, sapata, bloco, tubulão ou cortina")
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.50
    ed.pilares.append(p)


def _caso():
    ed = Edificio("Sapatas", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                        Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund = ed.pavimentos[0]
    _pilar(ed, "P1", 5.0, 2.0)
    _pilar(ed, "P2", 10.0, 2.0)
    s1 = el.Sapata("S1", id="S1", tipo="Divisa", origem=(5.0, 2.0), angulo=math.pi / 2, contorno=list(RET_S1),
                   altura=0.60, altura_borda=0.25, desnivel_topo=0.10, pilares=["P1"])
    s2 = el.Sapata("S2", id="S2", tipo="Isolada", origem=(10.0, 2.0), contorno=list(RET_S2), pilares=["P2"])
    va = el.VigaAlavanca("VA1", id="VA1", sapata_divisa="S1", equilibrio="S2", b=0.25, h=0.60)
    fund.sapatas += [s1, s2]
    fund.vigas_alavanca.append(va)
    return proj, ed, fund, s1, s2, va


def _problemas(proj, sev=ERRO):
    return [p for p in validar(proj) if p.severidade == sev and ("sapatas" in p.caminho or "vigas_alavanca" in p.caminho
                                                                 or "blocos" in p.caminho)]


def _arred(pts):
    return sorted((round(x, 9) + 0.0, round(y, 9) + 0.0) for x, y in pts)


def test_geometria_e_cota_do_topo():
    *_r, s1, _s2, _va = _caso()
    assert _arred(sp.contorno_na_planta(s1)) == [(4.4, 1.2), (4.4, 2.8), (5.6, 1.2), (5.6, 2.8)]
    assert sp.cota_do_topo(s1, 0.0) == pytest.approx(-0.10)
    assert sp.cota_do_topo(s1, 3.0) == pytest.approx(2.90)


def test_modelo_valido_e_arquivo(tmp_path):
    proj, ed, fund, s1, s2, va = _caso()
    assert not _problemas(proj) and not _problemas(proj, AVISO), [p.mensagem for p in validar(proj)]
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "s.estr"))
    pav = lido.edificios[0].pavimentos[0]
    assert pav.sapatas == [s1, s2] and pav.vigas_alavanca == [va]
    assert isinstance(pav.sapatas[0].origem, tuple) and isinstance(pav.sapatas[0].contorno[0], tuple)
    # JSON provisório de antes do P.6i1 (sem as listas): abre com as listas vazias
    caminho = provisorio.salvar(proj, tmp_path / "s.json")
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    for p in dados["projeto"]["edificios"][0]["pavimentos"]:
        del p["sapatas"], p["vigas_alavanca"]
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    antigo = provisorio.abrir(caminho)
    assert all(p.sapatas == [] and p.vigas_alavanca == [] for p in antigo.edificios[0].pavimentos)


def _sai(s1, ed):          # S1 levada para y ∈ [2,20; 3,80]: o P1 (y de 1,75 a 2,25) sai da sapata
    s1.origem = (5.0, 3.0)


@pytest.mark.parametrize("mudar, trecho, sev", [
    (lambda s, ed: setattr(s, "tipo", "Tubulão"), "tipo de sapata", ERRO),
    (lambda s, ed: setattr(s, "origem", (float("nan"), 0.0)), "origem", ERRO),
    (lambda s, ed: setattr(s, "contorno", [(0.0, 0.0), (1.0, 0.0)]), "contorno", ERRO),
    (lambda s, ed: setattr(s, "altura", 0.0), "altura (h1)", ERRO),
    (lambda s, ed: setattr(s, "altura_borda", 0.70), "altura na borda", ERRO),     # h0 0,70 > h1 0,60
    (lambda s, ed: setattr(s, "altura_borda", 0.0), "altura na borda", ERRO),
    (lambda s, ed: setattr(s, "fck", -1.0), "fck", ERRO),
    (lambda s, ed: setattr(s, "cobrimento", 0.0), "cobrimento", ERRO),
    (lambda s, ed: setattr(s, "pilares", ["P1", "P1"]), "pilar repetido", ERRO),
    (lambda s, ed: setattr(s, "pilares", ["P1", "P2"]), "com mais de um pilar", ERRO),
    (lambda s, ed: setattr(s, "pilares", ["P9"]), "pilar inexistente", ERRO),
    (lambda s, ed: setattr(ed.pilares[0], "nasce_pavimento_id", ed.pavimentos[1].id), "não nasce", ERRO),
    (_sai, "sai da sapata", AVISO),
    (lambda s, ed: setattr(s, "tipo", "Associada"), "menos de dois pilares", AVISO),
])
def test_validacao_da_sapata(mudar, trecho, sev):
    proj, ed, _fund, s1, _s2, _va = _caso()
    mudar(s1, ed)
    assert any(trecho in p.mensagem for p in _problemas(proj, sev)), [p.mensagem for p in validar(proj)]


def test_associada_com_dois_pilares_e_valida():
    proj, ed, fund, s1, s2, va = _caso()
    fund.vigas_alavanca.clear()
    fund.sapatas.remove(s2)
    # P1 em x ∈ [4,90; 5,10] e P2 levado para (6,00; 2,00): x ∈ [5,90; 6,10]; sapata local u ∈ [−0,80; 0,80] com θ = 0
    # e origem (5,50; 2,00) cobre x ∈ [4,70; 6,30], y ∈ [1,40; 2,60]
    ed.pilares[1].x = 6.0
    s1.tipo, s1.origem, s1.angulo, s1.pilares = "Associada", (5.5, 2.0), 0.0, ["P1", "P2"]
    assert not _problemas(proj) and not _problemas(proj, AVISO), [p.mensagem for p in validar(proj)]


@pytest.mark.parametrize("mudar, trecho", [
    (lambda va, ed, s2: setattr(va, "b", 0.0), "b deve"),
    (lambda va, ed, s2: setattr(va, "h", -0.6), "h deve"),
    (lambda va, ed, s2: setattr(va, "sapata_divisa", "S9"), "sem a sapata de divisa"),
    (lambda va, ed, s2: setattr(va, "sapata_divisa", "S2"), "não é sapata de divisa"),
    (lambda va, ed, s2: setattr(va, "equilibrio", "S1"), "própria sapata de divisa"),
    (lambda va, ed, s2: setattr(va, "equilibrio", "X9"), "sem a sapata ou o pilar de equilíbrio"),
    (lambda va, ed, s2: (setattr(va, "equilibrio", "P2"),
                         setattr(ed.pilares[1], "nasce_pavimento_id", ed.pavimentos[1].id)), "não nasce"),
])
def test_validacao_da_viga_alavanca(mudar, trecho):
    proj, ed, _fund, _s1, s2, va = _caso()
    mudar(va, ed, s2)
    assert any(trecho in p.mensagem for p in _problemas(proj)), [p.mensagem for p in validar(proj)]


def test_viga_alavanca_com_pilar_de_equilibrio_e_valida():
    proj, ed, fund, s1, s2, va = _caso()
    va.equilibrio = "P2"
    assert not _problemas(proj)


def test_nome_repetido_e_pilar_em_duas_fundacoes():
    proj, ed, fund, s1, s2, va = _caso()
    fund.sapatas.append(el.Sapata("S1", origem=(20.0, 2.0), contorno=list(RET_S2)))
    fund.vigas_alavanca.append(el.VigaAlavanca("VA1", sapata_divisa="S1", equilibrio="S2"))
    msgs = [p.mensagem for p in _problemas(proj)]
    assert any("nome de sapata repetido" in m for m in msgs), msgs
    assert any("nome de viga alavanca repetido" in m for m in msgs), msgs
    # o P2 numa sapata e num bloco ao mesmo tempo: a checagem junta blocos e sapatas
    proj, ed, fund, s1, s2, va = _caso()
    fund.blocos.append(el.BlocoEstacas("B1", origem=(10.0, 2.0), contorno=list(RET_S2), pilares=["P2"],
                                       estacas=[ct.Estaca("E1", 0.0, 0.0, 0.40)]))
    assert any("outra fundação" in p.mensagem for p in _problemas(proj))
    assert sp.fundacao_do_pilar(fund, "P1") is s1
    assert sp.fundacao_do_pilar(fund, "P2") is fund.blocos[0]          # o bloco vem antes (ordem: blocos, sapatas)
    assert sp.fundacao_do_pilar(fund, "P9") is None
    assert sp.fundacao_do_pilar(ed.pavimentos[1], "P1") is None


def test_comandos_criar_alterar_apagar_e_desfazer():
    proj, ed, fund, s1, s2, va = _caso()
    fund.sapatas.clear()
    fund.vigas_alavanca.clear()
    for obj in (s1, s2, va):
        cmd.aplicar(ed, cmd.criar(ed, obj, fund.id))
    assert fund.sapatas == [s1, s2] and fund.vigas_alavanca == [va]
    assert cmd.localizar(ed, "S1")[0] == "Sapata" and cmd.localizar(ed, "VA1")[0] == "VigaAlavanca"
    dif = cmd.alterar(ed, "S1", altura=0.80)
    cmd.aplicar(ed, dif)
    assert s1.altura == 0.80
    cmd.reverter(ed, dif)
    assert s1.altura == 0.60
    dif = cmd.mover(ed, ["S1", "P1"], 0.0, 1.0)        # 16/12/2026: 1 m tiraria o P1 da base (a S1 se soltaria)
    cmd.aplicar(ed, dif)
    assert s1.origem == pytest.approx((5.0, 3.0))
    cmd.reverter(ed, dif)
    # a VA depende da sapata; com propagar, sai junto
    with pytest.raises(cmd.ComandoRecusado):
        cmd.apagar(ed, ["S1"])
    dif = cmd.apagar(ed, ["S1"], propagar=True)
    cmd.aplicar(ed, dif)
    assert fund.sapatas == [s2] and fund.vigas_alavanca == []
    cmd.reverter(ed, dif)
    assert [s.id for s in fund.sapatas] == ["S1", "S2"] and [v.id for v in fund.vigas_alavanca] == ["VA1"]
    # o pilar apagado sai da sapata (com propagar), e volta ao desfazer
    with pytest.raises(cmd.ComandoRecusado):
        cmd.apagar(ed, ["P2"])
    dif = cmd.apagar(ed, ["P2"], propagar=True)
    cmd.aplicar(ed, dif)
    assert fund.sapatas[1].pilares == []
    cmd.reverter(ed, dif)
    assert fund.sapatas[1].pilares == ["P2"]


def test_espelhar_e_girar():
    proj, ed, fund, s1, s2, va = _caso()
    assert para_planta(s1, (0.80, 0.60)) == pytest.approx((4.4, 2.8))
    cmd.aplicar(ed, cmd.espelhar(ed, ["S1"], (0.0, 2.0), (10.0, 2.0), apagar_originais=True))
    s = next(x for x in fund.sapatas if x.nome == "S1")
    assert s.origem == pytest.approx((5.0, 2.0))
    assert s.angulo == pytest.approx(3 * math.pi / 2)
    assert (0.80, -0.60) in [(round(u, 9) + 0.0, round(v, 9) + 0.0) for u, v in s.contorno]
    assert para_planta(s, (0.80, -0.60)) == pytest.approx((4.4, 1.2))
    assert pg.area_assinada(s.contorno) > 0                     # continua anti-horário
    proj, ed, fund, s1, s2, va = _caso()
    cmd.aplicar(ed, cmd.girar(ed, ["S2"], (10.0, 2.0), math.pi / 2))
    s = next(x for x in fund.sapatas if x.nome == "S2")
    assert s.angulo == pytest.approx(math.pi / 2) and s.origem == pytest.approx((10.0, 2.0))
    assert para_planta(s, (0.90, 0.90)) == pytest.approx((9.1, 2.9))


def test_copiar_religa_so_o_que_foi_copiado_junto():
    proj, ed, fund, s1, s2, va = _caso()
    cmd.aplicar(ed, cmd.copiar(ed, ["S1", "S2", "VA1", "P1"], 20.0, 0.0))
    novas = fund.sapatas[2:]
    nova_va = fund.vigas_alavanca[1]
    p1_novo = ed.pilares[-1]
    assert p1_novo.id != "P1" and novas[0].pilares == [p1_novo.id]
    assert novas[1].pilares == []                               # o P2 não foi copiado: um pilar nasce numa fundação só
    assert (nova_va.sapata_divisa, nova_va.equilibrio) == (novas[0].id, novas[1].id)
    assert novas[0].origem == pytest.approx((25.0, 2.0))
    # a VA copiada sozinha não aponta as sapatas do original (fica sem ligação, e a validação acusa)
    proj, ed, fund, s1, s2, va = _caso()
    cmd.aplicar(ed, cmd.copiar(ed, ["VA1"], 0.0, 5.0))
    assert (fund.vigas_alavanca[1].sapata_divisa, fund.vigas_alavanca[1].equilibrio) == ("", "")
    assert any("sem a sapata de divisa" in p.mensagem for p in _problemas(proj))


def test_c05_pilar_sobre_fundacao():
    """D-276 (decisão do Eng. Rodrigo, 14/11/2026): o pilar que nasce em «Pilar, sapata, bloco, tubulão ou cortina»
    precisa de apoio reconhecido embaixo (aqui, a sapata que o lista), também na planta de fundação; «Vinculado no
    solo» não exige fundação lançada."""
    from estructo.modelo import consistencia_planta as cp
    proj, ed, fund, s1, s2, va = _caso()
    assert cp.pilares_sem_apoio(ed, fund) == []
    s2.pilares = []                                             # o P2 fica sem fundação
    fund.vigas_alavanca.clear()
    assert cp.pilares_sem_apoio(ed, fund) == ["P2"]
    ed.pilares[1].nasce_em = el.APOIOS_PILAR[0]                 # «Vinculado no solo»: não exige a fundação lançada
    assert cp.pilares_sem_apoio(ed, fund) == []
    proj, ed, fund, *_r = _caso()
    fund.sapatas.clear()
    fund.vigas_alavanca.clear()
    assert cp.pilares_sem_apoio(ed, fund) == ["P1", "P2"]       # nenhuma fundação lançada: os dois acusam


def test_excecao_de_pavimento_tipo_na_sapata_e_validada():
    """Revisão do P.6i1: a sapata da ocorrência passa pela validação da sapata (não pela do pilar)."""
    from estructo.modelo.pavimento_tipo import chave
    proj, ed, fund, s1, s2, va = _caso()
    fund.repeticoes = 2
    s1.excecoes = {chave(fund.id, 2): {"altura": 0.0}}
    va.excecoes = {chave(fund.id, 2): {"b": 0.0}}
    msgs = [p.mensagem for p in validar(proj) if p.severidade == ERRO]
    assert any("ocorrência 2" in m and "altura (h1)" in m for m in msgs), msgs
    assert any("ocorrência 2" in m and "b deve" in m for m in msgs), msgs
