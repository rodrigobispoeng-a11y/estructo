"""LP.10: lajes protendidas PavPlus no editor de lajes protendidas (`estructo/lajes/pavplus.py`).

Regras (parafraseadas): Manual de Boas Práticas do Sistema PavPlus (Impacto Protensão, 15/06/2021), itens 4.4 a 4.6 e
5.4 (cabos distribuídos dentro das nervuras, entre as cubetas; até 3 cordoalhas por nervura; faixa concentrada no
pilar + 3,5h de cada lado); NBR 6118:2023, 20.3.2.2 (cabos da faixa externa de apoio dentro da largura do pilar mais
3,5h de cada lado); TQS, Editor de lajes protendidas, «RPU e RTE» (docs id 3228: RPU fora da direção das nervuras é
inconsistência e nada se detalha com dado inconsistente).

Fôrma Impacto 10 + capa 10 (catálogo do fabricante, tabela 2 do manual; a mesma do test_grelha_pavplus_s5c): módulo
de 0,61 m nas duas direções; vazio de 0,485 m embaixo e 0,455 m em cima. Cubeta (i, j) com centro em
(0,305 + 0,61·i; 0,305 + 0,61·j); eixos das nervuras nos múltiplos de 0,61 (centro ± meio intereixo).
"""
from __future__ import annotations

import pytest

from estructo.lajes import cabos_planta as cp
from estructo.lajes import pavplus as pp
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import protensao_lajes as pl
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _pilar

M = 0.61
IMPACTO_10_10 = FormaNervura("Impacto 10", "Impacto", "bidirecional", 0.10, M, 0.485, 0.455, M, 0.485, 0.455)
UNIDIRECIONAL = FormaNervura("Uni 10", "", "unidirecional", 0.10, M, 0.485, 0.455)


def _pavimento(nx: int, ny: int, modulos_j, forma=IMPACTO_10_10, angulo=0.0, pilares=()):
    """Laje PavPlus de nx × ny módulos com cubetas nos módulos i = 1..nx−2 e j em `modulos_j` (o resto é maciço)."""
    ed = Edificio("PavPlus", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                        Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    tipo.protendido = True
    for k, (x, y) in enumerate(pilares, start=1):
        _pilar(ed, f"P{k}", x, y, fund, fund)
    vazios = [el.VazioLaje((0.305 + M * i, 0.305 + M * j)) for i in range(1, nx - 1) for j in modulos_j]
    lx, ly = nx * M, ny * M
    laje = el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (lx, 0.0), (lx, ly), (0.0, ly)], espessura=0.20,
                   nervura=el.NervuraLaje(forma, 0.10, angulo, 0.0, vazios))
    tipo.lajes.append(laje)
    return proj, ed, tipo


def _rpu(pav, ed, **k):
    base = dict(nome="RPU 1", largura=6 * M, numero_cabos=4, cordoalhas_por_cabo=2)
    base.update(k)
    r = pl.RegiaoProtensaoUniforme(**base)
    cm.aplicar(ed, cm.criar(ed, r, pav.id))
    return r


def _y(r, posicoes):
    """y de cada cabo de uma RPU em x (linha y = cte, da esquerda para a direita: afastamento = +y)."""
    return [round(r.pontos[0][1] + d, 4) for d in posicoes]


# --- direção das nervuras (consistência do TQS) ----------------------------------------------------------------------
def test_rpu_na_direcao_das_nervuras_nao_acusa_e_fora_dela_e_erro():
    _proj, ed, pav = _pavimento(12, 6, range(1, 5))
    ok_x = _rpu(pav, ed, pontos=[(0.0, 1.83), (12 * M, 1.83)])
    ok_y = _rpu(pav, ed, nome="RPU 2", pontos=[(3.66, 0.0), (3.66, 6 * M)], direcao="Secundária")
    torta = _rpu(pav, ed, nome="RPU 3", pontos=[(0.5, 0.5), (6.5, 3.0)])         # atan(2,5/6) = 22,6°
    # (a RPU 3 também sai da laje e cruza a RPU 1: os erros de posição da LP.10b ficam fora desta conferência)
    erros = [(i, m) for g, i, m in pl.consistencia(pav) if g == "erro" and "nervuras" in m]
    assert [i for i, _m in erros] == [torta.id]
    assert "fora da direção das nervuras" in erros[0][1] and "L1" in erros[0][1]
    assert pp.fora_da_direcao(pav, ok_x) == [] and pp.fora_da_direcao(pav, ok_y) == []


