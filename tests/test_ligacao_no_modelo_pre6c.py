"""PRE.6c (24/12/2026, ADR-0022, D-2783 e D-2924): a ligação calculada na ponta da viga do modelo e os avisos dela.

Oráculo à mão, com 4 ø20 e d' = 5 cm na viga 20 × 60 (C40) de 8 m entre pilares 40 × 40 com consolos de 40 cm: a peça assenta a
0,6667 · 0,40 = 0,2667 m da face, logo La = 0,2667 e Lef = 8 − 2 · (0,20 + 0,2667) = 7,0667 m. As = 12,566 cm², d = 0,55 m,
Led = 25 · 0,02 + 0,2667 = 0,7667 m; Rsec = 0,75 · 12,566e-4 · 210e6 · 0,3025/0,7667 = 78 093 kN·m/rad. Eci = 5600·√40 = 35 418 MPa,
I = 0,0036 m⁴, (EI)sec = 63 752 kN·m²; αR = 1/[1 + 3 · 63 752/(78 093 · 7,0667)] = 0,7426; f = 1/[1 + 0,34657 · (0,9/0,5) · 7,0667/8]
= 0,6447. My,lim = 0,9 · 12,566e-4 · 500e3 · 0,55 = 311,0 kN·m.
"""
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.analitico import portico as pt
from estructo.concreto import ligacao_viga_pilar as lvp
from estructo.modelo import articulacao_trecho as at
from estructo.modelo import comandos
from estructo.modelo import elementos as el
from estructo.modelo import ligacao_calculada as lc
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo import pre_moldado as pm
from estructo.vigas import central
from estructo.vigas.armacao import PRINCIPAL, SUPERIOR
from tests.test_apoio_viga_pre5b import com_consolos
from tests.test_ligacao_pre6a import _engaste

F, ALFA = 0.6447, 0.7426


def _caso():
    p, e, v = com_consolos()
    v.capa_ligacao = el.SOLIDARIZADA
    return p, e, v


def _aplicar(e, v, **campos):
    ponta = lc.na_ponta(e, v.id, (0.0, 0.0))
    dados = replace(ponta.dados, d_linha=0.05, **{"msd_rig": 200.0, **campos})
    dif = lc.aplicar(e, v.id, ponta.s, ponta.lado, json.loads(json.dumps(lvp.para_dicionario(dados))))
    comandos.aplicar(e, dif)


def _codigos(p, e, codigo):
    return [a.mensagem for a in pm.avisos_da_central(p, e) if a.codigo == codigo]


def test_le_a_ponta_da_viga():
    _p, e, v = _caso()
    for ponto, pilar, lado in (((1.0, 0.0), "P1", "inicio"), ((7.5, 0.0), "P2", "fim")):
        x = lc.na_ponta(e, v.id, ponto)
        assert (x.pilar, x.lado, x.fator) == (pilar, lado, 0.0)
        d = x.dados
        assert (d.b, d.h, d.fck, d.vao) == pytest.approx((0.20, 0.60, 40.0, 8.0))
        assert (d.la, d.lef) == pytest.approx((0.2667, 7.0667), abs=1e-3)


def test_a_capa_entra_na_altura_e_na_inercia():
    _p, e, v = _caso()
    v.capa_h = 0.05
    d = lc.na_ponta(e, v.id, (0.0, 0.0)).dados
    assert d.h == pytest.approx(0.65) and 0.0036 < d.inercia < 0.20 * 0.65 ** 3 / 12 + 1e-9


def test_sem_consolo_gira_na_face():
    _p, e, v = _caso()
    e.pavimentos[1].consolos.clear()
    d = lc.na_ponta(e, v.id, (0.0, 0.0)).dados
    assert (d.la, d.lef) == pytest.approx((0.0, 7.60))


@pytest.mark.parametrize("mudar, texto", [
    (lambda e, v: setattr(v, "moldada_no_local", True), "não é pré-moldada"),
    (lambda e, v: setattr(v, "capa_ligacao", el.SOLTA), "não é solidarizada")])
