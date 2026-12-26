"""D-3150 (VI.11f4j): o pilar que nasce com o centro fora da seção do de baixo, em cima da viga que o recebe («RP», D-3130),
descarrega na viga: no pórtico a base liga ao nó da viga e na grelha a carga dele entra na viga (OBRA-13, P802 na V110).

LDF inventado: o PA (30 × 20) morre no Tipo em x = 0 (seção de −0,15 a 0,15), o PC (14 × 20) nasce em x = 0,20 (área comum de
2 cm com o PA, centro 5 cm fora) e a V1 vai de x = 0 a 5,00 m. Oráculo: equilíbrio à mão. O cortante da V1 salta, no nó em
x = 0,20, o que o PC traz; antes ele ia direto ao topo do PA e o cortante não saltava.
"""
import pytest

from estructo.analitico import pilares_nascendo as pn
from estructo.analitico import portico
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.modelo import Projeto
from estructo.modelo.elementos import APOIOS_PILAR
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf
from estructo.vigas import processamento as pv
from test_importar_ldf import FATOR
from test_importar_ldf_transicao_ao_lado_do_pilar_d3130 import _ldf


def _edificio(x_cm: float, no: str = "3RPC"):
    base = _ldf("1PA 2PB", (("PA", 1, "NAS"), ("PB", 2, "NAS")), x_cm)
    tipo = _ldf(f"1PA {no} 2PB", (("PA", 1, "MOR"), ("PB", 2, "CON"), ("PC", 3, "NAS")), x_cm)
    topo = _ldf("3PC 2PB", (("PB", 2, "MOR"), ("PC", 3, "MOR")), x_cm)
    e, _avisos = edificio_de_ldf("Teste", [PlantaTQS(n, t, c, 3.0, ler_ldf(texto, FATOR)) for n, t, c, texto in (
        ("Topo", "Cobertura", 6.0, topo), ("Tipo", "Tipo", 3.0, tipo), ("Base", "Fundação", 0.0, base))], 25.0)
    return e, next(p for p in e.pilares if p.nome == "PC"), next(p for p in e.pavimentos if p.nome == "Tipo")


def _elo(e, pc):
    s = portico.gerar(Projeto(edificios=[e]), e)
    assert not s.erros
    (elo,) = [b for b in s.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "pilar_sobre_pilar"]
    nos = {n.id: n for n in s.nos}
    return {o.elemento_id for o in elo.origem} - {pc.id}, [nos[k] for k in (elo.no_i, elo.no_j)], s


def test_no_portico_a_base_liga_a_viga_que_o_recebe():
    e, pc, tipo = _edificio(20.0)
    outro, (a, b), s = _elo(e, pc)
    assert outro == {tipo.vigas[0].id}
    assert (a.x, b.x) == pytest.approx((0.20, 0.20)) and (a.y, b.y) == pytest.approx((0.0, 0.0))
    # a V1 tem um trecho de 20 cm entre o nó do PA e o do PC: é ele que leva a carga
    nos = {n.id: n for n in s.nos}
    trechos = sorted(tuple(sorted((round(nos[q.no_i].x, 3), round(nos[q.no_j].x, 3)))) for q in s.barras
                     if q.tipo == "portico" and q.origem[0].elemento_id == tipo.vigas[0].id)
    assert trechos == [(0.0, 0.2), (0.2, 5.0)]


@pytest.mark.parametrize("x_cm, no", [(13.0, "3RPC"), (20.0, "3PC")])
def test_com_o_centro_no_de_baixo_ou_sem_a_viga_receber_liga_ao_pilar(x_cm, no):
    e, pc, tipo = _edificio(x_cm, no)
    outro, _nos, _s = _elo(e, pc)
    assert outro == {p.id for p in e.pilares if p.nome == "PA"}
    assert not pn.ao_lado_do_de_baixo(e, pc) and pn.nascendo_na_planta(e, tipo.id) == []