def test_unidirecional_so_aceita_a_direcao_das_nervuras():
    """Fôrma unidirecional: nervuras só no x da fôrma; girada 90°, só em y da planta. As RPUs passam pelo meio das
    cubetas (x = 0,305 + 0,61·5 = 3,355 e y = 0,305 + 0,61·3 = 2,135), porque desde a conferência na OBRA-4 (D-1273)
    só o trecho oblíquo que atravessa cubeta é erro."""
    _proj, ed, pav = _pavimento(12, 6, range(1, 5), forma=UNIDIRECIONAL)
    rx = _rpu(pav, ed, pontos=[(0.0, 2.135), (12 * M, 2.135)])
    ry = _rpu(pav, ed, nome="RPU 2", pontos=[(3.355, 0.0), (3.355, 6 * M)])
    assert pp.fora_da_direcao(pav, rx) == [] and len(pp.fora_da_direcao(pav, ry)) == 1
    pav.lajes[0].nervura.angulo = 90.0
    assert len(pp.fora_da_direcao(pav, rx)) == 1 and pp.fora_da_direcao(pav, ry) == []


def test_rpu_fora_da_direcao_bloqueia_o_detalhar_todas():
    """«Não é possível detalhar nenhuma RPU caso algum dado esteja inconsistente» (TQS, id 3228)."""
    from estructo.lajes import detalhar_rpus as dt
    _proj, ed, pav = _pavimento(12, 6, range(1, 5))
    _rpu(pav, ed, pontos=[(0.5, 0.5), (6.5, 3.0)])
    res = dt.detalhar_todas(None, ed, pav, 0, {})                 # nem chega à grelha
    assert res.rpus == [] and "fora da direção das nervuras" in res.avisos[0]


def test_rpu_obliqua_so_na_regiao_macica_passa_e_trecho_obliquo_sobre_cubeta_e_erro():
    """D-1273, conferido na OBRA-4: o TQS detalhou RPUs com trecho oblíquo (5,5° a 13,4°) correndo só na região
    maciça da nervurada; a regra olha cada trecho do eixo e só acusa o oblíquo que atravessa cubeta.
    Laje 12 × 6 módulos (7,32 × 3,66 m), cubetas em i = 1..10 e j = 1..4, caixa de baixo = centro ± 0,2425 m: as
    cubetas ocupam x de 0,915 − 0,2425 = 0,6725 a 6,405 + 0,2425 = 6,6475 e y de 0,6725 a 2,745 + 0,2425 = 2,9875.
    - RPU A: (0; 3,40) → (3,0; 3,40) → (7,32; 3,55): o 2.º trecho está a atan(0,15/4,32) = 1,99° (> 1°), mas em
      y ≥ 3,40 > 2,9875, só na faixa maciça: sem erro.
    - RPU B: (0; 1,83) → (3,0; 1,83) → (7,32; 2,40): o 2.º trecho, a atan(0,57/4,32) = 7,52°, entra na cubeta j = 3
      (y de 2,135 − 0,2425 = 1,8925 a 2,3775): erro.
    - RPU C: (0,30; 0) → (0,40; 3,66), a atan(0,10/3,66) = 1,57° do y, em x ≤ 0,40 < 0,6725 (faixa maciça): sem erro."""
    _proj, ed, pav = _pavimento(12, 6, range(1, 5))
    a = _rpu(pav, ed, pontos=[(0.0, 3.40), (3.0, 3.40), (12 * M, 3.55)])
    b = _rpu(pav, ed, nome="RPU 2", pontos=[(0.0, 1.83), (3.0, 1.83), (12 * M, 2.40)])
    c = _rpu(pav, ed, nome="RPU 3", pontos=[(0.30, 0.0), (0.40, 6 * M)], direcao="Secundária")
    assert pp.fora_da_direcao(pav, a) == []
    assert [la.nome for la in pp.fora_da_direcao(pav, b)] == ["L1"]
    assert pp.fora_da_direcao(pav, c) == []