def test_recusa_a_viga_sem_ligacao_da_9062(mudar, texto):
    _p, e, v = _caso()
    mudar(e, v)
    with pytest.raises(comandos.ComandoRecusado, match=texto):
        lc.na_ponta(e, v.id, (0.0, 0.0))
    with pytest.raises(comandos.ComandoRecusado, match=texto):
        lc.aplicar(e, v.id, 0.0, "inicio", lvp.para_dicionario(lvp.DadosLigacao()))


def test_aplicar_grava_o_fator_a_analise_usa_e_desfazer_volta():
    p, e, v = _caso()
    v.articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.3, "torcao": 0.0}]
    antes = json.loads(json.dumps(v.articulacoes))
    dados = lvp.para_dicionario(replace(lc.na_ponta(e, v.id, (0.0, 0.0)).dados, d_linha=0.05, msd_rig=200.0))
    h = comandos.Historico(p)
    h.executar(lc.aplicar(e, v.id, 0.0, "inicio", dados))
    v = e.pavimentos[1].vigas[0]
    [a] = v.articulacoes
    assert a["flexao"] == pytest.approx(F, abs=2e-4) and a["torcao"] == 0.0
    assert lvp.calcular(lvp.de_dicionario(a[lig.CALCULADA])).alfa_r == pytest.approx(ALFA, abs=2e-4)
    snap = pt.gerar(p, e)
    fatores = [b.articulacao_i[0] for b in snap.barras if b.articulacao_i]
    assert pytest.approx(F, abs=2e-4) in fatores
    assert not [d for d in snap.diagnosticos if d.codigo == "K2-LIGACAO-VELHA"]
    assert lc.na_ponta(e, v.id, (0.0, 0.0)).dados.msd_rig == 200.0
    h.desfazer()
    assert e.pavimentos[1].vigas[0].articulacoes == antes


def test_fator_velho_quando_a_viga_muda():
    p, e, v = _caso()
    _aplicar(e, v)
    v = e.pavimentos[1].vigas[0]
    v.h = 0.61
    assert "K2-LIGACAO-VELHA" not in {d.codigo for d in pt.gerar(p, e).diagnosticos}
    v.h = 0.90
    [d] = [d for d in pt.gerar(p, e).diagnosticos if d.codigo == "K2-LIGACAO-VELHA"]
    assert d.elemento_id == v.id and "0,64" in d.mensagem


def test_fator_dado_a_mao_depois_apaga_a_ligacao():
    _p, e, v = _caso()
    _aplicar(e, v)
    comandos.aplicar(e, at.articular_trecho(e, v.id, 0.0, "inicio", flexao=0.5))
    assert lig.CALCULADA not in e.pavimentos[1].vigas[0].articulacoes[0]


def test_central_fator_sem_justificativa():
    """f = 0,6447 digitado tem de devolver o αR de onde saiu, 0,74."""
    p, e, v = _caso()
    assert _codigos(p, e, "PRE-18") == []
    v.articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": F}]
    [m] = _codigos(p, e, "PRE-18")
    assert "f = 0,64 (αR = 0,74)" in m and "V1 no P1" in m and "P2" not in m
    _engaste(p, e, F)
    assert "São 2" in _codigos(p, e, "PRE-18")[0]                               # o padrão do edifício também não se justifica
    _aplicar(e, v)
    [m] = _codigos(p, e, "PRE-18")
    assert "V1 no P2" in m and "P1" not in m


def test_central_ligacao_nao_verificada():
    p, e, v = _caso()
    _aplicar(e, v, msd_rig=0.0)
    assert "sem o momento de engaste perfeito" in _codigos(p, e, "PRE-19")[0]
    _aplicar(e, e.pavimentos[1].vigas[0], msd_rig=342.1)                        # 1,10 · 311,0
    assert "em 10 %" in _codigos(p, e, "PRE-19")[0]
    _aplicar(e, e.pavimentos[1].vigas[0], msd_rig=310.0)
    assert _codigos(p, e, "PRE-19") == []


