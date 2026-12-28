"""MET.22f: chapas, parafusos, chumbadores e nomes dos nós no 3D da tela. As contas esperadas são feitas à mão sobre o galpão das capturas:
pilares W 310 × 52,0 em x = 0, 6 e 12 m e y = 0 e 8 m, vigas de ponta a ponta nos níveis 4,00 e 7,00."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import nos_tipicos as nt
from estructo.aplicacoes import metalica_3d as m3
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_nos as mn
from estructo.cena3d import CaixaCorte, Cena3D
from estructo.geometria.malha3d import malha_de_prismas
from estructo.geometria.solidos import solidos_do_edificio
from tools.bench.capturar_met21b import galpao


@pytest.fixture(scope="module")
def tudo():
    p, e = galpao()
    obra = md.montar(e, p.criterios)
    prismas = solidos_do_edificio(e)
    return e, obra, prismas, m3.montar(obra, prismas)


def _area(s) -> float:
    v, t = np.array(s.vertices), np.array(s.triangulos)
    return float(np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1).sum() / 2)


def _viga(e, nome, pavimento="Mezanino"):
    return next(v for q in e.pavimentos if q.nome == pavimento for v in q.vigas if v.nome == nome)


def test_a_viga_aparece_com_o_comprimento_cortado(tudo):
    """V3 vai de y = 0 a y = 8 entre as mesas de dois W 310 × 52,0 (d = 317 mm), com uma chapa de topo de 16 mm em cada ponta:
    8.000 − 317 − 2 × 16 = 7.651 mm."""
    e, _o, prismas, d = tudo
    v = _viga(e, "V3")
    s = next(s for s in d.solidos if s.elemento_id == v.id and s.id.endswith(":perfil"))
    ys = [p[1] for p in s.vertices]
    assert max(ys) - min(ys) == pytest.approx(7.651, abs=1e-5) and max(ys) + min(ys) == pytest.approx(8.0, abs=1e-5)
    assert s.pavimento_id == prismas[v.id][0].pavimento_id and v.id in d.trocados
    assert s.tipo == "Viga" and s.cor_propria is None


def test_triangulacao_cobre_as_faces_dos_corpos(tudo):
    """A área dos triângulos é a das faces: a do contorno pela soma dos produtos vetoriais, menos a dos vazios."""
    from estructo.geometria import vista_de_solidos as vs
    _e, obra, _p, _d = tudo

    def area(f):
        return float(np.linalg.norm(np.cross(f - f[0], np.roll(f, -1, 0) - f[0]).sum(0)) / 2)
    for q in obra.cena.pecas:
        for c in q.corpos:
            malha = m3._Malha()  # noqa: SLF001
            malha.corpo(c, m3._triangulos(c))  # noqa: SLF001
            esperada = sum(area(f) - sum(area(x) for x in c.vazios.get(k, ())) for k, f in enumerate(c.faces))
            assert _area(malha.solido("x", "x", "Viga", "", 0, None, None)) * 1e6 == pytest.approx(esperada, rel=1e-4)
    l_ = np.array([(0, 0, 0), (30, 0, 0), (30, 10, 0), (10, 10, 0), (10, 30, 0), (0, 30, 0)], float)       # em L: 30·10 + 10·20 = 500
    furo = np.array([(2, 2, 0), (2, 8, 0), (8, 8, 0), (8, 2, 0)], float)                                    # 36
    c = vs.Corpo([l_], np.zeros((0, 2, 3)), vazios={0: [furo]})
    malha = m3._Malha()  # noqa: SLF001
    malha.corpo(c, m3._triangulos(c))  # noqa: SLF001
    assert _area(malha.solido("x", "x", "Viga", "", 0, None, None)) * 1e6 == pytest.approx(464.0, abs=1e-6)


def test_cada_parafuso_da_cena_esta_no_3d(tudo):
    """A superfície dos parafusos das vigas, à mão: cabeça e porca sextavadas (lado r = 1,625·d/√3; duas faces de 3√3/2·r² e seis lados de
    r·h, com h de 0,625·d e 0,98·d) e a haste de oito lados (corda 2·R·sen 22,5°, com a ponta de 4·R²·sen 45°)."""
    e, obra, _p, d = tudo
    esperado = 0.0
    for b in obra.cena.parafusos:
        x = fb.PARAFUSOS[b.nome][0]
        r = 1.625 * x / math.sqrt(3)
        esperado += 4 * 1.5 * math.sqrt(3) * r ** 2 + 6 * r * (0.625 + 0.98) * x
        esperado += 8 * x * math.sin(math.pi / 8) * b.mm + 4 * (x / 2) ** 2 * math.sin(math.pi / 4)
    pilares = {p.id for p in e.pilares}
    achado = sum(_area(s) for s in d.solidos if s.tipo == m3.TIPO_PARAFUSOS and s.elemento_id not in pilares)
    assert obra.cena.parafusos and achado * 1e6 == pytest.approx(esperado, rel=1e-3)


def test_chumbadores_e_chapa_de_base_ficam_com_o_pilar(tudo):
    """Seis pilares, cada um com a sua base: os ganchos descem abaixo do nível 0 do pavimento de fundação."""
    e, _o, prismas, d = tudo
    for p in e.pilares:
        meus = [s for s in d.solidos if s.elemento_id == p.id]
        assert {s.id.rsplit(":", 1)[1] for s in meus} == {"chapas", "parafusos", "grout"}
        miudos = min((s for s in meus if s.tipo == m3.TIPO_PARAFUSOS), key=lambda s: s.z0)
        x0, y0, _z0, x1, y1, _z1 = miudos.caixa
        assert (x0 + x1) / 2 == pytest.approx(p.x, abs=0.06) and (y0 + y1) / 2 == pytest.approx(p.y, abs=0.06)
        assert miudos.z0 < min(q.z0 for q in prismas[p.id]) - 0.2
        assert p.id not in d.trocados                                              # dois lances, em dois pavimentos: fica o do modelo


def test_a_chapa_de_no_tipica_e_os_parafusos_dela_aparecem_com_o_apoio(tudo):
    """A chapa de nó dos critérios não está no modelo: sai uma vez, inteira, junto do pilar ou da viga que a recebe. À mão: a caixa dela, pelos cantos."""
    e, obra, _p, d = tudo
    com = obra.o.edificio
    apoio = {i: x.pecas[0] for x in com.ligacoes_metalicas for i in x.criadas.values()}
    tipicas = [c for c in com.chapas_metalicas if c.id.startswith(nt.DO_NO)]
    assert tipicas and not e.chapas_metalicas
    for c in tipicas:
        cantos = np.array([c.ponto(x, y, w) for x, y in c.contorno for w in c.faixa])
        achados = [sum(int((np.linalg.norm(np.array(s.vertices) - q, axis=1) < 0.0005).any()) for s in d.solidos if s.id.endswith(":chapas")) for q in cantos]
        assert set(achados) == {1}, c.nome
        donos = {s.elemento_id for s in d.solidos if s.id.endswith(":chapas") and any((np.linalg.norm(np.array(s.vertices) - q, axis=1) < 0.0005).any() for q in cantos)}
        assert donos == {apoio[c.id]}
    barras = {b.id for b in e.barras_metalicas if b.perfil}
    assert barras <= d.trocados and barras == {s.elemento_id for s in d.solidos if s.id.endswith(":perfil")} & barras          # também a partida na chapa do X


def test_nomes_dos_nos_sao_os_das_pranchas(tudo):
    e, obra, _p, d = tudo
    nomes = [r.texto for r in d.rotulos]
    dets = [t.nome for t in obra.ligacoes for _n in t.nos]
    assert sorted(n for n in nomes if n.startswith("DET.")) == sorted(dets) and len(dets) == 28        # 6 pilares × 2 níveis e 16 dos contraventamentos (MET.22b)
    assert sum(n.startswith("Base") for n in nomes) == 6
    assert mn.juntos(sorted(set(dets)))
    canto = next(r for r in d.rotulos if r.texto.startswith("DET.") and np.allclose(r.ponto[:2], (0.0, 0.0), atol=1e-3) and r.ponto[2] < 5)
    assert set(canto.elementos) == {_viga(e, "V1").id, _viga(e, "V3").id}


class _Registro:
    """Guarda o que está no desenho, como o `RendererVTK`."""

    def __init__(self) -> None:
        self.p: dict = {}

    def adicionar(self, p) -> None:
        self.p[p.id] = p

    def remover(self, i) -> None:
        self.p.pop(i, None)

    def __getattr__(self, _nome):
        return lambda *a, **k: None


def test_ligar_editar_e_desligar_na_cena(tudo):
    from estructo.modelo.comandos import Diferenca, Entrada
    e, _o, _p, d = tudo
    r = _Registro()
    cena = Cena3D(r)
    cena.carregar(e)
    simples = dict(r.p)
    cena.definir_detalhe(d)
    v = _viga(e, "V3")
    outra = _viga(e, "V1")
    assert {p.elemento_id for p in simples.values()} == {p.elemento_id for p in r.p.values()}
    assert {i for i, p in r.p.items() if p.elemento_id == v.id} == {s.id for s in d.solidos if s.elemento_id == v.id}
    malha_de_prismas(tuple(r.p.values()))
    # a caixa, a seleção e o ocultar continuam os do elemento
    assert cena.caixa([*cena.prismas_de(v.id)]) == cena.caixa(simples[i] for i in simples if simples[i].elemento_id == v.id)
    cena.ocultar([v.id])
    assert not any(p.elemento_id == v.id for p in cena.desenhados()) and any(isinstance(p, m3.PecaExata) for p in cena.desenhados())
    cena.mostrar([v.id])
    # editar: só o que mudou volta ao sólido do modelo
    cena.aplicar(Diferenca(edificio_id=e.id, alterados=(Entrada(v.id, "Viga", "", objeto=v),)))
    assert {i for i, p in r.p.items() if p.elemento_id == v.id} == {i for i, p in simples.items() if p.elemento_id == v.id}
    assert any(isinstance(p, m3.PecaExata) for p in r.p.values() if p.elemento_id == outra.id) and cena.detalhe_em_falta
    cena.definir_detalhe(d)
    assert not cena.detalhe_em_falta and all(isinstance(p, m3.PecaExata) for p in r.p.values() if p.elemento_id == v.id)
    cena.definir_detalhe(None)
    assert r.p == simples


def _com_macro(tipo, *pecas, **medidas):
    import test_macros_de_ligacao_met28 as t28
    g = t28.galpao()
    t28.fazer(g, tipo, *(getattr(g, x) for x in pecas), **medidas)
    prismas = solidos_do_edificio(g.e)
    return g, prismas, m3.montar(md.montar(g.e, g.projeto.criterios), prismas)


@pytest.mark.parametrize("caso", [("SIMPLES", ("v3", "v1"), {}), ("ENRIJECEDORES", ("v2",), dict(posicao=1000.0, quantidade=3, passo=500.0))])
def test_viga_com_macro_continua_inteira(caso):
    """A viga contínua de dois vãos com um deles num conjunto do modelo: nenhum trecho some, e as chapas lançadas não se repetem."""
    from estructo.modelo import ligacoes_modelo as lgm
    tipo, pecas, medidas = caso
    g, prismas, d = _com_macro(getattr(lgm, tipo), *pecas, **medidas)
    r = _Registro()
    cena = Cena3D(r)
    cena.carregar(g.e)

    vigas = [v.id for q in g.e.pavimentos for v in q.vigas]
    antes = [p for p in r.p.values() if p.elemento_id in vigas and p.tipo == "Viga"]
    assert len(antes) > len(vigas)                                                  # há viga de mais de um vão
    cena.definir_detalhe(d)
    for p in antes:                                                                 # as duas pontas de cada vão continuam lá, a menos do corte
        pontos = np.vstack([malha_de_prismas((q,)).pontos for q in r.p.values() if q.elemento_id == p.elemento_id and q.tipo == "Viga"])
        eixo = 0 if p.caixa[3] - p.caixa[0] > p.caixa[4] - p.caixa[1] else 1
        for ponta in (p.caixa[eixo], p.caixa[eixo + 3]):
            assert np.abs(pontos[:, eixo] - ponta).min() < 0.05
    lancados = {x.id for x in (*g.e.chapas_metalicas, *g.e.parafusos_metalicos)}
    assert lancados and lancados <= {p.elemento_id for p in r.p.values()} and not lancados & {s.elemento_id for s in d.solidos}


def test_base_com_macro_nao_repete_os_chumbadores():
    """P1 tem a base da macro, com os chumbadores do modelo; os outros pilares, a base típica."""
    from estructo.modelo import ligacoes_modelo as lgm
    g, _prismas, d = _com_macro(lgm.BASE, "p1")
    com_miudos = {s.elemento_id for s in d.solidos if s.tipo == m3.TIPO_PARAFUSOS and s.z0 < -0.2}
    assert com_miudos == {p.id for p in g.e.pilares} - {g.p1.id}
    for s in d.solidos:
        if s.elemento_id in com_miudos and s.tipo == m3.TIPO_PARAFUSOS:
            assert s.caixa[3] - s.caixa[0] < 1.0                                    # nenhum pilar leva os chumbadores do vizinho


def test_o_pilar_soldado_a_uma_chapa_do_modelo_fica_com_a_base_tipica_dele():
    """P4 vira um conjunto do modelo com a chapa simples da V2; os quatro chumbadores da base típica continuam com ele, e não com o vizinho."""
    import test_macros_de_ligacao_met28 as t28

    from estructo.modelo import ligacoes_modelo as lgm
    g = t28.galpao()
    antes = _chumbadores_de(g)
    t28.fazer(g, lgm.SIMPLES, g.v2, g.e.pilares[3])
    assert set(antes) == {p.id for p in g.e.pilares} and _chumbadores_de(g) == antes


def _chumbadores_de(g) -> dict:
    prismas = solidos_do_edificio(g.e)
    d = m3.montar(md.montar(g.e, g.projeto.criterios), prismas)
    return {s.elemento_id: tuple(round(v, 3) for v in s.caixa) for s in d.solidos if s.tipo == m3.TIPO_PARAFUSOS and s.z0 < -0.2}


def test_a_barra_cortada_da_tesoura_e_as_vizinhas_ficam_cada_uma_no_seu_lugar():
    """Cada corpo da tesoura leva o id da barra dele, e a chapa de nó, que é do modelo, não se repete."""
    import test_macros_de_ligacao_met28 as t28
    import test_macros_de_ligacao_met28c as t28c

    from estructo.modelo import conjuntos_metalicos as cj
    g = t28.galpao()
    g.h.executar(cj.lancar(g.e, cj.ConjuntoMetalico("TS1", cj.TESOURA, [(0.0, 9.0, 6.0), (12.0, 9.0, 6.0)], parametros={"alma": "De pé"})))
    [t] = fb.fabricacao(g.e).trelicas
    g.barras = dict(t.peca.barras)
    cortada, _x = t28c.cortar(g)
    d = m3.montar(md.montar(g.e, g.projeto.criterios), solidos_do_edificio(g.e))
    perfis = {s.elemento_id: s for s in d.solidos if s.id.endswith(":perfil")}
    barras = {b.id: b for b in g.barras.values()}
    assert not [s for s in d.solidos if s.elemento_id in barras and s.id.endswith(":chapas")]
    vistas = 0
    for i, b in barras.items():
        if i not in perfis:
            continue
        vistas += 1
        eixo = np.subtract(b.fim, b.inicio) / b.comprimento
        meio = np.array(perfis[i].caixa).reshape(2, 3).mean(0)
        fora = meio - b.inicio - ((meio - b.inicio) @ eixo) * eixo
        assert np.linalg.norm(fora) < 0.15 and 0.2 < ((meio - b.inicio) @ eixo) / b.comprimento < 0.8
        inteira = float(np.ptp(np.array(perfis[i].vertices) @ eixo)) > b.comprimento - 0.001
        assert inteira == ("-B" in b.nome)                                         # as da alma param na face do banzo (MET.22b)
    assert vistas >= len(barras) - 1 and cortada.id in perfis


def test_a_cantoneira_lancada_nao_sai_em_dobro():
    """As duas cantoneiras da macro já estão no 3D pelo modelo: nenhuma peça daqui tem os cantos delas. E um perfil fora do catálogo não derruba o 3D."""
    import test_macros_de_ligacao_met28 as t28

    from estructo.geometria.pecas_de_aco import da_chapa
    from estructo.modelo import ligacoes_modelo as lgm
    g = t28.galpao()
    t28.fazer(g, lgm.CANTONEIRAS, g.v1, g.p1)
    d = m3.montar(md.montar(g.e, g.projeto.criterios), solidos_do_edificio(g.e))
    cantoneiras = [c for c in g.e.chapas_metalicas if c.perfil]
    assert len(cantoneiras) == 2
    for c in cantoneiras:
        cantos = np.unique(np.round(np.vstack(da_chapa(c).faces), 6), axis=0)
        for s in d.solidos:
            v = np.array(s.vertices)
            assert sum(int((np.linalg.norm(v - q, axis=1) < 0.0005).any()) for q in cantos) < len(cantos) / 2, (c.nome, s.id)
    _p, e = galpao()
    b = e.barras_metalicas[-1]
    b.perfil = "PERFIL QUE SAIU"
    assert b.id not in m3.montar(md.montar(e, _p.criterios), solidos_do_edificio(e)).trocados


def test_o_no_numerado_tem_no_3d_o_mesmo_nome_da_prancha():
    """AS.2b: depois de «Numerar», trocar o perfil de uma viga dá nome novo só aos nós dela, no 3D como nas pranchas."""
    from estructo.aplicacoes import numerar_pecas as np_
    from estructo.modelo import comandos as cm
    from tools.bench.capturar_met21b import galpao
    p, e = galpao()
    h = cm.Historico(p)
    h.executar(np_.numerar(e, p.criterios))
    h.executar(cm.alterar(e, e.pavimentos[-1].vigas[0].id, perfil="W 310 × 52,0"))
    obra = md.montar(e, p.criterios)
    nos = [r.texto for r in m3.montar(obra, solidos_do_edificio(e)).rotulos if r.texto.startswith("DET.")]
    assert {n: nos.count(n) for n in nos} == {t.nome: t.quantidade for t in obra.ligacoes}
    assert sorted(set(nos)) == [f"DET. {k:02d}" for k in range(1, 16)]


# --- na janela ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    p, _e = galpao()
    j = JanelaPrincipal()
    qtbot.addWidget(j)                               # apagada no fim: a janela só fechada tomava o Esc dos testes seguintes do mesmo processo
    j.definir_projeto(p)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    return j


def test_botao_liga_as_pecas_e_os_nomes(janela):
    from estructo.modelo import comandos as cm
    j = janela
    v, c = j.vista_principal.vista3d, j.pecas_exatas
    assert not v.botao_exatas.isHidden() and v.cena.detalhe is None
    v.acoes_exatas["pecas"].trigger()
    assert v.cena.detalhe is not None and not v.nomes_dos_nos_ligados and v.acoes_exatas["pecas"].isChecked()
    assert j.vistas_desenho._obra is not None                                       # noqa: SLF001 (a mesma montagem serve às pranchas)
    v.acoes_exatas["nomes"].trigger()
    assert len(v.rotulos_dos_nos_a_vista()) == 34 and v._nomes_dos_nos[1].n_rotulos == 34  # noqa: SLF001
    e = v.cena.edificio
    v.cena.cortar(CaixaCorte((-1, -1, 2), (1, 1, 5)))                                # só o nó do canto no nível 4,00
    assert [r.ponto[:2] for r in v.rotulos_dos_nos_a_vista()] == [(0.0, 0.0)] * 2                      # o das vigas e o do contraventamento
    v.cena.cortar(None)
    v3 = _viga(e, "V3")
    antes = v.cena.detalhe
    assert j._executar_dominio(cm.alterar(e, v3.id, perfil="W 310 × 38,7"))  # noqa: SLF001
    v.em_dia()                                                                      # o 3D espera o quadro da planta
    assert v3.id in v.cena._soltos and c._falta()  # noqa: SLF001
    c._espera.stop()  # noqa: SLF001
    c._comecar()  # noqa: SLF001
    assert v.cena.detalhe is not antes and not v.cena.detalhe_em_falta
    v.acoes_exatas["pecas"].trigger()
    assert v.cena.detalhe is None and v.nomes_dos_nos_ligados
    v.acoes_exatas["nomes"].trigger()
    v.desenhar()
    assert v._nomes_dos_nos is None  # noqa: SLF001


@pytest.mark.parametrize("erro", [False, True])
def test_o_preparo_das_folhas_espera_ate_as_pecas_aparecerem(janela, monkeypatch, erro):
    from estructo import prioridade
    from estructo_ui import pecas_exatas_tela as pt
    c, na_conta = janela.pecas_exatas, []
    calcular = pt._calcular  # noqa: SLF001

    def conta(*a):
        na_conta.append(id(c) in prioridade._pedidas)  # noqa: SLF001
        if erro:
            raise ValueError("teste")
        return calcular(*a)
    monkeypatch.setattr(pt, "_calcular", conta)
    c.alternar("pecas", True)
    assert na_conta == [True]
    c._espera.start()  # noqa: SLF001 (editado: a próxima conta já vem)
    c._apareceu()  # noqa: SLF001
    assert (id(c) in prioridade._pedidas) == c.ligado == (not erro)  # noqa: SLF001
    c._espera.stop()  # noqa: SLF001
    c._apareceu()  # noqa: SLF001
    assert id(c) not in prioridade._pedidas and not c._ate_aparecer.isActive()  # noqa: SLF001


def test_edificio_de_concreto_nao_tem_o_botao(qtbot):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[Edificio("Torre", "Residencial", pavimentos=[Pavimento("T", 0.0, 3.0)])]))
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    assert j.vista_principal.vista3d.botao_exatas.isHidden()


def test_janela_3d_propria_e_parafusos_de_longe(janela, qtbot):
    """Na janela 3D própria o botão fica na barra do alto. De longe, os parafusos menores que um ponto da tela não se desenham."""
    from dataclasses import replace

    from estructo_ui.vista3d.janela import JanelaVista3D
    j = janela
    j.pecas_exatas.alternar("pecas", True)
    e = j.vista_principal.vista3d.cena.edificio
    w = JanelaVista3D(e)
    qtbot.addWidget(w)
    j.janelas_3d.append(w)
    j.atualizar_mapa()
    v = w.vista
    assert w.acoes_barra["pecas_exatas"].isVisible() and v.acoes_exatas["pecas"].isChecked() and v.cena.detalhe is not None
    r = v.renderer
    v.desenhar_agora()
    lotes = [x for x in r.lotes.values() if x.chave[1] == m3.TIPO_PARAFUSOS]
    assert lotes
    cam = r.camera()
    for distancia, longe in ((8.0, False), (400.0, True), (8.0, False)):
        r.definir_camera(replace(cam, ortogonal=False, alvo=(6.0, 4.0, 4.0), posicao=(6.0, 4.0 - distancia, 4.0)))
        r.desenhar()
        assert all(x.longe == longe and bool(x.solido.GetVisibility()) != longe for x in lotes)
    j.janelas_3d.remove(w)


def test_dois_edificios_em_duas_vistas(janela, qtbot):
    """O Início mostra um edifício e a janela própria, outro: cada vista recebe as peças do seu."""
    from estructo_ui.vista3d.janela import JanelaVista3D
    j = janela
    _p, outro = galpao()
    outro.nome = "Galpão 2"
    j.projeto.edificios.append(outro)
    w = JanelaVista3D(outro)
    qtbot.addWidget(w)
    j.janelas_3d.append(w)
    j.atualizar_mapa()
    w.vista.acoes_exatas["pecas"].trigger()
    minhas = {p.id for p in outro.pilares}
    assert w.vista.cena.detalhe is not None and minhas <= {s.elemento_id for s in w.vista.cena.detalhe.solidos}
    v = j.vista_principal.vista3d
    assert v.cena.detalhe is not None and not minhas & {s.elemento_id for s in v.cena.detalhe.solidos}
    j.janelas_3d.remove(w)


# --- MET.22f3: os nomes num desenho só -----------------------------------------------------------------------------------
class _Tela:
    """O bastante de um renderer: câmera ortogonal de cima, um metro = 10 pontos, 400 × 300."""

    def __init__(self, dpi=72):
        from vtkmodules.vtkRenderingCore import vtkCamera
        self.dpi, self.camera = dpi, vtkCamera()
        self.camera.SetPosition(0, 0, 50)
        self.camera.SetFocalPoint(0, 0, 0)
        self.camera.SetViewUp(0, 1, 0)
        self.camera.ParallelProjectionOn()
        self.camera.SetParallelScale(15.0)
        self.camera.SetClippingRange(1.0, 100.0)

    def GetRenderWindow(self): return self
    def GetDPI(self): return self.dpi
    def GetSize(self): return 400, 300
    def GetTiledAspectRatio(self): return 400 / 300
    def GetActiveCamera(self): return self.camera


def test_nomes_num_desenho_so_ficam_no_ponto_e_o_da_frente_vence():
    from estructo_ui.vista3d.nomes_em_bloco import MARGEM, NomesEmBloco
    rs = [m3.Rotulo("DET. 01", (0.0, 0.0, 0.0), ("a",)), m3.Rotulo("DET. 02", (1.0, 0.0, 5.0), ("b",)),      # a 10 pontos um do outro
          m3.Rotulo("DET. 01", (10.0, 10.0, 0.0), ("c",)), m3.Rotulo("DET. 03", (90.0, 0.0, 0.0), ("d",))]   # o último, fora da tela
    n, tela = NomesEmBloco(rs, False), _Tela()
    n.atualizar(tela)
    assert len(n.textos) == 3 and sorted(n.a_vista.tolist()) == [1, 2]
    canto = np.array(n.malha.GetPoints().GetPoint(4 * n.a_vista.tolist().index(2))[:2])
    assert canto == pytest.approx((200 + 100 - MARGEM, 150 + 100 - MARGEM), abs=1.0)
    n.mostrar([rs[0], rs[2]])                                             # sem o da frente, o de trás aparece
    n.atualizar(tela)
    assert sorted(n.a_vista.tolist()) == [0, 2] and n.ator.n_rotulos == 2
    antes = n.medidas.copy()
    tela.dpi = 144                                                        # a escala do Windows
    n.atualizar(tela)
    assert n.medidas == pytest.approx(2 * antes, rel=0.1)