# --- cabos distribuídos nas nervuras ---------------------------------------------------------------------------------
def test_cabos_sobre_cubetas_vao_para_o_eixo_da_nervura_mais_perto():
    """Laje 12 × 6 módulos (7,32 × 3,66 m), cubetas nos módulos j = 1..4: em y, cubetas (embaixo) de 0,6725–1,1575,
    1,2825–1,7675, 1,8925–2,3775 e 2,5025–2,9875; eixos das nervuras em x: y = 0,61, 1,22, 1,83, 2,44, 3,05.
    RPU em x com a linha em y = 1,83, largura 3,66, 4 cabos, bordas 1/2. À mão (protensao_lajes.espacamento):
    s = 3,66/(4 − 1 + 0,5 + 0,5) = 0,915; afastamentos −1,3725, −0,4575, +0,4575, +1,3725 → y = 0,4575, 1,3725,
    2,2875, 3,2025.
    - y = 0,4575 e 3,2025: na faixa maciça das bordas (fora das cubetas) → ficam;
    - y = 1,3725 (cubeta 1,2825–1,7675) e 2,2875 (1,8925–2,3775) → nervuras. Atribuição em ordem de menor soma:
      (1,22; 2,44) custa 0,1525 + 0,1525 = 0,305 contra (1,22; 1,83) 0,61 ou (1,83; 2,44) 0,61 → y = 1,22 e 2,44."""
    _proj, ed, pav = _pavimento(12, 6, range(1, 5))
    r = _rpu(pav, ed, pontos=[(0.0, 1.83), (12 * M, 1.83)])
    assert _y(r, pl.posicoes_dos_cabos(r)) == [0.4575, 1.3725, 2.2875, 3.2025]
    assert pp.eixos_na_faixa(r, pav.lajes) == pytest.approx([-1.22, -0.61, 0.0, 0.61, 1.22])
    res = pp.posicoes_dos_cabos(pav, r)
    assert _y(r, res.posicoes) == [0.4575, 1.22, 2.44, 3.2025]
    assert res.nas_nervuras == [1, 2] and res.avisos == []
    caixas = pp.cubetas(pav.lajes)
    assert not any(pp.passa_sobre_cubeta(pl.polilinha_deslocada(r.pontos, d), caixas) for d in res.posicoes)


def test_criterio_nao_mantem_o_espacamento_uniforme_e_sem_nervurada_nada_muda():
    _proj, ed, pav = _pavimento(12, 6, range(1, 5))
    r = _rpu(pav, ed, pontos=[(0.0, 1.83), (12 * M, 1.83)])
    assert pp.posicoes_dos_cabos(pav, r, central={"cabos_nas_nervuras": "Não"}).posicoes == pl.posicoes_dos_cabos(r)
    pav.lajes[0].nervura = None
    assert pp.posicoes_dos_cabos(pav, r).posicoes == pl.posicoes_dos_cabos(r)


def test_rpu_em_y_e_sentido_invertido():
    """RPU em y descendo (de y = 3,66 a 0) com a linha em x = 1,83 numa laje 6 × 6 com cubetas em i = 1..4 (a laje do
    helper só tem cubetas em i = 1..nx−2, j dado: j = 1..4). Andando para −y, a esquerda é +x: afastamento d → x =
    1,83 + d. Mesmos números do caso em x (simetria): x = 0,4575, 1,22, 2,44, 3,2025."""
    _proj, ed, pav = _pavimento(6, 6, range(1, 5))
    r = _rpu(pav, ed, pontos=[(1.83, 6 * M), (1.83, 0.0)], direcao="Secundária")
    res = pp.posicoes_dos_cabos(pav, r)
    assert [round(1.83 + d, 4) for d in res.posicoes] == [0.4575, 1.22, 2.44, 3.2025]


