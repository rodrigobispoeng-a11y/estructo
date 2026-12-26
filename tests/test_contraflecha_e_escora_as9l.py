"""AS.9l: contraflecha e viga mista escorada (D-4120 e D-4121). NBR 8800:2024, B.3.2, L.1.1.2 g, L.1.2.3, L.2.3.1.1.2 e L.2.3.2. O oráculo é a conta à mão
da viga biapoiada, com as inércias já conferidas contra o exemplo publicado em test_viga_mista_as9g."""
import math

import numpy as np
import pytest

from estructo.aco import viga_mista as vm
from estructo.modelo import barras_de_aco as bda
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import vigas_mistas as mistas
from tests.test_viga_mista_as9g import GR350, PINOS, PS, X, _de, _laje, _perfis, _piso

K = 5 * 8 ** 4 / (384 * 200e6)                    # flecha no meio para 1 kN/m e I = 1 m⁴, vão de 8 m
ETA = 14 * 0.8 * 70.97 / 1438.47


def _inercia(longa):
    return vm.inercia_efetiva(PS, vm.homogeneizada(PS, _laje(), longa).inercia, ETA)


def _roda(antes=8.0, fixa=0.0, depois=10.0, **k):
    """8 m com `antes` de concreto, `fixa` permanente depois da cura e `depois` de sobrecarga, em kN/m."""
    para, flecha = X * (8.0 - X) / 2, X * (512 - 16 * X ** 2 + X ** 3) / (24 * 200e6 * PS.ix)
    return vm.verificar(PS, GR350, _laje(), 8.0, PINOS, [vm.Obra(0.0, 8.0, 0.0, antes, 3.0)], X, ["C1"], np.array([para * (1.35 * (antes + fixa) + 1.5 * depois)]),
                        ["R1"], [vm.Rara(para * (antes + fixa), para * depois, flecha * (antes + fixa), flecha * depois)], 0.4, 350.0, **k)


# --- a viga escorada ------------------------------------------------------------------------------------------------
def test_escorada_a_mao():
    r = _roda(escorada=True)
    assert not {vm.OBRA, vm.CORTANTE_OBRA} & {v.nome for v in r.verificacoes}
    # tudo na seção mista: os 8 kN/m do concreto e 40 % da sobrecarga com 3n, 60 % com n
    f = _de(r, vm.FLECHA)
    assert f.solicitante == pytest.approx(1000 * K * ((8 + 4) / _inercia(True) + 6 / _inercia(False)), rel=2e-3)
    wa = PS.ix / 0.175

    def modulo(longa):
        h = vm.homogeneizada(PS, _laje(), longa)
        return wa + math.sqrt(ETA) * (h.inercia / h.y_inferior - wa)
    assert _de(r, vm.TENSAO).solicitante == pytest.approx((96 / modulo(True) + 48 / modulo(False)) / 1e3, rel=1e-3)      # q·L²/8 = 8·q
    sem = _roda()
    assert _de(r, vm.MOMENTO).solicitante == _de(sem, vm.MOMENTO).solicitante and _de(r, vm.FLECHA).solicitante < _de(sem, vm.FLECHA).solicitante


def test_grau_minimo_com_escora():
    """cp = 1,0: com utilização de 0,9, 0,81·(1 − 200.000/(580·350)·(0,75 − 0,03·8)) = 0,81·0,49754 = 0,40301; sem escora, 0,34256, e vale 0,4·0,9 = 0,36."""
    assert vm.eta_minimo(350.0, 8.0, 0.9, vm.COM_ESCORA) == pytest.approx(0.40301, abs=2e-5)
    assert vm.eta_minimo(350.0, 8.0, 0.9) == pytest.approx(0.36)
    a, b = (_de(_roda(depois=22.0, escorada=x), vm.INTERACAO) for x in (True, False))
    assert a.solicitante > b.solicitante and a.resistente == b.resistente


# --- a contraflecha -------------------------------------------------------------------------------------------------
def test_contraflecha_a_mao():
    w0, dep = 1000 * K * 8 / PS.ix, 1000 * K * 10 * (0.4 / _inercia(True) + 0.6 / _inercia(False))
    f = _de(_roda(contraflecha=0.015), vm.FLECHA)
    assert w0 > 15 and f.solicitante == pytest.approx(w0 + dep - 15, rel=2e-3)
    # maior que a flecha das permanentes: só ela desconta (B.3.2)
    assert _de(_roda(contraflecha=0.079), vm.FLECHA).solicitante == pytest.approx(dep, rel=2e-3)


