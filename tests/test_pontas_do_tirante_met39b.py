"""MET.39b: a chapa de ponta e o esticador do tirante de barra redonda, nas chapas de nó típicas, nas pranchas e na verificação."""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import nos_tipicos as nt
from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes import exportar_cnc
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.desenho import etapas_detalhamento as ed
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import Criterio, comandos
from estructo.modelo import esticadores as es
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import trabalho_em_chapas as tc
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_tirantes_flexiveis_met39 import _com_vento
from tests.test_vistas_de_trabalho_met20c import _galpao

TIRANTE = dict(funcao="Contraventamento", articulada_inicio=True, articulada_fim=True, so_tracao=True)
REDONDA = 'Ø 3/4"'
TODAS = ['Ø 3/8"', 'Ø 1/2"', 'Ø 5/8"', REDONDA, 'Ø 7/8"', 'Ø 1"', 'Ø 1 1/4"', 'Ø 1 1/2"']
GAMA_A1, GAMA_A2, GAMA_W2 = 1.10, 1.35, 1.35


def _em_x(e, perfil):
    return [_barra(e, i, f, perfil=perfil, **TIRANTE) for i, f in (((0.0, 0.0, 0.0), (6.0, 0.0, 4.0)), ((6.0, 0.0, 0.0), (0.0, 0.0, 4.0)))]


def galpao(perfil=REDONDA):
    """O galpão com um X de barra redonda no primeiro vão."""
    p, e = _galpao()
    return p, e, *_em_x(e, perfil)


def _sem_esticador(p, e):
    chave = "metalicas_detalhe_esticador"
    p.criterios = [*(c for c in p.criterios if c.chave != chave), Criterio(chave, "Sem esticador", "edifício", e.id)]


@pytest.fixture(scope="module")
def obra():
    p, e, a, b = galpao()
    return p, e, a, b, fb.nos_da_fabricacao(e, p.criterios), fb.fabricacao(e, p.criterios), md.montar(e, p.criterios)


def _reta(tipicos, barra):
    """m, os começos das duas chapas de ponta da barra, no meio da espessura delas: a reta entre eles é o eixo da barra."""
    return [np.array(feito.chapas[b.chapa].ponto(0.0, 0.0), float) for feito in tipicos.contraventamentos for no in feito.nos for b in no.barras if b.ident == barra.id]


# --- a geometria -----------------------------------------------------------------------------------------------------
def test_chapa_de_ponta_com_as_medidas_a_mao(obra):
    """Barra de 19,05 mm: chapa de 70 × 9,5; borda de 40, passo de 60 e borda de 40 na chapa de nó, 10 mm de folga e 50 mm de rasgo, com 21 mm."""
    c = next(c for c in obra[5].chapas if "200 × 70" in c.texto("Ch "))
    assert c.t == 9.5 and obra[5].quantas[c] == 4
    assert c.peso == pytest.approx((200 * 70 - 50 * (19.05 + 2)) * 9.5 * 7.85e-6 - 2 * math.pi * 21 ** 2 / 4 * 9.5 * 7.85e-6, abs=0.06)


def test_dois_pedacos_e_o_vao_do_esticador_fecham_a_barra(obra):
    """Entre os começos das duas chapas de ponta: 150 mm de chapa em cada lado até a barra, os dois pedaços e 76,2 mm entre eles."""
    _p, _e, a, _b, t, f, _o = obra
    inicio, fim = _reta(t, a)
    total = sum(m.peca.geometria.do_perfil[1] - m.peca.geometria.do_perfil[0] for m in f.marcas if m.marca.startswith("CV"))
    assert total == pytest.approx(1000 * float(np.linalg.norm(fim - inicio)) - 2 * 150 - 76.2, abs=0.3)


@pytest.mark.parametrize("perfil", TODAS)
def test_os_dois_tirantes_do_x_nao_se_tocam(perfil):
    """A distância entre os eixos é a chapa de nó mais uma chapa de ponta, e tem de passar do diâmetro."""
    p, e, a, b = galpao(perfil)
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert not (t.sem_no or t.sem_cruzamento or t.sem_esticador) and len(t.esticadores) == 2
    (a0, a1), (b0, b1) = _reta(t, a), _reta(t, b)
    n = np.cross(a1 - a0, b1 - b0)
    entre = 1000 * abs(float((b0 - a0) @ n)) / float(np.linalg.norm(n))
    feito = t.contraventamentos[0]
    no, ponta = (feito.chapas[k].espessura for k in (feito.nos[0].chave, feito.nos[0].barras[0].chapa))
    assert entre == pytest.approx(no + ponta, abs=0.1) and entre > pf.perfil(perfil).b