def test_mais_cabos_sobre_cubetas_que_nervuras_avisa_e_nao_mexe():
    """12 cabos em 3,66 m: s = 0,305; os afastamentos sobre cubetas passam de 5 (os eixos das nervuras da faixa)."""
    _proj, ed, pav = _pavimento(12, 6, range(1, 5))
    r = _rpu(pav, ed, pontos=[(0.0, 1.83), (12 * M, 1.83)], numero_cabos=12)
    res = pp.posicoes_dos_cabos(pav, r)
    assert res.posicoes == pl.posicoes_dos_cabos(r)
    assert "só 5 nervura(s)" in res.avisos[0]


def test_cordoalhas_por_cabo_acima_do_maximo_por_nervura_avisa():
    _proj, ed, pav = _pavimento(12, 6, range(1, 5))
    r = _rpu(pav, ed, pontos=[(0.0, 1.83), (12 * M, 1.83)], cordoalhas_por_cabo=4)
    assert any("4 cordoalhas por cabo numa nervura (máximo 3" in a for a in pp.posicoes_dos_cabos(pav, r).avisos)
    assert pp.posicoes_dos_cabos(pav, r, central={"cordoalhas_por_nervura": 4}).avisos == []


def test_gerar_todos_sem_grelha_poe_os_cabos_nas_nervuras_e_a_consistencia_aceita():
    _proj, ed, pav = _pavimento(12, 6, range(1, 5))
    _rpu(pav, ed, pontos=[(0.0, 1.83), (12 * M, 1.83)])
    ger = cp.gerar_todos(None, ed, pav, {})
    assert [round(c.pontos[0][1], 4) for c in ger.cabos] == [0.4575, 1.22, 2.44, 3.2025]
    for c in ger.cabos:
        cm.aplicar(ed, cm.criar(ed, c, pav.id))
    assert not [m for _g, _i, m in pl.consistencia_dos_cabos(pav) if "Gerar todos" in m]
    ger2 = cp.gerar_todos(None, ed, pav, {"cabos_nas_nervuras": "Não"})
    assert [round(c.pontos[0][1], 4) for c in ger2.cabos] == [0.4575, 1.3725, 2.2875, 3.2025]


# --- cabo sobre cubeta ------------------------------------------------------------------------------------------------
def test_cabo_sobre_cubeta_abaixo_da_capa_avisa():
    """Cabo Ø12,7 com capa: raio 0,635 + 0,15 = 0,785 cm (edicao_cabos.raio_com_capa_cm). Topo da cubeta = 10 cm.
    Cabo em y = 1,3725 (sobre cubetas): eixo a 6 cm → 6 − 0,785 < 10 → aviso; eixo a 15 cm (na capa) → 14,2 > 10 →
    sem aviso. O mesmo cabo no eixo da nervura (y = 1,22) não passa sobre cubeta."""
    _proj, ed, pav = _pavimento(12, 6, range(1, 5))
    baixo = pl.CaboLaje(nome="Cabo 9.1", pontos=[(0.0, 1.3725), (12 * M, 1.3725)], cordoalhas=2,
                        alturas=[(0.0, 6.0), (1.0, 6.0)])
    alto = pl.CaboLaje(nome="Cabo 9.2", pontos=[(0.0, 1.3725), (12 * M, 1.3725)], cordoalhas=2,
                       alturas=[(0.0, 15.0), (1.0, 15.0)])
    nervura = pl.CaboLaje(nome="Cabo 9.3", pontos=[(0.0, 1.22), (12 * M, 1.22)], cordoalhas=2)
    sem_altura = pl.CaboLaje(nome="Cabo 9.4", pontos=[(0.0, 2.2875), (12 * M, 2.2875)], cordoalhas=2)
    pav.cabos_laje.extend([baixo, alto, nervura, sem_altura])
    achados = dict(pp.cabos_sobre_cubetas(pav))
    assert set(achados) == {baixo.id, sem_altura.id}
    assert "eixo a 6.0 cm" in achados[baixo.id] and "sem altura gravada" in achados[sem_altura.id]


