"""K.9a3: consistência da planta com níveis auxiliares (D-112). Vigas em níveis diferentes não se encontram: duas vigas
sobre o mesmo alinhamento em níveis diferentes não são C-02 (no Mod-Padrão, a VE1 no PAX 1 fica sob a V5 do nível da
planta), uma ponta sobre o eixo de viga de outro nível não é apoio (C-04) e vértices próximos em níveis diferentes não
são nó quase coincidente (C-06). Planta do caso K.4a: V1 (0; 0)–(4; 0), sem pilares."""
import pytest

from estructo.modelo import NivelAuxiliar
from estructo.modelo import consistencia_planta as cp
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso


def _planta(nivel):
    proj, ed, tipo, _laje = _caso()
    tipo.niveis_auxiliares = [NivelAuxiliar(1, 1.40)]
    return ed, tipo


@pytest.mark.parametrize("nivel, sobrepostas", [(0, True), (1, False)])
def test_c02_so_no_mesmo_nivel(nivel, sobrepostas):
    ed, tipo = _planta(nivel)
    tipo.vigas.append(el.Viga("VA", id="VA", b=0.20, h=0.35, pontos=[(1.0, 0.0), (3.0, 0.0)], nivel_auxiliar=nivel))
    assert (("V1", "VA") in cp.vigas_sobrepostas(tipo)) is sobrepostas


@pytest.mark.parametrize("nivel, solta", [(0, False), (1, True)])
def test_c04_apoio_so_em_viga_do_mesmo_nivel(nivel, solta):
    ed, tipo = _planta(nivel)
    tipo.vigas.append(el.Viga("VB", id="VB", b=0.20, h=0.35, pontos=[(2.0, -2.0), (2.0, 0.0)], nivel_auxiliar=nivel))
    assert ("VB" in cp.vigas_soltas(ed, tipo)) is solta


@pytest.mark.parametrize("nivel, quase", [(0, True), (1, False)])
def test_c06_so_no_mesmo_nivel(nivel, quase):
    ed, tipo = _planta(nivel)
    tipo.vigas.append(el.Viga("VC", id="VC", b=0.20, h=0.35, pontos=[(4.01, 0.0), (6.0, 0.0)], nivel_auxiliar=nivel))
    assert any({a, b} == {"V1", "VC"} for a, b, _p in cp.nos_quase_coincidentes(tipo)) is quase


def test_c04_viga_do_nivel_apoia_no_pilar_que_passa_pela_cota():
    """Caso do K.9a2: pilares de 0 a 3,00 (lance na Fundação); a VE1 no nível 1 do Tipo fica na cota 1,60, dentro do lance,
    e apoia em P1 e P3. Com desnível 3,00 o nível cai na cota 0,00 (fora de todo lance aberto): sem pilar, solta."""
    from test_nivel_auxiliar_k9a2 import _caso as caso_k9a2
    _proj, ed, tipo = caso_k9a2()
    assert "VE1" not in cp.vigas_soltas(ed, tipo)
    tipo.niveis_auxiliares[0].desnivel = 3.0
    assert "VE1" in cp.vigas_soltas(ed, tipo)


def test_c04_nivel_sobre_tipo_repetido():
    """Revisão do K.9a3: Fundação 0 (h 3), Tipo 3 (h 3, ×2: ocorrências de 3,00 a 6,00 e de 6,00 a 9,00), Cobertura 9;
    pilares de 0 a 9 (lances na Fundação e no Tipo). VE1 na Cobertura, nível 1 com desnível 1,40 → cota 7,60, dentro da
    2ª ocorrência do Tipo: apoia em P1 e P3 (como no pórtico). Antes só a 1ª ocorrência (3 a 6) era olhada."""
    from estructo.analitico import portico
    from test_nivel_auxiliar_k9a2 import _caso_dois_pavimentos
    proj, ed, tipo = _caso_dois_pavimentos()
    ve1 = tipo.vigas.pop()
    cob = ed.pavimentos[2]
    cob.niveis_auxiliares = [NivelAuxiliar(1, 1.40)]
    cob.vigas.append(ve1)
    assert "VE1" not in cp.vigas_soltas(ed, cob)
    snap = portico.gerar(proj, ed)
    cortes = {round(c, 6) for b in snap.barras if b.origem and b.origem[0].elemento_id == "P1"
              and b.origem[0].motivo == "lance_pilar" for c in b.origem[0].intervalo}
    assert 1.6 in cortes          # o pórtico também parte o lance de P1 (6,00 a 9,00) em 7,60: s = 1,60 no lance


# --- vista analítica e linha de comando -----------------------------------------------------------------------------
def test_vista_lista_a_grelha_do_nivel():
    from estructo.analitico import vista as va
    from test_nivel_auxiliar_k9a2 import _caso as caso_k9a2
    proj, ed, tipo = caso_k9a2()
    modelos = va.modelos_do_edificio(ed)
    assert ("Grelha • Tipo • nível auxiliar 1", f"{tipo.id}#1") in modelos
    assert ("Grelha • Tipo", tipo.id) in modelos
    assert va.chave_da_grelha(f"{tipo.id}#1") == (tipo.id, 1) and va.chave_da_grelha(tipo.id) == (tipo.id, 0)
    with pytest.raises(ValueError, match="chave de grelha inválida"):
        va.chave_da_grelha(f"{tipo.id}#x")
    snap = va.gerar_modelo(proj, ed, f"{tipo.id}#1")
    assert {b.origem[0].elemento_id for b in snap.barras if b.origem} == {"VE1"}


def test_pax_da_linha_de_comando():
    from tools.importar_ldf import _pax
    assert _pax("Tipo:1=1.40") == ("Tipo", 1, 1.40)
    assert _pax("Térreo: A:2=0,7") == ("Térreo: A", 2, 0.7)
    with pytest.raises(SystemExit):
        _pax("Tipo=1.4")


@pytest.mark.parametrize("nivel, sem_apoio", [(0, False), (1, True)])
def test_c03_laje_so_se_apoia_em_viga_do_mesmo_nivel(nivel, sem_apoio):
    """Pendência do K.9a3: laje (0; 0)–(4; 0)–(4; 2)–(0; 2) com o lado de baixo sobre a V1 (nível 0). No nível 0 apoia
    na V1; no nível 1 a V1 não a apoia e, sem pilar no caso K.4a, fica sem apoio (C-03)."""
    ed, tipo = _planta(nivel)
    tipo.lajes.append(el.Laje("LX", id="LX", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.0), (0.0, 2.0)],
                              nivel_auxiliar=nivel))
    assert ("LX" in cp.lajes_sem_apoio(ed, tipo)) is sem_apoio


def test_c03_laje_do_nivel_apoia_no_pilar_que_passa_pela_cota():
    """Caso do K.9a2: laje no nível 1 do Tipo (cota 1,60, dentro do lance dos pilares de 0 a 3,00) sobre o P1 em (0; 0),
    sem viga do nível no contorno: apoia no pilar. Com desnível 3,00 (cota 0,00, fora de todo lance aberto): sem apoio."""
    from test_nivel_auxiliar_k9a2 import _caso as caso_k9a2
    _proj, ed, tipo = caso_k9a2()
    tipo.lajes.append(el.Laje("LX", id="LX", contorno=[(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)],
                              nivel_auxiliar=1))
    assert "LX" not in cp.lajes_sem_apoio(ed, tipo)
    tipo.niveis_auxiliares[0].desnivel = 3.0
    assert "LX" in cp.lajes_sem_apoio(ed, tipo)