def test_esticador_no_pe_e_longe_do_cruzamento(obra):
    _p, _e, a, b, t, _f, _o = obra
    for x in (a, b):
        centro, sobe, nome = t.esticadas[x.id]
        assert nome == '3/4"' and sobe[2] > 0
        pe = min(_reta(t, x), key=lambda q: q[2])
        # 150 mm de chapa de ponta até a barra e 1 m dela
        assert float((centro / 1000 - pe) @ sobe) == pytest.approx(1.15, abs=1e-3)


def test_tirante_curto_sai_sem_esticador_e_avisa(monkeypatch):
    p, e, a, b = galpao()
    monkeypatch.setattr(nt, "MENOR_PEDACO", 1.5)              # o esticador fica a 1 m da ponta: estes passam a ser curtos
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert sorted(t.sem_esticador) == sorted([a.nome, b.nome]) and not t.esticadores
    assert any("sem esticador" in x and a.nome in x and b.nome in x for x in fb.fabricacao(e, p.criterios).avisos)


def test_curto_nao_se_verifica_por_um_esticador_que_o_desenho_nao_tem(monkeypatch):
    monkeypatch.setattr(nt, "MENOR_PEDACO", 1.5)
    p, e = _com_vento()
    a, _b = _em_x(e, REDONDA)
    q = next(x for x in ve.verificar(p, e, portico_resolvido(p, e, "teste")).perfis if x.elemento_id == a.id)
    v = {y.nome: y for y in q.verificacoes}
    assert "Esticador" not in v and v["Força de travamento"].resistente == pytest.approx(63.34, abs=0.01)
    assert any("não traz como ela se aperta" in t for t in q.avisos)


def test_sem_esticador_a_barra_sai_inteira():
    p, e, *_ = galpao()
    _sem_esticador(p, e)
    f = fb.fabricacao(e, p.criterios)
    assert not any(c.esticador for c in f.chapas) and not f.esticadas
    assert [m.quantidade for m in f.marcas if m.marca.startswith("CV")] == [2]


# --- as medidas do esticador -----------------------------------------------------------------------------------------
def test_medidas_do_esticador_de_tres_quartos():
    """Cabeças de 1 1/16" e abertura de 6": 206,4 mm. Com as pontas no meio, 103,2 + 5 mm de rosca, e de 10 em 10: 110. Massa de 1,45 lb."""
    q = es.ESTICADORES['3/4"']
    assert q.comprimento == pytest.approx(6 * 25.4 + 2 * 27.0, abs=0.01) and q.rosca == 110.0 and q.massa == pytest.approx(0.66, abs=0.005)


@pytest.mark.parametrize("nome", es.ESTICADORES)
def test_esticador_crescente_e_com_a_massa_da_tabela(nome):
    q = es.ESTICADORES[nome]
    assert q.largura > q.janela + 6 and q.rosca >= q.comprimento / 2 + 5
    assert 0.5 < q.cheio < 0.65                               # o forjado tem as barras mais finas que as cabeças, na mesma proporção em todos
    antes = [x for x in es.ESTICADORES.values() if x.d < q.d]
    assert all(q.massa > x.massa and q.cabeca > x.cabeca for x in antes)


def test_esticador_nao_vai_para_o_corte_de_chapa(obra):
    p, e, *_r, f, _o = obra
    marca = next(m for c, m in f.chapas.items() if c.esticador)
    assert marca.startswith("ES") and f.quantas[next(c for c in f.chapas if c.esticador)] == 2
    assert "ES" not in {x.marca[:2] for x in exportar_cnc.linhas(e, p.criterios)}


# --- a verificação ---------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def verificada():
    p, e = _com_vento()
    barras = _em_x(e, REDONDA)
    return ve.verificar(p, e, portico_resolvido(p, e, "teste")), barras


