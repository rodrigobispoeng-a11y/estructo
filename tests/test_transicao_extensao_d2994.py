"""D-2994 (VI.11h2): só o vão em que o pilar nasce leva o MULETR no pórtico «transição enrijecida».

Oráculo, à mão: VA de (0; 0) a (12; 0), 20 × 50, sobre P1 (0; 0), P2 (6; 0) e P4 (12; 0); o P3 nasce nela em (3; 0). Os
vãos entre centros de apoio são 0 a 6 m e 6 a 12 m; o P3 está no primeiro. Com «Só o vão», Iy e Iz × 10 só nas barras
com x < 6; com «Viga inteira», em todas. A regra é a do TQS lida nas barras «enrijecidas» do FOR0001.POR de oito obras
(1.274 de 1.291 barras iguais; dados só na pasta privada) e a linha «(0) Toda a viga (1) Somente tramos» do CRITPOR.
"""
import pytest

from estructo.analitico import pilares_nascendo as pn
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.tqs import ida
from estructo.tqs.criterios_pasta import ler_criterios_modelo
from test_pilar_nascendo_carga import _pilar

CHAVE = "portico_transicao_extensao"


def _caso(x_nasce=3.0, **kw):
    ed = Edificio("Transição", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, piso, cob = ed.pavimentos
    for nome, x in (("P1", 0.0), ("P2", 6.0), ("P4", 12.0)):
        _pilar(ed, nome, x, 0.0, fund, fund)
    _pilar(ed, "P5", x_nasce, 4.0, fund, piso)
    p3 = _pilar(ed, "P3", x_nasce, 0.0, piso, piso, nasce_em="Viga", **kw)
    va = el.Viga("VA", b=0.20, h=0.50, pontos=[(0.0, 0.0), (12.0, 0.0)])
    piso.vigas.append(va)
    cob.vigas.append(el.Viga("VB", b=0.20, h=0.50, pontos=[(x_nasce, 0.0), (x_nasce, 4.0)]))
    return proj, ed, piso, p3, va


def _enrijecidas(proj, ed, va):
    """[(x do meio da barra da VA, fator)] do pórtico «transição enrijecida»."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    port = pm.portico_resolvido(proj, ed, "teste")
    antes = {b.id: dict(b.modificadores)["ELU_vertical"] for b in port[0].barras if b.modificadores
             and "ELU_vertical" in dict(b.modificadores)}
    saida = []
    for b in port.enrijecido[0].barras:
        o = b.origem[0] if b.origem else None
        if o is not None and o.elemento_id == va.id and o.motivo == "trecho_viga":
            depois = dict(b.modificadores)["ELU_vertical"]
            saida.append(((o.intervalo[0] + o.intervalo[1]) / 2, depois[1] / antes[b.id][1], depois[2] / antes[b.id][2]))
    return sorted(saida)


def test_so_o_vao_em_que_o_pilar_nasce():
    proj, ed, _piso, _p3, va = _caso()
    assert pn.trechos_de_transicao(ed) == {(va.id, 1): ((pytest.approx(0.0), pytest.approx(6.0)),)}
    barras = _enrijecidas(proj, ed, va)
    assert min(x for x, *_ in barras) < 6.0 < max(x for x, *_ in barras)
    for x, iy, iz in barras:
        assert (iy, iz) == pytest.approx((10.0, 10.0) if x < 6.0 else (1.0, 1.0))


def test_viga_inteira_como_o_v22():
    proj, ed, _piso, _p3, va = _caso()
    proj.criterios.append(Criterio(CHAVE, pn.VIGA_INTEIRA, "edifício", ed.id))
    assert all((iy, iz) == pytest.approx((10.0, 10.0)) for _x, iy, iz in _enrijecidas(proj, ed, va))


def test_dois_pilares_em_vaos_diferentes_e_a_marca_sempre():
    _proj, ed, piso, _p3, va = _caso()
    _pilar(ed, "P6", 8.0, 0.0, piso, piso, nasce_em="Viga")
    assert pn.trechos_de_transicao(ed) == {(va.id, 1): ((pytest.approx(0.0), pytest.approx(6.0)),
                                                        (pytest.approx(6.0), pytest.approx(12.0)))}
    va.transicao = "Sempre"
    assert pn.trechos_de_transicao(ed)[(va.id, None)] is None


def test_balanco_vai_do_ultimo_apoio_a_ponta():
    _proj, ed, _piso, _p3, va = _caso(x_nasce=13.0)
    va.pontos = [(0.0, 0.0), (13.0, 0.0)]
    assert pn.trechos_de_transicao(ed) == {(va.id, 1): ((pytest.approx(12.0), pytest.approx(13.0)),)}


def test_pilar_de_compatibilizacao_nao_faz_transicao():
    """OBRA-8: o P706 «NAS COMPAT» sobre a V711, sem barra enrijecida no .POR."""
    _proj, ed, *_ = _caso(trabalho=pn.TRABALHO_COMPATIBILIZA)
    assert pn.trechos_de_transicao(ed) == {}


def test_viga_que_so_apoia_no_ponto_do_pilar_nao_e_transicao():
    """A VC (3; 0)–(3; −4) apoia na VA no ponto em que o P3 nasce: a transição é a VA."""
    _proj, ed, piso, _p3, va = _caso()
    _pilar(ed, "P7", 3.0, -4.0, ed.pavimentos[0], ed.pavimentos[0])
    piso.vigas.append(el.Viga("VC", b=0.20, h=0.40, pontos=[(3.0, 0.0), (3.0, -4.0)]))
    assert set(pn.trechos_de_transicao(ed)) == {(va.id, 1)}


def test_parede_com_a_viga_de_apoio_fora_do_centro_nao_fica_sem_transicao():
    """O P3 vira parede de 1,00 × 0,20 ao longo da VA; a VC, apoio da VA em x = 3,40, passa sob a parede e não sob o centro
    dela: nenhuma outra viga recebe o pilar, e a VA segue de transição no vão de 0 a 3,40."""
    _proj, ed, piso, p3, va = _caso()
    for lc in p3.lances:
        lc.b, lc.h = 1.00, 0.20
    fund = ed.pavimentos[0]
    _pilar(ed, "P7", 3.4, -4.0, fund, fund)
    _pilar(ed, "P8", 3.4, 2.0, fund, fund)
    vc = el.Viga("VC", b=0.20, h=0.60, pontos=[(3.4, -4.0), (3.4, 2.0)])
    piso.vigas.append(vc)
    va.apoios = [vc.id]
    trechos = pn.trechos_de_transicao(ed)
    assert set(trechos) == {(va.id, 1)}
    assert trechos[(va.id, 1)] == ((pytest.approx(0.0), pytest.approx(3.4)),)


def test_viga_inclinada_com_os_apoios_na_planta():
    """Desnível de 1,50 m em 12 m: o detalhamento mede o P2 a 6,047 m (verdadeira grandeza); na planta ele está a 6,00."""
    _proj, ed, _piso, _p3, va = _caso()
    va.dfs, va.dfs_fim = 0.0, -1.5
    assert pn.trechos_de_transicao(ed) == {(va.id, 1): ((pytest.approx(0.0), pytest.approx(6.0)),)}


def test_viga_sem_apoio_fica_inteira():
    _proj, ed, _piso, _p3, va = _caso()
    va.pontos = [(1.0, 0.0), (5.0, 0.0)]
    assert pn.trechos_de_transicao(ed) == {(va.id, 1): None}


def test_ida_marca_so_a_viga_inteira():
    proj, ed, *_ = _caso()

    def marca():
        return next(v for pl in ida.pacote(ed, proj)["plantas"] for v in pl["vigas"] if v["nome"] == "VA").get("transicao")
    assert marca() is None                              # pela geometria: o V26 enrijece o mesmo vão
    proj.criterios.append(Criterio(CHAVE, pn.VIGA_INTEIRA, "edifício", ed.id))
    assert marca() == 1


@pytest.mark.parametrize("critpor, versao, esperado", [
    ("1.00000   (0) Toda a viga (1) Somente tramos", "V22.12.5", pn.SO_O_VAO),          # o CRITPOR manda
    ("0.00000   (0) Toda a viga (1) Somente tramos", "V26.8.42", pn.VIGA_INTEIRA),
    (None, "V26.8.42", pn.SO_O_VAO),                                              # sem a linha, a versão que processou
    (None, "V22.13.2", pn.VIGA_INTEIRA),
    (None, None, None)])
def test_leitura_do_criterio(tmp_path, critpor, versao, esperado):
    esp = tmp_path / "ESPACIAL"
    esp.mkdir()
    if critpor:
        (esp / "CRITPOR.DAT").write_text(critpor + "\n", encoding="latin-1")
    if versao:
        (esp / "PORFOR.LST").write_text(f"TQS Pórtico {versao}\n", encoding="latin-1")
    lido = ler_criterios_modelo(tmp_path).valores.get(CHAVE)
    assert (lido[0] if lido else None) == esperado