def _conferir(a, pedida, *barras):
    a = {"face": 0.2, lig.PILAR_DO_APOIO: "P1", **a}
    flexao = [SimpleNamespace(rotulo="Apoio P1", resultado=SimpleNamespace(as_adotada=pedida))]
    return lc.conferir_armadura([a], SimpleNamespace(inclinacao=0.0), SimpleNamespace(flexao=flexao), [
        SimpleNamespace(face=SUPERIOR, papel=papel, phi=phi, qtd=n, s0=s0, s1=s1) for n, phi, s0, s1, papel in barras])


def test_armadura_da_ligacao_contra_a_da_viga():
    """4 ø20 = 12,57 cm² na ligação. Barra que não chega à face do pilar e porta-estribo não contam."""
    _p, e, v = _caso()
    _aplicar(e, v)
    [a] = e.pavimentos[1].vigas[0].articulacoes
    ok = (4, 20.0, 0.0, 2.0, PRINCIPAL)
    assert _conferir(a, 10.0, ok) == ()
    assert "pede 14,00 cm²" in _conferir(a, 14.0, ok)[0]
    [m] = _conferir(a, 10.0, (4, 16.0, 0.0, 2.0, PRINCIPAL), (2, 20.0, 1.0, 3.0, PRINCIPAL), (2, 20.0, 0.0, 8.0, "PORTA"))
    assert "tem 8,04 cm²" in m
    assert "não tem nenhuma" in _conferir({"flexao": 0.5}, 0.0)[0]


def test_conferencia_chega_a_central():
    p, e, v = _caso()
    r = central.ResultadoVigaEdificio(e.pavimentos[1].id, v.id, None, (), "sem cálculo", ligacao=("a ligação no P1 mudou.",))
    assert [a.mensagem for a in central.avisos_de_vigas(p, e, [r]) if a.codigo == "VIG-12"] == ["V1 (Cobertura): a ligação no P1 mudou."]


def test_barras_detalhadas_entram_na_calculadora():
    """4 ø20 e, juntando as bitolas menores na mais fina, 2 ø16 + 2 ø12,5 = 6,476 cm² = 5 ø12,5 (6,136), arredondado para baixo."""
    _p, e, v = _caso()
    barras = [SimpleNamespace(face=SUPERIOR, papel=PRINCIPAL, phi=phi, qtd=n, s0=0.0, s1=2.0) for n, phi in ((4, 20.0), (2, 16.0), (2, 12.5))]
    d = lc.na_ponta(e, v.id, (0.0, 0.0), barras=barras).dados
    assert (d.n_dentro, d.phi_dentro, d.n_fora, d.phi_fora) == (4, 20.0, 5, 12.5)


def test_central_metade_da_armadura_pelo_pilar():
    """2 ø20 pelo pilar e 3 ø20 ao lado: 40 %."""
    p, e, v = _caso()
    _aplicar(e, v, n_dentro=2, n_fora=3, phi_fora=20.0)
    [m] = _codigos(p, e, "PRE-19")
    assert "menos de 50 %" in m


def test_processamento_da_viga_confere_a_ligacao():
    """Parede de 10 kN/m: o cálculo pede bem menos que 8 ø25 = 39,27 cm², e o detalhe também tem menos."""
    from tests.test_apoio_rigido_pre6b import _processada
    p, e, v = _caso()
    v.cargas.append(el.CargaAplicada("Permanente", 10.0))
    _aplicar(e, v, n_dentro=8, phi_dentro=25.0)
    v = e.pavimentos[1].vigas[0]
    vp = _processada(p, e).vigas[v.id]
    assert vp.calculada and len(vp.ligacao) == 1 and "calculada com 39,27 cm²" in vp.ligacao[0] and "o detalhe da viga tem" in vp.ligacao[0]
    assert vp.resultado_central("P").ligacao == vp.ligacao


