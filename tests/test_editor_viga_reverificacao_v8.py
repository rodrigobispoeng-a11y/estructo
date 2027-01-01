"""V.8a e V.8b: a viga inteira reverificada a cada edição do detalhe, e os diagramas embaixo dele.

Oráculo à mão (20 × 50, C30, CA-50, c = 3 cm, estribo ø5, principais ø16; NBR 6118:2023, 17.2.2, diagrama retangular):
  d = 50 − 3 − 0,5 − 0,8 = 45,7 cm; fyd = 43,478 kN/cm²; 0,85·fcd = 0,85·3,0/1,4 = 1,8214 kN/cm²; A(ø16) = 2,0106 cm²
  2 ø16: F = 174,84 kN; 0,8x = 174,84/(1,8214·20) = 4,799 cm; z = 45,7 − 2,400 = 43,300 cm; MRd = 75,71 kN·m
  3 ø16: F = 262,25 kN; 0,8x = 7,199 cm; z = 42,100 cm; MRd = 110,41 kN·m (uma camada: 3·1,6 + 2·4,1 = 13 cm)
Entre 2 e 3 barras o MRd é tomado na reta (D-726); até 2, na proporção (1 barra = metade de 2). O As pedido num ponto com o
momento decalado m é, então, 2,0106·(2 + (m − 75,71)/34,70) acima de 75,71 kN·m e 2,0106·2·m/75,71 abaixo.
O momento decalado de cada estação é entrada (os testes do V.5)."""
from __future__ import annotations

import copy

import pytest

from estructo.aplicacoes import conferencia_armadura as ca
from estructo.aplicacoes import conferencia_viga as cv
from estructo.aplicacoes import vigas_do_modelo as vm

A16, MRD2, MRD3 = 2.0106, 75.71, 110.41


def _pedida(m):
    return A16 * (2 + (m - MRD2) / (MRD3 - MRD2)) if m > MRD2 else A16 * 2 * m / MRD2


@pytest.fixture(scope="module")
def _base():
    """Dois vãos de 20 × 50 com 45 kN/m (V1) e a viga que apoia o meio dela (V2)."""
    from test_fatia_viga_continua import caso
    proj, ed, ter = caso(q=45.0)[:3]
    usados, exigencias = [], cv.exigencias
    with pytest.MonkeyPatch.context() as mp:              # o dimensionamento que gerou o detalhe (grelha com o pórtico)
        mp.setattr(cv, "exigencias", lambda doc, res, *resto: usados.append((doc, res)) or exigencias(doc, res, *resto))
        vm.documentos(proj, ed, pavimentos=[ter.id], servico=False)
    doc, res = next((d, r) for d, r in usados if d.nome == "V1")
    return proj, ed, ter, doc, res


@pytest.fixture
def doc(_base):
    return copy.deepcopy(_base[3])


def _momento(res, s):
    d = res.decalada
    i = next(k for k in range(1, len(d.x)) if d.x[k] >= s - 1e-9 and d.x[k] > d.x[k - 1])
    return d.m_max[i - 1] + (d.m_max[i] - d.m_max[i - 1]) * (s - d.x[i - 1]) / (d.x[i] - d.x[i - 1])


def _corta(doc, face, qtd, de, para):
    """Encurta a ponta direita da barra de `qtd` ø16 que termina perto de `de`."""
    topo = doc.aplicacao["elevacao_topo"]
    (f,) = [o.ferro for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.faixa is None
            and o.ferro.quantidade == qtd and o.ferro.bitola == 16.0 and cv._face(o.ferro, topo) == face
            and abs(cv._intervalo(o.ferro)[1] - de) < 0.05]
    x1 = cv._intervalo(f)[1]
    f.pontos = [(para if abs(x - x1) < 1e-6 else x, y) for x, y in f.pontos]


def _trechos(doc):
    return [ln for ln in ca.conferir_documento(doc) if ln.chave.startswith("trecho")]


def test_pedida_ao_longo_contra_a_conta_a_mao(_base):
    """No vão 1, dos dois lados do MRd de 2 ø16; a pedida nunca passa da que o detalhe do cálculo tem."""
    *_x, doc, res = _base
    pontos = [(s, tem, req) for s, tem, req in cv.ao_longo(doc, doc.aplicacao["exigido"])["inferior"] if 0.1 <= s <= 4.2]
    assert len(pontos) > 20 and max(b - a for (a, *_), (b, *_x) in zip(pontos, pontos[1:])) <= 0.1001
    assert min(_momento(res, s) for s, *_r in pontos) < MRD2 < max(_momento(res, s) for s, *_r in pontos)
    for s, tem, req in pontos:
        assert req == pytest.approx(min(tem, _pedida(_momento(res, s))), abs=0.01)


def test_sem_edicao_nenhum_trecho_em_falta(_base):
    assert not _trechos(_base[3])


def test_barra_cortada_cedo_demais_passa_na_secao_do_vao_e_falta_no_trecho(_base, doc):
    """A 3ª ø16 de baixo cortada em 2,75 m: a 53,4 cm (ℓb) do pico ela ainda conta inteira lá, mas dali em diante ficam 2 ø16
    (75,71 kN·m) até o momento decalado descer a esse valor."""
    res = _base[4]
    _corta(doc, "inferior", 1, 3.926, 2.75)
    linhas = ca.conferir_documento(doc)
    assert next(ln for ln in linhas if ln.descricao == "Vão 1, embaixo").atende
    (ln,) = _trechos(doc)
    assert ln.atende is False and ln.descricao.endswith("embaixo") and ln.adotada == pytest.approx(2 * A16, abs=0.01)
    fim = float(ln.descricao.split(" a ")[1].split(" m")[0].replace(",", "."))
    assert _momento(res, fim) > MRD2 > _momento(res, fim + 0.11)
    assert ca.avisos(linhas) and "envoltória decalada" in ln.aviso()