def test_a_fluencia_nao_entra_no_teto_da_contraflecha():
    """2 kN/m permanentes depois da cura: descem com 3n, mas a contraflecha só tira o que desceriam com n."""
    w0 = 1000 * K * 8 / PS.ix
    total = w0 + 1000 * K * ((2 + 4) / _inercia(True) + 6 / _inercia(False))
    teto = w0 + 1000 * K * 2 / _inercia(False)
    r = _roda(fixa=2.0, contraflecha=0.079)
    assert _de(r, vm.FLECHA).solicitante == pytest.approx(total - teto, rel=3e-3) and 1000 * r.permanente == pytest.approx(teto, rel=2e-3)


def test_contraflecha_nao_soma_na_viga_que_sobe():
    x = np.array([0.0, 4.0, 8.0])
    assert vm.com_contraflecha(np.array([0.0, -0.010, 0.0]), np.array([0.0, 0.005, 0.0]), 0.02, x, 8.0)[1] == pytest.approx(-0.010)
    # a parábola: a 1/4 do vão, 3/4 do valor do meio
    assert vm.com_contraflecha(np.full(3, 0.05), np.full(3, 0.05), 0.02, np.array([0.0, 2.0, 4.0]), 8.0) == pytest.approx([0.05, 0.035, 0.03])


@pytest.mark.parametrize("vao,base,permanente,total,limite,c", [
    (10.0, 0.032, 0.035, 0.040, 0.0286, 0.025),        # 80 % de 32 = 25,6, de 5 em 5 mm
    (10.0, 0.024, 0.030, 0.028, 0.0286, 0.0),          # 19,2 mm: não compensa
    (6.0, 0.032, 0.035, 0.040, 0.0171, 0.0),           # vão curto
    (10.0, 0.032, 0.045, 0.062, 0.0286, 0.035),        # 25 não basta: faltam 33,4
    (10.0, 0.010, 0.030, 0.034, 0.0286, 0.020),        # faltam 5,4: a menor que se faz
    (10.0, 0.032, 0.033, 0.075, 0.0286, 0.0)])         # nem a maior resolve
def test_contraflecha_sugerida(vao, base, permanente, total, limite, c):
    assert vm.contraflecha_sugerida(vao, base, permanente, lambda x: total - x <= limite) == pytest.approx(c)


def test_a_sugerida_resolve_a_flecha():
    r = _roda(antes=9.0, depois=6.0)
    assert r.sugerida == pytest.approx(math.floor(0.8 * 1000 * K * 9 / PS.ix / 5) * 0.005) and r.sugerida >= 0.020
    assert _de(_roda(antes=9.0, depois=6.0, contraflecha=r.sugerida), vm.FLECHA).ok