# --- a mola do pórtico é o Rsec da calculadora ----------------------------------------------------------------------
def _mola_do_portico(p, e, viga_id):
    """K = f/(1 − f)·3·E·I/L da ponta inicial da viga no pórtico gerado, com Ecs = 0,9·Eci do C40."""
    snap = pt.gerar(p, e)
    assert not [d for d in snap.diagnosticos if d.codigo == "K2-LIGACAO-VELHA"]
    secoes = {x.id: x for x in snap.secoes}
    b = min((b for b in snap.barras if b.articulacao_i and b.origem[0].elemento_id == viga_id), key=lambda b: b.origem[0].intervalo[0])
    f, vao = b.articulacao_i[0], b.articulacao_i[4]
    return f / (1 - f) * 3 * 0.9 * 5600e3 * 40 ** 0.5 * secoes[b.secao_id].iy / vao


@pytest.mark.parametrize("caso", ("um vão", "caimento", "sobre o pilar do meio"))
def test_mola_do_portico_e_o_rsec(caso):
    """Rsec = 78 093 kN·m/rad (cabeçalho) nos três: o caimento de 5 cm não tira o consolo, e o apoio do meio não estica o vão da mola."""
    if caso == "sobre o pilar do meio":
        p, e, v = _sobre_o_pilar_do_meio()
        d = lc.na_ponta(e, v.id, (0.0, 0.0)).dados
        assert (d.vao, d.lef) == pytest.approx((8.0, 8.0 - 0.4667), abs=1e-3)       # do consolo ao eixo do pilar do meio
    else:
        p, e, v = _caso()
        if caso == "caimento":
            v.dfs_fim = v.dfs + 0.05
    assert lc.na_ponta(e, v.id, (0.0, 0.0)).dados.la == pytest.approx(0.2667, abs=1e-3)
    _aplicar(e, v)
    assert _mola_do_portico(p, e, v.id) == pytest.approx(78093, rel=2e-3)


def _sobre_o_pilar_do_meio():
    """A viga de 16 m em uma peça: consolos em P1 e P3, e o P2 termina debaixo dela."""
    from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (2, 180)))
    v = e.pavimentos[1].vigas[0]
    v.capa_ligacao = el.SOLIDARIZADA
    meio = e.pilares[1]
    meio.morre_pavimento_id = e.pavimentos[1].id
    el.sincronizar_lances(e, meio)
    meio.desnivel_topo = 0.61
    return p, e, v


def test_balanco_fica_fora():
    """O balanço solidarizado na montagem engasta para ficar de pé: nem aviso, nem calculadora."""
    p, e, v = _caso()
    v.pontos = [(0.0, 0.0), (10.0, 0.0)]
    v.capa_ligacao = el.NA_MONTAGEM
    ls = lig.ligacoes(e, e.pavimentos[1].id, 1, p.criterios)[v.id]
    if [a for a in ls if a["lado"] == "inicio" and a["s"] > 7]:
        assert _codigos(p, e, "PRE-18") == []
        with pytest.raises(comandos.ComandoRecusado, match="balanço"):
            lc.na_ponta(e, v.id, (9.5, 0.0))
    else:
        pytest.fail(f"sem ligação do balanço: {ls}")


def test_ponta_livre_alem_do_pilar_do_meio():
    """Peça de 10 m com consolo no P1, apoiada sobre o P2 em 8 m e 2 m em balanço: tem dois apoios, e a ligação no P1 é de vão."""
    from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo
    p, e = pre_moldado_continuo((0.0, 8.0), 10.0, ((0, 0),))
    v, sob = e.pavimentos[1].vigas[0], e.pilares[1]
    v.capa_ligacao, sob.desnivel_topo = el.SOLIDARIZADA, 0.61
    sob.morre_pavimento_id = e.pavimentos[1].id
    el.sincronizar_lances(e, sob)
    d = lc.na_ponta(e, v.id, (0.0, 0.0)).dados
    assert (d.vao, d.lef) == pytest.approx((8.0, 7.5333), abs=1e-3)
    _engaste(p, e, 0.5)
    assert "V1 no P1" in _codigos(p, e, "PRE-18")[0]
    _aplicar(e, v)
    assert _mola_do_portico(p, e, v.id) == pytest.approx(78093, rel=2e-3)