def test_negativo_cortado(doc):
    _corta(doc, "superior", 2, 6.558, 5.35)
    (ln,) = _trechos(doc)
    assert ln.descricao.endswith("em cima") and ln.adotada < ln.requerida


def test_falta_na_secao_nao_se_repete_no_trecho(doc):
    topo = doc.aplicacao["elevacao_topo"]
    doc.objetos[:] = [o for o in doc.objetos if not (
        o.ferro is not None and not o.ferro.vinculo and o.ferro.faixa is None and o.ferro.quantidade == 1
        and cv._face(o.ferro, topo) == "inferior" and cv._intervalo(o.ferro)[0] < 1.0)]
    assert [ln.descricao for ln in ca.conferir_documento(doc) if ln.atende is False] == ["Vão 1, embaixo"]


def test_area_para_o_momento():
    def mrd(n):                                         # 0, 10, 20, 28 e 30 (linear entre os inteiros)
        t = [0.0, 10.0, 20.0, 28.0, 30.0]
        return t[int(n)] + (n - int(n)) * (t[min(int(n) + 1, 4)] - t[int(n)])
    assert cv._area_para(mrd, 5.0, 4.0) == pytest.approx(0.5)
    assert cv._area_para(mrd, 24.0, 4.0) == pytest.approx(2.5)
    assert cv._area_para(mrd, 24.0, 2.75) == pytest.approx(2.5)      # a parte fracionária da última barra
    assert cv._area_para(mrd, 27.0, 2.25) == 2.25                    # nem com todas: o que o cálculo deixou
    assert cv._area_para(lambda n: None, 5.0, 3.0) == 3.0


def test_detalhe_gravado_antes_nao_fica_desatualizado(doc):
    from estructo.aplicacoes import detalhar as dtl
    antigo = copy.deepcopy(doc)
    del antigo.aplicacao["exigido"]["envoltoria"]
    assert not _trechos(antigo) and dtl.mesmo_calculo(antigo, doc)
    antigo.aplicacao["exigido"]["secoes"][0]["req"] += 0.5
    assert not dtl.mesmo_calculo(antigo, doc)


# --- V.8a -----------------------------------------------------------------------------------------------------------------
@pytest.fixture
def editor(qtbot, _base):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janela_principal import JanelaPrincipal
    proj, ed, ter, original, _res = _base
    principal = JanelaPrincipal()
    qtbot.addWidget(principal)
    principal.definir_projeto(proj)
    principal._edificio_de_trabalho = lambda: ed
    principal.pavimento_atual = ter.id
    j = JanelaDocumentoProjeto(copy.deepcopy(original), principal, projeto=proj, edificio=ed)
    qtbot.addWidget(j)
    j.esforcos_da_viga = lambda viga: principal.esforcos_para_o_editor(ed, viga)
    j.show()
    j.showNormal()
    j.resize(1500, 950)
    return principal, j


def _ligar(qtbot, j):
    j.ribbon.botoes["editor.diagramas_viga"].click()
    qtbot.wait(50)
    return j.diagramas.painel


def test_sem_processar_so_a_armadura(qtbot, editor):
    _p, j = editor
    painel = _ligar(qtbot, j)
    assert painel.ordem() == ("As",) and "processar" in j.diagramas.aviso.text()
    assert not painel.grab().isNull()
    j.ribbon.botoes["editor.diagramas_viga"].click()
    assert j.diagramas.isHidden() and not j.ribbon.botoes["editor.diagramas_viga"].isChecked()


def test_diagramas_no_mesmo_x_da_elevacao_e_a_edicao_aparece(qtbot, editor):
    from PySide6.QtCore import QPointF
    principal, j = editor
    assert principal.dimensionar_vigas(mostrar=False) is not None
    painel = _ligar(qtbot, j)
    assert [k for k, _r in painel.paineis()] == ["As", "M", "V"]

    def no_desenho(s):
        canvas = j.vista.canvas
        return painel.mapFromGlobal(canvas.viewport().mapToGlobal(canvas.mapFromScene(QPointF(s, 0.0)))).x()
    for _vez in range(2):
        for s in (0.0, 4.9, painel.d.comprimento):
            assert painel._x(s) == pytest.approx(no_desenho(s), abs=1.5)
        j.vista.zoom_em(QPointF(300, 100), 1.7)
        j.vista.arrastar(-120, 0)
    assert not any(cv.falta_ao_longo(p) for pts in painel.as_ao_longo.values() for p in pts)
    _corta(j.vista.doc, "inferior", 1, 3.926, 2.75)
    j.vista.documentoMudou.emit()
    assert any(cv.falta_ao_longo(p) for p in painel.as_ao_longo["inferior"])
    assert "abaixo do cálculo" in j.titulo_adotada.text()
    j.diagramas.escala.setChecked(True)
    assert painel.escala_fixa["As"] == pytest.approx(painel.limite("As"))
    assert not painel.grab().isNull()