# --- no modelo ------------------------------------------------------------------------------------------------------
def _longo(**v):
    """O piso do `_piso` com secundárias de 9 m."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from tests.test_macros_metalicas_met20d import H, _galpao, _por
    p, e = _galpao(porticos=2)
    c = e.pavimentos[-1]
    for q in e.pilares:
        q.y = 9.0 if q.y else 0.0
    for g in c.vigas:
        g.pontos = [(x, 9.0 if y else 0.0) for x, y in g.pontos]
    for y in (0.0, 9.0):
        c.vigas.append(el.Viga(nome=f"V{len(c.vigas) + 1}", pontos=[(0.0, y), (12.0, y)], perfil="W 610 × 101,0"))
    for x in (3.0, 6.0, 9.0):
        c.vigas.append(el.Viga(nome=f"V{len(c.vigas) + 1}", pontos=[(x, 0.0), (x, 9.0)], perfil="W 310 × 38,7", articulacoes=[{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": 9.0, "lado": "fim", "flexao": 0.0}]))
    _por(e, cj.AREA, [(0.0, 0.0, H), (12.0, 0.0, H), (12.0, 9.0, H), (0.0, 9.0, H)], normal=(0.0, 0.0, 1.0),
         **{"sentido": cj.HORIZONTAL_DA_VISTA, "espessura": "0,95 mm", "viga_mista": True, **v})
    return p, e


def test_escora_na_macro():
    p, e, area = _piso()
    antes, chave = _perfis(p, e)["V7"], mistas.assinatura(e)
    assert not antes.escorada and any("sem escora" in a for a in antes.avisos)
    p, e, area = _piso(vigas_escoradas=True)
    v = _perfis(p, e)["V7"]
    assert v.escorada and vm.OBRA not in {q.nome for q in v.verificacoes} and any("75 % do fck" in a for a in v.avisos)
    assert all("escorada" in q for q in mistas.assinatura(e)) and not any("escorada" in q for q in chave)


def test_sugerir_adotar_e_a_flecha_cair():
    from estructo.aco import relatorio as ra
    from estructo.aco.verificacao_edificio import ResultadoMetalicas
    p, e = _longo()
    r = _perfis(p, e)
    v = r["V7"]
    assert v.sugerida >= 0.020 and not v.contraflecha and any("Contraflecha sugerida" in a for a in v.avisos)
    sugestoes = ra.sugestoes_de_contraflecha(ResultadoMetalicas(list(r.values())))
    assert sugestoes[v.elemento_id] == v.sugerida
    html = "".join(ra._mistas(ResultadoMetalicas(list(r.values()))) + ra._adotar(ResultadoMetalicas(list(r.values()))))
    assert f"sugerida {1000 * v.sugerida:.0f} mm" in html and "acao:contraflechas/" in html
    cm.aplicar(e, bda.dar_contraflechas(e, sugestoes))
    novo = _perfis(p, e)
    a, b = (next(q for q in x.verificacoes if q.nome == vm.FLECHA) for x in (v, novo["V7"]))
    assert b.solicitante == pytest.approx(a.solicitante - 1000 * v.sugerida, abs=0.2)
    assert not ra.sugestoes_de_contraflecha(ResultadoMetalicas(list(novo.values()))) & {v.elemento_id: 0}.keys()


def test_viga_de_aco_sem_laje_tambem_desconta():
    p, e = _longo(viga_mista=False)
    v = next(x for x in e.pavimentos[-1].vigas if x.nome == "V7")
    antes = next(q for q in _perfis(p, e)["V7"].verificacoes if q.nome == "Flecha")
    v.contraflecha = 0.01
    depois = _perfis(p, e)["V7"]
    assert next(q for q in depois.verificacoes if q.nome == "Flecha").solicitante == pytest.approx(antes.solicitante - 10, abs=0.1)
    assert any("Contraflecha de 10 mm" in a for a in depois.avisos)


def test_recusas_e_validacao():
    from estructo.modelo import validar
    p, e = _longo()
    v = next(x for x in e.pavimentos[-1].vigas if x.nome == "V7")
    with pytest.raises(cm.ComandoRecusado):
        bda.dar_contraflechas(e, {e.pilares[0].id: 0.02})
    v.contraflecha = 0.10                                          # mais que 1/100 dos 9 m
    assert any("1/100" in q.mensagem for q in validar(p))
    assert bm.erro_na_contraflecha(-0.01, 9.0) and bm.erro_na_contraflecha(float("nan"), 9.0) and not bm.erro_na_contraflecha(0.0, 9.0)


def test_sem_contraflecha_a_assinatura_e_a_de_antes():
    from estructo.modelo.pre_moldado import sem_dados_inativos
    from estructo.processamento import sem_desenho
    assert "contraflecha" not in sem_desenho({"nome": "V1", "contraflecha": 0.0}) and "contraflecha" in sem_desenho({"contraflecha": 0.02})
    d = sem_dados_inativos({"barras_metalicas": [{"nome": "B1", "contraflecha": 0.0}, {"nome": "B2", "contraflecha": 0.01}], "vento": {}})
    assert [sorted(b) for b in d["barras_metalicas"]] == [["nome"], ["contraflecha", "nome"]]


# --- fabricação e desenho -------------------------------------------------------------------------------------------
def _textos(e, p, nome):
    from estructo.aplicacoes import metalica_desenho as md
    docs, _avisos = md.documentos(e, p.criterios)
    return {d.nome: " ".join(o.anotacao.texto for o in d.objetos if o.anotacao is not None and o.anotacao.texto) for d in docs if nome in d.nome}


def test_marca_propria_e_nota_na_folha_da_peca():
    from estructo.aco import fabricacao as fb
    p, e = _longo()
    iguais = [x for x in e.pavimentos[-1].vigas if x.nome in ("V5", "V6", "V7")]

    def da(x):
        return next(m for m in fb.fabricacao(e, p.criterios).vigas if x.id in m.elementos)
    assert len({da(x).marca for x in iguais}) == 1
    iguais[0].contraflecha = 0.025
    marca = da(iguais[0])
    assert marca.quantidade == 1 and marca.peca.contraflecha == 25.0 and {da(x).marca for x in iguais[1:]}.isdisjoint({marca.marca})
    textos = _textos(e, p, "")
    assert [n for n, t in textos.items() if "CONTRAFLECHA DE 25 mm NO MEIO DO VÃO, PARA CIMA." in t] and any(f"{marca.marca} CF 25" in t for t in textos.values())


def test_a_nota_da_escora_na_prancha():
    p, e, area = _piso()
    assert "Vigas calculadas sem escoramento" in _textos(e, p, "Vigas mistas")["Vigas mistas"]
    p, e, area = _piso(vigas_escoradas=True)
    texto = _textos(e, p, "Vigas mistas")["Vigas mistas"]
    assert "Vigas escoradas" in texto and "sem escoramento" not in texto


def test_painel_e_janela(qapp):
    from estructo_ui.janelas import elementos as je
    p, e = _longo()
    v = next(x for x in e.pavimentos[-1].vigas if x.nome == "V7")
    assert "contraflecha" in {q.chave for q in je.descricao_viga(e, [{"perfil": v.perfil}]).propriedades}
    assert "contraflecha" in je._ocultos_pelo_perfil({"perfil_familia": ""}) and "contraflecha" not in je._ocultos_pelo_perfil({"perfil_familia": "W"})


# --- achados da revisão ---------------------------------------------------------------------------------------------
def test_duas_areas_so_uma_escorada():
    """A V6, na divisa, não é escorada; a V5 é, e a V7 não."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.processamento import assinaturas
    from tests.test_macros_metalicas_met20d import H, _por
    p, e = _longo()
    e.conjuntos_metalicos.clear()
    for x0, x1, escora in ((0.0, 6.0, True), (6.0, 12.0, False)):
        _por(e, cj.AREA, [(x0, 0.0, H), (x1, 0.0, H), (x1, 9.0, H), (x0, 9.0, H)], normal=(0.0, 0.0, 1.0), sentido=cj.HORIZONTAL_DA_VISTA,
             espessura="0,95 mm", viga_mista=True, vigas_escoradas=escora)
    assert assinaturas(e)
    r = _perfis(p, e)
    assert [r[n].escorada for n in ("V5", "V6", "V7")] == [True, False, False] and not any(r[n].sem_laje for n in ("V5", "V6", "V7"))
    texto = _textos(e, p, "Vigas mistas")["Vigas mistas"]
    escoradas, _, resto = texto.partition("escoradas, com as")
    assert escoradas.rstrip().endswith("V5:") and "escoradas só nos vãos" in resto and "As outras vigas" in resto


