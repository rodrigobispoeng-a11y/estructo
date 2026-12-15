"""VI.11z11 (D-2335): a grelha da transferência ao pórtico leva o pilar que nasce em viga pela normal do pórtico
enrijecido, como o TQS, com o pórtico resolvido duas vezes.

Medido na obra-padrão (TQS V26, pacote privado, só leitura): o P16 nasce na V5 da Transição e o FOR0003M.GRE da planta
(a grelha que dá as cargas das lajes ao FOR0001.POR) põe na barra 31 da V5 PP 22,824, G 4,624 e Q 6,925 tf: a normal do
P16 no pórtico enrijecido (CARPIL, 34,26 tf no pé do lance; Estructo 22,816 / 4,739 / 6,763 tf). A descida das grelhas
de cima (D-1934) dava 26,9 tf de PP; a V5 cedia mais e a laje levava 0,2 tf a mais à V7 junto do P8 (R mín P8 +3,6 %).
Com a normal: carga da laje na V7 junto do P8, caso PP, 4,597 + 4,287 tf no Estructo × 4,639 + 4,253 do TQS.
Oráculos escritos à mão em cada teste (corpo livre do pilar e as forças dadas).
"""
import pytest

from estructo.analitico import grelha, transferencia
from estructo.analitico import pilares_nascendo as pn
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.modelo import Criterio
from tests.test_grelha_cobertura_obra2_vi10b3l import _transicao

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")


def _cargas_do_pilar(g, pilar_id):
    return {c.caso: -c.forca[2] for c in g.cargas_concentradas if c.origem[0].elemento_id == pilar_id}


def test_com_normais_a_viga_de_transicao_recebe_a_normal_dada_e_nao_a_descida():
    """Oráculo: com `normais` = {P3: PP 10 kN, Permanente 7 kN} a carga do P3 na VT da grelha da transferência é
    exatamente essa (a «carga estimada nas vigas de transição» do TQS), por caso; sem `normais`, a descida (D-1934),
    que no PP tem o peso do lance (25 × 0,20 × 0,20 × 3,00 = 3,0 kN) somado à reação da cobertura."""
    proj, ed, piso, _cob, p3, vt = _transicao()
    base = grelha.carregada(proj, ed, piso.id, 1, 0)
    g = transferencia._com_pilares_em_laje(proj, ed, [base], isolar=False,
                                           normais={p3.id: {"PP": 10.0, "Permanente": 7.0}})[0]
    assert _cargas_do_pilar(g, p3.id) == pytest.approx({"PP": 10.0, "Permanente": 7.0}, abs=1e-6)
    barra = next(b for b in g.barras
                 if b.id == next(c.barra_id for c in g.cargas_concentradas if c.origem[0].elemento_id == p3.id))
    assert barra.tipo == "grelha_viga" and barra.origem[0].elemento_id == vt.id
    descida = _cargas_do_pilar(transferencia._com_pilares_em_laje(proj, ed, [base], isolar=False)[0], p3.id)
    assert descida["PP"] > 3.0 and descida["PP"] != pytest.approx(10.0)


def test_portico_resolvido_refaz_a_transferencia_pela_normal_do_primeiro_portico():
    """Oráculo: com o critério ligado (padrão, como o TQS) o pórtico entregue é o da transferência refeita com a normal
    do P3 no primeiro pórtico (enrijecido): a carga das lajes nas barras da VT é a mesma que a transferência dá com
    essas normais à mão; com o critério em 0, a do pórtico de uma volta (descida, D-1934)."""
    proj, ed, piso, _cob, p3, vt = _transicao()
    assert pm._normal_na_transferencia(proj, ed)
    primeiro = pm._portico_resolvido(proj, ed, "teste", False, False, None)
    primeiro_com = pm.PorticoResolvido(tuple(primeiro))
    primeiro_com.enrijecido = pm._enrijecido(proj, ed, primeiro[0], primeiro[1])
    normais = pn.normais_do_portico(ed, primeiro_com)
    assert set(normais) == {p3.id} and normais[p3.id]["PP"] > 0.0
    esperado = pm._portico_resolvido(proj, ed, "teste", False, False, normais)
    final = pm.portico_resolvido(proj, ed, "teste", extras=False)

    def na_vt(snap):
        barras = {b.id for b in snap.barras if b.origem and b.origem[0].elemento_id == vt.id}
        soma = {}
        for c in snap.cargas_concentradas:
            if c.barra_id in barras and c.origem and c.origem[0].motivo == transferencia.MOTIVO:
                soma[c.caso] = soma.get(c.caso, 0.0) - c.forca[2]
        return soma
    assert na_vt(final[0]) == pytest.approx(na_vt(esperado[0]), abs=1e-9)
    proj.criterios.append(Criterio("grelha_transferencia_normal_portico", 0.0, "edifício", ed.id))
    assert not pm._normal_na_transferencia(proj, ed)
    uma_volta = pm.portico_resolvido(proj, ed, "teste", extras=False)
    assert na_vt(uma_volta[0]) == pytest.approx(na_vt(primeiro[0]), abs=1e-9)


def test_portico_com_extras_tem_enrijecido_e_vtn_na_segunda_volta():
    """Oráculo: com `extras` o pórtico das duas voltas entrega o enrijecido (a VT é transição: P3 nasce nela) e diz
    que os extras foram calculados (RR.10)."""
    proj, ed, _piso, _cob, _p3, _vt = _transicao()
    final = pm.portico_resolvido(proj, ed, "teste")
    assert final.com_extras and final.enrijecido is not None