def test_na_grelha_a_carga_dele_entra_na_viga_no_centro_do_pilar():
    e, pc, tipo = _edificio(20.0)
    assert [p.nome for p in pn.nascendo_na_planta(e, tipo.id)] == ["PC"]
    projeto = Projeto(edificios=[e])
    proc = pv.resolver_grelha(projeto, e, tipo.id)
    cargas = [c for c in proc.snapshot.cargas_concentradas if c.origem[0].motivo == pn.MOTIVO and c.caso == "PP"]
    assert [c.origem[0].elemento_id for c in cargas] == [pc.id]
    # peso à mão: V1 da cobertura, 14/50, apoiada só no PC e no PB; o PC leva a reação dela mais 0,14 · 0,20 · 3,00 · 25 = 2,1 kN
    cobertura = next(p for p in e.pavimentos if p.nome == "Topo")
    topo = pv.resolver_grelha(projeto, e, cobertura.id)
    reacao = pn.reacao_na_grelha(topo.snapshot, topo.resultados, pc.id)["PP"]
    assert reacao == pytest.approx(0.14 * 0.50 * 25 * 4.80 / 2, rel=0.05)
    assert -cargas[0].forca[2] == pytest.approx(reacao + 2.1, abs=1e-3)
    # equilíbrio do Tipo: os apoios levam o peso da V1 e o que o PC trouxe
    total = sum(pn.reacao_na_grelha(proc.snapshot, proc.resultados, p.id)["PP"] for p in e.pilares)
    assert total - (reacao + 2.1) == pytest.approx(0.14 * 0.50 * 25 * 5.00, rel=0.05)


def test_sem_pilar_embaixo_nada_muda():
    e, _pc, _tipo = _edificio(20.0)
    base = next(p for p in e.pavimentos if p.nome == "Base")
    for v in base.vigas:
        v.transicao = "Sempre"
    for p in e.pilares:
        if p.nome != "PC":
            p.nasce_em = APOIOS_PILAR[3]
            assert not pn.ao_lado_do_de_baixo(e, p)
    assert pn.nascendo_na_planta(e, base.id) == []


def test_viga_sempre_sem_vertice_sob_o_pilar_nao_o_recebe():
    """A viga é «Sempre» por outro motivo (dado à mão ou outro pilar com «RP»): o PC segue ligado ao PA, no pórtico e na grelha (D-1420)."""
    e, pc, tipo = _edificio(20.0, "3PC")
    v = tipo.vigas[0]
    v.transicao, v.pontos = "Sempre", [v.pontos[0], v.pontos[-1]]
    outro, _nos, _s = _elo(e, pc)
    assert outro == {p.id for p in e.pilares if p.nome == "PA"}
    assert pn.nascendo_na_planta(e, tipo.id) == []


def test_o_cortante_da_viga_salta_a_carga_do_pilar_no_portico():
    """Peso próprio no pórtico: a força vertical nas pontas dos dois trechos da V1, no nó em x = 0,20, soma o que o PC traz: metade da V1 da
    cobertura (0,14 · 0,50 · 4,80 · 25 / 2 = 4,2 kN) e o peso do lance dele (2,1 kN). Ligado ao topo do PA, a soma era zero."""
    e, _pc, tipo = _edificio(20.0)
    snap, resultados, *_ = pm.portico_resolvido(Projeto(edificios=[e]), e, "teste")
    nos, r = {n.id: n for n in snap.nos}, resultados["PP"]
    salto = 0.0
    for b in snap.barras:
        if b.tipo == "portico" and b.origem[0].elemento_id == tipo.vigas[0].id:
            for no, fz in ((b.no_i, r.esforcos[b.id][2]), (b.no_j, r.esforcos[b.id][8])):
                salto += fz if abs(nos[no].x - 0.20) < 1e-6 else 0.0
    assert abs(salto) == pytest.approx(4.2 + 2.1, rel=0.05)


def test_na_ida_ao_tqs_ele_nasce_em_viga():
    """D-3791: o PC em cima da V1 vai «Viga»; com o centro sobre o PA (13 cm) segue nascendo no pilar."""
    from estructo.tqs import ida

    def nasce(x_cm):
        e, _pc, _tipo = _edificio(x_cm)
        return next(p["nasce_em"] for p in ida.pacote(e)["pilares"] if p["nome"] == "PC")
    assert nasce(20.0) == "Viga" and nasce(13.0) != "Viga"