def test_ligacao_da_barra_de_tres_quartos_a_mao(verificada):
    """Chapa de ponta de 70 × 9,5 em ASTM A36 (250 e 400 MPa), dois parafusos de 3/4" A325 em furos de 21 mm, quatro cordões de 50 mm com perna de 5 mm."""
    r, (a, _b) = verificada
    c = next(x for x in r.chapas if x.nome.startswith(a.nome))
    v = {y.nome: y for y in c.verificacoes}
    bruta, liquida = 70 * 9.5, (70 - (21 + 2)) * 9.5                                     # 665 e 446,5 mm²; a do rasgo, com 21,05, é maior
    assert liquida < 0.85 * bruta
    esperadas = {
        "Chapa de ponta, no furo e no rasgo": min(bruta * 250 / GAMA_A1, liquida * 400 / GAMA_A2) / 1e3,                             # 132,3 kN
        "Solda da barra na chapa de ponta, um dos quatro cordões": 0.60 * 485 * 50 * 5 * math.sqrt(0.5) / GAMA_W2 / 1e3,             # 38,1 kN
        "Chapa de ponta junto da solda da barra": min(0.60 * 250 / GAMA_A1, 0.60 * 400 / GAMA_A2) * 2 * 50 * 9.5 / 1e3,              # 129,5 kN
        # uma linha de corte de 100 mm com um furo e meio e meia largura menos meio furo
        "Rasgamento da chapa de ponta": (min(0.60 * 400 * (100 - 1.5 * 23) * 9.5, 0.60 * 250 * 100 * 9.5) + 400 * (35 - 11.5) * 9.5) / GAMA_A2 / 1e3,
    }
    for nome, rd in esperadas.items():
        assert v[nome].resistente == pytest.approx(rd, rel=2e-3), nome
    forca = v["Chapa de ponta, no furo e no rasgo"].solicitante
    assert forca < 45.0                                                                  # a força mínima de 45 kN não vale para a barra redonda (6.1.5.2)
    assert v["Solda da barra na chapa de ponta, um dos quatro cordões"].solicitante == pytest.approx(forca / 4)
    assert v["Cisalhamento no parafuso"].solicitante == pytest.approx(forca / 2)
    assert not any("Flambagem" in nome or "aba" in nome for nome in v)


def test_esticador_a_mao_na_barra_e_no_travamento(verificada):
    """Carga de trabalho de 5.200 lbf (23,13 kN) vezes 1,5: 34,7 kN, abaixo dos 63,3 kN da rosca."""
    r, (a, _b) = verificada
    v = {y.nome: y for y in next(x for x in r.perfis if x.elemento_id == a.id).verificacoes}
    rd = 1.5 * 5200 * 4.4482216e-3
    assert rd == pytest.approx(34.70, abs=0.01) and v["Esticador"].resistente == pytest.approx(rd) and v["Esticador"].solicitante == v["Tração"].solicitante
    assert v["Força de travamento"].resistente == pytest.approx(rd)


def test_sem_esticador_so_a_rosca_limita():
    p, e = _com_vento()
    a, _b = _em_x(e, REDONDA)
    _sem_esticador(p, e)
    v = {y.nome: y for y in next(x for x in ve.verificar(p, e, portico_resolvido(p, e, "teste")).perfis if x.elemento_id == a.id).verificacoes}
    assert "Esticador" not in v and v["Força de travamento"].resistente == pytest.approx(63.34, abs=0.01)


# --- as pranchas -----------------------------------------------------------------------------------------------------
def test_no_da_prancha_com_os_dois_parafusos_da_chapa_de_ponta(obra):
    nos = [n for n in mc.nos(obra[6].cena) if n.tipo in mc.DAS_BARRAS]
    assert len(nos) == 4 and all(len(n.parafusos) == 2 for n in nos)


def _textos(d) -> str:
    return " | ".join(str(x) for x in _todos(d))