def test_o_balanco_sai_reto_da_fabrica():
    from estructo.aco import fabricacao as fb
    p, e = _longo(viga_mista=False)
    v = next(x for x in e.pavimentos[-1].vigas if x.nome == "V1")
    v.pontos, v.contraflecha = [(0.0, 0.0), (0.0, 11.0)], 0.02
    f = fb.fabricacao(e, p.criterios)
    do_vao, balanco = sorted((q for m in f.vigas for q in m.pecas if q.elemento_id == v.id), key=lambda q: -q.comprimento)
    assert do_vao.contraflecha == 20.0 and balanco.contraflecha == 0.0 and any("V1" in a and "sem a contraflecha" in a for a in f.avisos)


def test_a_sugerida_atende_tambem_fora_do_meio():
    """Carga a 1 m do apoio de um vão de 10 m: a flecha maior fica fora do meio, onde a parábola desconta menos."""
    x = np.linspace(0.0, 10.0, 201)
    w = np.where(x <= 1, 9 * x * (100 - 81 - x ** 2), (10 - x) * (100 - 1 - (10 - x) ** 2))
    w = 0.0685 * w / w.max()
    c = vm.contraflecha_sugerida(10.0, 0.0, 0.0685 * 0.7, lambda c: vm.atendem([(w, 0.7 * w)], c, x, 10.0, 10 / 350))
    # no pico, x = 4,255: 4·x·(10 − x)/100 = 0,978; faltam 39,9 mm, e 40 × 0,978 = 39,1 não basta
    assert c == pytest.approx(0.045)