# --- 20.3.2.2: faixa externa de apoio ---------------------------------------------------------------------------------
def _faixa_macica():
    """Laje 12 × 10 módulos (7,32 × 6,10 m), cubetas em j = 1, 2, 7, 8; faixa maciça de y = 1,83 a 4,27 (módulos
    3 a 6); cubeta j = 2 vai até 1,525 + 0,2425 = 1,7675 e a j = 7 começa em 4,575 − 0,2425 = 4,3325. Pilar 20 × 20 em
    (3,66; 3,05), h = 0,20: os cabos da faixa concentrada ficam em ±(0,10 + 3,5 · 0,20) = ±0,80 m do eixo do pilar."""
    return _pavimento(12, 10, (1, 2, 7, 8), pilares=[(3.66, 3.05)])


def test_faixa_concentrada_dentro_do_pilar_mais_3_5h_nao_avisa():
    """Largura 1,60, 4 cabos: s = 1,60/4 = 0,40; afastamentos ±0,20 e ±0,60 ≤ 0,80."""
    _proj, ed, pav = _faixa_macica()
    r = _rpu(pav, ed, pontos=[(0.0, 3.05), (12 * M, 3.05)], largura=1.60)
    assert pp.faixa_de_apoio(ed, pav, r) == []


def test_faixa_concentrada_larga_demais_avisa():
    """Largura 2,40, 4 cabos: s = 0,60; afastamentos ±0,30 e ±0,90 > 0,80 → aviso. Sem número de cabos, vale a faixa
    inteira (±1,20) → aviso também."""
    _proj, ed, pav = _faixa_macica()
    r = _rpu(pav, ed, pontos=[(0.0, 3.05), (12 * M, 3.05)], largura=2.40)
    msgs = pp.faixa_de_apoio(ed, pav, r)
    assert len(msgs) == 1 and "P1" in msgs[0] and "20 cm" in msgs[0] and "70 cm" in msgs[0]
    assert [m for _g, i, m in pl.consistencia(pav, ed) if i == r.id and "20.3.2.2" in m]
    r.numero_cabos = 0
    assert len(pp.faixa_de_apoio(ed, pav, r)) == 1


def test_rpu_distribuida_sobre_cubetas_nao_e_faixa_de_apoio():
    """RPU de 3,66 m centrada no pilar pega as cubetas j = 2 e 7: é distribuída, a 20.3.2.2 não se aplica."""
    _proj, ed, pav = _faixa_macica()
    r = _rpu(pav, ed, pontos=[(0.0, 3.05), (12 * M, 3.05)], largura=6 * M)
    assert pp.faixa_de_apoio(ed, pav, r) == []


def test_planta_do_editor_mostra_as_cubetas():
    """O fundo do editor (`laje_desenho.documento_forma`) leva uma polilinha por cubeta no nível «Enchimentos»: 10 × 4
    cubetas na laje 12 × 6 módulos com j = 1..4; a primeira em x 0,61 + (0,61 − 0,485)/2 = 0,6725 a 1,1575."""
    from estructo.aplicacoes import laje_desenho as ld
    _proj, ed, pav = _pavimento(12, 6, range(1, 5))
    doc = ld.documento_forma(ed, pav)
    cub = [o for o in doc.objetos if o.nivel == ld.N_ENCHIMENTO]
    assert len(cub) == 40 and ld.N_ENCHIMENTO in [n.numero for n in doc.niveis]
    xs = sorted({round(p[0], 4) for o in cub for p in o.primitiva.pontos})
    assert xs[:2] == [0.6725, 1.1575]