def _todos(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for y in x.values():
            yield from _todos(y)
    elif isinstance(x, (list, tuple)):
        for y in x:
            yield from _todos(y)
    elif hasattr(x, "__dict__"):
        yield from _todos(vars(x))


def test_prancha_traz_rosca_chapa_de_ponta_e_esticador(obra):
    p, e = obra[:2]
    t = _textos(ed.estrutura_metalica(p, e).diferenca)
    assert "Rosca direita Ø 3/4\", de 110 mm" in t and "Rosca esquerda Ø 3/4\", de 110 mm" in t
    assert "ROSCA DIREITA" in t and "ROSCA ESQUERDA" in t and "carga de trabalho de pelo menos 23,1 kN" in t
    assert "Ch 200 × 70 × 9,5" in t


# --- a ligação lançada no modelo -------------------------------------------------------------------------------------
def test_chapa_de_no_lancada_com_barra_redonda():
    p, e, a, _b = galpao()
    pilar = next(q for q in e.pilares if abs(q.x) < 0.01 and abs(q.y) < 0.01)
    x = lm.LigacaoMetalica(tipo=lm.NO, pecas=[pilar.id, a.id])
    f = gl.gerar(e, x)
    assert sum(c.contorno and len(c.contorno) == 8 for c in f.chapas.values()) == 1 and [k for k in f.soldas if k.startswith("SR")]
    with pytest.raises(gl.LigacaoInvalida, match="barra redonda: parafuse a chapa de ponta"):
        gl.gerar(e, lm.LigacaoMetalica(tipo=lm.NO, pecas=[pilar.id, a.id], parametros={"prender": lm.SOLDADA}))


def _lancar(e, x, barra, **parametros):
    pilar = next(q for q in e.pilares if abs(q.x - x) < 0.01 and abs(q.y) < 0.01)
    comandos.aplicar(e, lm.lancar(e, lm.LigacaoMetalica(tipo=lm.NO, pecas=[pilar.id, barra.id], parametros=parametros)))


@pytest.mark.parametrize("quantas", [1, 2, 4])
def test_x_com_chapas_de_no_lancadas(quantas):
    """Cada barra fica do mesmo lado nas duas pontas, e uma do lado oposto ao da outra."""
    p, e, a, b = galpao()
    for x, barra in ((0.0, a), (6.0, a), (6.0, b), (0.0, b))[:quantas]:
        _lancar(e, x, barra, espessura=12.5)
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert not t.redondas_juntas and not t.sem_no and len(t.esticadores) == 2
    y = [{round(d[1], 5) for f in (*t.contraventamentos, *e.ligacoes_metalicas) for i, _k, d in f.desvios if i == barra.id} for barra in (a, b)]
    assert all(len(v) == 1 for v in y) and {*y[0], *y[1]} == {0.011, -0.011}            # (12,5 + 9,5) / 2, de cada lado


def test_x_lancado_com_os_dois_do_mesmo_lado_avisa():
    p, e, a, b = galpao()
    for x, barra in ((0.0, a), (6.0, a), (6.0, b), (0.0, b)):
        _lancar(e, x, barra, lado=lm.ATRAS if x else lm.FRENTE)            # a frente da chapa vira de um pilar para o outro
    lados = {barra.nome: {round(1000 * d[1], 2) for f in e.ligacoes_metalicas for i, _k, d in f.desvios if i == barra.id} for barra in (a, b)}
    assert lados == {a.nome: {9.5}, b.nome: {9.5}} or lados == {a.nome: {-9.5}, b.nome: {-9.5}}
    assert any("se atravessam no cruzamento: B1, B2" in x for x in fb.fabricacao(e, p.criterios).avisos)


def test_chapa_lancada_fina_para_a_barra_grossa_avisa():
    """Barra de 1 1/2" (38,1 mm) com chapa de nó de 9,5: os eixos ficam a 9,5 mm mais a espessura da chapa de ponta."""
    p, e, a, b = galpao('Ø 1 1/2"')
    for x, barra in ((0.0, a), (6.0, a), (6.0, b), (0.0, b)):
        _lancar(e, x, barra)
    assert sorted(fb.nos_da_fabricacao(e, p.criterios).redondas_juntas) == [a.nome, b.nome]


def test_x_na_outra_direcao_do_galpao():
    p, e = _galpao()
    a, b = (_barra(e, i, f, perfil=REDONDA, **TIRANTE) for i, f in (((0.0, 0.0, 0.0), (0.0, 5.0, 4.0)), ((0.0, 5.0, 0.0), (0.0, 0.0, 4.0))))
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert not (t.sem_no or t.redondas_juntas) and len(t.esticadores) == 2
    x = [{round(d[0], 5) for f in t.contraventamentos for i, _k, d in f.desvios if i == barra.id} for barra in (a, b)]
    assert all(len(v) == 1 for v in x) and {*x[0], *x[1]} == {0.011, -0.011}


def test_rosca_direita_e_esquerda_tem_marcas_diferentes():
    """Dois pedaços do mesmo comprimento, com o esticador bem no meio da barra."""
    p, e = _galpao()
    _barra(e, (0.0, 0.0, 1.0), (6.0, 0.0, 1.0), perfil=REDONDA, **TIRANTE)
    f = fb.fabricacao(e, p.criterios)
    assert len([m for m in f.marcas if m.marca.startswith("CV")]) == 2


def test_esticador_nao_se_trabalha_como_chapa(obra):
    c = next(c for c in obra[4].edificio.chapas_metalicas if c.esticador)
    with pytest.raises(comandos.ComandoRecusado, match="um esticador"):
        tc._chapa(replace(obra[4].edificio, ligacoes_metalicas=[]), c.id)  # noqa: SLF001


def test_criterio_do_esticador_nasce_com_ele():
    p, e, *_ = galpao()
    assert fb.regras(e, p.criterios).esticador == nt.COM_ESTICADOR
